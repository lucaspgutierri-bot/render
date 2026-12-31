"""Two players in love, and walks with the child. Screens 'casal' and 'filho' of the phone.

Couple. Only for whoever turned requests on (u['aceita'], off for everybody at first) and only between two people
who already talked. Every affectionate line is a fixed text, there is no touching, and either side ends it at once;
blocking the other also ends it. u['par'] = None or dict(who, stage 0 to 2, v feelings, wait); both sides keep it.
Child. Goes out only by the hand of the parent, on foot, and goes home before anything dangerous: a gun, the police
looking for the parent, a storm, a shot or an explosion near. Nothing in the city can touch it.
"""
import math,random
from plan import CENTRES,STORES
from pets import Body
from family import DAY,STAGES,NEED,RING,WEDDING,KIDS

TALKED=2                        # messages of each side before anybody can ask
TREATS={'recado':('Mandar um recado carinhoso',0,5),'flores':('Mandar flores',30,11),'jantar':('Pedir um jantar para dois',45,18)}
LINES={'recado':'mandou: "Pensei em você hoje."','flores':'mandou flores para você!','jantar':'pediu um jantar para vocês dois!'}
SCHOOL=next(i for i,s in enumerate(STORES) if s[2]=='Escola')
CLASS=240.0                     # seconds at school
DANGER=('blast','shot','alarm','crash')

