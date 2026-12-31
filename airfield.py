"""The airstrip of the Valley: the flight lesson, the two jobs in the air and what follows a forced landing.
The plane itself flies in mobility.py (DriveCar.soar); game/airfield.gd draws the strip."""
import math,random
from plan import AIR_DESK,RUNWAY,RIO,river,STALL,FARMS,MORRO
from mobility import PLANE,runway
import vale

LESSON=250
REPAIR=60
HOME_AFTER=120.0
JOBS=('passeio','cargaaerea')
# The right answer is the first of each list and is shown in a random place.
QUIZ=[('Para decolar, o que fazer primeiro?',['Ganhar velocidade na pista','Puxar o manche parado','Desligar o motor']),
      ('O avião ficou lento demais no ar. O que acontece?',['Ele perde altura','Ele para no ar','Nada muda']),
      ('Como pousar bem?',['Devagar, alinhado com a pista','De lado e bem rápido','Em cima de um telhado'])]

class Airfield:
    def __init__(self,world):
        self.w=world
        self.random=random.Random()
        self.plane=next(i for i,c in enumerate(world.mobility.fleet) if c.kind==PLANE)
        self.away=0.0

    def at(self,p):
        if p['level'] or p['car']>=0 or math.hypot(p['x']-AIR_DESK[0],p['z']-AIR_DESK[1])>2.6:return None
        return 0

    def menu(self,name,k):
        p,u=self.w.online[name],self.w.data['accounts'][name]
        e=p['lesson']
        if e:
            q,options=QUIZ[e['n']]
            return dict(id='a0',title=q,hint='Pista',rows=[[f'r{i}',options[i],''] for i in e['mix']])
        rows=[]
        if not u.get('brevet'):rows.append(['licenca','Aula de voo (3 perguntas)',f'{LESSON} EC'])
        elif p['gig']:
            if p['gig']['kind'] not in JOBS:return None
            rows.append(['largar_voo','Largar o trabalho no ar',''])
        else:
            level=self.w.life.level
            rows.append(['passeio','Passeio panorâmico',f"Nível {level(u,'passeio')}"])
            rows.append(['cargaaerea','Levar carga aos sítios',f"Nível {level(u,'cargaaerea')}"])
        trip=next((m for m in self.w.extras if m.key=='travel'),None)
        if trip and trip.sister() and not p['gig']:rows.append(['aviao','Voar para '+trip.other(),'150 EC'])
        return dict(id='a0',title='Pista de voo',hint='Pista',rows=rows)

    def act(self,name,what,k):
        p,u=self.w.online[name],self.w.data['accounts'][name]
        m=self.menu(name,k)
        if not m or what not in [r[0] for r in m['rows']]:return ''
        if what=='aviao':return next(m for m in self.w.extras if m.key=='travel').leave_by(name,'aviao')
        if what=='licenca':
            if not self.w.life.pay(u,LESSON):return 'Saldo insuficiente.'
            p['lesson']=dict(n=0,ok=0,mix=self.random.sample(range(3),3))
            return 'A instrutora faz três perguntas.'
        e=p['lesson']
        if e:
            right=what=='r0'
            e.update(n=e['n']+1,ok=e['ok']+right,mix=self.random.sample(range(3),3))
            if e['n']<len(QUIZ):return 'Certo!' if right else 'Errado.'
            p['lesson']=None
            if e['ok']<len(QUIZ):return f"Você acertou {e['ok']} de {len(QUIZ)}. Estude e faça a aula de novo."
            u['brevet']=True
            self.w.town.report(f'{name} tirou a licença de piloto')
            return 'Aprovado! A licença de voo é sua. O avião está na cabeceira da pista.'
        if what=='largar_voo':
            p['gig']=None
            return 'Trabalho encerrado sem pagamento.'
        if p['work']>=0 or p['duty'] or p['cop']:return 'Termine o outro trabalho antes.'
        if p['carry']:return 'Suas mãos estão ocupadas.'
        if u['heat']>=1:return 'Ninguém contrata alguém procurado pela polícia.'
        end=(RUNWAY[0]-20,RUNWAY[1])
        if what=='passeio':points=[(MORRO[0],MORRO[1]),tuple(FARMS[1]),(-25,13),end]
        else:points=[tuple(STALL),tuple(FARMS[5]),tuple(FARMS[0]),end]
        p['gig']=dict(kind=what,points=points,i=0,left=300.0,pay=0,hits=0,aboard=False)
        return 'Pegue o avião (F) na cabeceira da pista e siga a marca.'

    def desk(self,x,z):
        """A dry, free place to leave somebody who came down at (x, z)."""
        if vale.water(x,z):x=river(z)-RIO[3]-1.5
        if x<200 or self.w.blocked(x,z):x,z=AIR_DESK
        return x,z

    def forced(self,car):
        car.forced=False
        names=[n for n in [car.seat]+car.riders if n in self.w.online]
        x,z=car.box.x,car.box.z
        car.seat,car.riders='',[]
        car.place(*car.home)
        for name in names:
            p,u=self.w.online[name],self.w.data['accounts'][name]
            fx,fz=self.desk(x,z)
            p.update(car=-1,x=fx,z=fz,move=(0,0,False),last=0,up=0)
            u.update(x=fx,z=fz)
            fee=''
            if name==names[0] and not self.w.motor.insured(name):
                cost=min(REPAIR,u['cash'])
                u['cash']-=cost
                fee=f' Conserto: -{cost} EC.'
            if p['gig'] and p['gig']['kind'] in JOBS:p['gig']=None
            self.w.crime.tell(name,'Pouso forçado! O avião voltou rebocado para a pista.'+fee)
            if not p['god'] and not self.w.medic.fall(name):p.update(down=3.0)
        self.w.save()

    def advance(self,dt):
        car=self.w.mobility.fleet[self.plane]
        for name,p in self.w.online.items():p['wings']=bool(self.w.data['accounts'][name].get('brevet'))
        if car.forced:return self.forced(car)
        # A plane left far from the strip is brought back.
        empty=not car.seat and not car.riders
        self.away=self.away+dt if empty and math.hypot(car.box.x-car.home[0],car.box.z-car.home[1])>8 else 0.0
        if self.away>HOME_AFTER:car.place(*car.home)
        name=car.seat
        if name not in self.w.online:return
        p=self.w.online[name]
        g=p['gig']
        if not g or g['kind'] not in JOBS:return
        if g['i']==len(g['points'])-1:
            if car.y>.05 or abs(car.speed)>1 or not runway(car.box.x,car.box.z):return
        else:
            x,z=g['points'][g['i']]
            if car.y<4 or math.hypot(car.box.x-x,car.box.z-z)>22:return
        pay={'passeio':28,'cargaaerea':32}[g['kind']]
        p.update(msg=self.w.gigs.done(name,pay),seq=p['seq']+1)
