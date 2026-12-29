"""A player who grows up in a family: born as the child of another player, or going back to it later.

Screens 'infancia' and 'nascer' of the phone, inside Família. u['small'] = None or dict(pai, idade, wait, look),
with age from 7 to 18; pai is '' when an aunt of the city raises the child. u['pais'] keeps who raised them,
u['aceita_filhos'] is the switch of who wants to be a parent (off at first).
Safety, on purpose: a child is always dressed; nothing hurts it; it does not date, work, drive, buy land, fight or
break the law; it does only what is in MAY. Who raised somebody, and brothers, can never date. The
child or the parent leaves at any moment, and "Virar adulto agora" ends the childhood at once.
"""
import math,random
from plan import CENTRES
import style

START,ADULT=7.0,18.0
YEAR=240.0                      # seconds in the city for each year
LESSON,REST=20.0,150.0          # length of a lesson and time until the next activity
STARS_N,STARS_TIME=5,120.0
POCKET=30
AUNT='a tia-avó Zulmira'
MAY=set('''abrir falar voltar receber piada conversa elogio presente provador suco almoco bolo agua lanche livro filme visita
flores consulta fatia pizza refri casquinha sundae milk corte banho soneca usar_cama usar_cama2 usar_cozinha usar_chuveiro
usar_tv usar_estante usar_sofa usar_lavadora usar_guarda_roupa subir dormir ducha tv sentar levantar sair_sala reclamar_filme descer
conversar repousar pao pastel caldo massa peixe torta brigadeiro cupcake passeio reforco vitamina remedio sabonete exame lentes caderno bola'''.split())
HOME=('fotos','mensagens','contatos','perfil','mapa','bicho','moderacao')
PROFILE=('info_estudo','info_saude','familia','aparelho')
NEVER=('namorar','pedir_par','casal','convidar')
OPS='xkutgbhj'                  # keys of weapons, clothes off, houses
NO='Isso é coisa de gente grande.'

def dist(a,b):return math.hypot(a[0]-b[0],a[1]-b[1])

