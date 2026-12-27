"""City events with prizes: race, treasure hunt, concert and money rain.

One at a time. They are opened in the administration panel, or by themselves twice a day
(rules['auto']). now is None or dict(kind, wait, left, prize, by, ...): wait counts down to the
start and left to the end. Nobody signs up: being at the place is enough.
"""
import math,random
from plan import CENTRES,STAGE,RACE,GRID,STREETS_X,STREETS_Z
from mobility import CAR,SPECS,MOTO
KINDS=dict(corrida=('Corrida',600,60,240),tesouro=('Caça ao tesouro',900,20,300),show=('Show na praça',500,30,150),chuva=('Chuva de dinheiro',800,20,60))
HOURS=(10,17)
SQUARE=(CENTRES[0][0],CENTRES[0][1]-14)     # fountain of the main square
PLACES=('1º','2º','3º')
def dist(a,b):return math.hypot(a[0]-b[0],a[1]-b[1])

class Events:
    def __init__(self,world):
        self.w=world
        self.random=random.Random()
        self.now=None
        self.last=''
        self.serial=0
        world.data['rules'].setdefault('auto',True)
        self.hour=self.clock()

    def enter(self,p):pass
    def clock(self):return (8+self.w.data['seconds']*.4/60)%24
    def tell(self,names,text):
        for n in names:self.w.crime.tell(n,text)

    def open(self,kind,prize=0,by=''):
        if self.now:return False
        title,usual,wait,left=KINDS[kind]
        self.now=dict(kind=kind,wait=float(wait),left=float(left),prize=prize or usual,by=by,items={},people={},done=[],next=0.0,given=0)
        self.last=kind
        if by:self.tell(self.w.online,title+' vai começar!')
        return True

    def close(self,text=''):
        e,self.now=self.now,None
        if e and text:
            self.tell(self.w.online if e['by'] else e['people'],text)
            self.w.town.report(text)

    def solid(self,x,z):
        """The stage exists only during the concert."""
        return bool(self.now) and self.now['kind']=='show' and abs(x-STAGE[0])<STAGE[2]+.2 and abs(z-STAGE[1])<STAGE[3]+.2

    def advance(self,dt):
        hour,old=self.clock(),self.hour
        self.hour=hour
        if not self.now:
            # A jump of the clock made by the administration does not count.
            if self.w.data['rules']['auto'] and any(old<h<=hour for h in HOURS) and hour-old<.1:
                self.open(self.random.choice([k for k in KINDS if k!=self.last]))
            return
        e=self.now
        if e['wait']>0:
            e['wait']-=dt
            if e['wait']<=0:getattr(self,'start_'+e['kind'])(e)
            return
        e['left']-=dt
        getattr(self,'run_'+e['kind'])(e,dt)
        if self.now is e and e['left']<=0:getattr(self,'end_'+e['kind'])(e)

    def pay(self,name,n):
        self.w.data['accounts'][name]['cash']+=n
        self.now['given']+=n

    # -------------------------------------------------------------------- race
    def racing(self,name):
        p=self.w.online.get(name)
        if not p or p['car']<0:return None
        car=self.w.mobility.fleet[p['car']]
        return car if car.seat==name and car.spec in (CAR,SPECS[MOTO]) else None

    def start_corrida(self,e):
        for n in self.w.online:
            car=self.racing(n)
            if car and dist(GRID,(car.box.x,car.box.z))<18:e['people'][n]=0
        if not e['people']:return self.close('A corrida acabou: ninguém estava na largada.')
        self.tell(e['people'],'Valendo! Siga as marcas.')

    def run_corrida(self,e,dt):
        for n in list(e['people']):
            if n in e['done']:continue
            if n not in self.w.online:
                del e['people'][n]
                continue
            car=self.racing(n)
            if not car or dist(RACE[e['people'][n]],(car.box.x,car.box.z))>8.5:continue
            e['people'][n]+=1
            if e['people'][n]<len(RACE):continue
            place=len(e['done'])
            e['done'].append(n)
            prize=e['prize']>>place if place<3 else 0
            if prize:self.pay(n,prize)
            self.w.crime.tell(n,f'{PLACES[place]} lugar! +{prize} EC' if prize else f'Você chegou em {place+1}º.')
        if all(n in e['done'] for n in e['people']):self.end_corrida(e)

    def end_corrida(self,e):self.close(f"{e['done'][0]} venceu a corrida!" if e['done'] else 'A corrida acabou sem vencedor.')

    def order(self,e):
        def key(n):
            p=self.w.online.get(n)
            i=e['people'][n]
            return (e['done'].index(n),0,0) if n in e['done'] else (99,-i,dist(RACE[i],(p['x'],p['z'])) if p else 999)
        return sorted(e['people'],key=key)

    # ---------------------------------------------------------- treasure hunt
    def start_tesouro(self,e):
        spots=[]
        for _ in range(4000):
            if len(spots)==6:break
            q=(self.random.uniform(-88,98),self.random.uniform(-90,66))
            if min(abs(q[0]-s) for s in STREETS_X)<6 or min(abs(q[1]-s) for s in STREETS_Z)<6:continue
            if any(dist(q,s)<30 for s in spots) or self.w.sheltered(dict(level=0,x=q[0],z=q[1],car=-1)):continue
            # Free all around, so that nobody needs to enter a corner.
            if any(self.w.blocked(q[0]+a,q[1]+b) for a in (-1.2,0,1.2) for b in (-1.2,0,1.2)):continue
            spots.append(q)
        for x,z in spots:self.add(e,x,z,e['prize']//6)
        self.tell(self.w.online if e['by'] else [],'Seis baús escondidos! Siga o quente e o frio.')

    def add(self,e,x,z,value):
        self.serial+=1
        e['items'][self.serial]=[round(x,1),round(z,1),value,0.0]

    def walkers(self):
        return [(n,p) for n,p in self.w.online.items() if p['car']<0 and not p['level'] and p['down']<=0 and not p['fly']]

    def run_tesouro(self,e,dt):
        for n,p in self.walkers():
            for k,(x,z,value,_) in list(e['items'].items()):
                if dist((x,z),(p['x'],p['z']))>1.5:continue
                del e['items'][k]
                e['people'][n]=e['people'].get(n,0)+1
                self.pay(n,value)
                self.w.crime.tell(n,f"Você achou um baú! +{value} EC • faltam {len(e['items'])}")
        if not e['items']:self.end_tesouro(e)

    def end_tesouro(self,e):
        if not e['people']:return self.close('Ninguém achou os baús.')
        best=max(e['people'].values())
        self.close(' e '.join(sorted(n for n,k in e['people'].items() if k==best)[:3])+f" venceu a caça ao tesouro com {best} baú{'s' if best>1 else ''}!")

    # ----------------------------------------------------------------- concert
    def start_show(self,e):
        # Whoever stands where the stage appears is moved to the audience.
        for n,p in self.walkers():
            if self.solid(p['x'],p['z']):p.update(x=STAGE[0],z=STAGE[1]+3)

    def listening(self):return [n for n,p in self.walkers() if dist((p['x'],p['z']),STAGE)<13]

    def run_show(self,e,dt):
        for n in self.listening():
            e['people'][n]=e['people'].get(n,0)+dt
            needs=self.w.data['accounts'][n]['needs']
            needs[4]=min(100,needs[4]+dt*.6)

    def end_show(self,e):
        there=[n for n in self.listening() if e['people'].get(n,0)>25]
        if not there:return self.close('O show acabou.')
        lucky=self.random.choice(there)
        for n in there:self.pay(n,40)
        self.pay(lucky,e['prize'])
        self.close(f"O show acabou! {lucky} ganhou o sorteio de {e['prize']} EC.")

    # -------------------------------------------------------------- money rain
    def start_chuva(self,e):pass

    def run_chuva(self,e,dt):
        e['next']-=dt
        if e['next']<=0 and e['left']>4 and len(e['items'])<45:
            e['next']=max(.12,.5/max(1,len(self.walkers())))
            a,r=self.random.uniform(0,math.tau),self.random.uniform(3.4,12)
            x,z=SQUARE[0]+math.cos(a)*r,SQUARE[1]+math.sin(a)*r*.5
            if not self.w.blocked(x,z):self.add(e,x,z,self.random.choice((5,5,10,10,20,50)))
        for k in e['items']:e['items'][k][3]+=dt
        for n,p in self.walkers():
            for k,(x,z,value,age) in list(e['items'].items()):
                if age<1.8 or dist((x,z),(p['x'],p['z']))>1:continue
                del e['items'][k]
                if e['given']>=e['prize']:continue
                e['people'][n]=e['people'].get(n,0)+value
                self.pay(n,value)
                self.w.crime.tell(n,f"+{value} EC • você já pegou {e['people'][n]} EC")
        if e['given']>=e['prize']:e['left']=0

    def end_chuva(self,e):self.close(f"A chuva de dinheiro acabou: {e['given']} EC distribuídos.")

    # ----------------------------------------------------------------- screens
    def snapshot(self,name):
        e=self.now
        if not e:return None
        p=self.w.online[name]
        me=(p['x'],p['z'])
        kind,wait=e['kind'],e['wait']>0
        x,z={'corrida':GRID,'show':STAGE[:2],'chuva':SQUARE}.get(kind,(None,None))
        if wait:text={'corrida':'Leve um carro ou uma moto à largada','tesouro':'Seis baús pela cidade. Vá a pé','show':'Música e sorteio no palco da praça','chuva':'Corra para a fonte da praça'}[kind]
        elif kind=='corrida':
            text=f"Você está em {self.order(e).index(name)+1}º de {len(e['people'])}" if name in e['people'] else 'Corrida em andamento'
            x=z=None
        elif kind=='tesouro':
            d=min((dist(me,i[:2]) for i in e['items'].values()),default=0)
            text=('Muito quente!' if d<8 else 'Quente' if d<20 else 'Morno' if d<40 else 'Frio' if d<70 else 'Gelado')+f" • faltam {len(e['items'])}"
        elif kind=='show':text='Fique perto do palco para o sorteio' if dist(me,STAGE)>13 else 'Você está no sorteio!'
        else:text='Pegue as notas em volta da fonte'
        reach=24 if kind=='tesouro' else 60
        return dict(kind=kind,title=KINDS[kind][0],text=text,wait=wait,left=math.ceil(e['wait'] if wait else e['left']),x=x,z=z,prize=e['prize'],
            items=[[k,i[0],i[1]] for k,i in e['items'].items() if dist(me,i[:2])<reach])

    def task(self,name):
        """The route of the race, shown like a job."""
        e=self.now
        if not e or e['kind']!='corrida' or e['wait']>0 or name not in e['people'] or name in e['done']:return None
        i=e['people'][name]
        return dict(title='Corrida',text='Chegada' if i==len(RACE)-1 else 'Próxima marca',prop='',x=RACE[i][0],z=RACE[i][1],left=math.ceil(e['left']),n=i+1,of=len(RACE),pay=e['prize'])
