"""Crimes, wanted level, police and arrests.

heat is the wanted level kept in the account; its integer part is the number of stars.
A patrol car drives along the streets, stops near the suspect and officers follow on foot. They give
a warning and shoot at whoever keeps a gun in the hand. Without anybody watching, the heat cools down.
Crimes are actions in the world (scenes.py): what matters is who is looking. Hold-ups are in holdup.py
and what comes after the arrest in prison.py.
"""
import math,random
from collections import deque
from plan import STORES,KINDS,POLICE,LOTS,VAULT
from plan import ROADS_X,ROADS_Z,ROAD
STREETS_X,STREETS_Z=sorted(ROADS_X),sorted(ROADS_Z)
from mobility import Box
from holdup import GUN,AMMO,MASK,ROUNDS

STARS=5
EXIT=(STORES[POLICE][0],STORES[POLICE][1]+6.6)
STEAL=('market','fashion','books','garden')      # shops with goods at hand

def dist(a,b):return math.hypot(a[0]-b[0],a[1]-b[1])

GATE=(95,13,True)        # where the road to the Valley leaves the city (plan.ROAD)

def road(x,z):
    """Closest point on the street grid: (x, z, runs along x)."""
    if x>104:return min(x,ROAD[2]),float(ROAD[1]),True
    sx=min(STREETS_X,key=lambda s:abs(s-x))
    sz=min(STREETS_Z,key=lambda s:abs(s-z))
    if abs(sx-x)<abs(sz-z):return sx,max(STREETS_Z[0],min(STREETS_Z[-1],z)),False
    return max(STREETS_X[0],min(STREETS_X[-1],x)),sz,True

def drive_path(a,b):
    """Points along the streets between two places that are already on them."""
    # The Valley has one road: it is reached from the end of its street.
    east=a[0]>104 or a[0]>95.5 and abs(a[1]-ROAD[1])<ROAD[3]     # already past the last corner
    if east and b[0]>104:return [road(*b)[:2]]
    if b[0]>104:return drive_path(a,GATE[:2])+[road(*b)[:2]]
    if a[0]>104:return [GATE[:2]]+drive_path(GATE[:2],b)
    (ax,az,ah),(bx,bz,bh)=road(*a),road(*b)
    if ah==bh and (abs(az-bz)<.1 if ah else abs(ax-bx)<.1):return [(bx,bz)]
    def corners(x,z,along):
        line=STREETS_X if along else STREETS_Z
        v=x if along else z
        low=max([s for s in line if s<=v+.01],default=line[0])
        high=min([s for s in line if s>=v-.01],default=line[-1])
        return {(s,z) if along else (x,s) for s in (low,high)}
    best=None
    for p in corners(ax,az,ah):
        for q in corners(bx,bz,bh):
            # Any order of the two legs has the same length on a grid.
            way=[p,(q[0],p[1]),q]
            cost=dist((ax,az),p)+abs(p[0]-q[0])+abs(p[1]-q[1])+dist(q,(bx,bz))
            if best is None or cost<best[0]:best=(cost,way)
    out=[]
    for p in best[1]+[(bx,bz)]:
        if not out or dist(out[-1],p)>.1:out.append(p)
    return out

