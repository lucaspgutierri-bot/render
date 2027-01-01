"""Fire brigade: players on duty put out bins, kitchens, houses and smoking cars, and take out who is inside.

A fire is [id, kind, x, z, heat, trapped, seconds]. Heat grows alone up to 100. Each spray needs one of the CHARGES
of the extinguisher, which is filled again at any hydrant. With nobody on duty fires are rare and end by themselves.
Nothing is lost: a burnt shop front is clean again when the fire ends, and nobody is hurt.
"""
import math,random
from extras import Extra,goal
from plan import STORES,KINDS,OBJECTS,LOTS

HYDRANTS=[(o[1],o[2]) for o in OBJECTS if o[0]=='hidrante']
BINS=[(o[1],o[2]) for o in OBJECTS if o[0]=='lixeira']
BASE=next(j for j,k in enumerate(KINDS) if k=='police')
KIND={'lixeira':('Lixeira em chamas',22,35.0),'loja':('Fogo na cozinha da loja',55,60.0),'casa':('Incêndio em uma casa',70,70.0),'carro':('Motor pegando fogo',30,55.0)}
CHARGES,SPRAY,REACH=4,34.0,4.6
GROW=.55              # heat per second
LIFE=170.0            # seconds until it dies alone
LEVEL=['Recruta','Bombeiro','Cabo','Sargento','Capitão']

