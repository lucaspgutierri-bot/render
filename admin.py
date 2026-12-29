"""Administration panel (F2). The server builds the pages and checks every action again.

Who: on this computer, whoever plays; on the public server, the names in ECO_MODERADOR (owners) and
the accounts that an owner made moderators, each with a list of powers (u['staff']).
Nobody else gets the panel, not even in their own city in the browser (mode '').

p['adm'] is None (closed) or dict(tab, who, note). p['boss'] and p['open'] say, for this
connection, whether the password was already given. Messages: {"adm": id, "v": text}, and
{"adm": "senha", "user": ..., "pass": ...} handled in unlock().
Every action goes to data['adminlog'].
"""
import math,time
import guard
from guard import mask
from plan import CENTRES,STORES,EDGE
from events import KINDS as EVENTS
AIR=9                    # level of who is flying: above the houses and cinemas, below the hotel rooms
TOP=70.0
LOG=300
MOST=1_000_000
POWERS=dict(voar='Voar',poderes='Superpoderes',dinheiro='Criar dinheiro',armas='Armas exclusivas',mundo='Mudar o mundo',avisar='Avisar a todos',
    mover='Teleportar',policia='Prender e soltar',moderar='Silenciar e expulsar',eventos='Abrir eventos',suspender='Suspender contas')
ARMS=['Arma comum','Pistola dourada','Raio congelante','Canhão de vento']
ABOUT=['','Dano dobrado e munição sem fim','Paralisa por 5 segundos','Joga longe sem ferir']
HOURS=[('hora_6','Amanhecer',6),('hora_12','Meio-dia',12),('hora_17','Fim de tarde',17.6),('hora_21','Noite',21)]
SKIES=[('tempo_sol','Sol',(0.0,0.0,0.0)),('tempo_nublado','Nublado',(0.0,0.0,.9)),('tempo_chuva','Chuva',(1.0,1.0,1.0)),('tempo_temporal','Temporal',(1.0,1.0,1.0,1.0,1.0,(-1,0))),('tempo_auto','Automático',None)]
TABS=[('eu','Poderes',('voar','poderes','armas')),('gente','Pessoas',('dinheiro','armas','mover','policia','moderar','suspender')),('mundo','Mundo',('mundo','avisar','dinheiro')),('eventos','Eventos',('eventos',)),('equipe','Equipe',()),('registro','Registro',())]
FIELD=dict(gente='Valor em EC',mundo='Aviso ou valor em EC',eventos='Prêmio em EC (opcional)',equipe='Apelido de quem vai moderar')

class Note(Exception):
    """An answer for whoever is at the panel only. It does not go to the log."""