class Patrol:
    """Police car. It follows the middle of the street, between the lanes."""
    wreck=fire=0
    damage=0
    def __init__(self,x,z,name):
        self.name=name
        self.a=0.0
        self.speed=0.0
        self.path=[]
        self.box=Box(x,z,0)
        self.push=[0.0,0.0]
        self.plan=0.0
        self.wait=0.0
        self.visit=None       # place of a report, instead of a suspect
        self.stay=0.0
        self.stage='go'       # go, stop (officers are out), leave
    # The road simulation treats it like any other car.
    def velocity(self):return -self.speed*math.sin(self.a),-self.speed*math.cos(self.a)
    def hurt(self,*_):self.speed*=.3
    def dent(self,*_):pass

    def move(self,sim,dt):
        while self.path and dist(self.path[0],(self.box.x,self.box.z))<.6:self.path.pop(0)
        if not self.path:
            self.speed=max(0,self.speed-14*dt)
            return
        tx,tz=self.path[0]
        d=dist((tx,tz),(self.box.x,self.box.z))
        want=math.atan2(self.box.x-tx,self.box.z-tz)
        turn=(want-self.a+math.pi)%(2*math.pi)-math.pi
        left=d+sum(dist(p,q) for p,q in zip(self.path,self.path[1:]))
        top=min(17,2+left*1.1,5+d*.9 if len(self.path)>1 else 17,17 if abs(turn)<.5 else 5)
        self.speed+=max(-14*dt,min(6*dt,top-self.speed))
        self.a+=max(-3.2*dt,min(3.2*dt,turn))
        step=min(d,self.speed*dt)
        b=Box(self.box.x+(tx-self.box.x)/d*step,self.box.z+(tz-self.box.z)/d*step,self.a)
        if sim.touching(b,self) and self.wait<1.6:
            # Waits a moment for crossing cars, then the siren opens the way.
            self.wait+=dt
            self.speed*=.8
            return
        self.wait=max(0,self.wait-dt*.5)
        self.box=b

    def wire(self):return [round(self.box.x,2),round(self.box.z,2),round(self.a,3),round(self.speed,1),self.stage!='leave']

class Officer:
    count=0
    def __init__(self,x,z,car,name):
        Officer.count+=1
        self.serial=Officer.count
        self.x,self.z,self.a=x,z,0.0
        self.car=car
        self.name=name
        self.down=0.0
        self.moving=False
        self.lost=0.0
        self.warn=0.0         # seconds since the order to drop the gun
        self.say=''

    def walk(self,x,z,speed,dt):
        d=dist((x,z),(self.x,self.z))
        if d<.03:
            self.moving=False
            return
        k=min(1,speed*dt/d)
        self.a=math.atan2(self.x-x,self.z-z)
        self.x+=(x-self.x)*k
        self.z+=(z-self.z)*k
        self.moving=True

    def wire(self):return [round(self.x,2),round(self.z,2),round(self.a,2),self.moving,self.down>0,self.serial,self.warn>0,self.say]

