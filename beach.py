"""The beach beside the quay: sand, sea, kiosks, swimming, shells, castles and two jobs.

Measures are in plan.py (BEACH, KIOSKS, CHAIRS, BUOYS). The bottom goes down in a straight line, the same
here and in game/beach.gd: up to WADE people walk, slower and slower; from DEEP on they swim.
Nobody drowns: whoever gets too tired is brought back to the sand by the lifeguard of the city.
Jobs use p['gig'] of gigs.py, with the kinds 'ambulante', 'salva' and 'travessia'.
"""
import math,random
from plan import BEACH,KIOSKS,CHAIRS,BUOYS,DEEP,SURF,BAY

FOME,SEDE,SONO,HIGIENE,DIVERSAO,SOCIAL=range(6)
# id: label, price, changes by need, wish tag
FOOD={'coco':('Água de coco',9,{SEDE:55},'beber'),'milho':('Milho verde',12,{FOME:28},'comer'),
      'pastel':('Pastel na hora',16,{FOME:42,SEDE:-4},'comer'),'acai':('Açaí na tigela',20,{FOME:34,DIVERSAO:12},'comer')}
CHAIR,SWIM=15,10                    # rent of a chair and price of the crossing
SHELLS=[('uma concha comum',4,50),('uma concha rosada',9,28),('uma estrela-do-mar seca',16,15),('um búzio raro',45,5)]
MOST,CASTLES=7,8                    # shells on the sand and castles standing at the same time
STAND=1500.0                        # seconds a castle stands

def dist(a,b):return math.hypot(a[0]-b[0],a[1]-b[1])
def inside(x,z):
    """On the sand or in the water where people may go. The rope of buoys closes the sea."""
    return BEACH[0]<x<BEACH[2] and BEACH[1]<z<BEACH[3] and math.hypot(x-BAY[0],z-BAY[1])<BAY[2]-7

