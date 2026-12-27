"""Daily routine of the 27 residents who can be spoken to: work, strolls, home and visits.

Each resident lives and works in the same block. Walks follow the pavements in
EDGES. To reach another block a resident enters a building there and leaves
through a door in the destination block, so nobody crosses a street at random.

A walker follows w.script, a list of steps executed by mobility.Walker:
    ['walk',[(x,z),...]]        goes through the points
    ['wait',seconds,(x,z)]      hidden inside a building, then appears at the point
    ['stay',x,z,angle,room]     stands there until the script changes
    ['gone']                    hidden inside a building until the script changes
    ['stroll',time]             back to the fixed loop
"""
import math,random
from plan import CENTRES,LOTS,STORES,POLICE
from mobility import PATHS,pedestrian

PEOPLE=27
SHIFTS=[(7,13),(13,19),(17,23)]
NIGHTS=[(21.5,6.5),(22.5,8),(23.4,7.5)]
W,E,N,F,S=-23.6,23.6,-29.3,-18.0,9.3
NODES=dict(nw=(W,N),ne=(E,N),fw=(W,F),fe=(E,F),sw=(W,S),se=(E,S))
EDGES=[('nw','ne'),('nw','fw'),('ne','fe'),('fw','fe'),('fw','sw'),('fe','se'),('sw','se')]
# Where customers stand in front of the counter. The right side stays free for players.
QUEUE=[(-1.35,-.75),(-.5,-.72)]
CHATS=[
    ['Bom dia! Tudo bem?','Tudo! E a família?','Todo mundo ótimo.','Manda um abraço!'],
    ['Será que chove hoje?','Eu já trouxe o guarda-chuva.','Esperto!'],
    ['Viu o jornal?','Ainda não. O que houve?','Tem festa na cidade!','Então a gente se vê lá.'],
    ['O trânsito está terrível.','Por isso eu vim a pé.','Fez muito bem.'],
    ['Provou o bolo da padaria?','Comi dois pedaços!','Vou lá agora mesmo.'],
    ['A praça ficou bonita.','Limpa assim dá gosto.','Tomara que continue.'],
    ['Estou juntando para um terreno.','Está caro, hein?','Um dia eu chego lá!'],
    ['Trabalhou muito hoje?','Nem me fale!','Descanse um pouco.'],
]
LINE=3.0            # seconds for each line
GUEST=(-.7,-.1)     # where a visitor stands inside a house