class Fire(Extra):
    key='fires'
    def __init__(self,world):
        super().__init__(world)
        self.random=random.Random()
        self.all=[]
        self.count=0
        self.pause=40.0

    def setup(self,u):u.setdefault('fogos',0)
    def enter(self,p):
        p.setdefault('job2','')
        p.update(charge=CHARGES)
    def team(self):return [n for n,p in self.w.online.items() if p['job2']=='fogo']
    def rank(self,u):return min(4,u['jobs'].get('bombeiro',0)//60)

    # ------------------------------------------------------------- the duty
    def rows(self,name,j):
        if j!=BASE:return []
        p,u=self.w.online[name],self.user(name)
        if p['job2']=='fogo':return [['fogo_fim','Encerrar o plantão de bombeiro',f"{u['fogos']} incêndios"]]
        return [['fogo','Plantão de bombeiro',LEVEL[self.rank(u)]]]

    def shop(self,name,what,j):
        p=self.w.online[name]
        if what=='fogo_fim' and p['job2']=='fogo':
            p['job2']=''
            return 'Plantão encerrado. A cidade agradece!'
        if what!='fogo' or j!=BASE:return None
        why=self.busy(name)
        if why:return why
        p.update(job2='fogo',charge=CHARGES)
        self.pause=min(self.pause,4.0)
        return f'Você é bombeiro! O extintor tem {CHARGES} cargas e enche em qualquer hidrante. Aguarde o chamado.'

    def guise(self,name,look):
        """The uniform is one of the ready bodies (READY in game/people.gd)."""
        return (look+[0]*11)[:10]+[8] if self.w.online[name]['job2']=='fogo' else look

    # ------------------------------------------------------------ the fires
    def start(self,kind,x,z,car=None):
        self.count+=1
        f=dict(id=self.count,kind=kind,x=x,z=z,heat=KIND[kind][2],trapped=kind in ('casa','loja') and self.random.random()<.55,age=0.0,car=car,by={})
        self.all.append(f)
        for n in self.team():self.tell(n,'Central: '+KIND[kind][0].lower()+'! Siga a marca.')
        return f

    def spark(self):
        """A new fire at a believable place, near somebody on duty when there is one."""
        r=self.random
        team=self.team()
        here=self.w.online[r.choice(team)] if team else None
        near=lambda q:not here or 14<math.hypot(q[0]-here['x'],q[1]-here['z'])<110
        houses=[(x,z+3.4) for (x,z),l in zip(LOTS,self.w.data['lots']) if l['step']>=5]
        some={'lixeira':BINS,'loja':[(s[0]+3.6,s[1]+5.5) for s,k in zip(STORES,KINDS) if k in ('cafe','market')],'casa':houses}
        kind=r.choice([k for k in ('lixeira','loja','loja','casa') if some[k]])
        spots=[q for q in some[kind] if near(q) and all(math.hypot(q[0]-f['x'],q[1]-f['z'])>12 for f in self.all)]
        if spots:self.start(kind,*r.choice(spots))

    def close(self,name):
        """The fire this player can reach."""
        p=self.w.online[name]
        if p['level'] or p['car']>=0 or p['down']>0:return None
        some=[f for f in self.all if math.hypot(f['x']-p['x'],f['z']-p['z'])<REACH]
        return min(some,key=lambda f:math.hypot(f['x']-p['x'],f['z']-p['z']),default=None)
    def hydrant(self,p):return not p['level'] and p['car']<0 and any(math.hypot(x-p['x'],z-p['z'])<2 for x,z in HYDRANTS)

    def prompt(self,name):
        p=self.w.online[name]
        if p['job2']!='fogo':return ''
        if self.hydrant(p) and p['charge']<CHARGES:return 'Encher o extintor'
        f=self.close(name)
        if not f:return ''
        if f['trapped']:return 'Tirar quem ficou preso'
        return f"Apagar o fogo • {p['charge']} de {CHARGES}" if p['charge'] else 'Extintor vazio: procure um hidrante'

    def use(self,name):
        p=self.w.online[name]
        work=self.w.scenes.work
        if self.hydrant(p) and p['charge']<CHARGES:
            def full(n):
                self.w.online[n]['charge']=CHARGES
                return 'Extintor cheio.'
            return work(name,'hidrante','Enchendo o extintor',3,full)
        f=self.close(name)
        if not f:return ''
        if f['trapped']:
            def out(n):
                if f not in self.all or not f['trapped']:return 'Alguém já tirou a pessoa de lá.'
                f['trapped']=False
                self.user(n)['cash']+=40
                self.w.life.add(self.user(n),{5:10})
                return '"Você me salvou!" +40 EC. Agora apague o fogo.'
            return work(name,'resgate','Entrando no meio da fumaça',5,out)
        if not p['charge']:return 'Extintor vazio. Encha em um hidrante: são vermelhos e ficam nas calçadas.'
        p['a']=math.atan2(-(f['x']-p['x']),-(f['z']-p['z']))
        def spray(n):
            self.w.online[n]['charge']-=1
            if f not in self.all:return 'O fogo já apagou.'
            f['by'][n]=f['by'].get(n,0)+1
            f['heat']-=SPRAY+4*self.rank(self.user(n))
            return self.finish(f) if f['heat']<=0 else 'O fogo baixou. Continue!'
        return work(name,'apagar','Apagando o fogo',2.6,spray,gesture='apagar')

    def finish(self,f):
        self.all.remove(f)
        car=f['car']
        if car is not None:car.damage=min(car.damage,40)
        total=sum(f['by'].values())
        text='O fogo apagou.'
        pay=KIND[f['kind']][1]
        for n,k in f['by'].items():
            if n not in self.w.online:continue
            u=self.user(n)
            got=round(pay*(.5+.5*k/total)*(1+.1*self.rank(u)))
            u['cash']+=got
            u['fogos']+=1
            u['jobs']['bombeiro']=u['jobs'].get('bombeiro',0)+12
            self.w.life.add(u,{0:-3,1:-6,2:-4,3:-6})
            self.tell(n,f'Fogo apagado! +{got} EC')
        if f['kind']!='lixeira':self.w.town.report('Bombeiros apagaram: '+KIND[f['kind']][0].lower())
        self.w.save()
        return ''

    def advance(self,dt):
        team=self.team()
        for n in team:
            u=self.user(n)
            if u['heat']>=1 or u['jail']>0:
                self.w.online[n]['job2']=''
                self.tell(n,'Você perdeu o posto de bombeiro.')
        for f in list(self.all):
            f['age']+=dt
            f['heat']=min(100,f['heat']+GROW*dt)
            if f['heat']>25:
                # Whoever strolls by runs from it, once for each fire.
                for w in self.w.mobility.crowd:
                    if w.state==0 and w.i not in f.setdefault('fled',set()) and math.hypot(w.x-f['x'],w.z-f['z'])<7:
                        f['fled'].add(w.i);w.hold=0;w.scare(self.w.mobility)
            car=f['car']
            if car is not None:
                f['x'],f['z']=car.box.x,car.box.z
                if car.wreck or car.damage<50:self.all.remove(f)
            elif f['age']>LIFE:self.all.remove(f)
        for c in self.w.mobility.fleet:
            if team and c.damage>=55 and not c.wreck and not c.fire and not c.seat and all(f['car'] is not c for f in self.all):self.start('carro',c.box.x,c.box.z,c)
        self.pause-=dt
        if self.pause<=0:
            self.pause=self.random.uniform(25,45) if team else self.random.uniform(420,700)
            if len(self.all)<1+len(team):self.spark()

    def wire(self):return [[f['id'],f['kind'],round(f['x'],1),round(f['z'],1),int(f['heat']//5*5),int(f['trapped'])] for f in self.all]

    def task(self,name):
        p=self.w.online[name]
        if p['job2']!='fogo':return None
        here=(p['x'],p['z'])
        if not self.all:return goal('Bombeiro','Aguarde um chamado',*here,note=f"Extintor {p['charge']} de {CHARGES}")
        if not p['charge']:
            x,z=min(HYDRANTS,key=lambda q:math.dist(q,here))
            return goal('Bombeiro','Encha o extintor no hidrante',x,z,note='Extintor vazio')
        f=min(self.all,key=lambda f:math.dist(here,(f['x'],f['z'])))
        return goal('Bombeiro',KIND[f['kind']][0],f['x'],f['z'],note='Tem gente presa!' if f['trapped'] else f"Fogo {int(f['heat'])}% • extintor {p['charge']} de {CHARGES}",pay=KIND[f['kind']][1])
