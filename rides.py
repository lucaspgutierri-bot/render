"""What the special vehicles are for: the bus line and fishing from a boat.

Whoever drives a bus runs the line: stop at each marked place for two seconds and the passengers
pay. Players on board pay a ticket once. A truck takes freight: load at a store of materials, deliver to
three shops, and knocks on the way break the load and lower the pay. With a boat stopped on the water, E casts the line.
"""
import math,random
from plan import STOPS,STORES,SUPPLY
from mobility import BUS,BOAT,TRUCK
from crime import road
HAUL=(38,.22)      # pay of a delivery: fixed, and per metre
FARE=5
FISH=[('uma sardinha',12,30),('uma tainha',28,26),('um robalo',45,18),('uma lula',34,12),('um dourado',80,8),('uma bota velha',0,6)]

SHOAL,SHOAL_GAP=4,40.0          # fish in each place and how far the next shoal is

FEE,DEPOSIT,TIME=15,30,240

class Rides:
    def __init__(self,world):
        self.w=world
        self.random=random.Random()

    def enter(self,p):p.update(line=None,hook=0.0,tickets=set(),rent=None)

    # The boats of the Marina are rented: a fee, a deposit that comes back when the boat is left in time.
    def rent(self,name):
        """Charges for a boat before boarding it at the wheel. Returns why not, or ''."""
        p,u=self.w.online[name],self.w.data['accounts'][name]
        if u['cash']<FEE+DEPOSIT:return f'Alugar o barco custa {FEE} EC mais {DEPOSIT} EC de caução.'
        u['cash']-=FEE+DEPOSIT
        p['rent']=float(TIME)
        return ''

    def rented(self,name,p,car,dt):
        if p['rent'] is None:return
        if not car or car.kind!=BOAT:
            if p['rent']>0:
                self.w.data['accounts'][name]['cash']+=DEPOSIT
                self.w.crime.tell(name,f'Barco devolvido no prazo. Caução de {DEPOSIT} EC de volta.')
            p['rent']=None
            self.w.save()
            return
        before=p['rent']
        p['rent']-=dt
        if before>30>=p['rent']:self.w.crime.tell(name,'Faltam 30 s do aluguel. Volte ao píer para receber a caução.')
        elif before>0>=p['rent']:self.w.crime.tell(name,'O aluguel venceu: a caução fica com a Marina.')

    def vehicle(self,name):
        p=self.w.online[name]
        return self.w.mobility.fleet[p['car']] if p['car']>=0 else None

    def fish(self,name):
        p,car=self.w.online[name],self.vehicle(name)
        if not car or car.kind!=BOAT:return ''
        if p['hook']>0:return 'A linha já está na água.'
        if abs(car.speed)>.6:return 'Pare o barco para pescar.'
        spot=p.get('shoal')
        if spot and spot[2]>=SHOAL and math.hypot(car.box.x-spot[0],car.box.z-spot[1])<SHOAL_GAP:return 'O cardume foi embora. Procure outro mais longe.'
        if not spot or math.hypot(car.box.x-spot[0],car.box.z-spot[1])>=SHOAL_GAP:p['shoal']=[car.box.x,car.box.z,0]
        p['hook']=self.random.uniform(5,9)
        return 'Linha na água. Fique parado.'

    def advance(self,dt):
        for name,p in list(self.w.online.items()):
            car=self.vehicle(name)
            self.rented(name,p,car,dt)
            if p['hook']>0:self.wait(name,p,car,dt)
            if car and car.kind==BUS and car.seat==name and not car.fire and not car.wreck:self.drive(name,p,car,dt)
            elif car and car.kind==TRUCK and car.seat==name and not car.fire and not car.wreck:self.haul(name,p,car,dt)
            elif p['line']:p['line']=None

    def wait(self,name,p,car,dt):
        if not car or car.kind!=BOAT or abs(car.speed)>1:
            p['hook']=0
            self.w.crime.tell(name,'Você recolheu a linha.')
            return
        p['hook']-=dt
        if p['hook']>0:return
        p['hook']=0
        p['shoal'][2]+=1
        what,pay,_=self.random.choices(FISH,[f[2] if f[1] else f[2]+self.w.eco.e['sea']*.7 for f in FISH])[0]
        pay=round(pay*self.w.town.bonus(self.w.data['accounts'][name]))
        self.w.data['accounts'][name]['cash']+=pay
        self.w.crime.tell(name,f'Você pescou {what}! +{pay} EC' if pay else f'Você pescou {what}.')

    def drive(self,name,p,car,dt):
        l=p['line']
        if not l or 'load' in l:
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

    def trip(self,car):
        """Where to load, then three shops, each the closest to the one before."""
        at=lambda j:self.w.gigs.curb(*road(STORES[j][0],STORES[j][1]+6.4)[:2])
        here=(car.box.x,car.box.z)
        gap=lambda a,b:math.hypot(a[0]-b[0],a[1]-b[1])
        start=min(SUPPLY,key=lambda j:gap(STORES[j],here))
        way,left=[at(start)],self.random.sample([j for j in range(len(STORES)) if j not in SUPPLY and gap(STORES[j],STORES[start])>35],3)
        while left:
            j=min(left,key=lambda j:gap(STORES[j],way[-1]))
            left.remove(j)
            way.append(at(j))
        return way

    def haul(self,name,p,car,dt):
        l=p['line']
        if not l or 'load' not in l:l=p['line']=dict(way=self.trip(car),i=0,still=0.0,load=0,pay=0,worn=0.0)
        x,z=l['way'][l['i']]
        if math.hypot(x-car.box.x,z-car.box.z)>7.5 or abs(car.speed)>.6:
            l['still']=0.0
            return
        l['still']+=dt
        if l['still']<3.5:return
        l['still']=0.0
        if not l['i']:
            l.update(i=1,load=3,worn=car.damage)
            return self.w.crime.tell(name,'Caminhão carregado. Entregue nas três lojas, sem bater.')
        a,user=l['way'][l['i']-1],self.w.data['accounts'][name]
        kept=max(.3,1-.02*max(0,car.damage-l['worn']))
        pay=round((HAUL[0]+HAUL[1]*(abs(x-a[0])+abs(z-a[1])))*kept*self.w.town.bonus(user))
        user['cash']+=pay
        l.update(i=l['i']+1,load=l['load']-1,pay=l['pay']+pay,worn=car.damage)
        self.w.crime.tell(name,f'Carga entregue. +{pay} EC' if kept>.95 else f'Parte da carga quebrou. +{pay} EC')
        if l['i']==len(l['way']):l.update(way=self.trip(car),i=0)

    def snapshot(self,name):
        l=self.w.online[name]['line']
        if not l:return None
        if 'load' in l:
            x,z=l['way'][l['i']]
            return dict(title='Frete',text='Encoste e entregue' if l['i'] else 'Encoste para carregar',prop='parcel',x=x,z=z,left=-1,n=l['i']+1,of=len(l['way']),pay=l['pay'],note=f"{l['load']} cargas" if l['load']!=1 else '1 carga')
        x,z=STOPS[l['i']]
        return dict(title='Motorista de ônibus',text='Pare no ponto',prop='pessoa',x=x,z=z,left=-1,n=l['i']+1,of=len(STOPS),pay=l['pay'],note=f"{l['aboard']} a bordo")
