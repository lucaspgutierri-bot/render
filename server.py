"""EcoCoin Life 2 server. Python 3.12. Local by default; ECO_ONLINE=1 opens it to the internet (online.py)."""
from pathlib import Path
import asyncio, hashlib, hmac, json, math, os, sys, threading, time, webbrowser
import random,traceback
from plan import STREETS_X, STREETS_Z, ROADS_Z, ROADS_X, BLOCKS, PLOTS, LOTS, STORES, TREES, CENTRES, LIGHTS, BENCHES, OBJECTS, ROOMS, PLANS, TOWER, HOUSE, LIFT, LAND, SUPPLY, SUITE, EDGE, CINE, CINEMAS, COURT, VAULT, CAMS, plan, deck
from mobility import Mobility,Box
from life import Life
import style,guard,draw
from routine import Routine
from crime import Crime
from gigs import Gigs
from town import Town
import extras
from weather import Weather,REPAIR
from phone import Phone
from hotel import Hotel
from decor import Decor
from guard import Guard,rude,SUSPENDED
from scenes import Scenes
from prison import Prison
from holdup import Holdup
from cases import Cases
from service import Service
from cinema import Cinema
from admin import Admin
from rides import Rides
from street import Street
from farm import Farm
from mount import Mount
from airfield import Airfield
from village import Village
import vale
from events import Events
from firms import Firms
from plots import Plots
from justice import Justice
from medic import Medic
from floors import Floors
from drivers import Drivers
from cops import Cops
from heist import Heist,MATE
from beach import Beach
from photos import Photos
from election import Election,CITY
from estate import Estate
from stocks import Stocks
from family import Family
from motor import Motor
from services import Services,FOOD
from calls import Calls
from pets import Pets
from market import Market
from couple import Couple
from growing import Growing,OPS,NO
from life import TIRED
import account
import online
import shutil
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'vendor'))
from websockets.asyncio.server import serve
DB = ROOT / 'local.json'
WEB = ROOT.parent / 'web'
STAGES = 5
VERSION = 34      # snapshot format, the same in main.gd
RATE = 1          # steps between snapshots; the public server uses 2
PLACE = 0         # which of the two cities this copy of the module runs (places.py)
TITLE = ''        # name of the second city, written over the first one's in what is sent (online.py)
neighbour = None  # the other city of the public server

def seal(key):
    """Only this summary of the player's key is written in the save."""
    return 'h:'+hashlib.sha256(key.encode()).hexdigest()

def owns(user,key):
    # Saves up to 1.9 have the key itself.
    # 'keys' are the other devices of the same account.
    return any([hmac.compare_digest(kept.encode(),(seal(key) if kept.startswith('h:') else key).encode()) for kept in [user['key']]+user.get('keys',[])])

def clean(value):
    return ' '.join(''.join(c for c in str(value) if c.isalnum() or c in ' -_').split())[:22]

class Pace:
    """Limits actions to 8 per second on average. Slow computers deliver spaced keys
    together, so up to 5 at once are accepted instead of being lost."""
    def __init__(self):self.left,self.at=5.0,time.monotonic()
    def take(self,now=None):
        now=time.monotonic() if now is None else now
        self.left=min(5.0,self.left+(now-self.at)*8)
        self.at=now
        if self.left<1:return False
        self.left-=1
        return True

GRID={}
def around(i,j):
    """What stands in or next to one square of 4 metres: boxes, circles and lots."""
    boxes,discs=[],[]
    for (sx,sz,_,_),room in zip(STORES,ROOMS):
        boxes+=[(sx+d*6.165,sz,.395,5.25) for d in (-1,1)]+[(sx,sz-4.855,6.56,.395)]
        boxes+=[(sx+d*3.725,sz+4.86,2.835,.39) for d in (-1,1)]
        boxes+=[(sx+fx,sz+fz,w/2+.24,depth/2+.24) for _,fx,fz,w,depth in room]
    boxes+=[(sx,sz,1.35,.52) for sx,sz in BENCHES]
    discs+=[(cx,cz-14,9) for cx,cz in BLOCKS]+[(tx,tz,.42) for tx,tz in TREES+LIGHTS]+[(o[1],o[2],(o[4]+.2)**2) for o in OBJECTS]
    x,z=i*4+2,j*4+2
    return ([b for b in boxes if abs(b[0]-x)<b[2]+2.01 and abs(b[1]-z)<b[3]+2.01],
            [d for d in discs if abs(d[0]-x)<d[2]**.5+2.01 and abs(d[1]-z)<d[2]**.5+2.01],
            [k for k,(lx,lz) in enumerate(LOTS) if abs(lx-x)<6.8 and abs(lz-z)<9])

LEFT=60          # the hospital's bill of who leaves the game while wounded
class Thrown:
    def __init__(self,p):self.x,self.z,self.v=p['x'],p['z'],p['v']

MOVES=(('wave',1.7,'Você acenou.'),('dancar',60.0,'Dançando! Ande para parar.'),('aplaudir',6.0,'Você aplaude.'),('chao',300.0,'Você sentou no chão. Ande para levantar.'))

def road(x,z):return min(min(abs(x-a) for a in ROADS_X),min(abs(z-b) for b in ROADS_Z))<4.1

