"""Authoritative road simulation. Metres, seconds, forward along local -Z."""
from bisect import bisect_left,bisect_right
from operator import itemgetter
from math import sin, cos, pi, tan, hypot, sqrt, ceil, atan2
from plan import LIGHTHOUSE,STREETS_X, STREETS_Z, LANES_X, LANES_Z, NORTH, ROADS_Z, ROADS_X, BLOCKS, STORES, LIGHTS, TREES, CENTRES, BENCHES, OBJECTS, LOTS, RIDES, QUAY, PAD, PARK, BAY, COAST, RISE,BEACH,KIOSKS, TUNEL,VALE,RUNWAY,HANGAR,PAREDE,farm_houses,morro_height
import vale

def clamp(x,low,high):
    return min(high,max(low,x))

def toward(x,to,step):
    return x+clamp(to-x,-step,step)

class Box:
    __slots__=('x','z','c','s','w','l','rx','rz')
    def __init__(self,x,z,a=0,w=.948,l=2.24):
        self.x=x
        self.z=z
        self.c=cos(a)
        self.s=sin(a)
        self.w=w
        self.l=l
        self.rx=abs(self.c)*w+abs(self.s)*l
        self.rz=abs(self.s)*w+abs(self.c)*l

    def touches(self,x,z,r=.29):
        dx,dz=x-self.x,z-self.z
        if abs(dx)>self.rx+r or abs(dz)>self.rz+r:return False
        u=max(0,abs(dx*self.c-dz*self.s)-self.w)
        v=max(0,abs(dx*self.s+dz*self.c)-self.l)
        return u*u+v*v<=r*r

    def overlaps(self,b):
        dx=b.x-self.x
        if abs(dx)>=self.rx+b.rx:return False
        dz=b.z-self.z
        if abs(dz)>=self.rz+b.rz:return False
        c=abs(self.c*b.c+self.s*b.s)
        s=abs(self.c*b.s-self.s*b.c)
        return (abs(dx*self.c-dz*self.s)<self.w+c*b.w+s*b.l and
                abs(dx*self.s+dz*self.c)<self.l+s*b.w+c*b.l and
                abs(dx*b.c-dz*b.s)<b.w+c*self.w+s*self.l and
                abs(dx*b.s+dz*b.c)<b.l+s*self.w+c*self.l)

STATIC=[Box(x,z+.25,0,6.42,5.33) for x,z,*_ in STORES]
STATIC.extend(Box(x,z,0,1.19,.38) for x,z in BENCHES)
STATIC.extend(Box(x-2,z+2.94,0,.65,.09) for x,z in LOTS)
POLES=[(x,z,.19) for x,z in LIGHTS]+[(x,z,.32) for x,z in TREES]
# Only what stands by the kerb or in the squares: cars do not fit in the alleys.
POLES.extend((o[1],o[2],o[4]) for o in OBJECTS if o[0] in ('hidrante','jardineira','caixa_fibra','mesa','carrinho'))
POLES.extend((x,z-14,2.68) for x,z in BLOCKS)
POLES.extend((x+4.6*d,z+4.6*d,.19) for x in ROADS_X for z in ROADS_Z for d in (-1,1))
for x,z in BLOCKS:
    for d in (-1,1):
        STATIC.append(Box(x+d*17.62,z-14,0,4.4,.8))
for i in range(85):
    if i>43:POLES.append((-152 if i%2 else 102,-90+(i-44)*4,.24))
    else:POLES.append((-93+i%22*9,70 if i%2==0 else -144,.24))
POLES.extend((x,z,.24) for x in (-152,102) for z in range(-142,-92,8))
POLES.extend((x,z,.24) for x in range(-147,-97,9) for z in (70,-144))
POLES[:]=[(x,z,r) for x,z,r in POLES if not (x>100 and abs(z-13)<6)]     # the road to the Valley

BUILT=[]          # commercial plots with something on them (plots.py)
def solid(b,lots):
    if b.x+b.rx>104:return vale.car(b) or built(b)
    if b.x-b.rx < -154 or b.z-b.rz < -146 or b.z+b.rz>72:return True
    if any(b.overlaps(v) for v in STATIC):return True
    if any(b.touches(x,z,r) for x,z,r in POLES):return True
    for (x,z),l in zip(LOTS,lots):
        if l['step'] and b.overlaps(Box(x,z-2.1,0,4.46,4.56)):return True
    return built(b)
def built(b):
    return any(abs(b.x-x)<12 and abs(b.z-z)<14 and b.overlaps(Box(x,z-2.1,0,4.46,4.56)) for x,z in BUILT)