class Beach:
    def __init__(self,world):
        self.w=world
        self.random=random.Random()
        self.shells=[]
        self.castles=[]             # [x, z, name, seconds left]
        self.wait=0.0

    def enter(self,p):
        p.update(wet=0.0)
        # Nobody comes back to the city in the middle of the sea.
        if not p['level'] and inside(p['x'],p['z']) and p['z']>SURF:p['z']=SURF-3

    def at(self,p):return p['car']<0 and not p['level'] and not p['fly'] and inside(p['x'],p['z'])
    def swimming(self,p):return self.at(p) and p['z']>DEEP

    def solid(self,x,z):
        if not inside(x,z):return True
        return any(abs(x-kx)<1.75 and abs(z-kz)<1.35 for kx,kz in KIOSKS)

    def pace(self,p,run):
        """How much of the usual speed is left in the water."""
        if not self.at(p) or p['z']<SURF:return 1.0
        if p['z']<DEEP:return 1-.55*(p['z']-SURF)/(DEEP-SURF)
        return .52 if run else .5

    # ------------------------------------------------------------ kiosk
    def kiosk(self,p):
        if not self.at(p):return -1
        return next((k for k,o in enumerate(KIOSKS) if abs(p['x']-o[0])<2.6 and -.5<p['z']-o[1]<3.4),-1)

    def day(self):
        hour=(8+self.w.data['seconds']/150)%24
        return 6<=hour<18.5 and self.w.weather.now()[0]<.25

    def chair(self,p):
        """The free chair closest to the player, or None."""
        used=[(q['x'],q['z']) for q in self.w.online.values() if q['task'] and q['task']['kind']=='sol']
        free=[c for c in CHAIRS if all(dist(c,o)>1 for o in used)]
        return min(free,key=lambda c:dist(c,(p['x'],p['z'])),default=None)

    def menu(self,name,k):
        p,u=self.w.online[name],self.w.data['accounts'][name]
        rows=[[i,g[0],f'{g[1]} EC'] for i,g in FOOD.items()]
        rows.append(['cadeira','Cadeira e guarda-sol',f'{CHAIR} EC' if self.day() else 'Só de dia, sem chuva'])
        if p['gig']:rows.append(['largar_praia','Largar o trabalho',''])
        else:
            lv=lambda job:f"Nível {self.w.life.level(u,job)}"
            rows+=[['ambulante','Vender na areia',lv('ambulante')],['salva','Trabalhar de salva-vidas',lv('salva')],['travessia','Travessia a nado',f'{SWIM} EC']]
        return dict(id=f'q{k}',title=f'Quiosque {k+1}',hint='Quiosque',rows=rows)

    def act(self,name,what,k):
        p,u=self.w.online[name],self.w.data['accounts'][name]
        if what in FOOD:
            label,price,gain,tag=FOOD[what]
            if not self.w.life.pay(u,price):return 'Saldo insuficiente.'
            self.w.life.add(u,gain)
            p.update(gesture='holdR',duration=1.6)
            return f'{label} • -{price} EC.'+self.w.life.wish(name,tag)
        if what=='cadeira':return self.rest(name)
        if what=='largar_praia':
            if not p['gig']:return ''
            p['gig']=None
            return 'Trabalho encerrado sem pagamento.'
        if what in ('ambulante','salva','travessia'):return self.start(name,what,k)
        return ''

    def rest(self,name):
        p,u=self.w.online[name],self.w.data['accounts'][name]
        if not self.day():return 'As cadeiras só são alugadas de dia e sem chuva.'
        if p['carry'] or p['gig']:return 'Termine o que está fazendo antes.'
        c=self.chair(p)
        if not c:return 'Todas as cadeiras estão ocupadas.'
        if not self.w.life.pay(u,CHAIR):return 'Saldo insuficiente.'
        p.update(x=c[0],z=c[1],a=math.pi)
        def done(n):
            self.w.life.add(self.w.data['accounts'][n],{DIVERSAO:32,SONO:12,SEDE:-6})
            return 'Que descanso bom!'+self.w.life.wish(n,'lazer')
        return self.w.scenes.work(name,'sol','Descansando na praia',14,done,gesture='sol')

    # ------------------------------------------------------------ jobs
    def start(self,name,kind,k):
        p,u=self.w.online[name],self.w.data['accounts'][name]
        r=self.random
        if p['gig'] or p['work']>=0 or p['duty'] or p['cop']:return 'Termine o outro trabalho antes.'
        if p['carry']:return 'Suas mãos estão ocupadas.'
        if u['heat']>=1:return 'Ninguém contrata alguém procurado pela polícia.'
        if kind!='travessia' and not self.day():return 'Não há movimento agora. Volte de dia, sem chuva.'
        x,z=KIOSKS[k]
        if kind=='ambulante':
            points=sorted(r.sample([(c[0]-1.1,c[1]+.3) for c in CHAIRS],5),key=lambda q:abs(q[0]-x))
            left=80.0
        elif kind=='salva':
            points=[]
            for _ in range(2):
                points+=[self.sea(x),(max(BEACH[0]+4,min(BEACH[2]-4,x+r.uniform(-9,9))),SURF-3.5)]
            left=190.0
        else:
            if p['energy']<60:return 'Recupere o fôlego antes da travessia.'
            if not self.w.life.pay(u,SWIM):return 'Saldo insuficiente.'
            points=[tuple(b) for b in BUOYS]+[(BUOYS[0][0],SURF-2.5)]
            left=150.0
        p['gig']=dict(kind=kind,points=points,i=0,left=left,pay=0,hits=0,aboard=False)
        return {'ambulante':'Ofereça água de coco a quem está na areia.','salva':'Alguém pediu ajuda no mar! Nade até lá.','travessia':'Contorne as três boias e volte para a areia.'}[kind]

    def sea(self,x):
        """A place in the deep water, not too far to the side."""
        for _ in range(40):
            q=(self.random.uniform(max(BEACH[0]+6,x-22),min(BEACH[2]-6,x+22)),self.random.uniform(DEEP+2,BEACH[3]-3))
            if inside(*q):return q
        return BUOYS[1][0],DEEP+2

    def prompt(self,p):
        """Text of the E button for the beach jobs, or '' (gigs.here has already said yes)."""
        g=p['gig']
        if g['kind']=='salva':return 'Deixar na areia' if g['i']%2 else 'Socorrer'
        return 'Oferecer água de coco' if g['kind']=='ambulante' else ''

    def use(self,name):
        """E at the mark of a job."""
        p,u=self.w.online[name],self.w.data['accounts'][name]
        g=p['gig']
        if g['kind']=='ambulante':
            p.update(gesture='holdR',duration=1.0)
            return self.w.gigs.done(name,14)
        if g['kind']=='salva':
            if g['i']%2==0:
                g['i']+=1
                g['aboard']=True
                return 'Segure firme! Leve a pessoa até a areia.'
            g['aboard']=False
            p.update(gesture='build',duration=.9)
            return self.w.gigs.done(name,46)
        return ''

    # ------------------------------------------------------------ sand
    def shell(self,p):
        if not self.at(p):return -1
        return next((i for i,s in enumerate(self.shells) if dist(s,(p['x'],p['z']))<1.5),-1)

    def first(self,p):
        """What E does on the sand away from the kiosks, or None."""
        if self.shell(p)>=0:return 'concha','Pegar a concha'
        if self.at(p) and SURF-9<p['z']<SURF-1.5 and not p['carry'] and not p['gig'] and self.kiosk(p)<0 and not any(dist(c,(p['x'],p['z']))<2.2 for c in self.castles+CHAIRS):return 'castelo','Fazer um castelo de areia'
        return None

    def sand(self,name):
        p,u=self.w.online[name],self.w.data['accounts'][name]
        row=self.first(p)
        if not row:return ''
        if row[0]=='concha':
            self.shells.pop(self.shell(p))
            what,pay,_=self.random.choices(SHELLS,[s[2] for s in SHELLS])[0]
            u['cash']+=pay
            p.update(gesture='build',duration=.8)
            return f'Você achou {what}! +{pay} EC'
        x,z=p['x']-math.sin(p['a'])*1.1,p['z']-math.cos(p['a'])*1.1
        def done(n):
            self.castles=[c for c in self.castles if c[2]!=n][-(CASTLES-1):]+[[round(x,2),round(z,2),n,STAND]]
            self.w.life.add(self.w.data['accounts'][n],{DIVERSAO:22,HIGIENE:-6})
            return 'Que castelo bonito!'
        return self.w.scenes.work(name,'castelo','Fazendo um castelo',9,done,gesture='build')

    # ------------------------------------------------------------ time
    def advance(self,dt):
        self.wait-=dt
        if self.wait<=0 and len(self.shells)<MOST:
            self.wait=self.random.uniform(12,30)
            q=(self.random.uniform(BEACH[0]+3,BEACH[2]-3),self.random.uniform(SURF-3,SURF+1.5))
            if all(dist(q,s)>5 for s in self.shells):self.shells.append([round(q[0],1),round(q[1],1)])
        for c in self.castles:c[3]-=dt
        self.castles=[c for c in self.castles if c[3]>0]
        for name,p in self.w.online.items():
            if not self.at(p):continue
            u=self.w.data['accounts'][name]
            if p['z']>SURF and p['down']<=0:self.w.life.add(u,{DIVERSAO:.35*dt})
            if self.swimming(p):self.swim(name,p,u,dt)
            g=p['gig']
            if g and g['kind']=='travessia' and dist(g['points'][g['i']],(p['x'],p['z']))<2.6:self.w.scenes.tell(p,self.buoy(name,p,u,g))

    def swim(self,name,p,u,dt):
        # server.advance has already given back 7 per second to who does not run.
        cost=(5 if p['running'] else 8.4 if p['walk'] else 7.6)-u['fit']*.25
        p['energy']=max(0,p['energy']-cost*dt)
        if p['energy']>0 or p['god']:return
        g=p['gig']
        if g and g['kind'] in ('salva','travessia'):p['gig']=None
        p.update(z=SURF-3.0,energy=25,move=(0,0,False),gesture='deitado',duration=2.5)
        self.w.scenes.tell(p,'Você cansou no mar e o salva-vidas trouxe você para a areia. Descanse um pouco.')

    def buoy(self,name,p,u,g):
        g['i']+=1
        n=len(g['points'])
        if g['i']<n:return f"Boia {g['i']} de {n-1}." if g['i']<n-1 else 'Última boia! Agora volte para a areia.'
        prize=10+round(g['left']*.35)
        u['cash']+=prize
        u['fit']=min(10,u['fit']+.4)
        p['gig']=None
        best=u.get('nado',0)
        time=round(150-g['left'])
        if not best or time<best:u['nado']=time
        return f"Travessia completa em {time} s! +{prize} EC"+(' Novo recorde seu!' if best and time<best else '')

    def snapshot(self,name):
        """Only for who is on the beach or close to it."""
        p=self.w.online[name]
        if p['level'] or p['z']<BEACH[1]-26 or p['x']>BEACH[2]+30 or p['x']<BEACH[0]-30:return None
        return dict(shells=self.shells,castles=[c[:3] for c in self.castles],open=self.day())