class World:
    strict=True      # tests stop at the first fault
    faults=set()
    def __init__(self, db=DB, data=None):
        """db is None on the public server: online.py brings the data and saves it."""
        self.db = db
        self.data = data or (json.loads(db.read_text('utf8')) if db and db.exists() else dict(
            accounts={}, lots=[dict(owner='',step=0,job='',worker=[]) for _ in LOTS], seconds=0))
        if len(self.data['lots'])<len(LOTS):
            if db and db.exists():
                backup=db.with_suffix('.v02.json')
                if not backup.exists():shutil.copy2(db,backup)
            while len(self.data['lots'])<len(LOTS):
                self.data['lots'].append(dict(owner='',step=0,job='',worker=[]))
        for lot in self.data['lots']:
            lot.setdefault('style',0)
            lot.setdefault('work',0)
            lot.setdefault('furn',[])
            # floors, doors left open on each floor (one bit per door), lock and last rent day
            for k,v in (('floors',1),('locked',False),('paid',-1),('plan',0)):lot.setdefault(k,v)
            lot.setdefault('put',{})
            # What the owner drew (draw.py), materials on the lot and deliveries on the way: [when, stages]
            for k,v in (('draw',[]),('stock',0),('due',[])):lot.setdefault(k,v)
            lot.setdefault('open',[0]*lot['floors'])
        self.online = {}
        self.place=PLACE
        self.data.setdefault('rules',dict(pay=1,police=True,sky=''))
        self.lanes = Traffic()
        self.life=Life(self)
        self.weather=Weather(self)
        self.mobility=Mobility()
        self.mobility.routine=Routine(self)
        self.mobility.set_time(self.data['seconds'])
        self.crime=Crime(self)
        self.gigs=Gigs(self)
        self.town=Town(self)
        self.phone=Phone(self)
        self.hotel=Hotel(self)
        self.decor=Decor(self)
        self.guard=Guard(self)
        self.scenes=Scenes(self)
        self.prison=Prison(self)
        self.holdup=Holdup(self)
        self.cases=Cases(self)
        self.service=Service(self)
        self.cinema=Cinema(self)
        self.admin=Admin(self)
        self.rides=Rides(self)
        self.street=Street(self)
        self.valley=vale.Valley(self)
        self.farm=Farm(self)
        self.mount=Mount(self)
        self.airfield=Airfield(self)
        self.village=Village(self)
        self.events=Events(self)
        self.firms=Firms(self)
        self.plots=Plots(self)
        self.justice=Justice(self)
        self.medic=Medic(self)
        self.beach=Beach(self)
        self.photos=Photos(self)
        self.election=Election(self)
        self.estate=Estate(self)
        self.stocks=Stocks(self)
        self.family=Family(self)
        self.pets=Pets(self)
        self.floors=Floors(self)
        self.drivers=Drivers(self)
        self.cops=Cops(self)
        self.heist=Heist(self)
        self.mobility.on_crash=self.drivers.struck
        self.motor=Motor(self)        # after the two hooks it wraps
        self.services=Services(self)
        self.calls=Calls(self)
        self.market=Market(self)
        self.couple=Couple(self)
        self.growing=Growing(self)
        self.extras=extras.build(self)
        self.tick = 0

    def save(self):
        if not self.db:return
        tmp = self.db.with_suffix('.tmp')
        tmp.write_text(json.dumps(self.data,ensure_ascii=False),'utf8')
        os.replace(tmp,self.db)

    def login(self,name,key,code='',mine=False):
        """code brings an account from another device. mine: this city belongs to whoever is entering."""
        name = clean(name)
        users = self.data['accounts']
        if len(name)<2 or not isinstance(key,str) or len(key)!=48: raise ValueError('Escolha um apelido de 2 a 22 caracteres.')
        if name in users and not owns(users[name],key):
            if mine:self.guard.add(users[name],key)
            elif not code:raise ValueError('Este apelido já está em uso neste mundo.')
            elif not self.guard.claim(users[name],code,key):raise ValueError('Código da conta errado ou já usado.')
        if name in users and users[name].get('ban') and not mine:raise ValueError(SUSPENDED)
        if name not in users and (rude(name) or name in CITY):raise ValueError('Escolha outro apelido.')
        if name in self.online: raise ValueError('Apelido conectado. Use outro para testar em duas abas.')
        if name not in users:
            users[name] = dict(key=seal(key),cash=1500,carry=False,x=0,z=8)
            self.save()
        user = users[name]
        if not user['key'].startswith('h:'):user['key']=seal(key)
        user.setdefault('shirt',True)
        user.setdefault('order',-1)
        user.setdefault('fee',80)
        self.life.setup(user)
        style.setup(user,name)
        self.crime.setup(user)
        self.town.setup(user)
        self.phone.setup(user)
        self.hotel.setup(user)
        self.guard.setup(user)
        for part in (self.prison,self.holdup,self.cases,self.service,self.admin,self.justice,self.medic,self.heist,self.photos,self.pets,self.election,self.estate,self.stocks,self.family,self.motor,self.services,self.calls,self.market,self.couple,self.growing,*self.extras):part.setup(user)
        if user['jail']>0:
            x,z=self.prison.world(*self.prison.cell(6))
            user.update(x=x,z=z,shirt=True)
        elif user['x']>EDGE:user.update(x=0,z=8)
        if self.blocked(user['x'],user['z']) or self.mobility.blocked(user['x'],user['z']):
            for px,pz in ((0,8),(0,4),(10,4),(20,5),(-10,6)):
                if not self.mobility.blocked(px,pz) and not self.blocked(px,pz):
                    user.update(x=px,z=pz)
                    break
        self.online[name] = dict(name=name,x=user['x'],z=user['z'],a=0,walk=False,
            shirt=user['shirt'],gesture='',duration=0,running=False,car=-1,
            down=0,v=[0.0,0.0],fall=0,trace=(user['x'],user['z']),
            carry=user['carry'],energy=100,level=0,climb=None,lesson=None,wings=False,move=(0,0,False),last=0,msg='',seq=0,key=seal(key),mod=mine)
        self.life.enter(self.online[name])
        self.phone.enter(self.online[name])
        self.hotel.enter(self.online[name])
        for part in (self.scenes,self.prison,self.holdup,self.cases,self.service,self.cinema,self.admin,self.rides,self.events,self.firms,self.plots,self.justice,self.medic,self.floors,self.cops,self.heist,self.beach,self.photos,self.pets,self.election,self.estate,self.stocks,self.family,self.motor,self.services,self.calls,self.market,self.couple,self.growing,*self.extras):part.enter(self.online[name])
        self.online[name].update(dress=user['jail']>0 or user['fuga'],cell=6 if user['jail']>0 else -1)
        return name

    def step(self,part,*args):
        """One part of the city at a time: where people play (strict off), a fault in one does not stop the others."""
        try:part(*args)
        except Exception as fault:
            if self.strict:raise
            where=f'{part.__qualname__}: {fault!r}'
            if where not in self.faults:
                self.faults.add(where)
                traceback.print_exc()

    def logout(self,name):
        if name in self.online:
            self.settle(name)
            for part in self.extras:part.leave(name)
        self.mobility.park(self,name,True)
        self.online.pop(name,None)
        self.save()

    def settle(self,name):
        """What was paid and did not arrive goes back, and leaving does not cure a wounded person for free."""
        p,u=self.online[name],self.data['accounts'][name]
        if p['work']>=0:self.service.finish(name,'Turno encerrado')
        for j in list(self.service.shifts):
            o=self.service.waiting(name,j)
            if o:
                self.service.shifts[j]['queue'].remove(o)
                u['cash']+=o['paid']
        if p['meal']:u['cash']+=FOOD[p['meal'][0]][1]
        if p['mate']:u['cash']+=MATE
        p.update(meal=None,mate=False)
        if p['hurt']>0:
            u['cash']-=min(max(0,u['cash']),LEFT)
            # Wanted by the police: the hospital hands the person over, as it does with who stays.
            if u['heat']>=1 and u['jail']<=0:u.update(jail=float(45+30*int(u['heat'])),heat=0.0,loot=0)

    def action(self,name,op):
        p=self.online[name]
        u=self.data['accounts'][name]
        lots=self.data['lots']
        if p['evict']:return ''
        if p['fly']:return ''
        if p['ice']>0:return 'Você está congelado.'
        if p['busy']>0:return 'Você está dormindo.'
        if p['hurt']>0:return self.medic.give_up(name) if op=='e' else ''
        if p['scene'] or p['task']:return ''
        if p['small'] and (op in OPS or op=='e' and (self.holdup.loot(p)>=0 or self.market.prompt(name,p) and p['car']<0)):return NO
        if op=='u':return self.holdup.yield_(name)
        if op=='t':return self.holdup.shoot(name)
        if p['cam']>=0:
            p['cam']=-1
            return ''
        if p['shift']:return 'Termine a atividade ou afaste-se.'
        if u['jail']>0:
            if op=='e' and self.prison.here(p):return self.prison.use(name)
            if op=='q':p.update(gesture='wave',duration=1.7)
            return '' if op in ('e','q') else f"Você está preso por mais {int(u['jail'])+1} s."
        if op=='x':return self.holdup.draw(name)
        if op=='e' and self.holdup.loot(p)>=0:return self.holdup.act(name,'pegar',self.holdup.loot(p)) or ''
        if op=='k':return self.holdup.cover(name)
        if op=='e':
            wanted=self.cops.arrestable(name)
            if wanted:return self.cops.arrest(name,wanted)
            if self.heist.first(name):return self.heist.use(name)
        if self.heist.at(p):return ''
        if self.cinema.at(p):
            row=self.cinema.first(name)
            return self.cinema.act(name,row[0]) if op=='e' and row else ''
        if self.justice.at(p):
            row=self.justice.first(name)
            return self.justice.act(name,row[0]) if op=='e' and row else ''
        if op in ('pulo','agachar'):return self.body(p,op)
        if p['level'] and op not in ('e','g','q'):return 'Desça de elevador primeiro.'
        if op=='f':
            if p['down']>0:return 'Espere se levantar.'
            return self.mobility.board(self,name)
        if p['car']>=0:return (self.motor.use(name) or next((m.use(name) or ' ' for m in (self.eco,self.tune) if m.prompt(name)),'') or self.rides.fish(name) if op=='e' else '') or 'Estacione e saia do veículo primeiro.'
        if p['down']>0:return 'Espere se levantar.'
        def near(x,z,r=3):
            return math.hypot(p['x']-x,p['z']-z)<=r
        if op=='g':
            if u['look'][0]==1:return 'Troque a blusa em Mudar o visual.'
            if style.bare(u):return 'Você já está sem camisa. Escolha uma em Mudar o visual.'
            if p['dress']:return 'O uniforme fica. Troque de roupa em um guarda-roupa.'
            if p['level'] and p['level']<SUITE:return ''
            if u['shirt']:
                def off(n):
                    p['shirt']=u['shirt']=False
                    return 'Camiseta guardada.'
                self.scenes.play(name,'tirar',off)
            else:
                p['shirt']=u['shirt']=True
                self.scenes.play(name,'vestir',lambda n:'Camiseta vestida.')
            return ''
        if op=='q' and not p['carry']:
            # Each press while a gesture lasts goes to the next one; walking ends it.
            k=next((i+1 for i,(g,*_) in enumerate(MOVES[:-1]) if g==p['gesture']),0)
            move,seconds,text=MOVES[k]
            p.update(gesture=move,duration=seconds)
            if not k:self.life.greet(name)
            return text
        if p['level']>=SUITE:
            return self.floors.use(name) if op=='e' else ''
        if op=='e':
            if self.medic.here(p,name):return self.medic.use(name)
            if self.service.here(p):return self.service.use(name)
            if self.gigs.here(p):return self.gigs.use(name)
            if self.market.prompt(name,p):return self.market.use(name)
            if self.shore(name,p):return self.beach.sand(name)
            if self.weather.here(p):return self.weather.repair(name)
            extra=self.extra(name)
            if extra:return extra.use(name)
            near_door=self.reach(p)
            if near_door:return self.handle(name,p,*near_door)
            if self.drivers.prompt(name,p):return self.drivers.use(name)
            for j,(sx,sz,title,floors) in enumerate(STORES):
                if abs(p['x']-sx)<1.72 and 4.8<=p['z']-sz<7.35:
                    p.update(x=sx,z=sz+2.56,move=(0,0,False))
                    u.update(x=sx,z=sz+2.56)
                    return title+' • Aproxime-se do balcão.'
                if abs(p['x']-sx)<1.72 and 3.1<p['z']-sz<4.8:
                    p.update(x=sx,z=sz+6.6,move=(0,0,False))
                    u.update(x=sx,z=sz+6.6)
                    return 'De volta à rua.'
                if not near(sx,sz-1.25,2.15) or p['z']<sz-1.3:continue
                if p['small']:return 'Aperte R para ver o que tem aqui.'
                if p['work']>=0:return 'Siga a marca verde para atender o cliente.'
                if u['order']==j:
                    u.update(order=-1,cash=u['cash']+u['fee'])
                    p.update(gesture='wave',duration=1.2)
                    self.life.add(u,{0:-3,1:-4,2:-2})
                    msg=f"Entrega feita • +{u['fee']} EC."
                elif u['order']<0:
                    if self.life.empty(u):return TIRED
                    far=[(math.hypot(q[0]-sx,q[1]-sz),k) for k,q in enumerate(STORES)]
                    way,u['order']=random.choice([q for q in far if 60<q[0]<150] or [max(far)])
                    u['fee']=round(12+.3*way)
                    msg=f"Leve a encomenda a {STORES[u['order']][2]} • {u['fee']} EC"
                else:return 'Destino da entrega: '+STORES[u['order']][2]
                self.save()
                return msg
            if self.street.prompt(name):return self.street.use(name)
            if self.village.prompt(name):return self.village.use(name)
            if any(near(bx,bz,1.8) for bx,bz in BENCHES):
                p.update(energy=100,gesture='stretch',duration=2.1)
                return 'Você descansou na praça. Fôlego completo.'
        if p['small']:return ''
        i=min(range(len(LOTS)),key=lambda j:math.hypot(p['x']-LOTS[j][0],p['z']-LOTS[j][1]-3))
        x,z=LOTS[i]
        if not near(x,z+3): return 'Aproxime-se da placa do terreno.'
        l=lots[i]
        if not l['owner']:
            if op!='e':return 'Compre o terreno primeiro.'
            if any(a['owner']==name for a in lots):return 'Você já tem um terreno.'
            if u['cash']<LAND:return f"Este terreno custa {LAND} EC. Faltam {LAND-u['cash']} EC."
            u['cash']-=LAND
            l['owner']=name
            self.town.report(name+' comprou um terreno')
            self.save()
            return f'Terreno comprado • -{LAND} EC. Desenhe a planta da casa na placa.'
        if op=='b' and name==l['owner'] and not l['job']:
            if l['floors']>1:return 'O prédio já tem inquilinos.'
            l['style']=(l['style']+1)%4
            # A building needs the lift, which only exists in the first plan.
            if l['style']==TOWER and (l['plan'] or l['put'] or l['draw'] and l['step']>1):l['style']=0
            self.save()
            return 'Modelo • '+['Serra','Litoral','Urbano','Prédio'][l['style']]
        if l['step']>=STAGES:return 'Obra concluída. Entre pela porta.' if l['locked'] is False or l['owner']==name else 'A porta está trancada.'
        if not l['step'] and any(c.box.overlaps(Box(x,z-2.1,0,4.46,4.56)) for c in self.mobility.fleet):
            return 'Retire o carro do terreno antes de iniciar a obra.'
        owner=self.data['accounts'][l['owner']]
        if l['job']=='npc':return 'A equipe já está a caminho.'
        if not l['step'] and l['style']!=TOWER and not l['draw'] and name==l['owner'] and op in ('e','h','j') and not l['job']:
            return 'Desenhe a planta da casa primeiro.'
        if op in ('h','j'):
            if name!=l['owner']:return 'Apenas o proprietário pode contratar.'
            if l['job']:
                if op!='j':return 'Cancele a vaga antes de contratar a equipe.'
                l['job']=''
                owner['cash']+=100
                self.save()
                return 'Vaga cancelada. 100 EC devolvidos.'
            if u['cash']<100:return 'Saldo insuficiente.'
            u['cash']-=100
            if op=='h':
                l['job']='npc'
                l['worker']=[x,z+11]
                l['work']=0
            else:l['job']='vaga'
            self.save()
            return 'Equipe NPC contratada para uma etapa.' if op=='h' else 'Vaga aberta. Outro jogador pode entregar material por 100 EC.'
        if op!='e':return ''
        if name!=l['owner'] and not l['job']:return 'O proprietário precisa abrir uma vaga.'
        if not p['carry'] and not l['stock']:return 'Compre material em uma loja: '+' ou '.join(self.firms.name(j) for j in SUPPLY)+'.'
        if l['job']=='vaga':
            u['cash']+=100
        l['job']=''
        if p['carry']:u['carry']=p['carry']=False
        else:l['stock']-=1
        p.update(gesture='build',duration=1.3)
        l['step']+=1
        if l['step']==STAGES:self.town.report(l['owner']+' terminou a casa')
        self.save()
        return 'Casa pronta!' if l['step']==STAGES else 'Etapa concluída!'

    def wade(self,p):
        """Walking in a flooded street is slow."""
        return 1-.35*self.weather.flood if self.weather.flood>.2 and not p['level'] and road(p['x'],p['z']) else 1

    def body(self,p,op):
        """Jumping and walking crouched."""
        if p['down']>0 or p['car']>=0 or p['carry'] or p['seat']>=0 or p['gesture'] not in ('','wave','agachar','chao','dancar','aplaudir'):return ''
        if op=='agachar':
            low=p['gesture']!='agachar'
            p.update(gesture='agachar' if low else '',duration=1e6 if low else 0)
        elif p['gesture']!='pulo' and p['energy']>6:
            p.update(gesture='pulo',duration=.72,energy=p['energy']-5)
        return ''

    # ------------------------------------------------------------ inside homes
    def house(self,l,level,dx,dz,doors=True):
        """Walls, closed doors and furniture. Coordinates are relative to the lot."""
        if abs(dx)>4.7 or not -6.9<dz<2.7:return False
        for wx,wz,hw,hd,stage in plan(l)['walls']:
            if l['step']>=stage and abs(dx-wx)<hw+.18 and abs(dz-wz)<hd+.18:return True
        if l['step']>=5:
            if doors:
                for k,(x,z,w,_,axis) in enumerate(plan(l)['doors']):
                    across,side=(dx-x,dz-z) if not axis else (dz-z,dx-x)
                    if abs(side)<.24 and abs(across)<w/2 and not (l['open'][level]>>k&1 and (k or not level)):return True
            return self.life.solid(l,level,dx,dz)
        return False

    def sheltered(self,p):
        """True inside houses and shops, out of sight from the street."""
        return bool(p['level']) or self.life.home(p)>=0 or self.plots.inside(p)>=0 or any(abs(p['x']-x)<6 and -5<p['z']-z<4.6 for x,z,*_ in STORES)

    def reach(self,p):
        """Door or lift that E would use: (kind, lot, door)."""
        for i,((x,z),l) in enumerate(zip(LOTS,self.data['lots'])):
            dx,dz=p['x']-x,p['z']-z
            if l['step']<5 or abs(dx)>4.6 or not -6.6<dz<3.6:continue
            if l['style']==3 and l['floors']>1 and math.hypot(dx-LIFT[0],dz-LIFT[1])<1.15 and -3.25<dz<-2:return 'lift',i,0
            best=None
            for k,(kx,kz,w,_,axis) in enumerate(plan(l)['doors']):
                if k==0 and p['level']:continue
                across,side=(dx-kx,dz-kz) if not axis else (dz-kz,dx-kx)
                d=math.hypot(max(0,abs(across)-w/2),side)
                if d<1.15 and abs(across)<w/2+.35 and (best is None or d<best[0]):best=d,k
            return ('door',i,best[1]) if best else None
        return None

    def shut(self,i,level,k):
        """Closes a door unless somebody stands in it."""
        x,z,w,_,axis=plan(self.data['lots'][i])['doors'][k]
        hw,hd=(w/2+.1,.28) if not axis else (.28,w/2+.1)
        bodies=[(q['x'],q['z']) for q in self.online.values() if q['level']==level]
        if not level:bodies+=[(w_.x,w_.z) for w_ in self.mobility.crowd if w_.state!=5]
        if any(abs(bx-LOTS[i][0]-x)<hw and abs(bz-LOTS[i][1]-z)<hd for bx,bz in bodies):return False
        self.data['lots'][i]['open'][level]&=~(1<<k)
        return True

    def handle(self,name,p,kind,i,k):
        l=self.data['lots'][i]
        if kind=='lift':
            p['level']=(p['level']+1)%l['floors']
            p.update(x=LOTS[i][0]+LIFT[0]+.75,z=LOTS[i][1]+LIFT[1],move=(0,0,False))
            return 'Térreo' if not p['level'] else f"{p['level']+1}º andar"
        bit=1<<k
        if l['open'][p['level']]&bit:return '' if self.shut(i,p['level'],k) else 'Saia do vão da porta para fechar.'
        if k==0 and l['locked'] and self.estate.resident(i)!=name and not self.couple.key(i,name) and p['z']>LOTS[i][1]+2.3:return 'Trancada. Toque a campainha.'
        l['open'][p['level']]|=bit
        return ''

    def prompt(self,name):
        """Text of the E button when it is about a job, a door or an arrest."""
        p=self.online[name]
        if p['hurt']>1 and any(c['who']==name for c in self.medic.calls):return 'Ir direto ao hospital'
        if p['car']>=0 and p['down']<=0:return self.motor.prompt(name) or next((t for m in (self.eco,self.tune) if (t:=m.prompt(name))),'')
        if p['car']>=0 or p['down']>0 or p['evict'] or p['scene'] or p['task'] or p['fly']:return ''
        if self.data['accounts'][name]['jail']>0:return 'Fugir no barco' if self.prison.here(p) else ''
        if self.holdup.loot(p)>=0:return 'Pegar a sacola'
        wanted=self.cops.arrestable(name)
        if wanted:return 'Prender '+wanted
        if self.heist.first(name):return self.heist.first(name)[1]
        if self.heist.at(p):return ''
        if self.cinema.at(p):return (self.cinema.first(name) or ['',''])[1]
        if self.justice.at(p):return (self.justice.first(name) or ['',''])[1]
        if self.medic.here(p,name):return 'Socorrer'
        if self.service.here(p):return self.service.stop(self.service.shifts[p['work']],p['work'])[2]
        if p['level']>=SUITE:return self.floors.prompt(name,p)
        if self.gigs.here(p) and p['gig']['kind'] in ('ambulante','salva'):return self.beach.prompt(p)
        if self.gigs.here(p):return {'jardineiro':'Regar as plantas','encanador':'Fechar o vazamento','panfletos':'Entregar o panfleto','entregador':'Entregar o pedido','fotografo':'Tirar a foto','gari':'Recolher o lixo','mutirao':'Recolher o lixo','fiscal':'Vistoriar','carteiro':'Entregar','eletricista':'Consertar','patrulha':'Verificar','vila':'Entregar a encomenda','pericia':'Procurar pistas','carga':'Entregar as caixas' if p['gig']['i'] else 'Pegar as caixas'}[p['gig']['kind']]
        if self.market.prompt(name,p):return self.market.prompt(name,p)
        if self.shore(name,p):return self.shore(name,p)[1]
        if self.weather.here(p):return f'Religar a energia • +{REPAIR} EC'
        extra=self.extra(name)
        if extra:return extra.prompt(name)
        if self.street.prompt(name):return self.street.prompt(name)
        if self.village.prompt(name):return self.village.prompt(name)
        near=self.reach(p)
        if not near:return self.drivers.prompt(name,p)
        kind,i,k=near
        l=self.data['lots'][i]
        if kind=='lift':return 'Elevador • '+('térreo' if (p['level']+1)%l['floors']==0 else f"{p['level']+2}º andar")
        return ('Fechar' if l['open'][p['level']]>>k&1 else 'Abrir')+' • '+plan(l)['doors'][k][3]

    def extra(self,name):
        """The activity of extras.py that the E button belongs to now, or None."""
        return next((m for m in sorted(self.extras,key=lambda m:not m.first) if m.prompt(name)),None)
    def shore(self,name,p):
        """What the beach offers to E, unless something the player went there to do comes first."""
        return None if any(m.first and m.prompt(name) for m in self.extras) else self.beach.first(p)
    def fun(self):return {m.key:m.wire() for m in self.extras if m.key and m.key!='eco'}      # eco is long and rarely changes: it goes alone
    def guise(self,name):
        """The look everybody sees: a uniform may cover the player's own."""
        look=self.data['accounts'][name]['look']
        for m in self.extras:look=m.guise(name,look)
        return look

    def cinema_of(self,j):return CINEMAS.index(j)

    def blocked(self,x,z,level=0):
        if level>=SUITE:return self.floors.solid(x,z,level)
        if CINE<=level<CINE+len(CINEMAS):return self.cinema.solid(x,z,level)
        if level==COURT:return self.justice.solid(x,z)
        if level==VAULT:return self.heist.solid(x,z)
        if level:
            i=min(range(len(LOTS)),key=lambda j:math.hypot(x-LOTS[j][0],z-LOTS[j][1]+2))
            return self.house(self.data['lots'][i],level,x-LOTS[i][0],z-LOTS[i][1])
        if x>EDGE:return self.prison.solid(x,z)
        if x>=104:return vale.solid(x,z) or self.plots.solid(x,z) or any(m.solid(x,z) for m in self.extras)
        if z>71.5 and self.beach.solid(x,z) and not deck(x,z):return True
        if not (-154<x<104 and -146<z<72):return any(m.solid(x,z) for m in self.extras) if z>71.5 else not deck(x,z)
        if self.events.solid(x,z) or any(m.solid(x,z) for m in self.extras):return True
        if self.plots.solid(x,z):return True
        cell=(int(x//4),int(z//4))
        near=GRID.get(cell)
        if near is None:near=GRID[cell]=around(*cell)
        for bx,bz,hw,hd in near[0]:
            if -hw<x-bx<hw and -hd<z-bz<hd:return True
        for cx,cz,rr in near[1]:
            if (x-cx)**2+(z-cz)**2<rr:return True
        for i in near[2]:
            l=self.data['lots'][i]
            if l['step']>1 and self.house(l,0,x-LOTS[i][0],z-LOTS[i][1]):return True
        return False

    def knock(self,p,vx,vz):
        """Throw a player on foot. The body slides, rests and stands up."""
        if p['god'] or p['small']:return
        p.update(down=4.6,v=[vx*.92,vz*.92],fall=math.atan2(-vx,-vz),gesture='',duration=0,
            walk=False,running=False,energy=max(5,p['energy']-45),msg='Você foi atingido!',seq=p['seq']+1)

    def unstick(self,name,p):
        """Somebody who ended up inside a car or a wall goes to the nearest free place of the street."""
        x,z=p['x'],p['z']
        if p['level'] or p['x']>=100 or not (self.blocked(x,z) or self.mobility.blocked(x,z)):return
        self.admin.place(name,x,z)

    def advance(self,dt):
        if not self.online:return
        self.data['seconds']+=dt
        for name,p in self.online.items():
            if p['car']>=0 or p['evict']:continue
            if p['down']>0:
                p['down']=max(0,p['down']-dt)
                p['walk']=p['running']=False
                body=Thrown(p)
                self.mobility.slide(self,body,dt)
                p.update(x=body.x,z=body.z,v=body.v)
                self.data['accounts'][name].update(x=p['x'],z=p['z'])
                if p['down']==0:self.unstick(name,p)
                continue
            if p['fly']:
                self.admin.move(name,p,dt)
                continue
            dx,dz,run=p['move']
            p['ice']=max(0,p['ice']-dt)
            p['duration']=max(0,p['duration']-dt)
            if p['duration']==0:p['gesture']=''
            if p['gesture'] in ('dancar','aplaudir','chao'):self.enjoy(name,p,dt,dx*dx+dz*dz>.01)
            if p['gesture'] in ('build','sleep','deitado') or p['busy']>0 or p['scene'] or p['seat']>=0 or p['ice']>0 or p['climb'] is not None or p['riding']:dx=dz=0
            if time.monotonic()-p['last']>.45:dx=dz=0
            p['walk']=dx*dx+dz*dz>.01
            low=p['gesture']=='agachar'
            run=run and not low and p['walk'] and not p['carry'] and p['sacks']<3 and p['energy']>2 and not self.life.weak(name)
            p['running']=run
            p['energy']=min(100,max(0,p['energy']+dt*(0 if p['quick'] or p['climb'] is not None else -15+self.data['accounts'][name]['fit']*.8 if run else 7)))
            speed=(2.7 if p['carry'] else 13 if run and p['quick'] else 6 if run else 1.9 if low else 3.8)*(1-.07*p['sacks'])*self.beach.pace(p,run)*self.wade(p)*(.5 if self.valley.swimming(p) else 1)*dt/max(1,math.hypot(dx,dz))
            nx,nz=p['x']+dx*speed,p['z']+dz*speed
            free=lambda x,z:not self.blocked(x,z,p['level']) and (p['level'] or not self.mobility.blocked(x,z))
            before=p['x'],p['z']
            if free(nx,p['z']):p['x']=nx
            if free(p['x'],nz):p['z']=nz
            if p['walk'] and before==(p['x'],p['z']):self.unstick(name,p)
            self.data['accounts'][name].update(x=p['x'],z=p['z'])
        self.step(self.weather.advance,dt)
        self.step(self.life.advance,dt)
        self.step(self.mobility.routine.advance,dt)
        self.step(self.crime.advance,dt)
        for part in (self.scenes,self.prison,self.holdup,self.cases,self.service,self.cinema,self.rides,self.valley,self.farm,self.mount,self.airfield,self.village,self.events,self.firms,self.plots,self.justice,self.medic,self.floors,self.cops,self.heist,self.beach,self.photos,self.pets,self.election,self.estate,self.stocks,self.family,self.motor,self.services,self.calls,self.market,self.couple,self.growing,*self.extras):self.step(part.advance,dt)
        self.step(self.gigs.advance,dt)
        self.step(self.town.advance,dt)
        self.step(self.phone.advance,dt)
        self.step(self.hotel.advance,dt)
        self.step(self.mobility.advance,self,dt,time.monotonic())
        self.step(self.drivers.advance,dt)
        self.step(self.decor.advance_drawing)
        for (cx,cz),l in zip(LOTS,self.data['lots']):
            while l['due'] and self.data['seconds']>=l['due'][0][0]:
                l['stock']+=l['due'].pop(0)[1]
                self.crime.tell(l['owner'],'O caminhão deixou o material no seu terreno.')
                self.save()
            if l['job']!='npc':continue
            x,z=l['worker']
            dx,dz=cx-x,cz+3.65-z
            d=math.hypot(dx,dz)
            if d<.25:
                l['work']+=dt
                if l['work']<1.15:continue
                l.update(job='',worker=[],step=l['step']+1,work=0)
                if l['step']==STAGES:self.town.report(l['owner']+' terminou a casa')
                self.save()
            else:l['worker']=[x+dx/d*dt*3.4,z+dz/d*dt*3.4]
        self.tick+=1
        if self.tick%200==0:self.save()

    def common(self):
        """What everybody receives in full, whatever the distance."""
        m=self.mobility
        return dict(version=VERSION,fun=self.fun(),eco=self.eco.wire(),bag=self.street.bag(),mount=self.mount.snapshot(),guards=self.hotel.guards(),weather=self.weather.snapshot(),town=self.town.snapshot(),chats=m.routine.snapshot(),
            scars=m.scars(),police=m.police(),medics=self.medic.wire(),signs=self.firms.signs(),drivers=self.drivers.wire()|self.market.wire(),events=[e[1] for e in m.events],seconds=round(self.data['seconds'],2))

    def watching(self,name):
        """The place whose surroundings the player receives."""
        p=self.online[name]
        return (p['x'],p['z']) if p['cam']<0 else CAMS[p['cam']][:2]

    def shared(self):
        """What everybody sees, whole. Used by the tests; the delivery uses common() and rows()."""
        return dict(version=VERSION,fun=self.fun(),eco=self.eco.wire(),bag=self.street.bag(),mount=self.mount.snapshot(),guards=self.hotel.guards(),weather=self.weather.snapshot(),town=self.town.snapshot(),signs=self.firms.signs(),drivers=self.drivers.wire()|self.market.wire(),medics=self.medic.wire(),pets={n:b.wire() for n,b in (self.pets.bodies|self.couple.wire()).items()},chats=self.mobility.routine.snapshot(),**self.mobility.snapshot(),
            people=[{k:p[k] for k in ('name','x','z','a','walk','carry','gesture','shirt','running','car','fall','level','armed','mask','dress','cuffs')}|dict(gesture='evicted' if p['evict'] else p['gesture'] or ('phone' if p['phone'] is not None else ''),down=round(p['down'],2),look=self.guise(p['name'])) for p in self.online.values()],
            lots=self.data['lots'],seconds=self.data['seconds'])

    def personal(self,name):
        player,user=self.online[name],self.data['accounts'][name]
        return dict(draft=player['draft'] and player['draft']['note'],stay=self.hotel.snapshot(name),floor=self.floors.snapshot(name),phone=self.phone.snapshot(name),mail=self.phone.mail(name),life=self.life.snapshot(name),law=self.crime.snapshot(name),gig=self.medic.task(name) or self.cops.task(name) or self.heist.task(name) or self.justice.task(name) or self.events.task(name) or next((g for g in (m.task(name) for m in self.extras) if g),None) or self.gigs.snapshot(name) or self.service.snapshot(name) or self.rides.snapshot(name) or self.market.task(name),event=self.events.snapshot(name),
            mine={m.key:v for m in self.extras for v in [m.snapshot(name)] if v is not None},adm=self.admin.snapshot(name),team=self.admin.staff(name),jail=self.prison.snapshot(name),cine=self.cinema.snapshot(name),court=self.justice.snapshot(name),bank=self.heist.snapshot(name),beach=self.beach.snapshot(name),farm=self.farm.snapshot(name),village=self.village.snapshot(name),cam=player['cam'],**self.scenes.snapshot(name),**self.holdup.snapshot(name),
            prompt=self.prompt(name),fuel=self.motor.snapshot(name),level=player['level'],car=player['car'],order=user['order'],fee=user['fee'],years=int(user['small']['idade']) if user['small'] else 0,cash=user['cash'],energy=player['energy'],msg=player['msg'],seq=player['seq'])

    def enjoy(self,name,p,dt,moving):
        """Dancing is fun, more in company and at a concert or party. Sitting down rests."""
        if moving:p.update(gesture='',duration=0)
        elif p['gesture']=='dancar':
            near=sum(q['gesture']=='dancar' and q['level']==p['level'] and math.hypot(q['x']-p['x'],q['z']-p['z'])<8 for q in self.online.values())
            party=self.life.home(p) in self.town.parties or bool(self.events.now) and self.events.now['kind']=='show' and name in self.events.listening()
            self.life.add(self.data['accounts'][name],{4:dt*(.1+.1*min(3,near-1)+.3*party),5:dt*.1*min(3,near-1)})
        elif p['gesture']=='chao':p['energy']=min(100,p['energy']+dt*6)

    def snapshot(self,name):return self.shared()|self.personal(name)

pack=json.JSONEncoder(separators=(',',':'),ensure_ascii=False).encode
def texts(part):return {k:pack(v) for k,v in part.items()}

# Fields sent one row at a time, and how far (in metres) a row is worth every delivery.
# Beyond that people and parked cars arrive once per second, for the map; the others do not.
NEAR=dict(people=72.0,pets=52.0,walkers=56.0,fleet=84.0,lanes=96.0,lots=1e9,draws=160.0,cards=1e9,plots=1e9,shops=160.0)
FAR=('people','fleet')

def person(p,kind=0,age=0,box=False):
    """One row of people. The bits are read in unpack() of main.gd."""
    bits=(p['walk'] and 1)|(p['running'] and 2)|(p['carry'] and 4)|(p['shirt'] and 8)|(p['armed'] and 16)|(p['dress'] and 32)|(p['mask'] and 64)|(p['cuffs'] and 128)|(p['hurt']>0 and 256)|kind<<9|(p['ice']>0 and 2048)|(p['cop']=='policia' and 4096)|(p['cop']=='vigia' and 8192)|(p['duty'] and 16384)|(p['sacks']>0 and 32768)|age<<16|(box and 1<<20)
    gesture='evicted' if p['evict'] else 'sentado' if p['seat']>=0 else 'rendido' if p['hands'] else p['gesture'] or ('phone' if p['phone'] is not None else '')
    return [round(p['x'],2),round(p['z'],2),round(p['a'],2),int(bits),gesture,p['car'],round(p['down'],1),round(p['fall'],2),p['level']]+([round(p['y'],1)] if p['fly'] else [])

class Traffic:
    """Cars of the traffic. The page moves them by itself between corrections, so a car that
    keeps its speed costs almost nothing."""
    def __init__(self):self.last={}
    def rows(self,w):
        now=w.data['seconds']
        out={}
        for i,c in enumerate(w.mobility.traffic):
            l=self.last.get(i)
            if l:
                t=now-l[0]
                guess=l[1]+l[4]*t
                if 0<=t<3 and abs(guess-c.u)<.14 and abs(l[2]-c.off)<.03 and abs(l[3]-c.yaw)<.02 and not (c.speed<.05<l[4]):
                    out[str(i)]=l[5]
                    continue
            speed=round(c.speed,1)
            text=(c.box.x,c.box.z,pack([round(c.u,2),round(c.off,2),round(c.yaw,3),speed,round(now%1000,2)]))
            self.last[i]=(now,c.u,c.off,c.yaw,speed,text)
            out[str(i)]=text
        return out

def rows(w):
    """Every row with its place: field -> key -> (x, z, text)."""
    m=w.mobility
    return dict(
        people={n:(p['x'],p['z'],pack(person(p,w.data['accounts'][n]['kind'],int(w.data['accounts'][n]['small']['idade'])-5 if p['small'] and w.data['accounts'][n]['small'] else 0,w.data['accounts'][n]['order']>=0))) for n,p in w.online.items()},
        cards={n:(0,0,pack(w.guise(n))) for n in w.online},
        walkers={str(c.i):(c.x,c.z,pack(c.wire())) for c in m.crowd},
        fleet={str(i):(c.box.x,c.box.z,pack(c.wire())) for i,c in enumerate(m.fleet)},
        pets={n:(b.x,b.z,pack(b.wire())) for n,b in (w.pets.bodies|w.couple.wire()).items()},
        lanes=w.lanes.rows(w),
        lots={str(i):(0,0,pack(l|{'draw':1 if l['draw'] else 0})) for i,l in enumerate(w.data['lots'])},
        plots={str(i):(0,0,pack(w.plots.wire(i))) for i in range(len(PLOTS))},
        shops={str(i):(*PLOTS[i],w.plots.plan(i)) for i,l in enumerate(w.plots.all) if l['draw']},
        draws={str(i):(*LOTS[i],draw.wire(l['draw'])) for i,l in enumerate(w.data['lots']) if l['draw']})

def differences(new,old,x,z,all_):
    """Text of the rows the player does not have yet."""
    out=[]
    for field,have in new.items():
        got=old.setdefault(field,{})
        reach=NEAR[field]
        far=all_ and field in FAR
        first=not got
        some=[]
        for k,row in have.items():
            text=row[2]
            if got.get(k)==text:continue
            if not first and not far and (abs(row[0]-x)>reach or abs(row[1]-z)>reach):continue
            got[k]=text
            some.append('%s:%s'%(pack(k),text))
        if len(got)>len(have):
            for k in [k for k in got if k not in have]:
                del got[k]
                some.append(pack(k)+':null')
        if some:out.append('"%s":{%s}'%(field,','.join(some)))
    return out

world=World() if __name__=='__main__' and not os.environ.get('ECO_ONLINE') else None
peers={}
sent={}           # name: last text of each field the player received
doors=vault=None  # only on the public server
local=account.Desk()      # guards the panel's password on this computer
closing=False
ready=set()
leaving=set()     # goodbyes in progress
async def dismiss(name,why):
    """Ends a connection with a message for the player."""
    ws=peers.get(name)
    if not ws:return
    try:
        # 4001 tells the game not to connect again by itself.
        await ws.close(4001,why)
    except Exception:pass
    for _ in range(40):
        if peers.get(name) is not ws:return
        await asyncio.sleep(.05)

async def handle(ws):
    name=None
    write=None
    desk=getattr(doors,'desk',None) if doors else local
    mine=bool(doors) and not getattr(ws,'guest',True)     # the owner of a city in the browser (solo.py)
    try:
        hello=json.loads(await asyncio.wait_for(ws.recv(),10))
        if doors:
            await online.ready(sys.modules[__name__])
            nick,known=clean(hello['name']),False
            if desk:
                nick,write=await desk.enter(world,hello,doors.address(ws),clean,owns)
                if nick in world.data['accounts']:write(world.data['accounts'][nick])
            if nick in world.data['accounts']:
                user=world.data['accounts'][nick]
                if not isinstance(hello['key'],str):raise ValueError('Conexão recusada.')
                if not mine and not owns(user,hello['key']):
                    # Checked before the other session of this account is closed.
                    if not hello.get('code'):raise ValueError('Este apelido já está em uso neste mundo.')
                    if guard.seal(guard.tidy(hello['code']))!=user.get('code'):raise ValueError('Código da conta errado ou já usado.')
                known=True
                # The connection fell or the game was opened in another tab.
                await dismiss(nick,'Você entrou por outra aba.')
            doors.check(world,ws,nick,known)
        fresh=bool(write) and nick not in world.data['accounts']
        entered=world.login(nick if desk and doors else hello['name'],hello['key'],'' if desk and doors else str(hello.get('code',''))[:60],mine)
        name=entered
        if fresh:
            write(world.data['accounts'][name])
            world.save()
        if write and hello.get('auth') is not None:world.admin.arrive(name)
        if not doors:world.online[name]['mod']=True
        peers[name]=ws
        sent[name]={}
        await ws.send(json.dumps(dict(welcome=name)))
        ready.add(name)
        last_action=0
        pace=Pace()
        # Who plays in their own browser (solo.py) is never cut off.
        flood=online.Flood() if doors and getattr(ws,'guest',True) else None
        world.online[name]['active']=time.monotonic()
        async for raw in ws:
            if flood and not flood.ok():break
            m=json.loads(raw)
            p=world.online[name]
            if 'dx' not in m or m['dx'] or m['dz']:p['active']=time.monotonic()
            if 'dx' in m:
                x,z,a=map(float,(m['dx'],m['dz'],m['a']))
                if all(math.isfinite(n) and abs(n)<10000 for n in (x,z,a)):
                    p['up']=max(-1,min(1,int(m.get('up',0))))
                    if m.get('car',-1)==p['car']:
                        p.update(move=(max(-1,min(1,x)),max(-1,min(1,z)),bool(m['run'])),last=time.monotonic())
                        if p['car']<0 and p['busy']<=0 and not p['evict'] and not p['scene']:p['a']=a
                    ready.add(name)
            elif 'do' in m:
                if not pace.take():continue
                text=world.life.act(name,str(m['do'])[:32],m.get('at'))
                if text:p.update(msg=text,seq=p['seq']+1)
                ready.add(name)
            elif 'adm' in m:
                if not pace.take():continue
                if m['adm']=='senha':await world.admin.unlock(name,m.get('user',''),m.get('pass',''),doors.address(ws) if doors and desk else 'local',desk)
                else:world.admin.act(name,str(m['adm'])[:40],m.get('v',''))
                ready.add(name)
            elif 'planta' in m:
                if not pace.take():continue
                (world.plots if m.get('loja') else world.decor).draft(name,m['planta'],bool(m.get('salvar')))
                ready.add(name)
            elif 'foto' in m:
                if not pace.take():continue
                text=world.photos.shoot(name,m['foto'])
                if text:p.update(msg=text,seq=p['seq']+1)
                ready.add(name)
            elif 'phone' in m or 'say' in m:
                if not pace.take():continue
                text=world.phone.say(name,m.get('to'),m['say']) if 'say' in m else world.phone.act(name,str(m['phone'])[:32])
                if text:p.update(msg=text,seq=p['seq']+1)
                ready.add(name)
            elif 'style' in m:
                if not pace.take():continue
                text=style.wear(world,name,m['style'])
                if text:p.update(msg=text,seq=p['seq']+1)
                ready.add(name)
            elif m.get('op') in ('e','h','j','b','g','q','f','x','k','u','t','pulo','agachar') and time.monotonic()-last_action>.22:
                last_action=time.monotonic()
                p['msg']=(world.action(name,m['op']) or '').strip()
                p['seq']+=1
                ready.add(name)
    except (ValueError,LookupError,TypeError,TimeoutError,AttributeError,ArithmeticError,RecursionError) as e:
        # Whatever a player sends ends only their own connection. Only messages written for the player leave the server.
        own=not name and type(e) in (ValueError,online.Refused)
        try:await ws.send(json.dumps(dict(error=str(e) if own else 'Conexão recusada. Entre de novo.')))
        except Exception:pass
    finally:
        if name:
            ready.discard(name)
            peers.pop(name,None)
            sent.pop(name,None)
            world.logout(name)

beat=0
def deliver(broadcast):
    """Sends each player only what changed since their last delivery, and rows only when they are near."""
    global beat
    if not ready:return
    beat+=1
    common=texts(world.common())
    every=rows(world)
    slow=max(1,20//RATE)
    for n,name in enumerate(list(ready)):
        if name not in peers:continue     # left in the middle of a step
        p=world.online[name]
        old=sent[name]
        new=common
        # The menus and gauges of a full city may arrive every second time.
        if RATE<2 or (beat+n)%2 or p['seq']!=old.get('seq') or p['shift'] or len(old)<9:
            new=common|texts(world.personal(name))
        parts=['"%s":%s'%(k,v) for k,v in new.items() if old.get(k)!=v]
        old.update(new)
        old['seq']=p['seq']
        parts+=differences(every,old.setdefault('#',{}),*world.watching(name),(beat+n)%slow==0)
        message='{'+','.join(parts)+'}'
        if TITLE:message=message.replace('Porto Aurora',TITLE)
        broadcast([peers[name]],message)
    ready.clear()

async def loop():
    from websockets.asyncio.server import broadcast
    due=time.perf_counter()+.05
    turn=0
    while True:
        await asyncio.sleep(max(.001,due-time.perf_counter()))
        # An empty city rests while the other one has people, to leave them the processor.
        if world is None or (not world.online and neighbour and neighbour.world and neighbour.world.online):
            due=time.perf_counter()+.05
            continue
        # Fixed steps that follow the real clock. A busy computer catches up
        # instead of slowing the whole city; long pauses are not replayed.
        if time.perf_counter()-due>.5:due=time.perf_counter()
        while due<=time.perf_counter():
            try:world.advance(.05)
            except Exception:
                # On the public server one bad step must not close the city.
                if world.strict:raise
                online.report()
            due+=.05
            turn+=1
        while world.guard.leaving:
            job=asyncio.ensure_future(dismiss(*world.guard.leaving.pop()))
            leaving.add(job)
            job.add_done_callback(leaving.discard)
        # A background tab may stop processing frames. Send a fresh snapshot
        # only after the client polls again instead of filling the socket.
        if turn>=RATE:
            turn=0
            try:deliver(broadcast)
            except Exception:
                if world.strict:raise
                ready.clear()
                online.report()

class Static(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path=='/favicon.ico':
            self.send_response(204)
            self.end_headers()
            return
        super().do_GET()
    def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(WEB),**kwargs)
    def end_headers(self):
        self.send_header('Cache-Control','no-store')
        super().end_headers()

async def main(port=8764):
    world.admin.mode='local'
    world.strict=False
    http=ThreadingHTTPServer(('127.0.0.1',port),Static)
    async with serve(handle,'127.0.0.1',port+1,origins=[None,f'http://127.0.0.1:{port}',f'http://localhost:{port}'],max_size=2048):
        threading.Thread(target=http.serve_forever,daemon=True).start()
        print(f'Porto Aurora em http://127.0.0.1:{port}',flush=True)
        if '--open' in sys.argv:webbrowser.open('http://127.0.0.1:8764/')
        await loop()

if __name__=='__main__':
    try:asyncio.run(online.main(sys.modules[__name__]) if os.environ.get('ECO_ONLINE') else main())
    except KeyboardInterrupt:world.save()
    except OSError as exc:
        print('Confira se o servidor de Porto Aurora já está aberto.',exc)
        sys.exit(1)