class Admin:
    def __init__(self,world):
        self.w=world
        self.mode=''        # '' nobody, 'local' this computer, 'online' the public server
        self.rules=world.data.setdefault('rules',dict(pay=1,police=True,sky=''))
        self.log=world.data.setdefault('adminlog',[])
        self.sky(self.rules['sky'])

    def setup(self,u):
        for k,v in (('kind',0),('staff',[])):u.setdefault(k,v)
    def enter(self,p):p.update(adm=None,boss=False,open=False,fly=False,y=0.0,up=0.0,god=False,quick=False,ice=0.0)
    def user(self,name):return self.w.data['accounts'][name]

    # ------------------------------------------------------------------ rights
    def owner(self,name):return self.mode=='local' or self.mode=='online' and name in guard.NAMES
    def staff(self,name):return self.owner(name) or self.mode=='online' and bool(self.user(name)['staff'])
    def may(self,name,power):
        """Checked at every action: a power taken away stops working at once."""
        p=self.w.online.get(name)
        return bool(p and p['open'] and (self.owner(name) or self.mode=='online' and power in self.user(name)['staff']))
    def first(self,name):
        """This computer has no password yet: the first one typed becomes the panel's."""
        return self.mode=='local' and not self.w.data.get('panel')

    def arrive(self,name):
        """Just came in with the right password or with Google: the panel does not ask again."""
        if self.staff(name):self.w.online[name].update(open=True,mod=self.may_moderate(name))

    async def unlock(self,name,who,password,where,desk):
        import account
        p=self.w.online[name]
        if not p['adm'] or p['open'] or not self.staff(name):return
        good=False
        try:
            if self.first(name):
                account.fine(password,name)
                kept=await account.slowly(account.lock,password)
                if self.first(name):self.w.data['panel'],good=kept,True
            elif self.mode=='local':
                desk.tries.check(where,'painel');desk.tries.note(where,'painel')
                good=str(who).strip().lower()==name.lower() and await account.slowly(account.opens,str(password)[:account.LONG],self.w.data['panel'])
                if good:desk.tries.forget(where,'painel')
            else:
                right=desk.find(self.w,who)==name
                good=await desk.password(self.w,name,password,where) and right and self.staff(name)
        except ValueError as e:note=str(e)
        else:note='' if good else account.WRONG
        if self.w.online.get(name) is not p or not p['adm']:return
        if good:
            p.update(open=True,mod=self.may_moderate(name))
            tabs=self.tabs(name)
            p['adm'].update(tab=tabs[0][0] if tabs else '',note='')
            self.write(name,'abriu o painel')
        else:p['adm']['note']=note

    def may_moderate(self,name):return self.owner(name) or 'moderar' in self.user(name)['staff']

    def write(self,name,text):
        self.log.append([int(time.time()),name,text])
        del self.log[:-LOG]

    # ------------------------------------------------------------------- pages
    def tabs(self,name):return [[k,label] for k,label,need in TABS if self.owner(name) or any(self.may(name,x) for x in need)]

    def snapshot(self,name):
        p=self.w.online[name]
        a=p['adm']
        if a is None:return None
        if not p['open']:return dict(step='criar' if self.first(name) else 'senha',note=a['note'],user=name)
        title,rows,field=self.page(name,a)
        return dict(step='painel',tab=a['tab'],tabs=self.tabs(name),title=title,rows=rows,field=field,note=a['note'],who=a['who'])

    def page(self,name,a):
        """Rows are [id, label, detail, on]."""
        w,p,me=self.w,self.w.online[name],self.user(name)
        may=lambda x:self.may(name,x)
        tab,who,rows=a['tab'],a['who'],[]
        yes=lambda v:'Ligado' if v else 'Desligado'
        if tab=='eu':
            if may('voar'):rows.append(['voar','Voar','Espaço sobe, C desce',p['fly']])
            if may('poderes'):rows+=[['imortal','Não se machucar',yes(p['god']),p['god']],['veloz','Correr muito rápido',yes(p['quick'])+' • segure Shift',p['quick']],['encher','Encher necessidades e saúde','',False]]
            if may('armas'):rows+=[[f'arma_{i}',label,ABOUT[i],me['gun'] and me['kind']==i] for i,label in enumerate(ARMS) if i]+[['arma_fora','Guardar de vez as armas','',False]]
            return 'Seus poderes',rows,''
        if tab=='gente' and who:
            u,q=self.user(who),w.online.get(who)
            if may('dinheiro'):rows+=[['dar','Dar o valor digitado',f"Tem {u['cash']} EC",False],['tirar','Tirar o valor digitado','',False]]
            if q and who!=name and may('mover'):rows+=[['ir','Ir até a pessoa','',False],['trazer','Trazer até aqui','',False]]
            if q and may('armas'):rows+=[[f'arma_{i}','Dar: '+label,'',u['gun'] and u['kind']==i] for i,label in enumerate(ARMS)]+[['arma_fora','Tirar a arma','',False]]
            if q and may('policia'):rows+=[['soltar','Soltar e limpar a ficha','',False]] if u['jail']>0 or u['heat'] or u['fuga'] else [['prender','Prender','',False]]
            if who!=name:
                if may('moderar'):rows+=[['calar','Tirar o silêncio' if u.get('mute',0)>time.time() else 'Silenciar por 1 dia','',False]]+([['expulsar','Tirar da cidade agora','Pode voltar',False]] if q else [])
                if w.firms.mine(who):
                    if may('moderar'):rows.append(['placa','Apagar o nome das lojas','Volta ao nome da cidade',False])
                    if may('suspender'):rows.append(['lojas','Devolver as lojas à cidade','A pessoa recebe o valor',False])
                if may('suspender'):rows.append(['suspender','Permitir que volte' if u.get('ban') else 'Suspender a conta','',bool(u.get('ban'))])
                if self.owner(name) and self.mode=='online' and who not in guard.NAMES:rows+=[['codigo','Gerar código de nova senha','Para quem esqueceu',False],['cargo','Permissões de moderador',f"{len(u['staff'])} de {len(POWERS)}",bool(u['staff'])]]
            return who+(' • Online' if q else ' • Fora da cidade'),rows,FIELD['gente'] if may('dinheiro') else ''
        if tab=='gente':
            names=[name]+sorted(n for n in w.online if n!=name)
            rest=sorted(n for n,u in w.data['accounts'].items() if n not in w.online and (u.get('ban') or u.get('mute',0)>time.time() or u.get('staff')))
            for n in names+rest:rows.append(['p_'+n,n,'Você' if n==name else 'Suspenso' if self.user(n).get('ban') else 'Moderador' if self.user(n).get('staff') else 'Online' if n in w.online else 'Fora',False])
            return f'{len(w.online)} na cidade',rows,''
        if tab=='mundo':
            r=self.rules
            if may('avisar'):rows.append(['avisar','Enviar o aviso digitado','Todos recebem',False])
            if may('dinheiro'):rows.append(['todos','Dar o valor digitado a todos',f'{len(w.online)} na cidade',False])
            if may('mundo'):
                rows+=[[k,label,'Hora',False] for k,label,_ in HOURS]
                rows+=[[k,label,'Tempo',r['sky']==('' if k=='tempo_auto' else k)] for k,label,_ in SKIES]
                rows+=[[f'pagar_{n}',f'Salário × {n}','Trabalhos',r['pay']==n] for n in (1,2,3)]
                rows+=[['guarda','Polícia na rua',yes(r['police']),r['police']],['trava','Carros trancados',yes(r['trava'])+' • abrir exige gazua',r['trava']],['limpar','Limpar a cidade','',False]]
            return 'Mundo',rows,FIELD['mundo'] if may('avisar') or may('dinheiro') else ''
        if tab=='eventos':
            e=w.events.now
            if e:rows=[['encerrar','Encerrar agora','Começa em %d s'%math.ceil(e['wait']) if e['wait']>0 else 'Acaba em %d s'%math.ceil(e['left']),False]]
            else:rows=[['ev_'+k,v[0],f'Prêmio comum: {v[1]} EC',False] for k,v in EVENTS.items()]
            rows.append(['auto','Eventos automáticos',yes(self.rules['auto'])+' • 10h e 17h',self.rules['auto']])
            return ('Agora: '+EVENTS[e['kind']][0]) if e else 'Abrir um evento',rows,'' if e else FIELD['eventos']
        if tab=='equipe' and who:
            u=self.user(who)
            return 'O que '+who+' pode fazer',[['pode_'+k,label,'Sim' if k in u['staff'] else 'Não',k in u['staff']] for k,label in POWERS.items()]+[['demitir','Tirar da equipe','',False]],''
        if tab=='equipe':
            if self.mode=='local':return 'Neste computador, só você administra. A equipe vale para a cidade online.',[],''
            rows=[['nomear','Tornar moderador','Depois escolha o que pode',False]]
            rows+=[['e_'+n,n,f"{len(u['staff'])} permissões",False] for n,u in w.data['accounts'].items() if u.get('staff')]
            return 'Moderadores',rows,FIELD['equipe']
        rows=[[f'l_{i}',f'{who_}: {text}',time.strftime('%d/%m %H:%M',time.gmtime(at-10800)),False] for i,(at,who_,text) in enumerate(reversed(self.log[-60:]))]
        return 'Últimas ações',rows,''

    # ----------------------------------------------------------------- actions
    def act(self,name,what,value=''):
        """value: the text in the field. Everything is refused unless this very page offers it."""
        p=self.w.online[name]
        if what=='abrir':
            # Nothing happens for whoever is not in the team.
            if self.staff(name):p['adm']=dict(tab=(self.tabs(name) or [['']])[0][0] if p['open'] else '',who='',note='')
            return
        a=p['adm']
        if a is None:return
        if what=='fechar':
            p['adm']=None
            return
        if not p['open']:return
        if not self.staff(name):
            p.update(open=False,adm=None,mod=False)
            self.calm(p)
            return
        a['note']=''
        if what=='voltar':
            a['who']=''
            return
        if what.startswith('t_'):
            if what[2:] in [t[0] for t in self.tabs(name)]:a.update(tab=what[2:],who='')
            return
        _,rows,_=self.page(name,a)
        if what not in [r[0] for r in rows]:return
        if what.startswith('l_'):return
        if what.startswith(('p_','e_')):
            a['who']=what[2:]
            return
        who=a['who'] or name
        try:text=getattr(self,'on_'+a['tab'])(name,what,who,str(value)[:160].strip())
        except Note as e:a['note']=str(e)
        else:
            a['note']=text[:1].upper()+text[1:]
            if text:self.write(name,text)

    def amount(self,text):
        digits=''.join(c for c in text if c in '0123456789')[:9]
        return min(MOST,int(digits)) if digits else 0

    def give(self,name,i):
        u=self.user(name)
        u.update(gun=i>=0,kind=max(0,i),ammo=u['ammo'] if i else max(12,u['ammo']))
        if i<0:
            u['ammo']=0
            if name in self.w.online:self.w.online[name]['armed']=False

    def on_eu(self,name,what,who,value):
        p=self.w.online[name]
        if what=='voar':return self.land(name) if p['fly'] else self.fly(name)
        if what=='imortal':
            p['god']=not p['god']
            return 'não se machuca mais' if p['god'] else 'pode se machucar de novo'
        if what=='veloz':
            p['quick']=not p['quick']
            return 'corre muito rápido' if p['quick'] else 'corre na velocidade normal'
        if what=='encher':
            self.user(name)['needs']=[100.0]*6
            p.update(hp=100.0,energy=100)
            return 'encheu as próprias necessidades'
        i=-1 if what=='arma_fora' else int(what[5:])
        self.give(name,i)
        return 'ficou sem armas' if i<0 else f'pegou: {ARMS[i]} (tecla X)'

    def on_gente(self,name,what,who,value):
        u,q=self.user(who),self.w.online.get(who)
        tell=lambda text:self.w.crime.tell(who,text) if who!=name else None
        if what in ('dar','tirar'):
            n=self.amount(value)
            if not n:raise Note('Digite o valor no campo.')
            if what=='dar':n=min(n,max(0,10**9-round(u['cash'])));u['cash']+=n
            else:n=min(n,int(u['cash']));u['cash']-=n
            tell(f"A administração {'deu' if what=='dar' else 'retirou'} {n} EC.")
            return f"{'deu' if what=='dar' else 'tirou'} {n} EC {'a' if what=='dar' else 'de'} {who}"
        if what.startswith('arma_'):
            i=-1 if what=='arma_fora' else int(what[5:])
            self.give(who,i)
            tell('Sua arma foi retirada.' if i<0 else f'Você ganhou: {ARMS[i]}. Aperte X.')
            return f'tirou a arma de {who}' if i<0 else f'deu {ARMS[i]} a {who}'
        if what in ('ir','trazer'):
            a,b=(name,who) if what=='ir' else (who,name)
            text=self.bring(a,b)
            if text:raise Note(text+'.')
            tell('A administração trouxe você.') if what=='trazer' else None
            return f'foi até {who}' if what=='ir' else f'trouxe {who}'
        if what=='prender':
            self.w.online[who].update(god=False)
            if q['fly']:self.land(who)
            self.w.crime.arrest(who)
            return f'prendeu {who}'
        if what=='soltar':
            if u['jail']>0:u['jail']=.01
            u.update(heat=0.0,fuga=False,loot=0)
            tell('A administração limpou a sua ficha.')
            return f'soltou {who} e limpou a ficha'
        if what=='placa':
            for j in self.w.firms.mine(who):self.w.firms.of(j)['name']=self.w.firms.title(j)
            tell('A administração trocou o nome da sua loja.')
            return f'apagou o nome das lojas de {who}'
        if what=='lojas':
            self.w.plots.leave(who)
            for j in self.w.firms.mine(who):self.w.firms.close(j,'A administração devolveu a sua loja à cidade. O valor foi pago.')
            return f'devolveu as lojas de {who} à cidade'
        if what in ('calar','expulsar','suspender'):
            text=self.w.guard.punish(name,who,what)
            if text==guard.NOT_THIS:raise Note(text)
            return text
        if what=='codigo':
            self.write(name,f'gerou um código de nova senha para {who}')
            # Shown to the owner only and never written in the log.
            raise Note(f'Código de {who}: {self.w.guard.code(u)} • serve uma vez.')
        self.w.online[name]['adm'].update(tab='equipe',who=who)
        return ''

    def on_mundo(self,name,what,who,value):
        w=self.w
        if what=='avisar':
            text=mask(' '.join(value.split()))[:120]
            if len(text)<2:raise Note('Digite o aviso no campo.')
            for n in w.online:w.crime.tell(n,'Aviso: '+text)
            return 'avisou: '+text
        if what=='todos':
            n=self.amount(value)
            if not n:raise Note('Digite o valor no campo.')
            for q in w.online:
                self.user(q)['cash']+=n
                w.crime.tell(q,f'A administração deu {n} EC a todos!')
            return f'deu {n} EC a {len(w.online)} pessoas'
        for k,label,hour in HOURS:
            if what!=k:continue
            now=(8+w.data['seconds']*.4/60)%24
            w.data['seconds']+=(hour-now)%24*150
            w.mobility.set_time(w.data['seconds'])
            return 'mudou a hora: '+label
        for k,label,_ in SKIES:
            if what!=k:continue
            self.rules['sky']='' if k=='tempo_auto' else k
            self.sky(self.rules['sky'])
            return 'mudou o tempo: '+label
        if what.startswith('pagar_'):
            self.rules['pay']=int(what[6:])
            return f"mudou o salário: × {self.rules['pay']}"
        if what=='guarda':
            self.rules['police']=not self.rules['police']
            if not self.rules['police']:
                for u in w.data['accounts'].values():u['heat']=0.0
            return 'chamou a polícia de volta' if self.rules['police'] else 'tirou a polícia da rua'
        if what=='trava':
            self.rules['trava']=not self.rules['trava']
            return 'trancou os carros da cidade' if self.rules['trava'] else 'destrancou os carros da cidade'
        w.data['town']['clean']=100.0
        return 'limpou a cidade'

    def on_eventos(self,name,what,who,value):
        if what=='auto':
            self.rules['auto']=not self.rules['auto']
            return 'ligou os eventos automáticos' if self.rules['auto'] else 'desligou os eventos automáticos'
        if what=='encerrar':
            self.w.events.close('A administração encerrou o evento.')
            return 'encerrou o evento'
        prize=self.amount(value)
        # Who cannot create money opens events with the usual prize at most.
        usual=EVENTS[what[3:]][1]
        if not self.may(name,'dinheiro'):prize=min(prize,usual)
        self.w.events.open(what[3:],prize,name)
        return f'abriu: {EVENTS[what[3:]][0]}, prêmio de {prize or usual} EC'

    def on_equipe(self,name,what,who,value):
        if not self.owner(name) or self.mode!='online':return ''
        a=self.w.online[name]['adm']
        if what=='nomear':
            who=next((n for n in self.w.data['accounts'] if n.lower()==value.lower()),'')
            if not who:raise Note('Nenhuma conta com esse apelido.')
            if who in guard.NAMES:raise Note('Essa conta já pode tudo.')
            a['who']=who
            return ''
        u=self.user(who)
        if what=='demitir':
            u['staff']=[]
            a['who']=''
        else:
            k=what[5:]
            if k in u['staff']:u['staff'].remove(k)
            else:u['staff'].append(k)
        q=self.w.online.get(who)
        if q:
            q['mod']=q['open'] and self.may_moderate(who)
            self.calm(q)
        return f'tirou {who} da equipe' if what=='demitir' else f"{who}: {POWERS[k]} {'permitido' if k in u['staff'] else 'proibido'}"

    def on_registro(self,*_):return ''

    # ------------------------------------------------------------------ powers
    def calm(self,p):
        """Ends the powers that the player no longer has."""
        n=p['name']
        if p['fly'] and not self.may(n,'voar'):self.land(n)
        if not self.may(n,'poderes'):p.update(god=False,quick=False)

    def fly(self,name):
        p=self.w.online[name]
        if p['car']>=0 or p['level'] or p['scene'] or p['down']>0 or p['x']>EDGE or p['evict'] or p['busy']>0 or p['task'] or p['carry']:raise Note('Para voar, fique a pé, no térreo e com as mãos livres.')
        p.update(fly=True,level=AIR,y=max(p['y'],1.6),shift=None,talk=-1,armed=False,seat=-1)
        self.w.crime.tell(name,'Espaço sobe, C desce, Shift acelera.')
        return 'começou a voar'

    def land(self,name):
        p=self.w.online[name]
        p.update(fly=False,level=0,y=0.0,up=0.0)
        self.place(name,p['x'],p['z'])
        return 'pousou'

    def place(self,name,x,z):
        """The nearest free place of the street."""
        p,w=self.w.online[name],self.w
        for r in range(0,60):
            for k in range(max(1,r*4)):
                a=k/max(1,r*4)*math.tau
                px,pz=x+math.cos(a)*r*.6,z+math.sin(a)*r*.6
                if px<EDGE and not w.blocked(px,pz) and not w.mobility.blocked(px,pz):
                    p.update(x=px,z=pz)
                    self.user(name).update(x=px,z=pz)
                    return

    def bring(self,who,to):
        p,q=self.w.online.get(who),self.w.online.get(to)
        if not p or not q:return 'Essa pessoa saiu da cidade'
        if any(self.user(n)['jail']>0 for n in (who,to)):return 'Não dá com alguém preso'
        if q['x']>EDGE or p['x']>EDGE or q['level'] not in (0,AIR) or p['level'] not in (0,AIR) or p['scene'] or p['evict'] or p['task'] or p['down']>0:return 'Agora não: alguém está em outro lugar ou ocupado'
        self.w.mobility.park(self.w,who,True)
        if p['fly']:p.update(x=q['x'],z=q['z'])
        else:self.place(who,q['x']+1,q['z']+.6)
        return ''

    def sky(self,k):self.w.weather.force=dict((a,c) for a,_,c in SKIES).get(k)

    def move(self,name,p,dt):
        """Flight: no walls, up to the clouds."""
        dx,dz,run=p['move']
        up=p['up']
        if time.monotonic()-p['last']>.45:dx=dz=up=0
        speed=(26 if run else 11)*dt/max(1,math.hypot(dx,dz))
        p['x']=min(EDGE-2,max(-154,p['x']+dx*speed))
        p['z']=min(72,max(-146,p['z']+dz*speed))
        p['y']=min(TOP,p['y']+up*(14 if run else 7)*dt)
        p.update(walk=False,running=False,gesture='voar' if dx*dx+dz*dz>.01 else 'pairar',duration=.2)
        self.user(name).update(x=p['x'],z=p['z'])
        if p['y']<.3:
            self.land(name)
            self.w.crime.tell(name,'Você pousou.')
