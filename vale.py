"""The Valley east of the city: where one can walk and drive on the way there and inside it, and the river.
The measures are in plan.py; game/vale.gd draws it."""
import math
from plan import VALE,ROAD,TUNEL,RIO,PASSARELA,VALE_TREES,river,farm_houses,PAREDE,MORRO,HANGAR

TRUNK=.45
BUILT=[]           # factories that stand (eco.py): x, z, half width, half depth
CELLS={}
for _x,_z in VALE_TREES:CELLS.setdefault((int(_x//8),int(_z//8)),[]).append((_x,_z))

def inside(x,z):return VALE[0]<=x<=VALE[2] and VALE[1]<=z<=VALE[3]

def water(x,z):
    """In the river, not on either bridge."""
    return inside(x,z) and abs(x-river(z))<RIO[3] and abs(z-ROAD[1])>ROAD[3] and abs(z-PASSARELA[0])>PASSARELA[1]

def tree(x,z,reach):
    cx,cz=int(x//8),int(z//8)
    for i in (cx-1,cx,cx+1):
        for j in (cz-1,cz,cz+1):
            for a,b in CELLS.get((i,j),()):
                if (x-a)**2+(z-b)**2<reach*reach:return True
    return False

def solid(x,z):
    """For somebody on foot east of x=104."""
    if x<TUNEL[1]:return abs(z-ROAD[1])>ROAD[3]-.25
    if not inside(x,z):return True
    if any(abs(x-a)<w and abs(z-b)<d for a,b,w,d in farm_houses()+[PAREDE,HANGAR]+BUILT):return True
    return tree(x,z,TRUNK)

def car(b):
    """For a vehicle (mobility.Box) that reaches east of the city."""
    if b.x-b.rx<TUNEL[1]:return abs(b.z-ROAD[1])+b.rz>ROAD[3]
    if not (inside(b.x-b.rx,b.z-b.rz) and inside(b.x+b.rx,b.z+b.rz)):return True
    if any(water(b.x+dx,b.z+dz) for dx in (-b.rx,b.rx) for dz in (-b.rz,b.rz)):return True
    if any(abs(b.x-a)<w+b.rx and abs(b.z-c)<d+b.rz for a,c,w,d in farm_houses()+[PAREDE,HANGAR]+BUILT):return True
    if math.hypot(b.x-MORRO[0],b.z-MORRO[1])<MORRO[2]:return True
    cx,cz=int(b.x//8),int(b.z//8)
    return any(b.touches(x,z,TRUNK) for i in (cx-1,cx,cx+1) for j in (cz-1,cz,cz+1) for x,z in CELLS.get((i,j),()))

class Valley:
    def __init__(self,world):
        self.w=world

    def swimming(self,p):return not p['level'] and p['car']<0 and water(p['x'],p['z'])

    def advance(self,dt):
        for name,p in self.w.online.items():
            if not self.swimming(p):continue
            u=self.w.data['accounts'][name]
            # The current takes the swimmer down the river.
            if water(p['x'],p['z']+.7*dt):p['z']+=.7*dt
            p['energy']=max(0,p['energy']-(14 if p['walk'] else 11)*dt+u['fit']*.25*dt)
            if p['energy']>0 or p['god']:continue
            p.update(x=river(p['z'])-RIO[3]-1.5,energy=25,move=(0,0,False),gesture='deitado',duration=2.5)
            p.update(msg='Você cansou no rio e a corrente jogou você na margem. Descanse um pouco.',seq=p['seq']+1)