class Crime:
    def __init__(self,world):
        self.w=world
        self.random=random.Random()
        self.robbed={}       # place: city seconds when it can be robbed again
        self.free={}         # walkable cells outside the lots
        self.fields={}
        self.age=0.0
        world.mobility.on_strike=self.ran_over

    def setup(self,u):
        for k,v in (('heat',0.0),('loot',0),('ficha',0),('jail',0.0)):u.setdefault(k,v)
        # Whoever was in the old cell of the station goes to the prison.
        u['jail']=min(u['jail'],400)

    def user(self,name):return self.w.data['accounts'][name]
    def stars(self,name):return min(STARS,int(self.user(name)['heat']))
    def tell(self,name,text):
        p=self.w.online.get(name)
        if p:p.update(msg=text,seq=p['seq']+1)

    def raise_heat(self,name,amount):
        u=self.user(name)
        if u['jail']>0 or u['small'] or not self.w.data['rules']['police']:return
        before=int(u['heat'])
        u['heat']=min(STARS+.99,max(u['heat']+amount,1.0 if amount>=1 else 0))
        self.w.online[name]['trace']=self.w.online[name]['x'],self.w.online[name]['z']
        # The search only cools down after the police had time to arrive.
        if int(u['heat'])>before:self.w.online[name].update(calm=0,alert=14)

    def ran_over(self,name):
        p=self.w.online.get(name)
        if not p or p.get('hit',0)>self.age:return
        p['hit']=self.age+3
        # One accident is a warning. A second one brings the police.
        old=self.stars(name)
        self.raise_heat(name,.6)
        self.tell(name,'Atropelamento! A polícia foi chamada.' if self.stars(name)>old else 'Você atropelou alguém. Dirija com cuidado!')

    # ------------------------------------------------------------- the menu
    def rows(self,name,what,i):
        u=self.user(name)
        if what=='shop':
            kind=KINDS[i]
            if kind=='police':
                rows=self.w.cases.rows(name)+self.w.justice.desk(name)
                if u['heat']>=1:rows.append(['entregar','Entregar-se à polícia','Pena menor'])
                for n in self.prisoners(name)[:2]:rows.append(['soltar_'+n,'Pagar a fiança de '+n,f'{self.w.prison.bail(self.user(n))} EC'])
                if u['ficha']:rows.append(['limpar',f"Advogado: limpar a ficha ({u['ficha']})",'200 EC'])
                return rows
            rows=[]
            if kind in STEAL:rows.append(['furto','Esconder um produto na roupa','Crime'])
            if kind=='garage':rows.append(['municao',f"{ROUNDS} balas, por baixo do pano",f'{AMMO} EC'] if u['gun'] else ['arma','Comprar uma arma, sem perguntas',f'{GUN} EC'])
            if kind=='garage':rows+=self.w.heist.market(name)+self.w.market.desk(name)
            if kind=='fashion' and not u['mask']:rows.append(['mascara','Máscara para o rosto',f'{MASK} EC'])
            if u['gun']:rows.append(['sacar','Sacar a arma','Crime'])
            return rows
        if what=='npc':return [['carteira','Bater a carteira por trás','Crime']]
        if what=='porta':return [['campainha','Tocar a campainha',''],['arrombar','Forçar a fechadura','Crime']]
        return [['vasculhar','Revirar as gavetas','Crime']] if what=='home' else []

    def prisoners(self,name):return [n for n in self.w.online if n!=name and self.user(n)['jail']>0]

    def act(self,name,what,where,i):
        """Runs one of the rows above. Returns None when the id is not from here."""
        p,u=self.w.online[name],self.user(name)
        life=self.w.life
        now=self.w.data['seconds']
        go=self.w.scenes.work
        if where=='shop':
            case=self.w.cases.act(name,what,i)
            if case is not None:return case
        if what not in [r[0] for r in self.rows(name,where,i)]:return None
        if what=='pericia':return self.w.justice.investigate(name)
        if what=='entregar':
            self.arrest(name,.5)
            return p['msg']
        if what=='limpar':
            if not life.pay(u,200):return 'Saldo insuficiente.'
            u['ficha']-=1
            return 'Ficha limpa!' if not u['ficha'] else f"Ainda há {u['ficha']} registro(s)."
        if what.startswith('soltar_'):
            n=what[7:]
            if not life.pay(u,self.w.prison.bail(self.user(n))):return 'Saldo insuficiente para a fiança.'
            self.w.prison.free_now(n,f'{name} pagou a sua fiança. Você está livre!')
            return f'{n} está livre.'
        if what in ('arma','municao','mascara'):
            if not life.pay(u,{'arma':GUN,'municao':AMMO,'mascara':MASK}[what]):return 'Saldo insuficiente.'
            if what=='mascara':
                u['mask']=True
                return 'Máscara comprada. Ela esconde o rosto das câmeras.'
            u['ammo']+=ROUNDS
            if what=='municao':return f"Você tem {u['ammo']} balas."
            u['gun']=True
            return 'Você nunca esteve aqui. Use a arma com X.'
        if what in ('carro','guincho','vender_carro'):return self.w.market.deal(name,what,i)
        if what in ('furadeira','parceiro'):return self.w.heist.shop(name,what)
        if what=='sacar':return self.w.holdup.draw(name)
        if what=='campainha':
            self.tell(self.w.estate.resident(i),f'{name} tocou a campainha.')
            return 'Você tocou a campainha.'
        if p['carry']:return 'Devolva os materiais primeiro.'
        low=p['gesture']=='agachar'      # whoever comes crouched makes less noise
        key=(what,i,p['level'])
        if self.robbed.get(key,-1)>now:return {'npc':'Essa pessoa já está de olho em você.','porta':''}.get(where,'Não sobrou nada de valor aqui por enquanto.')
        def gain(cash):
            u['cash']+=cash
            u['loot']+=cash
        def case(kind,place,victim=''):self.w.cases.add(kind,place,i,p['x'],p['z'],victim,name,not p['mask'])
        if what=='furto':
            if not self.w.holdup.back(i):return 'O atendente está olhando. Espere ele virar de costas.'
            seen=[0.0]
            def watch(n,dt):
                if not self.w.holdup.back(i):seen[0]+=dt
                if seen[0]<(.95 if low else .5):return ''
                self.raise_heat(n,1)
                self.blame(u,('shop',i),20)
                case('furto','loja')
                return 'O atendente virou e viu você! Chamaram a polícia.'
            def done(n):
                self.robbed[key]=now+600
                cash=self.random.randint(22,48)
                gain(cash)
                if self.w.mobility.routine.buyers(i):case('furto','loja')
                return f'Ninguém percebeu. O produto valia {cash} EC.'
            return go(name,what,'Escondendo o produto',2.6,done,watch)
        if what=='carteira':
            w=self.w.mobility.crowd[i]
            if not self.behind(p,w):return 'Ela está te vendo. Chegue por trás.'
            w.hold=3.0
            def watch(n,dt):
                w.hold=max(w.hold,.5)
                if self.behind(p,w):return ''
                return self.noticed(n,w,case)
            def done(n):
                self.robbed[key]=now+1500
                if self.random.random()<(.05 if low else .15):return self.noticed(n,w,case)
                cash=self.random.randint(24,80)
                gain(cash)
                w.hold=0
                return f'Você pegou {cash} EC sem ser notado.'
            return go(name,what,'Mão na bolsa',1.8,done,watch)
        lot=self.w.data['lots'][i]
        if what=='arrombar':
            def watch(n,dt):
                if self.watched(n,7 if low else 12) and self.random.random()<dt*.09:
                    self.raise_heat(n,1)
                    return 'Alguém na rua viu você e chamou a polícia!'
                return ''
            def done(n):
                lot['locked']=False
                lot['open'][0]|=1
                self.tell(self.w.estate.resident(i),'Arrombaram a porta da sua casa!')
                case('arrombamento','casa',lot['owner'])
                bark=self.w.pets.alarm(i,p['x'],p['z'])
                if bark:
                    self.raise_heat(n,1)
                    return bark
                if self.w.weather.out or self.random.random()>.3:return 'A fechadura cedeu sem barulho.'
                self.w.mobility.emit('alarm',p['x'],p['z'],1)
                self.raise_heat(n,1)
                return 'A porta abriu, mas o alarme tocou!'
            return go(name,what,'Forçando a fechadura',7,done,watch)
        def done(n):
            self.robbed[key]=now+900
            cash=self.random.randint(40,130)
            gain(cash)
            case('arrombamento','casa',lot['owner'])
            if self.random.random()<.4:
                self.raise_heat(n,1)
                return f'Você achou {cash} EC em objetos. Um vizinho chamou a polícia!'
            return f'Você achou {cash} EC em objetos.'
        return go(name,what,'Revirando as gavetas',6,done)

    def behind(self,p,w):
        dx,dz=p['x']-w.x,p['z']-w.z
        d=dist((0,0),(dx,dz))
        return .2<d<2.0 and (-math.sin(w.a)*dx-math.cos(w.a)*dz)/d<-.2

    def noticed(self,name,w,case):
        u=self.user(name)
        self.raise_heat(name,1)
        u['friends'][str(w.i)]=max(0,u['friends'].get(str(w.i),0)-30)
        w.hold=0
        w.scare(self.w.mobility)
        case('carteira','rua')
        return 'Pega ladrão! A polícia foi chamada.'

    def watched(self,name,reach):
        """Somebody in the street close enough to see."""
        p=self.w.online[name]
        here=(p['x'],p['z'])
        return any(w.state==0 and not w.room and dist((w.x,w.z),here)<reach for w in self.w.mobility.crowd) or \
            any(n!=name and not q['level'] and dist((q['x'],q['z']),here)<reach for n,q in self.w.online.items())

    def blame(self,u,room,amount):
        """Residents who watch a crime like the player less."""
        for w in self.w.mobility.crowd[:27]:
            if w.room==room:u['friends'][str(w.i)]=max(0,u['friends'].get(str(w.i),0)-amount)

    # ----------------------------------------------------------- the arrest
    def arrest(self,name,ease=1.0):
        """Handcuffs here, a photograph at the prison and then a cell (prison.py)."""
        p,u=self.w.online[name],self.user(name)
        if u['jail']>0:return
        stars=max(1,self.stars(name))
        self.w.mobility.park(self.w,name,True)
        back=round(min(u['cash'],u['loot']))
        u['cash']-=back
        fine=min(u['cash'],round(35*stars*ease))
        u['cash']-=fine
        x,z=self.w.prison.world(*self.w.prison.cell(6))
        lost=u['gun']
        ran=u['fuga']
        u.update(heat=0.0,loot=0,jail=float(round((45+30*stars+40*u['fuga'])*ease)),ficha=u['ficha']+1,x=x,z=z,carry=False,gun=False,ammo=0,kind=0,fuga=False,kit=[],tunnel=0)
        self.w.justice.write(name,back,lost,ease<1,ran)
        self.w.town.report('Polícia prendeu '+name)
        if p['level']:p['level']=0
        self.w.heist.caught(name)
        p.update(carry=False,down=0,hurt=0.0,cop='',shift=None,busy=0,back=None,talk=-1,gig=None,held=0,armed=False,mask=False,hands=False,cuffs=True,seat=-1,cam=-1,tab='',
            msg=f"Você está preso • multa {fine} EC"+(f', {back} EC devolvidos' if back else '')+(' e a arma foi apreendida' if lost else ''),seq=p['seq']+1)
        self.w.scenes.play(name,'algema',self.photo)
        self.w.save()

    def photo(self,name):
        x,z=self.w.prison.reception()
        self.w.online[name].update(x=x,z=z,a=0.0,dress=True,cuffs=False,shirt=True)
        self.w.scenes.play(name,'foto',self.w.prison.admit)
        return ''

    def visit(self,x,z):
        """Somebody of the police goes to the place of a report: players on duty come first."""
        if not self.w.cops.report(x,z):self.patrol_to(x,z)

    def patrol_to(self,x,z):
        if len(self.w.mobility.patrols)>=4:return
        self.dispatch('',dict(x=x,z=z))
        for c in self.w.mobility.patrols[-1:]:
            if not c.name:c.visit=(x,z)

    # ----------------------------------------------------------- navigation
    def walkable(self,cx,cz):
        """Cells of one metre. Officers open doors, so only walls and furniture stop them."""
        for (x,z),l in zip(LOTS,self.w.data['lots']):
            if abs(cx-x)<5 and -7<cz-z<3:return not self.w.house(l,0,cx-x,cz-z,False)
        key=(cx,cz)
        if key not in self.free:self.free[key]=not self.w.blocked(cx,cz)
        return self.free[key]

    def field(self,x,z,reach):
        """Steps to the suspect for every cell in reach, from the suspect outwards."""
        sx,sz=round(x),round(z)
        start=min(((sx+a,sz+b) for a in (0,-1,1) for b in (0,-1,1) if self.walkable(sx+a,sz+b)),
                  key=lambda c:dist(c,(x,z)),default=(sx,sz))
        seen={start:0}
        queue=deque([start])
        while queue:
            c=queue.popleft()
            n=seen[c]+1
            if n>reach:break
            for a,b in ((1,0),(-1,0),(0,1),(0,-1)):
                q=(c[0]+a,c[1]+b)
                if q not in seen and self.walkable(*q):
                    seen[q]=n
                    queue.append(q)
        return seen

    def chase(self,o,x,z,field,dt):
        if dist((x,z),(o.x,o.z))<1.5:
            o.walk(x,z,4.4,dt)
            return
        c=(round(o.x),round(o.z))
        near=[(c[0]+a,c[1]+b) for a in (-1,0,1) for b in (-1,0,1)]
        near=[q for q in near if q in field]
        if not near:
            o.moving=False
            o.lost+=dt
            return
        here=field.get(c,999)
        def cost(q):
            side=q[0]!=c[0] and q[1]!=c[1]
            # Diagonals only when both corners are free.
            if side and not ((q[0],c[1]) in field and (c[0],q[1]) in field):return 999
            return field[q]+dist(q,(o.x,o.z))*.3
        q=min(near,key=cost)
        if field[q]<here or here==999:o.walk(*q,4.6,dt)
        else:o.walk(x,z,4.6,dt)

    # ----------------------------------------------------------------- time
    def sees(self,o,p):
        """Walls hide the suspect. A house with the front door closed hides them completely."""
        d=dist((o.x,o.z),(p['x'],p['z']))
        if p['level'] or d>16 or self.aloft(p) or self.w.heist.siege(p):return False
        i=self.w.life.home(p)
        if i>=0 and not self.w.data['lots'][i]['open'][0]&1:return False
        return d<7 or not self.w.sheltered(p)

    def aloft(self,p):
        """In a helicopter off the ground."""
        return p['car']>=0 and self.w.mobility.fleet[p['car']].y>2.5

    def suspect(self,name):
        p=self.w.online.get(name)
        return p if p and self.stars(name)>0 and self.user(name)['jail']<=0 else None

    def advance(self,dt):
        self.age+=dt
        sim=self.w.mobility
        for name,p in list(self.w.online.items()):
            u=self.user(name)
            if u['jail']>0:
                if p['scene'] or self.w.justice.holds(name):continue
                u['jail']-=dt
                if u['jail']<=0:self.w.prison.free_now(name,'Pena cumprida. Comece de novo!')
                continue
            if u['heat']<1:
                u['heat']=max(0,u['heat']-dt*.01)
                if u['loot'] and u['heat']==0:u['loot']=max(0,u['loot']-dt*1.5)
                continue
            seen=any(o.name==name and o.down<=0 and self.sees(o,p) for o in sim.officers)
            seen=seen or any(c.name==name and c.stage=='go' and dist((c.box.x,c.box.z),(p['x'],p['z']))<26 and not self.w.sheltered(p) for c in sim.patrols)
            seen=seen or self.w.cops.sees(name)
            p['alert']=max(0,p.get('alert',0)-dt)
            p['calm']=0 if seen or p['alert'] else p.get('calm',0)+dt
            if seen or p['alert'] and not self.w.sheltered(p):p['trace']=p['x'],p['z']
            # Hiding works after a few seconds out of sight.
            # Everybody recognizes the uniform of the prison.
            if p['calm']>5 and not p['dress']:
                before=int(u['heat'])
                u['heat']-=dt/14
                if u['heat']<1:
                    u['heat']=0.0
                    self.tell(name,'Você despistou a polícia.')
                elif int(u['heat'])<before:self.tell(name,'A busca diminuiu.')
            if not any(c.name==name and c.stage!='leave' for c in sim.patrols) and len(sim.patrols)<4 and not self.w.cops.covers(name):self.dispatch(name,p)
        self.fields={}
        for c in list(sim.patrols):self.patrol(c,dt)
        for o in list(sim.officers):self.officer(o,dt)

    def dispatch(self,name,p):
        corners=[(x,z) for x in STREETS_X for z in STREETS_Z]
        far=[c for c in corners if dist(c,(p['x'],p['z']))>48] or corners
        far.sort(key=lambda c:dist(c,(p['x'],p['z'])))
        for x,z in far[:5]:
            if not self.w.mobility.touching(Box(x,z,0)):
                self.w.mobility.patrols.append(Patrol(x,z,name))
                return

    def patrol(self,c,dt):
        sim=self.w.mobility
        p=self.suspect(c.name)
        here=(c.box.x,c.box.z)
        if c.visit and c.stay<14:
            # A report: drives there, looks around and leaves.
            c.plan-=dt
            if c.plan<=0:
                c.plan=1.5
                c.path=drive_path(here,c.visit)
            c.move(sim,dt)
            if dist(here,c.visit)<16 or dist(here,c.path[-1] if c.path else here)<3:
                c.path=[]
                c.stay+=dt
                c.stage='stop'
            return
        crew=[o for o in sim.officers if o.car is c]
        c.plan-=dt
        if not p:
            if c.stage!='leave':
                c.stage='leave'
                c.plan=0
                c.gone=0
            if crew:
                c.speed=0
                return
            c.gone+=dt
            if c.plan<=0:
                c.plan=30
                c.path=drive_path(here,max(((x,z) for x in STREETS_X for z in STREETS_Z),key=lambda q:dist(q,here)))
            c.move(sim,dt)
            if c.gone>25 or not any(dist(here,(q['x'],q['z']))<70 for q in self.w.online.values()):sim.patrols.remove(c)
            return
        there=p['trace']
        if c.stage=='stop':
            c.speed=0
            if not crew:c.stage,c.plan='go',0
            return
        c.stage='go'
        if c.plan<=0:
            c.plan=.7
            c.path=drive_path(here,there)
        c.move(sim,dt)
        end=c.path[-1] if c.path else here
        slow=p['car']<0 or abs(sim.fleet[p['car']].speed)<1.5
        if slow and c.speed<4 and (dist(here,end)<4 or dist(here,there)<9):
            c.stage='stop'
            c.speed=0
            side=(math.cos(c.a),-math.sin(c.a))
            n=min(3,1+self.stars(c.name)//2)-len([o for o in sim.officers if o.name==c.name])
            for k in range(max(1,n)):
                s=(1,-1,1)[k%3]
                back=(0,0,1.6)[k%3]
                sim.officers.append(Officer(here[0]+side[0]*1.5*s+math.sin(c.a)*back,here[1]+side[1]*1.5*s+math.cos(c.a)*back,c,c.name))

    def officer(self,o,dt):
        sim=self.w.mobility
        if o.down>0:
            o.down-=dt
            o.moving=False
            return
        p=self.suspect(o.name)
        d=dist((o.x,o.z),(p['x'],p['z'])) if p else 0
        back=(o.car.box.x,o.car.box.z)
        # Gives up on fast cars and on people who got far away.
        o.say=''
        if p and p['armed'] and d<15 and self.sees(o,p) and p['down']<=0:
            # An order first. Whoever keeps the gun gets shot at.
            o.moving=False
            o.a=math.atan2(o.x-p['x'],o.z-p['z'])
            if o.warn==0:self.tell(o.name,'Polícia! Largue a arma! • U levanta as mãos')
            o.warn+=dt
            o.say='Largue a arma!' if o.warn<2.8 else ''
            if o.warn>2.8:
                o.warn=1.4
                sim.emit('shot',o.x,o.z,.9)
                if self.random.random()<max(.2,.75-.04*d):self.w.holdup.wound(o.name,24)
            return
        o.warn=0
        if p and d<44 and p['level'] in (0,VAULT) and (p['car']<0 or abs(sim.fleet[p['car']].speed)<6 or d<12) and o.lost<4:
            # Without a view they search the last known place.
            x,z=p['trace']
            if o.name not in self.fields:self.fields[o.name]=self.fresh(o.name,x,z)
            if dist((x,z),(o.x,o.z))>.9:self.chase(o,x,z,self.fields[o.name],dt)
            else:o.moving=False
            reach=2.7 if p['car']>=0 else 1.15
            if p['car']>=0:reach+=self.w.mobility.fleet[p['car']].box.w-.95
            if d<reach and self.sees(o,p) and (p['car']<0 or abs(sim.fleet[p['car']].speed)<1.2):
                p['held']=p.get('held',0)+dt
                o.say='Você está preso!'
                if p['held']>.8:
                    # Giving up shortens the sentence.
                    self.arrest(o.name,.6 if p['hands'] else 1.0)
                    return
            elif d>3:p['held']=0
            return
        o.lost+=dt
        if 'back' not in o.__dict__ or o.car not in sim.patrols:o.back=self.field(*back,70)
        if dist((o.x,o.z),back)<2.6 or o.lost>16 or o.car not in sim.patrols:
            sim.officers.remove(o)
            return
        self.chase(o,*back,o.back,dt)

    def fresh(self,name,x,z):
        """The field is reused while the suspect stays in the same cell."""
        p=self.w.online[name]
        old=p.get('field')
        cell=(round(x),round(z))
        if not old or old[0]!=cell or self.age-old[2]>1.5:
            old=p['field']=(cell,self.field(x,z,62),self.age)
        return old[1]

    def snapshot(self,name):
        u=self.user(name)
        p=self.w.online[name]
        return dict(stars=self.stars(name),calm=p.get('calm',0)>5 and u['heat']>=1,ficha=u['ficha'],jail=math.ceil(u['jail']))
