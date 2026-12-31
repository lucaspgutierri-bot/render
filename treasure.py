"""The metal detector of the beach: rented for some minutes, it beeps faster near something buried, and E digs."""
import math,random
from extras import Extra,goal
from plan import BEACH
POST=(-24.0,73.2)
PRICE,TIME,HIDDEN=15,240.0,7
STRONG=1.3
FINDS=[('uma tampinha de garrafa',1,30),('uma moeda',12,26),('um brinco de prata',35,16),('uma pulseira',55,11),('um relógio',95,8),('um anel de ouro',160,5),('Medalha antiga da baía',0,4)]

class Treasure(Extra):
    key='detect'
    first=True
    def __init__(self,world):
        super().__init__(world)
        self.random=random.Random()
        self.spots=[]
    def enter(self,p):p.update(scan=0.0)
    def hide(self):
        for _ in range(60):
            x,z=self.random.uniform(BEACH[0]+4,BEACH[2]-4),self.random.uniform(75,89)
            if not self.w.blocked(x,z) and all(math.hypot(x-a,z-b)>6 for a,b in self.spots):return self.spots.append((x,z))

    def at(self,p):return 0 if p['car']<0 and not p['level'] and math.hypot(p['x']-POST[0],p['z']-POST[1])<1.8 else None
    def menu(self,name,k):
        left=self.w.online[name]['scan']
        return dict(id='detector',title='Detector de metais',hint='Detector',rows=[['devolver','Devolver o detector',f'{math.ceil(left/60)} min']] if left>0 else [['alugar','Alugar por 4 minutos',f'{PRICE} EC']])
    def act(self,name,what,k):
        p=self.w.online[name]
        if what=='devolver':p['scan']=0.0;return 'Detector devolvido.'
        if what!='alugar' or p['scan']>0:return ''
        if not self.w.life.pay(self.user(name),PRICE):return 'Saldo insuficiente.'
        p['scan']=TIME
        return 'Ande pela areia. Quanto mais rápido apitar, mais perto está!'

    def near(self,p):return min(((math.hypot(p['x']-a,p['z']-b),i) for i,(a,b) in enumerate(self.spots)),default=(99,-1))
    def ready(self,p):return p['scan']>0 and p['car']<0 and not p['level'] and not p['task'] and p['z']>71
    def prompt(self,name):
        p=self.w.online[name]
        return 'Cavar aqui' if self.ready(p) and self.near(p)[0]<STRONG else ''
    def use(self,name):
        def dig(n):
            p,u=self.w.online[n],self.user(n)
            d,i=self.near(p)
            if d>STRONG+.5:return 'Só areia.'
            self.spots.pop(i)
            title,worth,_=self.random.choices(FINDS,[f[2] for f in FINDS])[0]
            u['achados']+=1
            self.w.life.add(u,{4:8})
            if not worth:
                u['raros'].append([title,self.random.randint(250,480)])
                self.w.town.report(f'{n} achou uma medalha antiga na praia')
                return 'Uma MEDALHA ANTIGA! Leve à galeria para vender.'
            u['cash']+=worth
            return f'Você achou {title} • +{worth} EC'
        return self.w.scenes.work(name,'cavar','Cavando',3.5,dig)

    def advance(self,dt):
        while len(self.spots)<HIDDEN:
            n=len(self.spots);self.hide()
            if len(self.spots)==n:break
        for n,p in self.w.online.items():
            if p['scan']<=0:continue
            p['scan']-=dt
            if p['scan']<=0:self.tell(n,'O tempo do detector acabou.')

    def signal(self,p):return max(0.0,1-self.near(p)[0]/14) if self.ready(p) else 0.0
    def snapshot(self,name):
        p=self.w.online[name]
        return round(self.signal(p),2) if p['scan']>0 else None
    def task(self,name):
        p=self.w.online[name]
        if p['scan']<=0 or p['gig'] or p['z']<69:return None
        s=self.signal(p)
        return goal('Detector de metais','Sinal muito forte!' if s>.88 else 'Sinal forte' if s>.65 else 'Sinal fraco' if s>.2 else 'Sem sinal',p['x'],p['z'],left=math.ceil(p['scan']))
    def wire(self):return [n for n,p in self.w.online.items() if p['scan']>0]
