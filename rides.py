"""What the special vehicles are for: the bus line and fishing from a boat.

Whoever drives a bus runs the line: stop at each marked place for two seconds and the passengers
pay. Players on board pay a ticket once. With a boat stopped on the water, E casts the line.
"""
import math,random
from plan import STOPS
from mobility import BUS,BOAT
FARE=5
FISH=[('uma sardinha',12,30),('uma tainha',28,26),('um robalo',45,18),('uma lula',34,12),('um dourado',80,8),('uma bota velha',0,6)]

class Rides:
    def __init__(self,world):
        self.w=world
        self.random=random.Random()

    def enter(self,p):p.update(line=None,hook=0.0,tickets=set())

    def vehicle(self,name):
        p=self.w.online[name]
        return self.w.mobility.fleet[p['car']] if p['car']>=0 else None

    def fish(self,name):
        p,car=self.w.online[name],self.vehicle(name)
        if not car or car.kind!=BOAT:return ''
        if p['hook']>0:return 'A linha já está na água.'
        if abs(car.speed)>.6:return 'Pare o barco para pescar.'
        p['hook']=self.random.uniform(5,9)
        return 'Linha na água. Fique parado.'

    def advance(self,dt):
        for name,p in list(self.w.online.items()):
            car=self.vehicle(name)
            if p['hook']>0:self.wait(name,p,car,dt)
            if car and car.kind==BUS and car.seat==name and not car.fire and not car.wreck:self.drive(name,p,car,dt)
            elif p['line']:p['line']=None

    def wait(self,name,p,car,dt):
        if not car or car.kind!=BOAT or abs(car.speed)>1:
            p['hook']=0
            self.w.crime.tell(name,'Você recolheu a linha.')
            return
        p['hook']-=dt
        if p['hook']>0:return
        p['hook']=0
        what,pay,_=self.random.choices(FISH,[f[2] for f in FISH])[0]
        pay=round(pay*self.w.town.bonus(self.w.data['accounts'][name]))
        self.w.data['accounts'][name]['cash']+=pay
        self.w.crime.tell(name,f'Você pescou {what}! +{pay} EC' if pay else f'Você pescou {what}.')

    def drive(self,name,p,car,dt):
        l=p['line']
        if not l:
            # The line begins at the closest stop ahead of the bus.
            ahead=lambda i:-(STOPS[i][0]-car.box.x)*math.sin(car.a)-(STOPS[i][1]-car.box.z)*math.cos(car.a)
            near=lambda i:math.hypot(STOPS[i][0]-car.box.x,STOPS[i][1]-car.box.z)
            i=min(range(len(STOPS)),key=lambda i:near(i)+(200 if ahead(i)<2 else 0))
            l=p['line']=dict(i=i,n=0,still=0.0,aboard=0,pay=0)
        x,z=STOPS[l['i']]
        if math.hypot(x-car.box.x,z-car.box.z)>7.5 or abs(car.speed)>.6:
            l['still']=0.0
            return
        l['still']+=dt
        if l['still']<2:return
        off=self.random.randint(0,l['aboard'])
        up=self.random.randint(2,7)
        users=self.w.data['accounts']
        pay=round(up*FARE*self.w.town.bonus(users[name]))
        for n in car.riders:
            if n in self.w.online and car.seat not in self.w.online[n]['tickets'] and users[n]['cash']>=FARE:
                self.w.online[n]['tickets'].add(car.seat)
                users[n]['cash']-=FARE
                pay+=FARE
                self.w.crime.tell(n,f'Passagem: {FARE} EC.')
        users[name]['cash']+=pay
        l.update(i=(l['i']+1)%len(STOPS),n=l['n']+1,still=0.0,aboard=min(38,l['aboard']-off+up),pay=l['pay']+pay)
        self.w.crime.tell(name,f'{up} pessoas subiram. +{pay} EC')

    def snapshot(self,name):
        l=self.w.online[name]['line']
        if not l:return None
        x,z=STOPS[l['i']]
        return dict(title='Motorista de ônibus',text='Pare no ponto',prop='pessoa',x=x,z=z,left=-1,n=l['i']+1,of=len(STOPS),pay=l['pay'],note=f"{l['aboard']} a bordo")