def dist(a,b):return math.hypot(a[0]-b[0],a[1]-b[1])
def between(h,a,b):return a<=h<b if a<b else h>=a or h<b
def shift(i):return SHIFTS[(i%9+i//9)%3]
def night(i):return NIGHTS[(i%9+i//9)%3]
def job(i):return i%9*3+i//9
def home(i):return i%9*3+(i//9+1)%3
def door(j):return STORES[j][0],STORES[j][1]+6.6
def block(x,z):return min(range(9),key=lambda b:max(abs(x-CENTRES[b][0]),abs(z-CENTRES[b][1]+10)))

def project(p):
    """Closest point of the pavement network and its edge, in block coordinates."""
    best=None
    for e in EDGES:
        a,b=NODES[e[0]],NODES[e[1]]
        q=(max(min(a[0],b[0]),min(max(a[0],b[0]),p[0])),max(min(a[1],b[1]),min(max(a[1],b[1]),p[1])))
        d=dist(p,q)
        if best is None or d<best[0]:best=(d,q,e)
    return best[1],best[2]

def street(b,start,end):
    """Points from start to end along the pavements of block b, both included."""
    cx,cz=CENTRES[b]
    s=(start[0]-cx,start[1]-cz)
    t=(end[0]-cx,end[1]-cz)
    lead=[s]
    tail=[t]
    # The square is left through its sides, away from benches, trees and fountain.
    for points,other in ((lead,t),(tail,s)):
        x,z=points[0]
        # A lamp post stands in front of the middle door of the promenade.
        if abs(x)<.5 and 4<z<S-1:points.append((1.3,6.4))
        if abs(x)<22.6 and -17.3<z<-9 :
            side=1 if (x+other[0]*.5)>=0 else -1
            if abs(x)<19:points.append((side*19,-10.0))
            if z>-11.5:points.append((side*22,-11.0))
            points.append((side*22,F))
    a,ea=project(lead[-1])
    c,ec=project(tail[-1])
    if ea==ec:middle=[a,c]
    else:
        # Shortest way through the six corners.
        cost={n:(dist(a,NODES[n]),[n]) for n in ea}
        for _ in range(6):
            for u,v in EDGES:
                for m,n in ((u,v),(v,u)):
                    if m in cost:
                        d=cost[m][0]+dist(NODES[m],NODES[n])
                        if n not in cost or d<cost[n][0]-1e-9:cost[n]=(d,cost[m][1]+[n])
        last=min((n for n in ec),key=lambda n:cost[n][0]+dist(NODES[n],c))
        middle=[a]+[NODES[n] for n in cost[last][1]]+[c]
    out=[]
    for x,z in lead+middle+tail[::-1]:
        q=(x+cx,z+cz)
        if not out or dist(out[-1],q)>.02:out.append(q)
    return out

class Routine:
    def __init__(self,world):
        self.w=world
        self.random=random.Random()
        self.turn=0
        self.clock=0.0
        self.pulse=0.0
        self.errands={}     # resident: shop, place in the queue and seconds left
        self.chats=[]       # residents talking: a, b, lines, t
        self.rest={}        # resident: city time of the last talk
        self.quiet={}       # seconds until a player may get another spontaneous visit
        self.settle()

    def hour(self):return (8+self.w.data['seconds']/150)%24
    def day(self):return int((8+self.w.data['seconds']/150)//24)

    def wish(self,i):
        h=self.hour()
        if between(h,*shift(i)):return 'work'
        if between(h,*night(i)):return 'home'
        return 'stroll'

    def note(self,i):
        a,b=shift(i)
        w=self.w.mobility.crowd[i]
        now='em visita' if w.visit else {'work':'em horário de trabalho','home':'indo para casa','stroll':'com tempo livre'}[self.wish(i)]
        return f'Trabalha: {STORES[job(i)][2]}, {a}h às {b}h • {now}'

    # ------------------------------------------------------------- placing
    def settle(self):
        """Puts everybody where the current hour says, without walking."""
        self.errands.clear()
        self.chats.clear()
        self.rest.clear()
        for i,w in enumerate(self.w.mobility.crowd):
            w.visit=None
            w.state,w.clock,w.hold,w.room,w.script=0,0,0,None,[]
            w.time=self.w.data['seconds']
            w.x,w.z=pedestrian(i,w.time)
            if i>=PEOPLE:continue
            w.want=self.wish(i)
            if w.want=='work':
                x,z=STORES[job(i)][:2]
                w.x,w.z=x+.3,z-2.9
                w.script=[['stay',w.x,w.z,math.pi,('shop',job(i))]]
                w.room=('shop',job(i))
            elif w.want=='home':
                w.x,w.z=door(home(i))
                w.state,w.script=5,[['gone']]

    # -------------------------------------------------------------- routes
    def leave(self,w):
        """Points from the inside of a building to its front."""
        for j,(x,z,_,_) in enumerate(STORES):
            dx,dz=w.x-x,w.z-z
            if abs(dx)<6 and -5<dz<5:
                steps=[] if dz>1 or w.room==('buy',j) or -1.2<dz and dx<1.7 else [(x+2,z+1)] if dx>1.7 else [(x+2,z-2.9),(x+2,z+1)]
                return steps+[(x,z+2.6),(x,z+6.6)]
        for x,z in LOTS:
            if abs(w.x-x)<4.3 and -6.5<w.z-z<2.4:return [(x,z+1.4),(x,z+3.65)]
        return [(w.x,w.z)]

    def go(self,w,where,index=0):
        out=self.leave(w)
        here=out[-1]
        end=[]
        if where=='work':
            j=job(w.i)
            x,z=STORES[j][:2]
            spot=door(j)
            end=[['walk',[(x,z+2.6),(x+2,z+1),(x+2,z-2.9)]],['stay',x+.3,z-2.9,math.pi,('shop',j)]]
        elif where=='shop':
            x,z=STORES[index][:2]
            dx,dz=QUEUE[self.errands[w.i]['slot']]
            spot=door(index)
            end=[['walk',[(x,z+2.6)]],['stay',x+dx,z+dz,0.0,('buy',index)]]
        elif where=='home':
            spot=door(home(w.i))
            end=[['gone']]
        elif where=='door':
            x,z=LOTS[index]
            spot=(x,z+S)
            end=[['walk',[(x,z+3.65)]],['stay',x,z+3.65,0.0,('door',index)]]
        else:
            # Joins the loop at its closest point.
            length=PATHS[w.i][1]/(1.1+.09*(w.i%5))
            times=[w.time+length*k/160 for k in range(160)]
            t=min(times,key=lambda t:dist(pedestrian(w.i,t),here))
            spot=pedestrian(w.i,t)
            end=[['stroll',t]]
        a,b=block(*here),block(*spot)
        if a==b:way=[['walk',out+street(a,here,spot)]]
        else:
            exit_=min(range(a*3,a*3+3),key=lambda j:dist(door(j),here))
            entry=min(range(b*3,b*3+3),key=lambda j:dist(door(j),spot))
            way=[['walk',out+street(a,here,door(exit_))],['wait',3.0,door(entry)],['walk',street(b,door(entry),spot)]]
        w.room=None
        w.stuck=0
        if w.state in (3,5):w.state=0
        w.script=way+end

    # ------------------------------------------------------------ customers
    def buyers(self,j):return [i for i,e in self.errands.items() if e['shop']==j and self.w.mobility.crowd[i].room==('buy',j)]

    def shopping(self,w):
        """Someone with free time enters a shop of the block, more often where a player is."""
        if not between(self.hour(),7.5,22) or self.random.random()>.022:return
        here=block(w.x,w.z)
        options=[]
        for j,(x,z,*_) in enumerate(STORES):
            taken=[e['slot'] for e in self.errands.values() if e['shop']==j]
            if j==POLICE or len(taken)>=len(QUEUE) or block(*door(j))!=here:continue
            seen=any(abs(p['x']-x)<6 and abs(p['z']-z)<5 for p in self.w.online.values())
            options+=[(j,next(s for s in range(len(QUEUE)) if s not in taken))]*(4 if seen else 1)
        if not options:return
        j,slot=self.random.choice(options)
        self.errands[w.i]=dict(shop=j,slot=slot,left=self.random.uniform(14,30))
        self.go(w,'shop',j)

    def attend(self,dt):
        for i,e in list(self.errands.items()):
            w=self.w.mobility.crowd[i]
            if w.visit or w.want!='stroll' or not w.script:
                del self.errands[i]
                continue
            if w.room==('buy',e['shop']) and w.hold<=0:
                e['left']-=dt
                if e['left']<=0:
                    self.go(w,'stroll')
                    del self.errands[i]

    # ---------------------------------------------------------------- talks
    def free(self,w):
        return w.state==0 and w.hold<=0 and not w.visit and (w.room and w.room[0]=='buy' or not w.script and not w.room)

    def gossip(self,dt):
        """Residents who meet on the pavement or at a counter stop to talk."""
        crowd=self.w.mobility.crowd
        now=self.w.data['seconds']
        busy={p['talk'] for p in self.w.online.values()}
        for c in list(self.chats):
            c['t']+=dt
            pair=[crowd[c['a']],crowd[c['b']]]
            if c['t']>=len(c['lines'])*LINE or any(w.state or w.hold<=0 or w.i in busy for w in pair):
                self.chats.remove(c)
                for w in pair:
                    if w.i not in busy:w.hold=0
                    if w.room and w.room[0]=='talk':w.room=None
        if len(self.chats)>=5:return
        ready=[w for w in crowd[:PEOPLE] if self.free(w) and w.i not in busy and now-self.rest.get(w.i,-999)>100]
        for k,a in enumerate(ready):
            for b in ready[k+1:]:
                if not .5<math.hypot(a.x-b.x,a.z-b.z)<2.3 or bool(a.room)!=bool(b.room):continue
                lines=self.random.choice(CHATS)
                self.chats.append(dict(a=a.i,b=b.i,lines=lines,t=0.0))
                for w,o in ((a,b),(b,a)):
                    self.rest[w.i]=now
                    w.hold,w.moving=len(lines)*LINE+1,False
                    w.a=math.atan2(w.x-o.x,w.z-o.z)
                    if not w.room:w.room=('talk',o.i)
                return

    def snapshot(self):
        """Who is speaking now and what."""
        return [[c['b'] if int(c['t']/LINE)%2 else c['a'],c['lines'][int(c['t']/LINE)]] for c in self.chats if c['t']<len(c['lines'])*LINE and c['t']%LINE<LINE-.4]

    # -------------------------------------------------------------- visits
    def tell(self,name,text):
        p=self.w.online.get(name)
        if p:p.update(msg=text,seq=p['seq']+1)

    def lot_of(self,name):
        return next((i for i,l in enumerate(self.w.data['lots']) if l['owner']==name and l['step']>=5),-1)

    def guest(self,lot,stage='in'):
        """The resident visiting a lot at the given stage, or -1."""
        return next((w.i for w in self.w.mobility.crowd[:PEOPLE] if w.visit and w.visit['lot']==lot and w.visit['stage']==stage),-1)

    def invite(self,i,name):
        """Sends a friend to the player's house. Returns an error text or ''."""
        w=self.w.mobility.crowd[i]
        lot=self.lot_of(name)
        if lot<0:return 'Termine a sua casa antes de receber visitas.'
        if w.visit:return 'Já estou a caminho de uma visita!'
        if any(v.visit and v.visit['lot']==lot for v in self.w.mobility.crowd):return 'Parece que você já tem visita hoje.'
        want=self.wish(i)
        if want=='work':return f'Agora estou no trabalho. Saio às {shift(i)[1]}h!'
        if want=='home':return 'Hoje já está tarde. Me chame amanhã!'
        w.visit=dict(lot=lot,name=name,stage='coming',left=0.0)
        self.go(w,'door',lot)
        return ''

    def welcome(self,i):
        w=self.w.mobility.crowd[i]
        x,z=LOTS[w.visit['lot']]
        spot=(x+GUEST[0],z+GUEST[1])
        w.visit.update(stage='in',left=90.0)
        self.w.data['lots'][w.visit['lot']]['open'][0]|=1
        w.room=None
        w.script=[['walk',[(x,z+2.9),(x,z+1.0),spot]],['stay',*spot,math.pi,('home',w.visit['lot'])]]

    def part(self,w,text=''):
        from life import NAMES
        if text:self.tell(w.visit['name'],NAMES[w.i]+' '+text)
        self.quiet[w.visit['name']]=300
        if w.visit['stage']=='in':self.w.data['lots'][w.visit['lot']]['open'][0]|=1
        w.visit=None
        w.want=''

    def host(self,w,dt):
        from life import NAMES
        v=w.visit
        arrived=w.state==0 and w.room==('door',v['lot'])
        if v['name'] not in self.w.online:self.part(w)
        elif v['stage']=='coming' and arrived:
            v.update(stage='door',left=60.0)
            self.tell(v['name'],NAMES[w.i]+' chegou! Está na porta da sua casa.')
        elif v['stage']!='coming':
            if v['stage']=='in' and w.room:
                # Guests look at their host.
                p=self.w.online[v['name']]
                w.script[0][3]=math.atan2(w.x-p['x'],w.z-p['z'])
            if w.hold<=0:v['left']-=dt
            if v['left']<=0:self.part(w,'esperou um pouco e foi embora.' if v['stage']=='door' else 'agradeceu a visita e já vai indo.')

    def spontaneous(self,dt):
        """Friends drop by when their host is at home during the day."""
        life=self.w.life
        for name,p in self.w.online.items():
            self.quiet[name]=self.quiet.get(name,60)-dt
            lot=self.lot_of(name)
            if self.quiet[name]>0 or lot<0 or life.home(p)!=lot or not between(self.hour(),9,21) or self.random.random()>dt/40:continue
            friends=[int(k) for k,v in self.w.data['accounts'][name]['friends'].items()
                     if v>=20 and self.wish(int(k))=='stroll' and not self.w.mobility.crowd[int(k)].visit]
            if friends and not self.invite(self.random.choice(friends),name):self.quiet[name]=300

    # ---------------------------------------------------------------- time
    def advance(self,dt):
        crowd=self.w.mobility.crowd
        self.clock+=dt
        if self.clock>=1:
            self.spontaneous(self.clock)
            self.attend(self.clock)
            for w in crowd[:PEOPLE]:
                if w.visit:self.host(w,self.clock)
            self.clock=0.0
        self.pulse+=dt
        if self.pulse>=.25:
            self.gossip(self.pulse)
            self.pulse=0.0
        # One resident per tick keeps the cost flat.
        self.turn=(self.turn+1)%len(crowd)
        w=crowd[self.turn]
        if w.i>=PEOPLE:
            self.crosser(w)
            return
        if w.visit or w.state not in (0,3,5) or w.hold>0:return
        want=self.wish(w.i)
        if want!=w.want:
            w.want=want
            self.go(w,want)
        elif want=='stroll' and w.state==0 and not w.script:self.shopping(w)

    def crosser(self,w):
        """Fewer people cross the streets at night. They change only out of sight."""
        away=between(self.hour(),23,6) and w.i%3!=0
        if away==(w.state==5) or w.state not in (0,5):return
        if w.moving or any(math.hypot(p['x']-w.x,p['z']-w.z)<46 for p in self.w.online.values()):return
        if away:w.state,w.script=5,[['gone']]
        else:
            w.state,w.script,w.time=0,[],self.w.data['seconds']
            w.x,w.z=pedestrian(w.i,w.time)
