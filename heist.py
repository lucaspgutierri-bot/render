"""The robbery of the bank, for a group.

Hall: the guard and the hostages have to be kept under control by somebody with a gun in the hand.
Vault (level VAULT): the drill opens the round door, jams now and then and goes faster with company.
Each person carries at most four bags and gets slower. The money is shared at a hideout, far away.
One person alone may hire a partner, who watches the hall; a second player takes that place.
The guard is an NPC until a player takes the post (p['cop']=='vigia').
"""
import math,random
from plan import STORES,BANK,VAULT,VAULT_ROOM,BANK_DOOR,BANK_GUARD,VAULT_STAIRS,VAULT_EXIT,VAULT_DOOR,VAULT_PILES,VAULT_WALLS,VAULT_BOXES,KINDS
from holdup import Clerk

DRILL,MATE=300,250     # prices
QUIET=22.0             # seconds until the silent alarm brings the police
SIEGE=65.0             # seconds the police wait outside because of the hostages
HOLES=40.0             # seconds of drilling
SACKS=4
RUN=420.0              # seconds to reach the hideout
REST=1500.0            # seconds until there is money in the vault again
CUT=.3                 # share of the hired partner
WAGE,BEAT=14,30.0      # of the guard
SAY={'maos':['Tá bom, tá bom! Abaixei a arma!','Calma, ninguém precisa se machucar!'],'arma':['Larga isso agora!','Parado! Segurança!']}

def dist(a,b):return math.hypot(a[0]-b[0],a[1]-b[1])