class Couple:
    def __init__(self,world):
        self.w=world
        self.random=random.Random()
        self.bodies={}          # children in the street
        self.heard=0

    def setup(self,u):
        for k,v in (('par',None),('aceita',False)):u.setdefault(k,v)
    def enter(self,p):p.update(asked='',kid=False,school=0.0)
    def user(self,name):return self.w.data['accounts'][name]
    def tell(self,name,text):self.w.estate.write(name,text)

    # ------------------------------------------------------------ rules
    def talked(self,a,b):
        log=self.user(a)['chats'].get(b,dict(log=[]))['log']
        return min(sum(m[0]==k for m in log) for k in (0,1))>=TALKED
    def why(self,a,b):
        """Why a cannot ask b, or ''."""
        u,v=self.user(a),self.user(b)
        if a==b or b not in self.w.online:return 'Essa pessoa não está na cidade.'
        if u['small'] or v['small'] or self.w.growing.relatives(a,b):return 'Essa pessoa não aceita pedidos.'
        if not u['aceita']:return 'Ligue os pedidos em Perfil, Família.'
        if not v['aceita'] or a in v['blocked'] or b in u['blocked']:return 'Essa pessoa não aceita pedidos.'
        if u['par'] or u['love']:return 'Você já está em um relacionamento.'
        if v['par'] or v['love']:return f'{b} já está em um relacionamento.'
        if not self.talked(a,b):return 'Conversem um pouco antes.'
        return ''
    def contact(self,name,to):
        """Row in the conversation with another player."""
        u=self.user(name)
        if u['par'] and u['par']['who']==to:return [['casal','Nós dois','']]
        return [['pedir_par','Namorar','']] if u['aceita'] and to in self.w.online and self.user(to)['aceita'] and not u['par'] and not u['love'] else []
    def key(self,i,name):
        """The husband or wife of who lives in this house also has the key."""
        s=self.user(name)['small']
        if s and s['pai'] and self.w.estate.resident(i)==s['pai']:return True
        m=self.user(name)['par']
        return bool(m) and m['stage']==2 and self.w.estate.resident(i)==m['who']

    def ask(self,name,to):
        why=self.why(name,to)
        if why:return why
        if self.w.online[to]['asked']:return f'{to} já tem um pedido para responder.'
        self.w.online[to]['asked']=name
        self.tell(to,f'{name} pediu você em namoro. Responda em Perfil, Família.')
        return f'Pedido enviado a {to}.'
    def end(self,name,text=''):
        m=self.user(name)['par']
        if not m:return
        self.user(name)['par']=None
        v=self.w.data['accounts'].get(m['who'])
        if v and v.get('par') and v['par']['who']==name:
            v['par']=None
            self.tell(m['who'],text or f'{name} terminou o relacionamento.')

    # ------------------------------------------------------------ screens
    def owns(self,at):return at in ('casal','filho')
    def back(self,name,at):return 'familia'
    def rows(self,name):
        """What this module adds to the Family screen."""
        p,u=self.w.online[name],self.user(name)
        out=[]
        if p['asked']:out+=[['par_sim','Aceitar o pedido de '+p['asked'],''],['par_nao','Recusar com educação','']]
        if u['par']:out.append(['casal',f"{STAGES[u['par']['stage']]} com {u['par']['who']}",f"{round(u['par']['v'])}/100"])
        elif not u['love'] and not p['asked']:out.append(['aceita','Pedidos de namoro de jogadores','Ligado' if u['aceita'] else 'Desligado'])
        if u['kid']:out.append(['filho',u['kid']['name'],'Passeando' if p['kid'] else 'Na escola' if p['school']>0 else 'Em casa'])
        return out

    def screen(self,name,at):
        p,u=self.w.online[name],self.user(name)
        if at=='filho':
            k=u['kid']
            if not k:return 'Família','',[]
            note=f"{k['name']} • {k['grade']}º ano • fome {round(k['food'])} • alegria {round(k['fun'])} • lição {round(k['study'])}/100."
            if p['school']>0:return k['name'],note+f"\nNa escola por mais {math.ceil(p['school']/60)} min.",[]
            from family import CARE
            rows=[['f_'+q,t,f'{c} EC' if c else ''] for q,(t,c,_,_) in CARE.items()] if k['wait']<=0 else []
            rows.append(['levar','Voltar para casa' if p['kid'] else 'Levar para passear',''])
            if p['kid'] and self.at_school(p):rows.append(['escola','Deixar na escola','Lição +35'])
            return k['name'],note+'\nNa praça e na praia ela se diverte mais. A escola fica ao lado do '+self.w.firms.title(SCHOOL-1)+'.',rows
        m=u['par']
        if not m:return 'Nós dois','Vocês não estão juntos.',[]
        note=f"{STAGES[m['stage']]} com {m['who']} • carinho {round(m['v'])}/100."+('' if m['who'] in self.w.online else '\nFora da cidade agora.')
        rows=[]
        if m['wait']<=0:rows+=[['t_'+k,t,f'{c} EC' if c else ''] for k,(t,c,_) in TREATS.items()]
        if m['stage']<2:
            n=m['stage']+1
            rows.append(['pedir',['Pedir em casamento','Casar na praça'][m['stage']],f'{[RING,WEDDING][m["stage"]]} EC' if m['v']>=NEED[n] else f'Carinho {NEED[n]}'])
        return 'Nós dois',note,rows+[['terminar','Terminar','']]

    # ------------------------------------------------------------ actions
    def family(self,name,what):
        """Rows added to the Family screen. None when it is not one of them."""
        p,u=self.w.online[name],self.user(name)
        if what in ('casal','filho'):
            p['phone']=what
            return ''
        if what=='aceita':
            u['aceita']=not u['aceita']
            return 'Quem já conversou com você pode pedir.' if u['aceita'] else 'Ninguém pode pedir.'
        if what not in ('par_sim','par_nao'):return None
        who,p['asked']=p['asked'],''
        if not who:return ''
        if what=='par_nao':
            self.tell(who,f'{name} agradeceu, mas prefere a amizade.')
            return 'Resposta enviada.'
        why=self.why(who,name)
        if why:return 'O pedido não vale mais.'
        for a,b in ((name,who),(who,name)):
            self.user(a)['par']=dict(who=b,stage=0,v=25.0,wait=0.0)
            if b not in self.user(a)['pares']:self.user(a)['pares'].append(b)
            self.w.life.add(self.user(a),{4:15,5:25})
        self.tell(who,f'{name} aceitou! Vocês estão namorando.')
        return f'Você e {who} estão namorando!'

    def act(self,name,at,what):
        p,u=self.w.online[name],self.user(name)
        life=self.w.life
        if at=='filho':
            if what=='levar':return self.home(name,'Vocês voltaram. '+u['kid']['name']+' está em casa.') if p['kid'] else self.out(name)
            if what=='escola':
                p.update(school=CLASS,kid=False)
                return f"{u['kid']['name']} entrou na escola. Volta para casa sozinha com a turma."
            return self.w.family.act(name,'familia',what)
        m=u['par']
        if not m:return ''
        who=m['who']
        v=self.user(who)
        if what=='terminar':
            self.end(name)
            life.add(u,{4:-10,5:-10})
            p['phone']='familia'
            return f'Você e {who} seguiram caminhos diferentes.'
        here=who in self.w.online
        if what[:2]=='t_':
            _,cost,gain=TREATS[what[2:]]
            if m['wait']>0:return ''
            if what=='t_jantar' and not here:return f'{who} não está na cidade.'
            if not life.pay(u,cost):return 'Saldo insuficiente.'
            m['wait']=90.0
            for q in (m,v['par']):q['v']=min(100,q['v']+gain)
            for q in (u,v):life.add(q,{4:6,5:10,**({0:35} if what=='t_jantar' else {})})
            self.tell(who,f'{name} {LINES[what[2:]]}')
            return 'Enviado com carinho.'
        if what=='pedir':
            n=m['stage']+1
            if m['v']<NEED[n]:return f'Ainda é cedo. Cheguem a {NEED[n]} de carinho.'
            q=self.w.online.get(who)
            if not q:return f'{who} precisa estar na cidade.'
            if n==2 and any(min(math.hypot(o['x']-x,o['z']-z) for x,z in CENTRES)>26 or o['level'] for o in (p,q)):return 'O casamento é na praça, com os dois lá.'
            # Both must want each step: the second one to ask confirms it.
            if v['par'].get('wants')!=n:
                if m.get('wants')==n:return f'Esperando a resposta de {who}.'
                m['wants']=n
                self.tell(who,f"{name} quer {'ficar noivo' if n==1 else 'casar com você na praça'}. Para aceitar, escolha a mesma opção em Nós dois.")
                return f'Pedido feito a {who}.'
            if not life.pay(u,[RING,WEDDING][n-1]):return 'Saldo insuficiente.'
            for o in (m,v['par']):o.update(stage=n);o.pop('wants',None)
            for o in (u,v):life.add(o,{4:30,5:40})
            if n==1:
                self.w.town.report(f'{who} e {name} estão noivos')
                self.tell(who,f'{name} aceitou! Vocês estão noivos.')
                return 'Vocês estão noivos!'
            for o in (p,q):
                o['phone']=None
                if o['car']<0 and not o['scene'] and not o['task']:o.update(gesture='dancar',duration=20.0)
            self.w.mobility.emit('bell',p['x'],p['z'],1)
            for o in self.w.online:
                if o!=name:self.w.crime.tell(o,f'{who} e {name} acabaram de se casar na praça!')
            if not self.w.events.now:self.w.events.open('show')
            self.w.town.report(f'{who} e {name} se casaram na praça')
            return f'Casados! A chave da casa agora vale para os dois.'
        return ''

    # ------------------------------------------------------------ the child in the city
    def at_school(self,p):return math.hypot(p['x']-STORES[SCHOOL][0],p['z']-STORES[SCHOOL][1]-6)<9 and not p['level']
    def unsafe(self,name):
        """Why a child cannot be in the street with this player now, or ''."""
        p,u=self.w.online[name],self.user(name)
        if u['heat']>=1 or u['jail']>0 or p['armed'] or p['mask'] or p['hands'] or p['sacks']:return 'Agora não é seguro.'
        if p['down']>0 or p['hurt']>0 or p['evict']:return 'Você precisa estar bem.'
        if self.w.weather.hard>.4 or self.w.weather.flood>.2:return 'O tempo está perigoso.'
        if any(q['armed'] and math.hypot(q['x']-p['x'],q['z']-p['z'])<30 for q in self.w.online.values()):return 'Tem alguém armado por perto.'
        return ''
    def out(self,name):
        p,k=self.w.online[name],self.user(name)['kid']
        if p['school']>0:return f"{k['name']} está na escola."
        if p['level'] or p['x']>=100 or p['car']>=0:return 'Vá para a rua primeiro.'
        why=self.unsafe(name)
        if why:return why
        p['kid']=True
        return f"{k['name']} vem com você, de mãos dadas."
    def home(self,name,text):
        self.w.online[name]['kid']=False
        return text

    def advance(self,dt):
        w=self.w
        seen=[e[1] for e in w.mobility.events if e[1][0]>self.heard and e[1][1] in DANGER]
        self.heard=w.mobility.serial
        now=set()
        for name,p in w.online.items():
            u=self.user(name)
            m=u['par']
            if m:
                v=w.data['accounts'].get(m['who'])
                if not v or not v.get('par') or v['par']['who']!=name:u['par']=None
                elif m['who'] in u['blocked']:self.end(name)
                else:
                    m['wait']=max(0,m['wait']-dt)
                    q=w.online.get(m['who'])
                    near=q and q['level']==p['level'] and math.hypot(q['x']-p['x'],q['z']-p['z'])<7
                    # Time together counts; time away does not make it end.
                    m['v']=max(5,min(100,m['v']+dt*(.05 if near else -4/DAY)))
                    if near:w.life.add(u,{5:dt*.05})
            if p['asked'] and p['asked'] not in w.online:p['asked']=''
            k=u['kid']
            if not k:
                p.update(kid=False,school=0.0)
                continue
            if p['school']>0:
                p['school']=max(0,p['school']-dt)
                if p['school']==0:
                    k['study']=min(100,k['study']+35)
                    if k['study']>=100:k.update(study=0,grade=k['grade']+1)
                    w.crime.tell(name,f"{k['name']} chegou da escola.")
            if not p['kid']:continue
            why=self.unsafe(name) or ('Um barulho assustou.' if any(math.hypot(e[2]-p['x'],e[3]-p['z'])<45 for e in seen) else '')
            if why:
                w.crime.tell(name,self.home(name,f"{why} {k['name']} foi para casa com a vizinha."))
                continue
            if p['car']>=0 or p['level'] or p['fly'] or p['x']>=100:continue
            now.add(name)
            b=self.bodies.get(name)
            if not b:b=self.bodies[name]=Body(2,KIDS.index(k['name']) if k['name'] in KIDS else 0,p['x']+.75*math.cos(p['a']),p['z']-.75*math.sin(p['a']),p['a'])
            self.follow(b,p,dt)
            park=min(math.hypot(p['x']-x,p['z']-z) for x,z in CENTRES)<22 or w.beach.at(p)
            if p['walk']:
                k['fun']=min(100,k['fun']+dt*(.5 if park else .12))
                w.life.add(u,{4:dt*.03,5:dt*.05})
        for n in [n for n in self.bodies if n not in now]:del self.bodies[n]

    def follow(self,b,p,dt):
        """Close behind, in the steps of the parent."""
        w=self.w
        x,z=p['x'],p['z']
        last=b.trail[-1] if b.trail else (b.x,b.z)
        if math.hypot(x-last[0],z-last[1])>.35:
            b.trail.append((x,z))
            del b.trail[:-40]
        d=math.hypot(x-b.x,z-b.z)
        if d>14:b.x,b.z,b.trail=x+.75*math.cos(p['a']),z-.75*math.sin(p['a']),[]
        while b.trail and math.hypot(b.trail[0][0]-b.x,b.trail[0][1]-b.z)<.3:b.trail.pop(0)
        if d>1.15 and b.trail:w.pets.run(b,b.trail[0],min(6.4,1.4+(d-1.15)*2.4),dt)
        else:b.speed=0.0

    def wire(self):return {'filho '+n:b for n,b in self.bodies.items()}
