"""The phone: apps that work anywhere. Rules only, game/phone_ui.gd draws it.

p['phone'] is None (put away), 'home', an app of APPS, 'c_<resident>', 'm_<player>', 'd_<player>' (report),
'aparelho', and for moderators 'moderacao', 'pessoas', 'r_<report>' and 'a_<player>'.
The server sends the rows of the current screen and accepts only those rows back.
"""
import time
import guard
from plan import KINDS,STORES

APPS=['banco','mensagens','contatos','cidade','jornal','perfil','mapa','policia']
LABELS=['Banco','Mensagens','Contatos','Cidade','Jornal','Perfil','Mapa','Polícia']
SAME={'cidade':'prefeitura','banco':'banco','jornal':'jornal'}     # screens shared with the counters
ROWS,LOG,CHATS,LENGTH=8,30,20,140

def tidy(text):
    """One line without control or invisible formatting characters."""
    return ' '.join(''.join(c if c.isprintable() else ' ' for c in str(text)[:600]).split())[:LENGTH]

class Phone:
    def __init__(self,world):self.w=world

    def setup(self,u):
        u.setdefault('chats',{})
        u.setdefault('blocked',[])

    def enter(self,p):p.update(phone=None,sent=0.0,code='')
    def user(self,name):return self.w.data['accounts'][name]
    def mail(self,name):return sum(c['new'] for c in self.user(name)['chats'].values())

    def refuse(self,name):
        """Why the phone cannot be used now, or ''."""
        p=self.w.online[name]
        if self.user(name)['jail']>0:return 'O celular ficou na recepção da prisão.'
        if p['car']>=0:return 'Saia do carro para usar o celular.'
        if p['down']>0 or p['busy']>0 or p['shift'] or p['carry'] or p['evict'] or p['scene'] or p['task'] or p['armed'] or p['hands'] or p['cam']>=0:return 'Suas mãos estão ocupadas.'
        return ''

    # --------------------------------------------------------------- screens
    def screen(self,name):
        p,u=self.w.online[name],self.user(name)
        at=p['phone']
        rows,chat,note,to=[],None,'',''
        life=self.w.life
        if at=='home':
            title='Porto Aurora'
            mail=self.mail(name)
            rows=[[a,l,str(mail) if a=='mensagens' and mail else ''] for a,l in zip(APPS,LABELS)]
            n=self.w.firms.count(name)
            if n>=0:rows.append(['empresa','Empresa',str(n) if n else ''])
            if self.w.guard.moderator(name) and (len(self.w.data['accounts'])>1 or self.w.guard.reports):
                n=len(self.w.guard.open())
                rows.append(['moderacao','Moderação',str(n) if n else ''])
        elif at in SAME:
            title,rows=self.w.town.page(name,SAME[at])
        elif at=='policia':title,rows,note=self.w.cases.page(name)
        elif at=='autos':title,note,rows=self.w.justice.record(name)
        elif at=='empresa' or at[:2] in ('f_','g_','n_','v_'):
            title,note,rows=self.w.firms.screen(name,at)
            if at[0]=='n' and note and self.w.firms.of(int(at[2:])):to='placa'
        elif at=='contatos':
            from life import NAMES,bond
            title='Contatos'
            known=sorted((int(k) for k,v in u['friends'].items() if v>0),key=lambda k:-u['friends'][str(k)])
            rows=[[f'c_{k}',NAMES[k],bond(u['friends'][str(k)])] for k in known[:ROWS]]
            note='' if rows else 'Converse com moradores para salvar o contato deles aqui.'
        elif at.startswith('c_'):
            from life import NAMES,bond
            k=int(at[2:])
            v=u['friends'].get(str(k),0)
            title=NAMES[k]
            note=f'{bond(v)} • {v}/100. '+self.w.mobility.routine.note(k)
            rows=[['convidar','Convidar para a sua casa','' if v>=20 else 'A partir de Conhecido']]
        elif at=='mensagens':
            title='Mensagens'
            talked=sorted(u['chats'],key=lambda n:-u['chats'][n]['at'])
            names=talked+sorted(n for n in self.w.online if n!=name and n not in talked)
            rows=[[f'm_{n}',n,'Bloqueado' if n in u['blocked'] else f"{u['chats'][n]['new']} novas" if n in talked and u['chats'][n]['new']
                   else 'Online' if n in self.w.online else ''] for n in names[:ROWS]]
            note='' if rows else 'Ninguém mais está na cidade agora.'
        elif at.startswith('m_'):
            to=title=at[2:]
            chat=[m[:2] for m in u['chats'].get(to,dict(log=[]))['log'][-12:]]
            rows=[['bloquear','Desbloquear' if to in u['blocked'] else 'Bloquear',''],['denunciar','Denunciar','']]
        elif at.startswith('d_'):
            title='Denunciar '+at[2:]
            note='A moderação recebe as últimas mensagens desta conversa, e a pessoa fica bloqueada para você. Se for algo sério, conte também a um adulto de confiança.'
            rows=[['por_'+k,v,''] for k,v in guard.WHY.items()]
        elif at=='aparelho':
            title='Usar em outro aparelho'
            if p['code']:note=f"Seu código:\n{p['code']}\n\nAnote em um lugar seguro: ele não aparece de novo e vale uma vez. No outro aparelho, escreva o mesmo apelido e toque em Já é minha conta."
            else:note='Crie um código e guarde. Com ele você entra na mesma conta em outro aparelho, mesmo se perder este. Não mostre a ninguém.'+(' Você já tem um código guardado: criar outro cancela o antigo.' if u['code'] else '')
            rows=[['gerar','Criar outro código' if p['code'] or u['code'] else 'Criar o código','']]
            if u['keys']:rows.append(['so_aqui','Sair dos outros aparelhos',''])
        elif at in ('moderacao','pessoas') or at[:2] in ('r_','a_'):
            title,note,rows=self.moderate(name,at)
        else:
            from life import TITLES
            from town import DIPLOMAS
            title='Perfil'
            jobs=sorted(u['jobs'].items(),key=lambda j:-j[1])
            best=life.level(u,jobs[0][0]) if jobs else 0
            lot=self.w.mobility.routine.lot_of(name)
            h=u['hotel']
            rows=[['info_nivel','Nível',str(1+sum(u['jobs'].values())//60)],
                  ['info_cargo','Melhor cargo',TITLES[best-1] if best else 'Nenhum ainda'],
                  ['info_estudo','Estudo',DIPLOMAS[u['diploma']]],
                  ['info_saude','Saúde','Doente' if u['sick'] else 'Boa'],
                  ['info_fisico','Preparo físico',f"{u['fit']}/10"],
                  ['info_ficha','Ficha na polícia',f"{u['ficha']} prisões" if u['ficha'] else 'Limpa'],
                  ['info_casa','Casa',f'Lote {lot+1:02d}' if lot>=0 else f"{STORES[h['at']][2]} • {self.w.hotel.left(h)}" if h else 'Sem lugar para morar'],
                  ['aparelho','Usar em outro aparelho','Código da conta']]
        return dict(app=at,title=title,rows=rows,note=note,chat=chat,to=to)

    def moderate(self,name,at):
        g=self.w.guard
        if at=='moderacao':
            open_=g.open()
            return 'Moderação','' if open_ else 'Nenhuma denúncia para ver.',[[f"r_{r['id']}",r['who'],guard.WHY[r['why']]] for r in open_[:ROWS-1]]+[['pessoas','Jogadores','Silenciar, tirar ou suspender']]
        if at=='pessoas':
            rows=[['a_'+n,n,g.status(n)] for n in g.people(name)[:ROWS]]
            return 'Jogadores','' if rows else 'Só você está na cidade.',rows
        if at.startswith('a_'):return at[2:],g.status(at[2:]),g.powers(at[2:],name)
        r=next((r for r in g.reports if str(r['id'])==at[2:]),None)
        if not r:return 'Moderação','Esta denúncia saiu da lista.',[]
        lines=[f'{who}: {text}' for who,text in r['log'][-6:]]
        note=f"{guard.WHY[r['why']]} • enviada por {r['by']}\n\n"+('\n'.join(lines) or 'Sem mensagens na conversa.')
        return r['who'],note,[['a_'+r['who'],'Decidir o que fazer',g.status(r['who'])],['arquivar','Encerrar a denúncia','']]

    # --------------------------------------------------------------- actions
    def act(self,name,what):
        p,u=self.w.online[name],self.user(name)
        if what=='fechar':
            p['phone']=None
            return ''
        why=self.refuse(name)
        if why:
            p['phone']=None
            return why
        at=p['phone']
        if what=='abrir':
            if at is None:p['phone']='home'
            return ''
        if at is None:return ''
        if what=='voltar':
            if at[:2] in ('g_','n_','v_'):p['phone']='f_'+at[2:]
            else:p['phone']={'f_':'empresa','m_':'mensagens','c_':'contatos','d_':'m_'+at[2:],'r_':'moderacao','a_':'pessoas'}.get(at[:2],{'aparelho':'perfil','pessoas':'moderacao','autos':'policia'}.get(at,'home'))
            return ''
        if what not in [r[0] for r in self.screen(name)['rows']] or what.startswith('info_'):return ''
        if what=='mapa':
            p['phone']=None
            return ''
        if what=='denunciar' and at.startswith('m_'):
            p['phone']='d_'+at[2:]
            return ''
        if at in ('home','contatos','mensagens','moderacao','pessoas','empresa') or what[:2] in ('g_','n_','v_') and at[:2]=='f_' or what in ('aparelho','autos') or what.startswith('a_'):
            p.update(phone=what,code='')
            if what.startswith('m_') and what[2:] in u['chats']:u['chats'][what[2:]]['new']=0
            return ''
        text=''
        if at[:2] in ('f_','g_','v_'):text=self.w.firms.manage(name,at,what)
        elif at=='policia' and what[:2]=='j_':text=self.w.justice.join(name,what)
        elif what=='ligar_190':text=self.w.cases.call(name)
        elif what=='convidar':
            from life import NAMES
            k=int(at[2:])
            if u['friends'].get(str(k),0)<20:return 'Vocês ainda não se conhecem bem.'
            text=self.w.mobility.routine.invite(k,name) or 'Já estou indo!'
            text=f'{NAMES[k]}: {text}'
        elif what=='bloquear':
            to=at[2:]
            if to in u['blocked']:u['blocked'].remove(to)
            else:u['blocked'].append(to)
            text=to+(' foi bloqueado.' if to in u['blocked'] else ' foi desbloqueado.')
        elif at.startswith('d_'):
            p['phone']='mensagens'
            text=self.w.guard.report(name,at[2:],what[4:])
        elif what=='gerar':p['code'],text=self.w.guard.code(u),'Código criado. Anote!'
        elif what=='so_aqui':
            u.update(key=p['key'],keys=[])
            text='A conta agora só abre neste aparelho.'
        elif what=='arquivar':
            for r in self.w.guard.reports:
                if str(r['id'])==at[2:]:r['done']=True
            p['phone']='moderacao'
        elif at.startswith('a_'):text=self.w.guard.punish(name,at[2:],what)
        elif at=='banco':text=self.w.town.bank(u,what)
        elif what=='mutirao':
            shop=min(range(len(STORES)),key=lambda j:abs(STORES[j][0]-p['x'])+abs(STORES[j][1]-p['z']))
            p['phone']=None
            text=self.w.gigs.start(name,'mutirao',shop)
        elif at=='cidade':text=self.w.town.donate(name,u,what[5:])
        self.w.save()
        return text

    def say(self,name,to,text):
        """Sends a message from the open conversation. Offline players read it later."""
        p,u=self.w.online[name],self.user(name)
        if (p['phone'] or '')[:2]=='n_' and to=='placa':
            text=self.w.guard.muted(u) or self.w.firms.rename(name,int(p['phone'][2:]),tidy(text))
            self.w.save()
            return text
        text=guard.mask(tidy(text))[:LENGTH]
        if not text or p['phone']!='m_'+str(to) or to==name or to not in self.w.data['accounts']:return ''
        if to in u['blocked']:return 'Desbloqueie para conversar.'
        why=self.w.guard.muted(u)
        if why:return why
        now=time.monotonic()
        if now-p['sent']<.8:return 'Espere um instante para enviar outra.'
        p['sent']=now
        them=self.user(to)
        self.setup(them)
        if name in them['blocked']:return 'Este jogador não recebe suas mensagens.'
        reading=to in self.w.online and self.w.online[to]['phone']=='m_'+name
        for who,other,mine in ((u,to,1),(them,name,0)):
            c=who['chats'].setdefault(other,dict(log=[],new=0,at=0))
            c['log']=(c['log']+[[mine,text]])[-LOG:]
            c['at']=self.w.data['seconds']
            if not mine and not reading:c['new']+=1
            while len(who['chats'])>CHATS:del who['chats'][min((n for n in who['chats'] if n!=other),key=lambda n:who['chats'][n]['at'])]
        if to in self.w.online and not reading:
            q=self.w.online[to]
            q.update(msg=f'Mensagem de {name}. Está no celular.',seq=q['seq']+1)
        self.w.save()
        return ''

    def advance(self,dt):
        for name,p in self.w.online.items():
            if p['phone'] is not None and self.refuse(name):p['phone']=None

    def snapshot(self,name):return self.screen(name) if self.w.online[name]['phone'] is not None else None