class Heist:
    def __init__(self,world):
        self.w=world
        self.random=random.Random()
        self.guard=Clerk()
        self.rest=world.data.get('cofre',0.0)       # a new start of the server does not fill the vault
        self.loot=None       # the escape: crew, pot, left, drop, mate
        self.clean()

    def clean(self):
        self.stage=''        # cofre (door closed), furando, aberto
        self.t=0.0
        self.alarm=-1.0      # seconds until the police know; -1 without a robbery, 0 when they know
        self.crew=[]
        self.owner=''        # who hired the partner
        self.part=0.0
        self.jams=[]
        self.jam=False
        self.taken=0         # one bit per pile
        self.alone=0.0       # seconds without anybody watching the hall
        self.tense=0.0
        self.wait=SIEGE

    def setup(self,u):u.setdefault('drill',False)
    def enter(self,p):p.update(bag=0,sacks=0,mate=False,beat=0.0,away=0.0)
    def user(self,name):return self.w.data['accounts'][name]
    def tell(self,name,text):self.w.crime.tell(name,text)
    def spot(self,q):return STORES[BANK][0]+q[0],STORES[BANK][1]+q[1]
    def rel(self,p):return p['x']-STORES[BANK][0],p['z']-STORES[BANK][1]
    def siege(self,p):
        """The hostages keep the officers of the city outside for a while."""
        return self.loud() and self.wait>0 and self.firm() and self.hall(p)
    def loud(self):return bool(self.stage) and self.alarm==0

    # ------------------------------------------------------------ who is where
    def at(self,p):return p['level']==VAULT
    def hall(self,p):return not p['level'] and p['car']<0 and self.w.holdup.room(p['x'],p['z'])==BANK
    def robbers(self):return [n for n,p in self.w.online.items() if p['armed'] and not p['cop'] and p['down']<=0 and self.hall(p)]
    def below(self):return [n for n in self.crew if n in self.w.online and self.at(self.w.online[n])]
    def law(self):
        """Players who protect the bank and are able to."""
        return [n for n,p in self.w.online.items() if p['cop'] and p['down']<=0 and not p['hands'] and self.hall(p)]
    def guarded(self):return any(p['cop']=='vigia' for p in self.w.online.values())
    def mate(self):
        """The hired partner is in the hall."""
        if self.stage:return bool(self.owner)
        return any(p['mate'] and p['armed'] and self.hall(p) for p in self.w.online.values())
    def firm(self):return bool(self.robbers()) or bool(self.stage) and self.mate()

    def solid(self,x,z):
        dx,dz=self.rel(dict(x=x,z=z))
        a,b,c,d=VAULT_ROOM
        if not (a+.3<dx<c-.3 and b+.3<dz<d-.3):return True
        shut=[[VAULT_DOOR[0],VAULT_DOOR[1],VAULT_DOOR[2],.25]] if self.stage!='aberto' else []
        return any(abs(dx-bx)<hw+.18 and abs(dz-bz)<hd+.18 for bx,bz,hw,hd in VAULT_WALLS+VAULT_BOXES+shut)

    # ------------------------------------------------------------ the counter
    def rows(self,name,j):
        """The post of guard, at the counter of the bank."""
        if j!=BANK:return []
        p=self.w.online[name]
        if p['cop']=='vigia':return [['vigia_fim','Encerrar a vigilância','']]
        if p['cop'] or p['gig'] or p['duty'] or p['work']>=0:return []
        busy=next((n for n,q in self.w.online.items() if q['cop']=='vigia'),'')
        return [['vigiar','Vigiar o banco',busy+' está aqui' if busy else f'{WAGE} EC a cada {round(BEAT)} s']]

    def market(self,name):
        """What the garage sells to whoever has a gun."""
        p,u=self.w.online[name],self.user(name)
        if not u['gun']:return []
        return ([] if u['drill'] else [['furadeira','Furadeira de cofre',f'{DRILL} EC']])+([] if p['mate'] else [['parceiro','Contratar um parceiro para o banco',f'{MATE} EC']])

    def shop(self,name,what):
        p,u=self.w.online[name],self.user(name)
        if what=='vigia_fim' and p['cop']=='vigia':return self.w.cops.stop(name)
        if what=='vigiar':
            if self.guarded():return 'O banco já tem um vigia.'
            if u['ficha']:return 'O banco só contrata quem tem a ficha limpa.'
            if u['heat']>=1 or self.stage:return 'Agora não.'
            if p['gig'] or p['duty'] or p['work']>=0:return 'Termine o outro trabalho antes.'
            p.update(cop='vigia',beat=0.0,away=0.0)
            self.guard.go('calmo')
            return 'O vigia da casa foi descansar. Fique no salão; X saca a arma de serviço.'
        if what in ('furadeira','parceiro'):
            if not self.w.life.pay(u,DRILL if what=='furadeira' else MATE):return 'Saldo insuficiente.'
            if what=='furadeira':
                u['drill']=True
                return 'Ela abre o cofre do banco. Leve mais gente: o salão precisa de alguém com a arma na mão.'
            p['mate']=True
            return 'Ele entra no banco quando você sacar a arma lá dentro, e fica com 30% do dinheiro.'
        return None

    # ---------------------------------------------------------- the robbery
    def ready(self,name):
        """Why the robbery cannot be announced yet, or ''."""
        if self.stage:return 'O assalto já começou.'
        if self.rest>0:return 'O cofre está vazio. O carro-forte ainda não passou.'
        if self.loot:return 'A polícia ainda procura o último dinheiro.'
        if self.law():return 'O vigia ainda controla o salão.' if self.guarded() else 'Há polícia no salão.'
        if not self.guarded() and self.guard.state not in ('maos','caido'):return 'Aponte para o vigia, ao lado da porta.'
        if len(self.robbers())<2 and not self.w.online[name]['mate']:return 'Falta gente: venha com um amigo ou contrate um parceiro na oficina.'
        return ''

    def announce(self,name):
        why=self.ready(name)
        if why:return why
        self.clean()
        self.stage='cofre'
        self.crew=self.robbers()
        self.alarm=QUIET
        if len(self.crew)>1:
            for n in self.crew:
                if self.w.online[n]['mate']:
                    self.w.online[n]['mate']=False
                    self.user(n)['cash']+=MATE
                    self.tell(n,'O parceiro contratado deu lugar ao grupo e devolveu o dinheiro.')
        else:
            self.owner=name
            self.w.online[name]['mate']=False
        c=self.w.holdup.clerk(BANK)
        c.go('maos')
        c.called=True
        sim=self.w.mobility
        x,z=STORES[BANK][:2]
        sim.panic(x,z,9)
        sim.emit('scream',x,z,1)
        self.w.cases.add('assalto','loja',BANK,x,z,'',name,not self.w.online[name]['mask'])
        for n in self.crew:
            if n!=name:self.tell(n,f'{name} anunciou o assalto. Alguém fica no salão com a arma na mão!')
        return 'Todos no chão! Desça ao cofre pela porta do fundo. Alguém precisa ficar no salão.'

    def join(self,name):
        if name in self.crew:return
        self.crew.append(name)
        if self.alarm==0:self.w.crime.raise_heat(name,3)

    def ring(self):
        """The police know now."""
        self.alarm=0
        for n in self.crew:
            if n in self.w.online:
                self.w.crime.raise_heat(n,max(1,3-self.w.crime.stars(n)))
                self.tell(n,'O alarme silencioso tocou. A polícia está a caminho!')
        for n,p in self.w.online.items():
            if p['cop']:self.tell(n,'Central: assalto ao Banco! Todas as unidades!')
        self.w.town.report('Assalto ao Banco de Porto Aurora')

    def caught(self,name):
        """Somebody was arrested: the money goes back."""
        p=self.w.online[name]
        p.update(bag=0,sacks=0,mate=False)
        if name in self.crew:self.crew.remove(name)
        if self.loot and name in self.loot['crew']:self.loot['crew'].remove(name)

    def close(self):
        """Nobody is left inside. What was taken has to reach the hideout."""
        crew=[n for n in self.crew if n in self.w.online]
        if any(self.w.online[n]['bag'] for n in crew):
            self.loot=dict(crew=crew,pot=0,left=RUN,drop=self.drop(),mate=bool(self.owner))
            for n in crew:self.tell(n,'Vocês saíram! Leve as sacolas ao esconderijo marcado no mapa.')
        else:
            for n,p in self.w.online.items():
                if p['cop'] and dist((p['x'],p['z']),self.spot((0,0)))<40:
                    self.user(n)['cash']+=80
                    self.tell(n,'O banco está seguro: +80 EC.')
        if self.taken or self.stage=='aberto':self.rest=REST
        self.w.holdup.clerk(BANK).go('calmo')
        self.w.holdup.clerk(BANK).called=False
        fallen=self.guard.state=='caido'
        self.clean()
        if fallen:self.w.medic.post('vigia',BANK)
        else:self.guard.go('calmo')

    def drop(self):
        """A place behind a shop, far from the bank."""
        x,z=STORES[BANK][:2]
        far=[(sx,sz-7.6) for sx,sz,*_ in STORES if dist((sx,sz),(x,z))>75 and not self.w.blocked(sx,sz-7.6)]
        return self.random.choice(far)

    # ----------------------------------------------------------- the E button
    def first(self,name):
        """[id, text] of what E does here, or None."""
        p,u=self.w.online[name],self.user(name)
        if self.at(p):
            x,z=self.rel(p)
            if self.stage and self.stage!='aberto' and abs(x-VAULT_DOOR[0])<1.5 and -.7<z<1.3 and not p['cop']:
                if self.stage=='cofre':return ['furar','Instalar a furadeira'] if u['drill'] else ['sem','Falta a furadeira']
                return ['soltar','Soltar a broca'] if self.jam else None
            if self.stage=='aberto' and not p['cop']:
                k=self.pile(p)
                if k>=0:return ['pegar','Encher uma sacola'] if p['sacks']<SACKS else ['cheio','Você já leva quatro sacolas']
            if dist((x,z),VAULT_STAIRS)<1.5:return ['subir','Subir ao salão']
            if dist((x,z),VAULT_EXIT)<1.4:return ['fundos','Sair pelos fundos']
            return None
        if p['level'] or p['car']>=0:return None
        if self.stage and dist(self.rel(p),BANK_DOOR)<1.5:return ['descer','Descer ao cofre']
        l=self.loot
        if l and p['bag'] and dist((p['x'],p['z']),l['drop'])<2.6:return ['dividir','Entregar as sacolas']
        return None

    def pile(self,p):
        here=self.rel(p)
        k=min(range(len(VAULT_PILES)),key=lambda k:dist(here,VAULT_PILES[k])+99*(self.taken>>k&1))
        return k if not self.taken>>k&1 and dist(here,VAULT_PILES[k])<1.5 else -1

    def use(self,name):
        row=self.first(name)
        p,u=self.w.online[name],self.user(name)
        what=row[0] if row else ''
        if what=='descer':
            if not p['cop']:self.join(name)
            x,z=self.spot(VAULT_STAIRS)
            p.update(level=VAULT,x=x-.9,z=z,a=math.pi/2,move=(0,0,False),armed=False,talk=-1,tab='',phone=None)
            return 'O cofre fica atrás da porta redonda.' if self.stage!='aberto' else 'O cofre está aberto!'
        if what in ('subir','fundos'):
            x,z=self.spot(BANK_DOOR if what=='subir' else (VAULT_EXIT[0],-7.4))
            p.update(level=0,x=x,z=z,a=0.0 if what=='fundos' else math.pi,move=(0,0,False))
            u.update(x=x,z=z)
            return 'Você está atrás do banco.' if what=='fundos' else ''
        if what=='sem':return 'A oficina vende uma furadeira de cofre a quem tem uma arma.'
        if what=='cheio':return 'Mais que isso não dá para carregar. Chame alguém do grupo.'
        if what=='furar':
            def done(n):
                if self.stage!='cofre':return ''
                self.user(n)['drill']=False
                self.stage,self.part='furando',0.0
                self.jams=sorted(self.random.uniform(.15,.85) for _ in range(2))
                return 'A broca está girando. Com mais alguém ao lado, vai mais rápido.'
            return self.w.scenes.work(name,'furar','Instalando a furadeira',3,done)
        if what=='soltar':
            def done(n):
                self.jam=False
                return 'A broca voltou a girar.'
            return self.w.scenes.work(name,'soltar','Soltando a broca',2.2,done)
        if what=='pegar':
            k=self.pile(p)
            def done(n):
                if self.taken>>k&1:return 'Alguém pegou antes.'
                self.taken|=1<<k
                q=self.w.online[n]
                q['bag']+=self.random.randint(95,150)
                q['sacks']+=1
                return f"{q['sacks']} de {SACKS} sacolas • {q['bag']} EC"+('' if q['sacks']<3 else '. Pesado: não dá para correr.')
            return self.w.scenes.work(name,'encher','Enchendo a sacola',2.0,done)
        if what=='dividir':return self.share(name)
        return ''

    def share(self,name):
        p,l=self.w.online[name],self.loot
        here=(p['x'],p['z'])
        if any(dist((o.x,o.z),here)<18 for o in self.w.mobility.officers) or any(q['cop'] and dist((q['x'],q['z']),here)<18 for q in self.w.online.values()):
            return 'A polícia está perto demais. Despiste primeiro!'
        l['pot']+=p['bag']
        p.update(bag=0,sacks=0)
        self.split()
        return '' if not self.loot else 'Sacolas guardadas. Falta o resto do grupo chegar.'

    def split(self):
        """Pays everybody when no bag is on the way any more."""
        l=self.loot
        crew=[n for n in l['crew'] if n in self.w.online and self.user(n)['jail']<=0]
        if any(self.w.online[n]['bag'] for n in crew):return
        self.loot=None
        if not l['pot'] or not crew:return
        part=round(l['pot']*(1-CUT if l['mate'] else 1)/len(crew))
        for n in crew:
            u=self.user(n)
            u['cash']+=part
            u['loot']+=part
            self.tell(n,f"O grupo dividiu {l['pot']} EC. Sua parte: {part} EC"+(' (o parceiro levou 30%).' if l['mate'] else '.'))
        self.w.town.report(f"Quadrilha some com {l['pot']} EC do Banco")
        self.w.save()

    # ------------------------------------------------------ the armed menu
    def menu(self,name):
        """Rows and title that come before those of the clerk, for whoever has a gun in the hall."""
        g=self.guard.state
        if not self.stage:
            why=self.ready(name)
            title={'arma':'O vigia puxou a arma!'}.get(g if not self.guarded() else '',why) or 'O salão é seu'
            return title,[['anunciar','Anunciar o assalto','Banco']] if not why else []
        return f'Salão sob controle • {self.note()}',[]

    # ----------------------------------------------------------------- time
    def advance(self,dt):
        self.rest=self.w.data['cofre']=max(0,self.rest-dt)
        self.post(dt)
        here=self.robbers()
        if not self.guarded():self.react(here,dt)
        if self.stage:self.robbery(here,dt)
        l=self.loot
        if l:
            l['left']-=dt
            l['crew']=[n for n in l['crew'] if n in self.w.online]
            if l['left']<=0:
                for n in l['crew']:
                    if self.w.online[n]['bag']:self.tell(n,'O banco bloqueou as notas: o dinheiro não vale mais nada.')
                    self.w.online[n].update(bag=0,sacks=0)
            if not any(self.w.online[n]['bag'] for n in l['crew']):self.split()

    def robbery(self,here,dt):
        self.t+=dt
        self.crew=[n for n in self.crew if n in self.w.online]
        for n in here:self.join(n)
        below=self.below()
        if self.alarm>0:
            self.alarm=max(0,self.alarm-dt)
            if self.alarm==0:self.ring()
        if self.alarm==0 and self.t%7<dt and self.t<90:self.w.mobility.emit('alarm',*self.spot((0,3)),1)
        self.alone=0.0 if self.firm() else self.alone+dt
        if self.alone>8 and self.alarm>0:self.ring()
        # The police surround the building: hiding inside does not end the search.
        if self.alarm==0:
            before=self.wait
            self.wait=max(0,self.wait-dt)
            if self.wait==0<before:
                for n in self.crew:self.tell(n,'A polícia vai entrar! Saiam pelos fundos do cofre.')
            for n in here+below:
                p=self.w.online[n]
                p.update(alert=max(p.get('alert',0),1.0),trace=self.spot((0,3) if n in here and not self.siege(p) else (0,6.4)))
        if self.stage=='furando' and not self.jam:
            near=sum(1 for n in below if dist(self.rel(self.w.online[n]),(VAULT_DOOR[0],0))<3.2)
            before=self.part
            self.part+=dt/HOLES*(1.5 if near>1 else 1)
            if self.jams and before<self.jams[0]<=self.part:
                self.jams.pop(0)
                self.jam=True
                for n in below:self.tell(n,'A broca travou! Solte com E.')
            if self.part>=1:
                self.stage='aberto'
                self.w.mobility.emit('thud',*self.spot(VAULT_DOOR),1)
                for n in self.crew:self.tell(n,'O cofre abriu! Cada um leva até quatro sacolas.')
        # Over when nobody of the group is in the building.
        inside=below or any(self.hall(self.w.online[n]) for n in self.crew)
        self.tense=0.0 if inside else self.tense+dt
        if self.tense>1.5:self.close()

    def react(self,here,dt):
        g=self.guard
        g.t+=dt
        g.say_for=max(0,g.say_for-dt)
        if g.say_for==0:g.say=''
        aimed=[n for n in here if self.w.online[n]['aim'] and self.w.online[n]['aim'][0]=='guarda']
        held=aimed or self.firm()
        def go(state):
            g.go(state)
            if state in SAY:g.say,g.say_for=self.random.choice(SAY[state]),3.0
        if g.state=='calmo':
            g.fill=g.fill+dt if here else 0.0
            if aimed and g.fill>.4:go('maos')
            elif g.fill>2.6:go('arma')
        elif g.state=='maos':
            g.loose=0.0 if held else g.loose+dt
            if g.loose>8:go('calmo')
        elif g.state=='arma':
            if aimed and g.t<1.0 and self.random.random()<dt*1.2:go('maos')
            elif not here:
                g.loose+=dt
                if g.loose>5:go('calmo')
            elif g.t>1.4:
                g.t=g.loose=0.0
                x,z=self.spot(BANK_GUARD)
                name=min(here,key=lambda n:dist((self.w.online[n]['x'],self.w.online[n]['z']),(x,z)))
                q=self.w.online[name]
                self.w.mobility.emit('shot',x,z,.9)
                if self.random.random()<max(.25,.75-.07*dist((q['x'],q['z']),(x,z))):self.w.holdup.wound(name,26)
                if self.w.crime.stars(name)<2:self.w.crime.raise_heat(name,2)
        elif not self.stage and g.t>60:go('calmo')

    def post(self,dt):
        """The player who guards the bank."""
        for n,p in self.w.online.items():
            if p['cop']!='vigia':continue
            p['away']=0.0 if self.hall(p) or self.at(p) or self.stage or p['down']>0 else p['away']+dt
            if p['away']>25:
                self.tell(n,self.w.cops.stop(n,'Você saiu do posto e a vigilância acabou.'))
                continue
            if self.hall(p):p['beat']+=dt
            if p['beat']>=BEAT:
                p['beat']=0.0
                pay=round(WAGE*self.w.town.bonus(self.user(n)))
                self.user(n)['cash']+=pay
                self.tell(n,f'Tudo calmo no banco: +{pay} EC.')

    # ------------------------------------------------------------- the page
    def note(self):
        if self.alarm>0:return f'Alarme em {math.ceil(self.alarm)} s'
        return f'A polícia entra em {math.ceil(self.wait)} s' if self.wait>0 else 'A polícia está entrando!'

    def task(self,name):
        p,l=self.w.online[name],self.loot
        if self.stage and name in self.crew:
            x,z=self.spot(BANK_DOOR)
            text={'cofre':'Fure a porta redonda' if self.at(p) else 'Desça ao cofre','furando':'A broca travou!' if self.jam else 'A furadeira está trabalhando','aberto':'Pegue o dinheiro do cofre'}[self.stage]
            return dict(title='Assalto',text=text,prop='',x=round(x,1),z=round(z,1),left=-1,n=1,of=1,pay=p['bag'],note=self.note())
        if l and name in l['crew']:
            x,z=l['drop']
            return dict(title='Fuga',text='Leve as sacolas ao esconderijo' if p['bag'] else 'Encontre o grupo no esconderijo',prop='',x=round(x,1),z=round(z,1),left=math.ceil(l['left']),n=p['sacks'],of=SACKS,pay=p['bag'])
        return None

    def snapshot(self,name):
        """What is drawn in the hall and in the vault, only for whoever is there."""
        p=self.w.online[name]
        if not (self.at(p) or self.hall(p)):return None
        g=self.guard
        return dict(stage=self.stage,vault=self.at(p),guard=None if self.guarded() else [g.state,g.say],scared=bool(self.stage) and self.firm(),mate=self.mate(),
            part=round(self.part*100),jam=self.jam,taken=self.taken,sacks=p['sacks'],alarm=math.ceil(self.alarm))