def walking_paths():
    paths=[]
    # 40 residents of the first quarters and 14 passers-by of the north and the west.
    for i in range(54):
        cx,cz=CENTRES[i%9] if i<40 else NORTH[i%7]
        x,z=cx-23.6,cz-29.3
        points=[(x,z),(x+47.2,z),(x+47.2,z+38.6),(x,z+38.6)]
        if i<9:
            points=[(cx+dx,cz-14+dz) for dx,dz in ((-19,4),(19,4),(22,3),(22,-4),(-22,-4),(-22,3))]
        elif 27<=i<40:
            x,z=STREETS_X[i%4]+5.66,STREETS_Z[(i//4)%4]
            points=[(x,z-7.45),(x,z+7.45)]
        elif i<18:points=points[3:]+[points[2]]
        if i%2==0:points.reverse()
        edges=[(a,b,hypot(b[0]-a[0],b[1]-a[1])) for a,b in zip(points,points[1:]+points[:1])]
        paths.append((edges,sum(e[2] for e in edges)))
    return paths

PATHS=walking_paths()

def pedestrian(i,t):
    edges,length=PATHS[i]
    d=(t*(1.1+.09*(i%5))+(20.6 if i==9 else 23 if i==0 else i*16.87))%length
    if 27<=i<40:d=length*.5*((t//24)%2+clamp((t%24-10.5)/10.9,0,1))
    for (x,z),(xx,zz),size in edges:
        if d<=size:return x+(xx-x)*d/size,z+(zz-z)*d/size
        d-=size
    return edges[0][0]

HALF_W,HALF_L=.948,2.24
FAR=60.0         # beyond this the traffic moves in longer steps; the page fills in between
REACH=5.0        # no vehicle reaches farther than this from its centre
# half width, half length, wheelbase, acceleration, top speed, reverse, steering, brakes, seats, name
CAR=(HALF_W,HALF_L,2.65,4.85,22,-6,.575,12.2,4,'carro')
SPECS=[CAR,(.42,1.05,1.45,7.4,27,-2,.62,13.0,2,'moto'),(1.25,4.7,5.6,2.9,16,-4,.7,8.5,9,'ônibus'),
    (1.15,3.0,3.6,3.7,17,-3.5,.55,2.6,4,'barco'),(1.3,4.4,0,6.5,26,-7,0,6.5,4,'helicóptero'),
    (1.04,2.8,3.5,5.4,25,-5,.56,11.4,4,'ambulância'),CAR[:4]+(29,)+CAR[5:9]+('viatura',),(.3,.9,1.1,3.4,8.6,-1.4,.7,9.0,1,'bicicleta'),
    (1.15,3.6,4.3,3.3,18,-4,.62,9.0,2,'caminhão'),(1.2,3.0,3.6,5.0,32,0,.6,6.0,2,'avião')]
MOTO,BUS,BOAT,HELI,AMBULANCE,SQUAD,BIKE,TRUCK,PLANE=1,2,3,4,5,6,7,8,9
SINK,ROTATE,CRUISE,CEILING=14.0,18.0,22.0,55.0   # the plane: falls under, leaves the ground at, holds by itself
SKY=60.0         # highest a helicopter goes
HIGH=2.5         # above this nothing on the street touches it
DECKS=[Box(QUAY[0],(QUAY[1]+QUAY[2])/2,0,QUAY[3],(QUAY[2]-QUAY[1])/2),Box(PAD[0],PAD[1],0,PAD[2],PAD[2]),Box((PARK[0]+PARK[2])/2,(PARK[1]+PARK[3])/2,0,(PARK[2]-PARK[0])/2,(PARK[3]-PARK[1])/2)]
SHORE=Box((COAST[0]+COAST[2])/2,(COAST[1]+COAST[3])/2,0,(COAST[2]-COAST[0])/2,(COAST[3]-COAST[1])/2)
ROOFS=[(Box(x,z+.25,0,6.42,5.33),5.6+(floors-1)*3.16) for x,z,_,floors in STORES]+[(Box(x,z,0,2.75,2.25),3.95) for x,z in KIOSKS]
# Boats keep out of the bathing area.
SWIM=Box((BEACH[0]+BEACH[2])/2,(BEACH[1]+BEACH[3])/2+.5,0,(BEACH[2]-BEACH[0])/2+1,(BEACH[3]-BEACH[1])/2+.5)

def ashore(b):
    """A boat hits the coast, the quay or the foot of the mountains."""
    return hypot(b.x-BAY[0],b.z-BAY[1])+b.l>BAY[2] or b.overlaps(SHORE) or b.overlaps(SWIM) or any(b.overlaps(d) for d in DECKS) or b.touches(*LIGHTHOUSE[:3])

def below(b,lots):
    """Height of whatever is under a helicopter. The sea counts as one metre: nobody lands on it."""
    if hypot(b.x-BAY[0],b.z-BAY[1])+b.l>BAY[2]:return 99.0
    top=0.0
    if not b.overlaps(SHORE) and not any(abs(b.x-d.x)<d.w and abs(b.z-d.z)<d.l for d in DECKS):top=1.0
    if b.touches(*LIGHTHOUSE[:3]):top=LIGHTHOUSE[3]
    for v,h in ROOFS:
        if h>top and b.overlaps(v):top=h
    for v in STATIC[len(STORES):]:
        if top<2.9 and b.overlaps(v):top=2.9
    for x,z,r in POLES:
        # The wide ones are the fountains.
        h=2.9 if r>1 else 8.6
        if top<h and b.touches(x,z,r):top=h
    for (x,z),l in zip(LOTS,lots):
        if l['step'] and b.overlaps(Box(x,z-2.1,0,4.46,4.56)):top=max(top,RISE*l['floors']+3)
    return top
def runway(x,z,pad=0.0):return abs(x-RUNWAY[0])<=RUNWAY[2]+pad and abs(z-RUNWAY[1])<=RUNWAY[3]+pad

def skies(x,z):
    """Where the plane may be: the Valley, the way over the tunnel and the city."""
    if x>=TUNEL[1]:return x<VALE[2]-6 and VALE[1]+6<z<VALE[3]-6
    return x>=60 and -100<z<120 or hypot(x-BAY[0],z-BAY[1])<BAY[2]-10

def terrain(b,lots):
    """Height of what is under the plane."""
    x,z=b.x,b.z
    if x>=TUNEL[1]:
        if any(abs(x-a)<w+b.w and abs(z-c)<d+b.w for a,c,w,d in farm_houses()+[HANGAR]):return 5.0
        if abs(x-PAREDE[0])<PAREDE[2]+b.w and abs(z-PAREDE[1])<PAREDE[3]+b.w:return 12.5
        if any(abs(x-a)<w+b.w and abs(z-c)<d+b.w for a,c,w,d in vale.BUILT):return 14.0
        if vale.tree(x,z,1.6):return 6.0
        return morro_height(x,z)
    if x>=TUNEL[0]:return 31.0
    if hypot(x-BAY[0],z-BAY[1])+b.l>BAY[2]:return 0.0
    return below(b,lots)
WRECK=100

def touchpoint(a,b):
    """Approximate contact between two boxes, expressed in world space."""
    pts=[]
    for m,n in ((a,b),(b,a)):
        for i in (-1,1):
            for j in (-1,0,1):
                x=m.x+i*m.w*m.c+j*m.l*m.s
                z=m.z-i*m.w*m.s+j*m.l*m.c
                if n.touches(x,z,.32):pts.append((x,z))
    if not pts:return (a.x+b.x)/2,(a.z+b.z)/2
    return sum(q[0] for q in pts)/len(pts),sum(q[1] for q in pts)/len(pts)

class Body:
    """Damage shared by traffic and drivable cars."""
    def heal(self):
        self.damage=0
        self.dents=[]
        self.fire=0      # seconds until the blast once critical
        self.wreck=0     # seconds left as a burnt shell

    def dent(self,x,z,force):
        b=self.box
        dx,dz=x-b.x,z-b.z
        lx=dx*b.c-dz*b.s
        lz=dx*b.s+dz*b.c
        # Project the contact onto the closest side of the body.
        if abs(lz)/b.l>abs(lx)/b.w:
            lz=b.l if lz>0 else -b.l
            lx=clamp(lx,-b.w*.85,b.w*.85)
        else:
            lx=b.w if lx>0 else -b.w
            lz=clamp(lz,-b.l*.92,b.l*.92)
        depth=clamp(.02+force*.021,.03,.34)
        for d in self.dents:
            if hypot(d[0]-lx,d[1]-lz)<.55:
                d[2]=round(min(.4,max(d[2],depth)+depth*.3),3)
                return
        if len(self.dents)>=6:self.dents.remove(min(self.dents,key=lambda d:d[2]))
        self.dents.append([round(lx,2),round(lz,2),round(depth,3)])

    def hurt(self,sim,force,x,z):
        """force is the closing speed in m/s."""
        if force<1.6 or self.wreck:return
        self.dent(x,z,force)
        self.damage=min(WRECK if getattr(self,'kind',0)!=BIKE else 40,self.damage+1.05*max(0,force-1.6)**1.32*getattr(self,'parts',(1,1,1,1))[3])
        if self.damage>=WRECK and not self.fire:self.fire=3.4

    def flags(self):
        # 0 fine, 1 smoking, 2 burning, 3 burnt shell
        return 3 if self.wreck else 2 if self.fire else 1 if self.damage>=55 else 0

class LaneCar(Body):
    def __init__(self,axis,lane,d,slot):
        self.axis=axis
        self.d=d
        self.gap=60 if axis==0 else 50
        self.halt=None       # line where it already decided to stop
        self.late=0.0        # seconds since its last step
        self.a=((-pi/2 if axis==0 else pi)+(pi if d<0 else 0))
        self.fixed=(LANES_Z[lane]+d*1.92) if axis==0 else (LANES_X[lane]-d*1.92)
        self.start=(LANES_X if axis==0 else LANES_Z)[0 if d>0 else -1]
        self.u=slot*self.gap-9.95
        self.temper=((lane*7+slot*3+axis*5+d)%5)/4
        self.off=0.0     # metres to the right of the lane centre
        self.yaw=0.0
        self.speed=0
        self.push=[0.0,0.0]
        self.stun=0
        self.anger=0.0
        self.out=False       # the driver is in the street (drivers.py)
        self.wait=0.0
        self.honk=0
        self.heal()
        self.box=self.at(self.u)

    def at(self,u,off=None,yaw=None):
        off=self.off if off is None else off
        yaw=self.yaw if yaw is None else yaw
        v=self.start+self.d*u
        side=self.d*off if self.axis==0 else -self.d*off
        return Box(v,self.fixed+side,self.a+yaw) if self.axis==0 else Box(self.fixed+side,v,self.a+yaw)

    def relative(self,x,z):
        if self.axis==0:return self.d*(x-self.box.x),self.d*(z-self.fixed)
        return self.d*(z-self.box.z),-self.d*(x-self.fixed)

    def hit(self,sim,force,x,z,vx,vz):
        """Struck by a player's car moving at vx, vz."""
        self.hurt(sim,force,x,z)
        along,side=(vx,vz) if self.axis==0 else (vz,-vx)
        self.push[0]+=self.d*along*.55
        self.push[1]+=self.d*side*.55
        self.speed*=.3
        self.stun=1.3+force*.05
        self.anger=min(1,self.anger+.55+.3*self.temper)
        self.honk=0

    def horn(self,sim,every):
        if self.honk<=0:
            self.honk=every
            sim.emit('horn',self.box.x,self.box.z,.4+.6*self.anger)

    def gap_ahead(self,obstacles,off,reach):
        """Free metres in front of the bumper along a lateral offset."""
        best=reach
        for f,l,rf,rl,_ in obstacles:
            if f>0 and abs(l-off)<rl+HALF_W+.16:best=min(best,f-rf-HALF_L)
        return best

    def advance(self,sim,scene,seconds,dt):
        self.honk-=dt
        if self.wreck:
            self.wreck-=dt
            if self.wreck<=0:
                b=self.at(-13,0,0)
                if sim.contact(b,scene.people,ignore=self):self.wreck=.5
                else:
                    self.heal()
                    self.u,self.off,self.yaw,self.speed,self.anger=-13,0.0,0.0,0,0
                    self.push=[0.0,0.0]
                    self.box=b
            return
        if self.fire:
            self.fire-=dt
            if self.fire<=0:
                sim.blast(scene.world,self)
                return
        self.anger=max(0,self.anger-dt*.045)
        if abs(self.push[0])+abs(self.push[1])>.15:
            u=self.u+self.push[0]*dt
            off=clamp(self.off+self.push[1]*dt,-4.9,2.35)
            yaw=clamp(self.yaw+self.push[1]*dt*.09,-.5,.5)
            b=self.at(u,off,yaw)
            if sim.contact(b,scene.people,ignore=self) or solid(b,scene.lots):self.push=[0.0,0.0]
            else:self.u,self.off,self.yaw,self.box=u,off,yaw,b
            k=max(0,1-3.1*dt)
            self.push=[self.push[0]*k,self.push[1]*k]
        if self.stun>0:
            self.stun-=dt
            self.speed=toward(self.speed,0,9*dt)
            if self.stun<.7:self.horn(sim,2.6)
            return
        if self.out:
            self.speed=0
            return
        if self.fire:return
        phase=(seconds-12*self.axis)%24
        stop=ceil((self.u+9.8)/self.gap)*self.gap-9.95
        delta=stop-self.u
        limit=(8.1 if self.axis==0 else 7.3)*(1+.22*self.anger)*(1-.2*sim.wet)
        # Do not stop a car that is already committed to clearing the crossing.
        red=phase>=7.75 and delta>-.16 and (delta>self.speed*self.speed/11-.16 or self.speed<.15 or self.halt==stop)
        # Whoever started to brake in long steps does not change its mind.
        self.halt=stop if red and dt>.06 else self.halt if red else None
        # In a longer step, brake for where the car will be, or it would run the light.
        if red:limit=min(limit,sqrt(9.4*max(0,delta-(self.speed*dt if dt>.06 else 0))))
        near=[]
        rows,at=scene.along(self.axis,self.fixed)
        here=self.box.z if self.axis else self.box.x
        back,front=(4.6,34) if self.d>0 else (34,4.6)
        for x,z,rx,rz,player in rows[bisect_left(at,here-back):bisect_right(at,here+front)]:
            f,l=self.relative(x,z)
            if -4.6<f<34 and abs(l)<6.6:
                if x==self.box.x and z==self.box.z:continue
                rf,rl=(rx,rz) if self.axis==0 else (rz,rx)
                near.append((f,l,rf,rl,player))
        free=self.gap_ahead(near,self.off,30)
        target=0.0
        if near:
            blocked=self.gap_ahead(near,0,30)
            culprit=any(o[4] and o[0]>0 and o[0]-o[2]-HALF_L<13 and abs(o[1])<o[3]+HALF_W+.16 for o in near)
            crossing=delta>self.gap-17 or (red and delta<12)
            if culprit and blocked<13 and not crossing:
                # Prefer the kerb side, then the opposite lane when it is empty.
                for off,need in ((1.0,14),(-1.25,24),(-2.6,30),(-3.84,30)):
                    beside=any(-4.6<f<=4.8 and abs(l-off)<rl+HALF_W+.1 and abs(l-self.off)>=rl+HALF_W for f,l,rf,rl,_ in near)
                    if not beside and self.gap_ahead(near,off,30)>=need:
                        target=off
                        break
                self.anger=min(1,self.anger+dt*(.05+.1*self.temper))
                if free<8:self.horn(sim,5.5-3.2*self.anger)
            elif abs(self.off)>.05:
                # Stay out until the whole car has cleared the obstacle.
                if any(-5.2<f<9 and abs(l)<rl+HALF_W+.16 for f,l,rf,rl,_ in near):target=self.off
        if free<30:
            pace=sqrt(9.4*max(0,free-(1.05 if abs(target-self.off)<.05 else .45)))
            if abs(target-self.off)>.2 and free>.5:pace=max(pace,1.7)
            limit=min(limit,pace)
        self.speed=toward(self.speed,limit,(3.5 if limit>self.speed else 7.4)*dt)
        step=self.speed*dt
        self.wait=self.wait+dt if self.speed<.2 and not red else 0
        if self.wait>7:self.horn(sim,6.5-3*self.anger)
        rate=min(2.5,.25+self.speed*.42)*dt if self.speed>.05 else 0
        off=toward(self.off,target,rate)
        slip=(off-self.off)/dt
        yaw=toward(self.yaw,-atan2(slip,max(2,self.speed)) if self.speed>.05 else self.yaw,dt*1.3)
        if step<=0:return
        u=self.u+step
        if limit<7.3 and red and delta>=0 and step>=delta:
            u=stop
            self.speed=0
        if u>4*self.gap+13:
            u=-13
            off=yaw=0.0
            self.speed=min(self.speed,4.6)       # it still has to be able to stop at the first line
            if self.damage>20:self.heal()
        b=self.at(u,off,yaw)
        if sim.contact(b,scene.people,ignore=self):
            b=self.at(u,self.off,self.yaw)
            if u<self.u or sim.contact(b,scene.people,ignore=self):
                self.speed=0
                return
            off,yaw=self.off,self.yaw
        self.box=b
        self.u=u
        self.off=off
        self.yaw=yaw

class DriveCar(Body):
    def __init__(self,x,z,a,kind=0):
        self.home=(x,z,a)
        self.kind=kind
        self.spec=SPECS[kind]
        self.seat=''
        self.riders=[]      # passengers, in the order of the seats
        self.y=0.0
        self.vy=0.0
        self.spin=0.0       # rotor, from 0 to 1
        self.impact=0
        self.forced=False    # the plane came down where it should not
        self.fuel=100.0     # tools/motor.py spends it
        self.parts=(1.0,1.0,1.0,1.0)  # top speed, push, grip and damage taken (tune.py)
        self.electric,self.exhaust=False,1.4
        self.soak=self.stall=0.0    # fast in a flooded street, and seconds with the engine dead
        self.place(x,z,a)

    def place(self,x,z,a):
        self.heal()
        self.box=self.at(x,z,a)
        self.a=a
        self.y=self.vy=self.spin=0.0
        self.speed=0
        self.steer=0
        self.brake=True
        self.push=[0.0,0.0]

    def at(self,x,z,a):return Box(x,z,a,self.spec[0],self.spec[1])
    def wall(self,b,lots):return ashore(b) if self.kind==BOAT else solid(b,lots)
    def full(self):return len(self.riders)>=self.spec[8]-1

    def fly(self,sim,p,scene,dt,expired):
        """Helicopter: W and S push, A and D turn, up and down with their own keys."""
        x,gas,_=p['move']
        up=p['up']
        gas=-gas
        if expired:x=gas=up=0
        if self.fire:up=-1
        self.spin=toward(self.spin,1,dt*.45)
        floor=below(self.box,scene.lots)
        down=self.y<=floor+.02
        if self.spin<1 or down and up<=0:
            up=min(up,0)
            gas=x=0
        self.brake=down
        self.steer=toward(self.steer,-x*1.15,dt*2.4)
        top=self.spec[4] if gas>0 else -self.spec[5]
        self.speed=toward(self.speed,gas*top,dt*(self.spec[3] if abs(gas)>.05 else 5.5))
        self.vy=toward(self.vy,up*7.5,dt*10)
        a=(self.a+self.steer*dt+pi)%(2*pi)-pi
        b=self.at(self.box.x-sin(a)*self.speed*dt,self.box.z-cos(a)*self.speed*dt,a)
        if below(b,scene.lots)>self.y+.05:
            force=abs(self.speed)
            if force>2.5:
                self.impact+=1
                self.hurt(sim,force*.75,b.x-b.l*b.s,b.z-b.l*b.c)
                sim.emit('crash',b.x,b.z,min(1,force/16))
                p['seq']+=1
                p['msg']='Batida! Suba antes de passar por cima.'
            self.speed*=-.25
        else:self.a,self.box=a,b
        floor=below(self.box,scene.lots)
        y=self.y+self.vy*dt
        if y<HIGH and self.vy<0 and sim.contact(self.box,scene.people,ignore=self):y=max(self.y,HIGH)
        if y<=floor:
            if self.vy<-6.4 and self.y>floor:self.hurt(sim,3.4,self.box.x,self.box.z)
            y,self.vy=floor,0.0
        self.y=min(SKY,y)
        p.update(x=self.box.x,z=self.box.z,a=self.a,walk=False,running=False)

    def velocity(self):
        return -sin(self.a)*self.speed+self.push[0],-cos(self.a)*self.speed+self.push[1]

    def idle(self,sim,scene,dt):
        """Wrecks, fires and cars shoved by somebody else."""
        if self.wreck:
            self.wreck-=dt
            if self.wreck<=0:
                b=self.at(*self.home)
                if sim.contact(b,scene.people,ignore=self) or self.wall(b,scene.lots):self.wreck=1
                else:self.place(*self.home)
            return
        if self.kind==PLANE and not self.seat and self.y>0 and not self.riders:self.place(*self.home)
        if self.kind==HELI and not self.seat:
            # Nobody holds the stick: it comes down slowly where it is.
            self.spin=toward(self.spin,0,dt*.3)
            if self.y>0:self.y=max(below(self.box,scene.lots),self.y-3*dt)
            self.speed=0
        if self.fire:
            self.fire-=dt
            if self.fire<=0:
                sim.blast(scene.world,self)
                return
        if abs(self.push[0])+abs(self.push[1])<.12:
            self.push=[0.0,0.0]
            return
        b=self.at(self.box.x+self.push[0]*dt,self.box.z+self.push[1]*dt,self.a)
        if self.wall(b,scene.lots) or sim.contact(b,scene.people,ignore=self):self.push=[0.0,0.0]
        else:self.box=b
        k=max(0,1-3.4*dt)
        self.push=[self.push[0]*k,self.push[1]*k]

    def street(self):return min(min(abs(self.box.x-x) for x in ROADS_X),min(abs(self.box.z-z) for z in ROADS_Z))<4.2
    def soar(self,sim,p,scene,dt,expired):
        """Plane: W and S push and brake, A and D turn, Space climbs (only fast enough) and C comes down."""
        x,gas,_=p['move']
        up=p['up']
        gas=-gas
        if expired:x=gas=up=0
        if self.fire:gas,up=0,-1
        if self.fuel<=0:gas=0
        air=self.y>.05
        if air:
            want=0 if self.fire or self.fuel<=0 else SPECS[PLANE][4] if gas>0 else 15.0 if gas<0 else CRUISE
            self.speed=toward(self.speed,want,dt*(5.0 if gas else 2.0))
            self.vy=toward(self.vy,-6.0 if self.speed<SINK else up*(7.0 if up>0 else 4.5),dt*9)
        else:
            want=SPECS[PLANE][4] if gas>0 else 0
            self.speed=toward(self.speed,want,dt*(5.5 if gas>0 else 10.0 if gas<0 else 2.5))
            self.vy=0.0
            if up>0 and self.speed>=ROTATE:
                if p.get('wings'):self.y,self.vy,air=.1,5.0,True
                elif p['msg']!=(text:='Sem licença de voo: faça a aula na pista.'):p.update(msg=text,seq=p['seq']+1)
        self.brake=not air and self.speed<.1
        self.steer=toward(self.steer,-x*(.9 if air else .7*min(1.0,abs(self.speed)/6)),dt*2.4)
        a=(self.a+self.steer*dt+pi)%(2*pi)-pi
        if air and not skies(self.box.x,self.box.z):
            want=atan2(self.box.x-300,self.box.z-13)
            a=(self.a+clamp((want-self.a+pi)%(2*pi)-pi,-1.5*dt,1.5*dt)+pi)%(2*pi)-pi
        b=self.at(self.box.x-sin(a)*self.speed*dt,self.box.z-cos(a)*self.speed*dt,a)
        if not air:
            if self.wall(b,scene.lots) or sim.contact(b,scene.people,ignore=self):
                if abs(self.speed)>4:
                    self.impact+=1
                    self.hurt(sim,abs(self.speed)*.6,b.x-b.l*b.s,b.z-b.l*b.c)
                    sim.emit('crash',b.x,b.z,min(1,abs(self.speed)/16))
                self.speed=0
            else:self.a,self.box=a,b
        else:
            y=self.y+self.vy*dt
            top=terrain(b,scene.lots) if skies(b.x,b.z) else 0.0
            if top>y+.6:
                # Flew into something: it loses all its speed and comes down.
                self.impact+=1
                self.hurt(sim,9,b.x-b.l*b.s,b.z-b.l*b.c)
                sim.emit('crash',b.x,b.z,1)
                self.speed=0
                if y<.6:self.forced=True
            else:
                self.a,self.box=a,b
                if y<=top:
                    soft=self.vy>-5.6 and self.speed<=27 and abs(cos(a))<.45
                    if top<.5 and soft and runway(b.x,b.z,1):
                        y,self.vy=0.0,0.0
                        if not expired:p.update(msg='Pousou! Freie com S.',seq=p['seq']+1)
                    else:
                        self.forced=True
                        y,self.speed=max(0.0,top),0.0
            self.y=clamp(y,0.0,CEILING)
        p.update(x=self.box.x,z=self.box.z,a=self.a,walk=False,running=False)

    def drive(self,sim,p,scene,dt,expired):
        if self.kind==HELI:return self.fly(sim,p,scene,dt,expired)
        if self.kind==PLANE:return self.soar(sim,p,scene,dt,expired)
        lots=scene.lots
        _,_,base,force,top,back,wheel,stop,_,_=self.spec
        x,gas,brake=p['move']
        if expired:x,gas,brake=0,0,True
        if self.fire:gas,brake=0,True
        deep=sim.flood if self.kind in (0,MOTO,SQUAD) else 0
        self.soak=max(0,self.soak+dt*(1 if deep>.6 and abs(self.speed)>6.5 and self.street() else -.5))
        if self.soak>5:
            self.soak,self.stall=0,4.0
            p.update(msg='O motor afogou! Espere secar e vá mais devagar.',seq=p['seq']+1)
        self.stall=max(0,self.stall-dt)
        if self.fuel<=0 or self.stall:gas=0
        gas=-gas
        steer_limit=wheel/(1+abs(self.speed)*.055)
        self.steer=toward(self.steer,-x*steer_limit,dt*(2.2 if abs(x)<.1 else 1.65))
        self.brake=brake or self.speed*gas<-.15
        power=1-.45*self.damage/WRECK
        # A wet road needs almost twice the distance to stop.
        grip=1-.42*sim.wet*(self.kind!=BOAT)*self.parts[2]
        top,force=top*self.parts[0],force*self.parts[1]
        if brake:self.speed=toward(self.speed,0,stop*grip*dt)
        elif abs(gas)>.05:
            self.speed+=dt*gas*(stop*.68*grip if self.brake else force*power*(1-.15*sim.wet) if gas>0 else force*.76)
        else:self.speed=toward(self.speed,0,dt*(1.58+.008*self.speed**2))
        road=self.street()
        self.speed=clamp(self.speed,back,top)
        if not road and self.kind!=BOAT and abs(self.speed)>13:self.speed=toward(self.speed,13 if self.speed>0 else back,dt*9)
        if deep>.2 and road and abs(self.speed)>16-8*deep:self.speed=toward(self.speed,(16-8*deep)*(1 if self.speed>0 else -1),dt*13)
        steps=max(1,ceil(abs(self.speed)*dt/.17))
        for _ in range(steps):
            dist=self.speed*dt/steps
            da=dist*tan(self.steer)/base
            angle=self.a+da*.5
            b=self.at(self.box.x-dist*sin(angle),self.box.z-dist*cos(angle),self.a+da)
            if abs(self.speed)>2.1 and self.kind!=BOAT:sim.run_over(scene,b,self)
            wall=self.wall(b,lots)
            if wall or sim.contact(b,scene.people,ignore=self):
                if wall and abs(self.speed)>2 and self.scrape(sim,scene,b,dist):continue
                self.crash(sim,p,scene,b)
                break
            self.a=(self.a+da+pi)%(2*pi)-pi
            self.box=b
        p.update(x=self.box.x,z=self.box.z,a=self.a,walk=False,running=False)

    def scrape(self,sim,scene,b,dist):
        """Glancing blows slide along the wall instead of stopping dead."""
        for turn in (.05,-.05,.11,-.11):
            a=self.a+turn
            c=self.at(self.box.x-dist*sin(a),self.box.z-dist*cos(a),a)
            if self.wall(c,scene.lots) or sim.contact(c,scene.people,ignore=self):continue
            side=-1 if turn<0 else 1
            force=abs(self.speed)*.24
            x=c.x+side*c.w*c.c-c.l*.7*c.s
            z=c.z-side*c.w*c.s-c.l*.7*c.c
            self.hurt(sim,force,x,z)
            sim.emit('scrape',x,z,min(1,abs(self.speed)/16),.35)
            self.speed*=.93
            self.a=(a+pi)%(2*pi)-pi
            self.box=c
            return True
        return False

    def crash(self,sim,p,scene,b):
        speed=self.speed
        vx,vz=self.velocity()
        other=sim.touching(b,self)
        if other:
            x,z=touchpoint(b,other.box)
            if isinstance(other,LaneCar):
                ov=other.speed*other.d
                ox,oz=(ov,0) if other.axis==0 else (0,ov)
            else:ox,oz=other.velocity()
            force=hypot(vx-ox,vz-oz)
            if force>1.1:
                if isinstance(other,LaneCar):
                    other.hit(sim,force,x,z,vx-ox,vz-oz)
                    if sim.on_crash and self.seat:sim.on_crash(other,self.seat,force)
                elif not other.wreck:
                    other.hurt(sim,force,x,z)
                    other.push=[other.push[0]+vx*.5,other.push[1]+vz*.5]
            rebound=.12
        else:
            force=abs(speed)
            end=-1 if speed>0 else 1
            x=self.box.x+end*b.l*b.s
            z=self.box.z+end*b.l*b.c
            for px,pz,r in POLES:
                if b.touches(px,pz,r):x,z=px,pz
            rebound=.16
        if force>1.1:
            self.impact+=1
            self.hurt(sim,force*(.8 if other else 1),x,z)
            sim.emit('crash',x,z,min(1,force/16))
            if force>5:sim.panic(x,z,9)
            if (self.kind==MOTO and force>7 or self.kind==BIKE and force>5) and not p['god'] and not p['small']:
                self.speed=0
                sim.thrown.append((self,vx,vz))
            p['seq']+=1
            p['msg']=('Vai explodir • Saia agora!' if self.fire else 'Muito danificado • cuidado'
                      if self.damage>=55 else 'Impacto • freie e manobre')
        self.speed=-speed*rebound if abs(speed)>4 else 0
        self.brake=True

    def wire(self):
        return [round(self.box.x,3),round(self.box.z,3),round(self.a,4),round(self.speed,2),
                round(self.steer,3),self.seat,self.brake,self.impact,
                round(self.damage),self.flags(),self.dents,round(self.y,1),self.riders]

class Walker:
    """Pedestrian states: 0 routine, 1 on the ground, 2 standing up, 3 returning, 4 scared,
    5 hidden inside a building. The script comes from tools/routine.py."""
    def __init__(self,i):
        self.i=i
        self.x,self.z=pedestrian(i,0)
        self.time=0.0
        self.moving=True
        self.state=0
        self.clock=0.0
        self.hold=0.0     # seconds left standing still for a conversation
        self.v=[0.0,0.0]
        self.a=0.0
        self.script=[]
        self.room=None    # (shop|buy|home|door|talk, index) while standing at a place
        self.visit=None
        self.want=''
        self.stuck=0.0

    def strike(self,sim,vx,vz):
        speed=hypot(vx,vz)
        self.state=1
        self.clock=2.6+min(3,speed*.16)
        self.v=[vx*.92,vz*.92]
        self.a=atan2(-vx,-vz)
        self.moving=False
        sim.emit('scream',self.x,self.z,1,0,self.i)

    def scare(self,sim):
        if self.state==0:
            self.state,self.clock=4,3.4+self.i%3*.5
            sim.emit('scream',self.x,self.z,.55,0,self.i)

    def advance(self,sim,world,seconds,dt):
        self.clock-=dt
        if self.state==1:
            self.moving=False
            sim.slide(world,self,dt)
            if self.clock<=0:self.state,self.clock=2,1.7
            return
        if self.state==2:
            if self.clock<=0:self.state=0 if self.script else 3
            return
        if self.state==3:
            x,z=pedestrian(self.i,self.time)
            d=hypot(x-self.x,z-self.z)
            if d<.09:
                self.state=0
                return
            step=min(d,2.3*dt)
            nx,nz=self.x+(x-self.x)*step/d,self.z+(z-self.z)*step/d
            self.moving=not sim.blocked(nx,nz)
            if self.moving:self.x,self.z=nx,nz
            return
        if self.hold>0:
            self.hold-=dt
            if self.hold<=0 and self.room and self.room[0]=='talk':self.room=None
            if self.state==0:
                self.moving=False
                return
        pace=1
        if self.state==4:
            pace=2.5 if self.i<27 else 1
            if self.clock<=0:self.state=0
        if self.script:
            self.follow(sim,dt,pace)
            return
        t=self.time+dt*pace
        if 27<=self.i<40:
            # Resynchronize with the walk signal after any obstruction.
            t=min(t,seconds)
            if int(t/24)==int(seconds/24) and t%24<=10.5:t=min(seconds,t+dt*3)
        x,z=pedestrian(self.i,t)
        self.moving=False
        if not sim.blocked(x,z):
            self.time=t
            self.moving=hypot(x-self.x,z-self.z)>.0001
            if self.moving:self.a=atan2(self.x-x,self.z-z)
            self.x,self.z=x,z

    def step(self,sim,x,z,far,dt):
        """Moves towards a point. Returns True on arrival."""
        d=hypot(x-self.x,z-self.z)
        self.moving=False
        if d>.02:
            k=min(1,far/d)
            nx,nz=self.x+(x-self.x)*k,self.z+(z-self.z)*k
            if sim.blocked(nx,nz):
                # Waits for the car, but never forever.
                self.stuck+=dt
                if self.stuck<8:return False
            else:self.stuck=0
            self.a=atan2(-(x-self.x),-(z-self.z))
            self.x,self.z,self.moving=nx,nz,True
        return d<=far+.02

    def follow(self,sim,dt,pace):
        s=self.script[0]
        if s[0]=='walk':
            if not s[1] or self.step(sim,*s[1][0],(2.3 if self.visit else 1.35)*pace*dt,dt):
                if s[1]:s[1].pop(0)
                if not s[1]:self.script.pop(0)
        elif s[0]=='wait':
            self.state,self.moving=5,False
            s[1]-=dt
            if s[1]<=0:
                self.x,self.z=s[2]
                self.state=0
                self.script.pop(0)
        elif s[0]=='stay':
            if self.step(sim,s[1],s[2],1.35*dt,dt):self.a,self.room,self.moving=s[3],s[4],False
        elif s[0]=='gone':self.state,self.moving=5,False
        else:
            self.time=s[1]
            self.state=3
            self.script.pop(0)

    def wire(self):
        # 6 tells the client to use the angle of somebody standing at a place.
        state=6 if self.state==0 and self.room and not self.moving else self.state
        return [round(self.x,2),round(self.z,2),self.moving,state,round(self.a,2)]

class Scene:
    """Obstacle lists shared by one simulation tick."""
    def __init__(self,sim,world):
        self.world=world
        self.lots=world.data['lots']
        self.refresh(sim)
        self.obstacles=[]
        for c in sim.traffic:
            stuck=bool(c.wreck or c.fire or c.stun>0 or c.out)
            self.obstacles.append((c.box.x,c.box.z,c.box.rx,c.box.rz,stuck))
        for c in sim.patrols+sim.vans:self.obstacles.append((c.box.x,c.box.z,c.box.rx,c.box.rz,False))
        for c in sim.low():
            self.obstacles.append((c.box.x,c.box.z,c.box.rx,c.box.rz,True))
            vx,vz=c.velocity()
            if c.seat and hypot(vx,vz)>2:
                # Anticipate the player's car so drivers can swerve in time.
                for t in (.45,.9):
                    self.obstacles.append((c.box.x+vx*t,c.box.z+vz*t,c.box.rx,c.box.rz,True))
        self.obstacles.extend((x,z,.34,.34,True) for x,z in self.people)
        self.sorted=None
        self.lanes={}

    def along(self,axis,fixed):
        """Obstacles within 6.6 m of a lane, shared by every car in it, in the order of the street."""
        found=self.lanes.get((axis,fixed))
        if found is None:
            if self.sorted is None:
                self.sorted=[]
                for k in (1,0):
                    rows=sorted(self.obstacles,key=itemgetter(k))
                    self.sorted.append((rows,[o[k] for o in rows]))
            rows,at=self.sorted[axis]
            rows=sorted(rows[bisect_left(at,fixed-6.6):bisect_right(at,fixed+6.6)],key=itemgetter(axis))
            found=self.lanes[axis,fixed]=rows,[o[axis] for o in rows]
        return found

    def refresh(self,sim):
        self.people=[(w.x,w.z) for w in sim.crowd if w.state not in (1,5)]
        self.people+=[(p['x'],p['z']) for p in self.world.online.values() if p['car']<0 and p['down']<=0 and not p['level']]
        self.people+=[(o.x,o.z) for o in sim.officers+sim.helpers if o.down<=0]+[(d.x,d.z) for d in sim.out if d.state!=1]

class Mobility:
    def __init__(self):
        self.flood=0.0   # water in the streets, from weather.py
        self.wet=0.0     # road wetness of this tick, from weather.py
        self.fleet=[DriveCar(cx+offset,cz+10.54,pi/2) for cx,cz in CENTRES for offset in (-8.6,8.0)]
        self.fleet+=[DriveCar(x,z,a,k) for k,x,z,a in RIDES]
        self.thrown=[]      # motorbikes whose riders fall at the end of the step
        self.traffic=[LaneCar(axis,lane,d,slot) for axis in (0,1) for lane in range(5)
                      for d in (-1,1) for slot in range(5)]
        self.crowd=[Walker(i) for i in range(len(PATHS))]
        self.routine=None
        self.patrols=[]     # police cars and officers belong to tools/crime.py
        self.officers=[]
        self.vans=[]        # ambulances of the city and their paramedics, from tools/medic.py
        self.helpers=[]
        self.out=[]         # drivers who left their cars, from tools/drivers.py
        self.on_crash=None  # called with the car of the traffic, the player and the force
        self.on_strike=None  # called with the driver after somebody is run over
        self.events=[]
        self.serial=0
        self.recent={}
        self.age=0.0
        self.beat=0

    def set_time(self,seconds):
        for w in self.crowd:w.time=seconds
        if self.routine:self.routine.settle()

    def emit(self,kind,x,z,power,cooldown=0,who=0):
        """Short-lived cue for sounds and effects. Clients replay each id once."""
        if cooldown:
            if self.age-self.recent.get(kind,-9)<cooldown:return
            self.recent[kind]=self.age
        self.serial+=1
        self.events.append((self.age,[self.serial,kind,round(x,2),round(z,2),round(power,2),who]))

    def low(self):
        """What the traffic can meet: nothing in the air, on the sea or on the quay."""
        return [c for c in self.fleet if c.y<HIGH and c.box.z<74 and c.kind!=BOAT]

    # Most cars are far away. A plain distance check skips them before the exact test:
    # REACH is the largest half extent a car can have in any direction.
    def blocked(self,x,z):
        for group in (self.fleet,self.traffic,self.patrols,self.vans):
            for c in group:
                b=c.box
                if -REACH<x-b.x<REACH and -REACH<z-b.z<REACH and b.touches(x,z) and c.__dict__.get('y',0)<HIGH:return True
        return False

    def touching(self,b,ignore=None):
        bx,bz=b.x,b.z
        for group in (self.fleet,self.traffic,self.patrols,self.vans):
            for c in group:
                o=c.box
                if -2*REACH<bx-o.x<2*REACH and -2*REACH<bz-o.z<2*REACH and c is not ignore and b.overlaps(o) and (group is not self.fleet or c.y<HIGH):return c
        return None

    def contact(self,b,people,ignore=None):
        if self.touching(b,ignore):return True
        bx,bz=b.x,b.z
        for x,z in people:
            if -REACH<x-bx<REACH and -REACH<z-bz<REACH and b.touches(x,z,.3):return True
        return False

    def slide(self,world,body,dt):
        """Move a thrown body until friction, a wall or a car stops it."""
        vx,vz=body.v
        if abs(vx)+abs(vz)<.1:return
        # Whoever starts against a car, such as the one that blew up, may still leave it.
        out=not self.blocked(body.x,body.z)
        for _ in range(3):
            x,z=body.x+vx*dt/3,body.z+vz*dt/3
            if world.blocked(x,z) or (out and self.blocked(x,z)):
                vx=vz=0
                break
            body.x,body.z=x,z
        k=max(0,1-2.6*dt)
        body.v=[vx*k,vz*k]

    def run_over(self,scene,b,car):
        vx,vz=car.velocity()
        struck=False
        for w in self.crowd+self.out:
            if w.state not in (1,5) and b.touches(w.x,w.z,.32):
                w.strike(self,vx,vz)
                struck=True
        for p in scene.world.online.values():
            if p['car']<0 and p['down']<=0 and not p['level'] and b.touches(p['x'],p['z'],.32):
                scene.world.knock(p,vx,vz)
                self.emit('scream',p['x'],p['z'],1,0,sum(map(ord,p['name'])))
                struck=True
        for o in self.officers:
            if o.down<=0 and b.touches(o.x,o.z,.32):
                o.down=5
                self.emit('scream',o.x,o.z,1,0,o.serial)
                struck=True
        if struck:
            if getattr(car,'seat','') and self.on_strike:self.on_strike(car.seat)
            x=b.x-b.l*b.s*(1 if car.speed>0 else -1)
            z=b.z-b.l*b.c*(1 if car.speed>0 else -1)
            self.emit('thud',x,z,min(1,abs(car.speed)/12))
            car.dent(x,z,abs(car.speed)*.35)
            car.damage=min(WRECK-1,car.damage+abs(car.speed)*.25)
            car.speed*=.86
            self.panic(x,z,13)
            scene.refresh(self)

    def panic(self,x,z,radius):
        for w in self.crowd:
            if hypot(w.x-x,w.z-z)<radius:w.scare(self)

    def blast(self,world,car):
        x,z=car.box.x,car.box.z
        car.fire=0
        car.wreck=16
        car.damage=WRECK
        car.speed=0
        car.push=[0.0,0.0]
        self.emit('blast',x,z,1)
        name=getattr(car,'seat','')
        if name and hasattr(world,'town'):
            world.town.dirty(name,1.5)
            world.town.report(car.spec[9].capitalize()+' explodiu na cidade')
        for n in ([name] if name else [])+list(getattr(car,'riders',[])):
            self.park(world,n,True)
            p=world.online[n]
            d=max(.1,hypot(p['x']-x,p['z']-z))
            world.knock(p,(p['x']-x)/d*7,(p['z']-z)/d*7)
        for w in self.crowd+self.out:
            d=max(.1,hypot(w.x-x,w.z-z))
            if d<6.5 and w.state not in (1,5):w.strike(self,(w.x-x)/d*(9-d),(w.z-z)/d*(9-d))
        for p in world.online.values():
            d=max(.1,hypot(p['x']-x,p['z']-z))
            if p['car']<0 and d<6.5 and p['down']<=0 and not p['level']:world.knock(p,(p['x']-x)/d*(9-d),(p['z']-z)/d*(9-d))
        for c in self.fleet+self.traffic:
            d=hypot(c.box.x-x,c.box.z-z)
            if c is car or d>8 or c.wreck:continue
            force=11*(1-d/9)
            # A single blast damages neighbours without starting an endless chain.
            before=c.damage
            c.hurt(self,force,x,z)
            if c.fire and before<60:c.fire,c.damage=0,WRECK-4
            if isinstance(c,LaneCar):c.stun,c.anger=2.4,1
        self.panic(x,z,30)

    def park(self,world,name,force=False):
        """The driver or a passenger gets out."""
        p=world.online[name]
        if p['car']<0:return ''
        car=self.fleet[p['car']]
        if not force and not car.fire:
            if car.y>.4:return 'Pouse no chão antes de sair.'
            if abs(car.speed)>.35:return 'Pare antes de sair.'
        w,l=car.box.w+.67,car.box.l+.81
        for lateral,longitudinal in [(-w,0),(w,0),(0,l),(0,-l),(-w-1,0),(w+1,0)]+([(d*k,v) for k in (2.4,3.2) for v in (0,-2,2) for d in (-1,1)] if car.kind==BOAT else []):
            x=car.box.x+car.box.c*lateral+car.box.s*longitudinal
            z=car.box.z-car.box.s*lateral+car.box.c*longitudinal
            if not world.blocked(x,z) and not self.blocked(x,z):break
        else:
            if not force:return 'Encoste no píer para sair.' if car.kind==BOAT else 'Saída bloqueada. Manobre primeiro.'
            x,z=0,8
        if car.seat==name:
            car.seat=''
            car.speed=car.steer=0
            car.brake=True
            message='Afaste-se!' if car.fire else 'Carro estacionado.' if car.kind==0 else f"Você saiu {'da' if car.kind in (AMBULANCE,SQUAD,BIKE) else 'do'} {car.spec[9]}." if car.kind!=MOTO else 'Moto estacionada.'
        else:
            if name in car.riders:car.riders.remove(name)
            message='Você desceu.'
        p.update(x=x,z=z,car=-1,move=(0,0,False),last=0,up=0)
        world.data['accounts'][name].update(x=x,z=z)
        return message

    def board(self,world,name):
        p=world.online[name]
        if p['car']>=0:return self.park(world,name)
        if p['carry']:return 'Leve o material a pé ou peça a entrega na loja.'
        # Long vehicles are reached along their whole side.
        def gap(c):
            dx,dz=p['x']-c.box.x,p['z']-c.box.z
            side,along=abs(dx*c.box.c-dz*c.box.s),abs(dx*c.box.s+dz*c.box.c)
            return hypot(max(0,side-c.box.w+HALF_W),max(0,along-c.box.l+HALF_L))
        options=[(gap(c),i) for i,c in enumerate(self.fleet)
                 if not c.fire and not c.wreck and c.y<.4 and (not c.seat or not c.full() and abs(c.speed)<1.2)]
        if not options or min(options)[0]>4.2:return 'Aproxime-se de um veículo livre.'
        i=min(options)[1]
        car=self.fleet[i]
        if car.kind!=BOAT and any(world.blocked(p['x']+(car.box.x-p['x'])*j/10,p['z']+(car.box.z-p['z'])*j/10) for j in range(1,10)):
            return 'Aproxime-se pelo lado da porta.'
        if p['small'] and not car.seat and car.kind!=BIKE:return 'Você ainda não alcança os pedais. Vá de bicicleta ou de passageiro.'
        if hasattr(world,'market') and world.market.locked(name,car):return world.market.pick(name,car)
        driver=not car.seat
        if driver and car.kind==BOAT and hasattr(world,'rides'):
            why=world.rides.rent(name)
            if why:return why
        if driver:car.seat=name
        else:car.riders.append(name)
        p.update(car=i,walk=False,running=False,x=car.box.x,z=car.box.z,a=car.a,move=(0,0,True),last=0,armed=False)
        if driver and car.kind==SQUAD and p['cop']!='policia':world.crime.raise_heat(name,2)
        if not driver:
            world.crime.tell(car.seat,f'{name} entrou de passageiro.')
            return f'Você vai de passageiro com {car.seat}.'
        return ('Boa viagem!','Segure firme!','Siga as marcas e pare nos pontos.','Boa navegação! E lança a linha.','Espaço sobe, C desce.','Dirija com cuidado: tem gente esperando.','Viatura em patrulha.' if p['cop']=='policia' else 'Você roubou uma viatura!','Pedale à vontade: não gasta nada.','Siga a marca, encoste e carregue o caminhão.','W acelera; com velocidade, Espaço sobe. C desce, S freia.')[car.kind]

    def advance(self,world,dt,now):
        self.age+=dt
        self.wet=world.weather.now()[1]
        self.flood=world.weather.flood
        self.events=[e for e in self.events if self.age-e[0]<2.5]
        seconds=world.data['seconds']
        for w in self.crowd:w.advance(self,world,seconds,dt)
        scene=Scene(self,world)
        for car in self.fleet:
            if car.seat and not car.wreck:
                p=world.online[car.seat]
                car.drive(self,p,scene,dt,now-p['last']>.45)
            car.idle(self,scene,dt)
            for n in car.riders:world.online[n].update(x=car.box.x,z=car.box.z,a=car.a,walk=False,running=False)
        for car,vx,vz in self.thrown:
            for n in [car.seat]+car.riders:
                if not n:continue
                self.park(world,n,True)
                world.knock(world.online[n],vx*.6,vz*.6)
        self.thrown.clear()
        # A car nobody is near moves the same way in fewer, longer steps.
        eyes=[(p['x'],p['z']) for p in world.online.values()]
        self.beat=(self.beat+1)%3
        for i,car in enumerate(self.traffic):
            x,z=car.box.x,car.box.z
            car.late+=dt
            if (i+self.beat)%3 and car.late<.14 and not any(-FAR<x-a<FAR and -FAR<z-b<FAR for a,b in eyes):continue
            car.advance(self,scene,seconds,car.late)
            car.late=0.0

    def scars(self):
        return {str(i):[round(c.damage),c.flags(),c.dents,round(c.anger,1)] for i,c in enumerate(self.traffic) if c.damage or c.anger>.25}
    def police(self):return [[c.wire() for c in self.patrols],[o.wire() for o in self.officers]]

    def snapshot(self):
        return dict(fleet=[c.wire() for c in self.fleet],
                    lanes=[[round(c.u,3),round(c.off,2),round(c.yaw,3)] for c in self.traffic],
                    scars=self.scars(),
                    walkers=[w.wire() for w in self.crowd],
                    police=self.police(),
                    events=[e[1] for e in self.events])