class Growing:
    def __init__(self,world):
        self.w=world
        self.random=random.Random()

    def setup(self,u):
        for k,v in (('small',None),('pais',[]),('aceita_filhos',False),('pares',[]),('cresceu',False)):u.setdefault(k,v)
    def enter(self,p):p.update(small=bool(self.user(p['name'])['small']),asked_kid='')
    def user(self,name):return self.w.data['accounts'][name]
    def tell(self,name,text):self.w.estate.write(name,text)

    # ------------------------------------------------------------ rules
    def relatives(self,a,b):
        """Parent and child, or raised by the same person, for ever."""
        u,v=self.user(a),self.user(b)
        return a in v['pais'] or b in u['pais'] or bool(set(u['pais'])&set(v['pais']))
    def children(self,name):return [n for n,u in self.w.data['accounts'].items() if (u.get('small') or {}).get('pai')==name]
    def parents(self,name):
        """Players in the city who can raise this one."""
        u=self.user(name)
        return [n for n in self.w.online if n!=name and self.user(n)['aceita_filhos'] and not self.user(n)['small'] and self.user(n)['jail']<=0
                and n not in u['blocked'] and name not in self.user(n)['blocked'] and n not in u['pares'] and name not in self.user(n)['pais']]
    def why(self,name):
        """Why this player cannot become a child now, or ''."""
        p,u=self.w.online[name],self.user(name)
        if u['small']:return 'Você já é criança.'
        if u['love'] or u['par']:return 'Termine o relacionamento antes.'
        if u['kid'] or self.children(name):return 'Você tem alguém para criar.'
        if u['jail']>0 or u['heat']>=1 or u['fuga'] or u['loot']:return 'Resolva-se com a polícia antes.'
        if p['duty'] or p['cop'] or p['gig'] or p['work']>=0 or p['shift'] or p['sacks']:return 'Termine o trabalho antes.'
        if p['car']>=0 or p['down']>0 or p['hurt']>0 or p['scene'] or p['task'] or p['evict'] or p['level']:return 'Vá para a rua e fique livre antes.'
        return ''

    def begin(self,name,parent=''):
        p,u=self.w.online[name],self.user(name)
        look=u['look']
        u['small']=dict(pai=parent,idade=START,wait=0.0,look=[look[5],look[6],look[7]])
        look=u['look']=list(look)
        look[5]=0
        if style.TOPS[look[6]][5:]==[2]:look[6]=0
        if style.PANTS[look[7]][5:]==[3]:look[7]=0
        u['shirt']=True
        u['aceita']=u['aceita_filhos']=False
        if parent and parent not in u['pais']:u['pais'].append(parent)
        p.update(small=True,shirt=True,asked='',asked_kid='',kid=False,armed=False,mask=False,hands=False,buying=-1,carry=False)
        u['carry']=False
        self.w.town.report(f'{name} chegou à família de {parent}' if parent else f'{name} está crescendo em Porto Aurora')
        self.w.save()

    def finish(self,name):
        """Adult again."""
        p,u=self.w.online.get(name),self.user(name)
        s,u['small']=u['small'],None
        u['look']=list(u['look'])
        u['look'][5]=s['look'][0]
        if p:p.update(small=False,gig=None if p['gig'] and p['gig']['kind']=='estrelas' else p['gig'])
        text='Você agora é adulto. A cidade inteira está aberta para você.'
        if s['idade']>=ADULT and not u['cresceu']:
            u['cresceu']=True
            u['cash']+=300
            text='Feliz aniversário de 18 anos! Você ganhou 300 EC para começar a vida adulta.'
            self.w.town.report(f'{name} fez 18 anos')
        if s['pai'] in self.w.data['accounts']:self.tell(s['pai'],f'{name} cresceu e agora é adulto.')
        self.w.save()
        return text

    def years(self,name,n):
        s=self.user(name)['small']
        before=int(s['idade'])
        s['idade']=min(ADULT,s['idade']+n)
        if s['idade']>=ADULT:return self.finish(name)
        return f"Você fez {int(s['idade'])} anos!" if int(s['idade'])>before else ''

    # ------------------------------------------------------------ what a child may do
    def menu(self,m):
        """The same menu, only with what a child may do."""
        if not m:return m
        rows=[r for r in m['rows'] if r[0] in MAY]
        return dict(m,rows=rows) if rows else None
    def phone(self,at,rows):
        if at=='home':return [r for r in rows if r[0] in HOME]
        if at=='perfil':return [r for r in rows if r[0] in PROFILE]
        return [r for r in rows if r[0] not in NEVER]
    def clothes(self,look):
        """'' when a child may wear this."""
        if style.TOPS[look[6]][5:]==[2] or style.PANTS[look[7]][5:]==[3]:return 'Criança anda sempre vestida.'
        return 'Barba só depois de crescer.' if look[5] else ''
    def first(self,name):
        """Right after the first look is saved: offers a family, when somebody in the city wants to be a parent."""
        if self.parents(name) and not self.why(name):self.w.online[name]['phone']='nascer'

    # ------------------------------------------------------------ screens
    def owns(self,at):return at in ('infancia','nascer')
    def back(self,name,at):return 'infancia' if at=='nascer' else 'perfil' if self.user(name)['small'] else 'familia'
    def row(self,name):
        n=len(self.children(name))
        return ['infancia','Filhos jogadores e infância','Pedido novo' if self.w.online[name]['asked_kid'] else str(n) if n else '']

    def screen(self,name,at):
        p,u=self.w.online[name],self.user(name)
        s=u['small']
        if s:
            note=f"{int(s['idade'])} anos • {'com '+s['pai'] if s['pai'] else 'com '+AUNT}.\nVocê cresce com o tempo, e mais rápido na escola, brincando e perto da família."
            rows=[]
            if s['wait']<=0 and not p['gig']:
                rows.append(['estrelas','Caça às estrelas','Cresce mais'])
                rows.append(['aula','Assistir à aula','Cresce mais' if self.w.couple.at_school(p) else 'Na porta da escola'])
            if s['pai']:rows.append(['sair_familia','Morar com '+AUNT,''])
            rows.append(['adulto','Virar adulto agora',''])
            return 'Infância',note,rows
        if at=='nascer':
            return 'Crescer em uma família','Escolha quem vai criar você. A pessoa precisa aceitar. Você começa com 7 anos e cresce até os 18.',[['pai_'+n,n,'Na cidade'] for n in self.parents(name)[:6]]+[['tia_avo','Crescer com '+AUNT,'Sem esperar']]
        rows=[]
        if p['asked_kid']:rows+=[['cf_sim','Aceitar '+p['asked_kid']+' na família',''],['cf_nao','Recusar com educação','']]
        rows.append(['aceita_filhos','Aceitar filhos jogadores','Ligado' if u['aceita_filhos'] else 'Desligado'])
        kids=self.children(name)
        for n in kids[:3]:rows.append(['mesada_'+n,'Dar mesada a '+n,f'{POCKET} EC'])
        if not kids:rows.append(['nascer','Voltar a ser criança','Escolher a família'])
        return 'Filhos e infância','\n'.join(f"{n} • {int(self.user(n)['small']['idade'])} anos" for n in kids) or 'Um jogador pode crescer na sua família, dos 7 aos 18 anos.',rows

    # ------------------------------------------------------------ actions
    def act(self,name,at,what):
        p,u=self.w.online[name],self.user(name)
        s=u['small']
        if s:
            if what=='adulto':
                p['phone']='infancia'
                return self.finish(name)
            if what=='sair_familia':
                self.tell(s['pai'],f'{name} foi morar com {AUNT}.')
                s['pai']=''
                return f'Você agora mora com {AUNT}.'
            if what=='aula':
                if not self.w.couple.at_school(p):return 'Vá até a porta da escola. Ela aparece no mapa.'
                p['phone']=None
                return self.w.scenes.work(name,'aula','Na aula',LESSON,self.learn,gesture='sentado')
            if what=='estrelas':return self.stars(name)
            return ''
        if what=='nascer':
            p['phone']='nascer'
            return ''
        if what=='tia_avo' or what[:4]=='pai_':
            why=self.why(name)
            if why:return why
            if what=='tia_avo':
                self.begin(name)
                p['phone']='infancia'
                return f'Você tem 7 anos e mora com {AUNT}. Veja o que fazer nesta tela.'
            to=what[4:]
            if to not in self.parents(name):return 'Essa pessoa não pode agora.'
            q=self.w.online[to]
            if q['asked_kid'] and q['asked_kid'] in self.w.online:return f'{to} já tem um pedido para responder.'
            q['asked_kid']=name
            self.tell(to,f'{name} quer crescer na sua família. Responda em Perfil, Família.')
            return f'Pedido enviado a {to}.'
        if what=='aceita_filhos':
            u['aceita_filhos']=not u['aceita_filhos']
            return 'Quem quiser crescer em uma família pode pedir a você.' if u['aceita_filhos'] else 'Ninguém pode pedir.'
        if what in ('cf_sim','cf_nao'):
            who,p['asked_kid']=p['asked_kid'],''
            if who not in self.w.online:return 'Essa pessoa saiu da cidade.'
            if what=='cf_nao':
                self.tell(who,f'{name} agradeceu, mas não pode agora.')
                return 'Resposta enviada.'
            if name not in self.parents(who) or self.why(who):return 'O pedido não vale mais.'
            self.begin(who,name)
            self.w.online[who]['phone']=None
            self.tell(who,f'{name} acolheu você! Você tem 7 anos. Veja o que fazer em Perfil, Família.')
            self.w.life.add(u,{4:15,5:20})
            return f'{who} agora é da sua família. Fiquem perto: assim cresce mais rápido.'
        if what[:7]=='mesada_':
            to=what[7:]
            if to not in self.children(name):return ''
            if not self.w.life.pay(u,POCKET):return 'Saldo insuficiente.'
            self.user(to)['cash']+=POCKET
            self.tell(to,f'{name} deu {POCKET} EC de mesada.')
            return f'Mesada entregue a {to}.'
        return ''

    def learn(self,name):
        s=self.user(name)['small']
        if not s:return ''
        s['wait']=REST
        self.w.life.add(self.user(name),{4:12,5:6})
        return 'Você aprendeu muito na aula! '+self.years(name,.7)

    def stars(self,name):
        """Five stars around the block, taken by running over them."""
        p=self.w.online[name]
        if p['level'] or p['x']>=100 or p['car']>=0:return 'Vá para a rua primeiro.'
        cx,cz=min(CENTRES,key=lambda c:dist(c,(p['x'],p['z'])))
        at,points=(p['x'],p['z']),[]
        for _ in range(200):
            q=cx+self.random.uniform(-17,17),cz+self.random.uniform(-15,15)
            if dist(q,at)<8 or any(dist(q,o)<7 for o in points) or self.w.blocked(*q) or self.w.mobility.blocked(*q):continue
            points.append((round(q[0],2),round(q[1],2)))
            if len(points)==STARS_N:break
        if len(points)<STARS_N:return 'Procure um lugar mais aberto, como a praça.'
        order=[]
        while points:
            q=min(points,key=lambda o:dist(o,at))
            points.remove(q);order.append(q);at=q
        p['gig']=dict(kind='estrelas',points=order,i=0,left=STARS_TIME,pay=0,hits=0,aboard=False)
        p['phone']=None
        return 'Corra até as estrelas!'

    # ------------------------------------------------------------ time
    def advance(self,dt):
        for name,p in list(self.w.online.items()):
            u=self.user(name)
            s=u['small']
            p['small']=bool(s)
            if p['asked_kid'] and p['asked_kid'] not in self.w.online:p['asked_kid']=''
            if not s:continue
            if not u['shirt']:u['shirt']=True
            p.update(shirt=True,armed=False)
            s['wait']=max(0,s['wait']-dt)
            pai=s['pai']
            if pai and (pai not in self.w.data['accounts'] or pai in u['blocked'] or name in self.user(pai)['blocked']):pai=s['pai']=''
            q=self.w.online.get(pai)
            near=q and q['level']==p['level'] and dist((q['x'],q['z']),(p['x'],p['z']))<9
            if near:
                self.w.life.add(u,{4:dt*.05,5:dt*.05})
                self.w.life.add(self.user(pai),{4:dt*.03,5:dt*.05})
            text=self.years(name,dt/YEAR*(1.6 if near else 1))
            g=p['gig']
            if g and g['kind']=='estrelas' and u['small'] and p['car']<0 and not p['level'] and dist(g['points'][g['i']],(p['x'],p['z']))<1.7:
                g['i']+=1
                self.w.mobility.emit('bell',p['x'],p['z'],.5)
                if g['i']<len(g['points']):text=text or f"{g['i']} de {len(g['points'])} estrelas!"
                else:
                    p['gig']=None
                    s['wait']=REST
                    u['cash']+=20
                    self.w.life.add(u,{4:22,3:-4})
                    text='Todas as estrelas! +20 EC. '+self.years(name,.6)
            if text:p.update(msg=text,seq=p['seq']+1)
