"""Street grid in metres. Run before exporting after changing this file."""
from pathlib import Path
import json
import math
import random
import draw

CENTRES=[(5,-2),(-55,-2),(65,-2),(5,-52),(-55,-52),(65,-52),(-55,48),(5,48),(65,48)]
LOTS=[(x+d,z) for x,z in CENTRES[:4] for d in (-5,5,-15,15)]
# The new quarter, north of the old streets: three blocks with shops and the plots where players build theirs.
# It is not in CENTRES nor in STREETS_Z because the traffic and the residents live by those lists.
NORTH=[(5,-102),(-55,-102),(65,-102),(-115,-102),(-115,-52),(-115,-2),(-115,48)]
BLOCKS=CENTRES+NORTH
# Vila do Rio, in the south-west of the Valley: six blocks of four plots, three streets and the way down from the road.
VILLAGE=[(228,90),(276,90),(228,112),(276,112),(228,134),(276,134)]
VILLAGE_STREETS,VILLAGE_CROSS,VILLAGE_STATION=[98,120,142],252,39
# Jardim Aurora, north of the road and up to the hills, made like the village (6.0).
JARDIM=[(228,-64),(276,-64),(228,-86),(276,-86),(228,-108),(276,-108)]
JARDIM_STREETS=[-56,-78,-100]
PLOTS=[(x+d,z) for x,z in NORTH+VILLAGE+JARDIM for d in (-15,-5,5,15)]
# The factories (tools/eco.py, game/eco.gd): the street, from the road to its end, and the eight places beside it.
FACTORY_STREET=[432,17,112]
FACTORIES=[(x,z) for z in (34,56,78,100) for x in (414,450)]
FACTORY=[9,6.5,10]              # half width, half depth, height
ECO_POST=[22,70]                # the environment post on the quay
STREETS_X=[-85,-25,35,95]
STREETS_Z=[-87,-37,13,63]
ROADS_Z=STREETS_Z+[-137]
ROADS_X=STREETS_X+[-145]
LANES_X,LANES_Z=sorted(ROADS_X),sorted(ROADS_Z)      # where the moving traffic drives, evenly spaced
NAMES=[
    'Padaria Sol','Mercado Maré','Café Aurora','Oficina Sul','Clínica','Farmácia','Bistrô','Livraria','Ateliê',
    'Hotel Farol','Correios','Banco','Escola','Pousada','Galeria','Museu','Restaurante','Florista',
    'Marina','Prefeitura','Teatro','Construção','Sorveteria','Academia','Ótica','Posto Médico','Praia Clube']
STORES=[]
for i,(x,z) in enumerate(CENTRES):
    for j in range(3):
        STORES.append([x+(j-1)*16,z-24,NAMES[i*3+j],1+(i*5+j*3)%4])
# Promenades and the square leave enough room for public activities.
for i,(x,z) in enumerate(CENTRES[4:]):
    for j in range(3):
        STORES.append([x+(j-1)*16,z-2,['Cinema','Café Central','Delegacia','Papelaria','Hotel Azul','Lanchonete','Esportes','Oceano','Madeireira','Cantina','Loja Verde','Confeitaria','Jardim','Pastelaria','Restaurante Mar'][i*3+j],2+(j+i)%3])
for i,(x,z) in enumerate(NORTH):
    for j in range(3):
        STORES.append([x+(j-1)*16,z-24,['Café Norte','Mercado Novo','Oficina Norte','Galeria Nova','Café do Morro','Academia Norte','Sebo Serrano','Viveiro','Doceria Lua','Padaria do Oeste','Mercado do Poente','Oficina Poente','Galeria do Mar','Café da Serra','Academia Oeste','Livraria Poente','Jardim do Oeste','Casa do Bolo','Ateliê de Arte','Café Mirante','Empório do Oeste'][i*3+j],1+(i*2+j)%3])
BENCHES=[(x+d,z-13) for x,z in BLOCKS for d in (-11,11)]
TREES=[(x+d,z-15) for x,z in CENTRES for d in (-20,-11,11,20)]
TREES+=[(x+d,z+1) for x,z in CENTRES for d in (-22,22)]
# Nobody plants with a ruler: each one is moved a little, away from the benches and from where people walk.
import random
_r=random.Random(77)
TREES=[(round(x+_r.uniform(-1.5,1.5),2),round(z+_r.uniform(-.7,.15),2)) if i<36 else (round(x-math.copysign(_r.uniform(0,.9),x-min((c[0] for c in CENTRES),key=lambda c:abs(c-x))),2),round(z+_r.uniform(-1.8,1.5),2)) for i,(x,z) in enumerate(TREES)]
TREES+=[(x+d+_r.uniform(-1,1),z-15+_r.uniform(-.6,.1)) for x,z in NORTH for d in (-20,-11,11,20)]
TREES=[(round(x,2),round(z,2)) for x,z in TREES]
LIGHTS=[(x+d,z+8.5) for x,z in CENTRES for d in (-18,0,18)]
LIGHTS+=[(x+5.4,z+d) for x in STREETS_X for z in STREETS_Z[:-1] for d in (14,35)]
LIGHTS+=[(x+d,z+8.5) for x,z in NORTH for d in (-18,0,18)]+[(x+5.4,-137+d) for x in STREETS_X for d in (14,35)]+[(-139.6,z+d) for z in ROADS_Z if z<60 for d in (14,35)]
# Small things to do in the squares (tools/street.py, game/street.gd): a guitar player in three of them,
# pigeons in all of the old ones and, now and then, somebody who dropped the shopping.
MUSICIANS=[(BLOCKS[k][0]+4.2,BLOCKS[k][1]-10.4) for k in (0,4,8)]
PIGEONS=[(x-4.5,z-10.2) for x,z in BLOCKS]
DROPPED=[(x+.5,z-7.4) for x,z in BLOCKS]
# The Valley (tools/vale.py, game/vale.gd): east of the city, reached from the end of the street z=13 by a
# bridge over the bay and a tunnel under the hills.
VALE=[200,-130,480,160]        # x0, z0, x1, z1
ROAD=[104,13,460,4.2]          # the road: from x, along z, to x, half width
TUNEL=[156,200]
RIO=[318,16,47,8]              # the middle of the river is x = RIO[0]+RIO[1]*sin(z/RIO[2]); half width
PASSARELA=[100,2.4]            # the footbridge: z and half width
def river(z):return RIO[0]+RIO[1]*math.sin(z/RIO[2])
# Farms (tools/farm.py, game/farm.gd): the centres. Those north of the road open to the south.
FARMS=[[232,-30],[270,-30],[232,55],[368,-30],[408,-30],[368,55]]
STALL=[262,30]                 # the market of the Valley
FIELD=[284,36]                 # the field of the cooperative
def farm_spots(i):
    """Where each part of a farm is: gate, four beds, hens, cows, as (x, z, half width, half depth)."""
    x,z=FARMS[i]
    s=1 if z<ROAD[1] else -1
    return [(x,z+s*12,3.5,2.5)]+[(x+d,z+s*2,2.6,4.2) for d in (-9,-3,3,9)]+[(x+2,z-s*8,3,3),(x+9.5,z-s*8,3.5,3)]
def farm_houses():
    """Boxes nobody walks through: (x, z, half width, half depth)."""
    return [(x-9,z-(1 if z<ROAD[1] else -1)*8,3.2,2.7) for x,z in FARMS]
# The hill with the lookout, the climbing wall, the camp and the fishing spots (tools/mount.py, game/mount.gd).
MORRO=[422,-88,38,7,12]        # x, z, radius, radius of the flat top, height
TRILHA=[[422,-46],[398,-70],[399,-104],[443,-103],[422,-88]]
PAREDE=[456,-36,4,3]           # the climbing wall: x, z, half width, half depth
CAMP_FIRE=[350,119]
TENTS=[[344,113],[356,113],[344,125],[356,125]]
PESCA=[[round(river(z)+9.0,1),z] for z in (-60,75,128)]
def morro_height(x,z):
    """The height of the ground there; game/mount.gd draws the same."""
    cx,cz,r,top,high=MORRO
    t=max(0.0,min(1.0,(r-math.hypot(x-cx,z-cz))/(r-top)))
    return high*t*t*(3-2*t)
# The airstrip of the Valley (tools/airfield.py, game/airfield.gd): strip as x, z, half length, half width.
RUNWAY=[414,144,62,6]
HANGAR=[463,126,6,4]
AIR_DESK=[452,128]
def _woods():
    # The airstrip stays clear.
    strip=lambda x,z:abs(x-RUNWAY[0])<RUNWAY[2]+5 and abs(z-RUNWAY[1])<RUNWAY[3]+5 or math.hypot(x-HANGAR[0],z-HANGAR[1])<13
    rng=random.Random(5107)
    out=[]
    while len(out)<110:
        x,z=round(rng.uniform(VALE[0]+8,VALE[2]-4),1),round(rng.uniform(VALE[1]+4,VALE[3]-4),1)
        if any(abs(x-a)<18 and abs(z-b)<17 for a,b in FARMS+[STALL,FIELD]):continue
        if strip(x,z):continue
        if math.hypot(x-MORRO[0],z-MORRO[1])<MORRO[2]+3 or math.hypot(x-PAREDE[0],z-PAREDE[1])<9 or math.hypot(x-CAMP_FIRE[0],z-CAMP_FIRE[1])<16 or any(math.hypot(x-a,z-b)<6 for a,b in PESCA+TRILHA[:1]):continue
        if abs(z-ROAD[1])<10 or abs(x-river(z))<RIO[3]+4 or math.hypot(x-440,z-13)<20 or abs(z-PASSARELA[0])<6:continue
        if all((x-a)**2+(z-b)**2>36 for a,b in out):out.append((x,z))
    return out
# The village and the way to it stay clear.
VALE_TREES=[t for t in _woods() if not (202<t[0]<302 and (t[1]>76 or t[1]<-47) or abs(t[0]-VILLAGE_CROSS)<7 or 398<t[0]<466 and 17<t[1]<114)]
# Where somebody can plant a tree: the northern blocks, both sides of the road and the streets of the Jardim.
SEEDS=[(x+d,z+1) for x,z in NORTH for d in (-22,22)]
SEEDS+=[(x,ROAD[1]+s*8.5) for x in range(212,470,11) for s in (-1,1) if abs(x-river(ROAD[1]))>18 and abs(x-VILLAGE_CROSS)>8 and abs(x-FACTORY_STREET[0])>8 and abs(x-440)>13]
SEEDS+=[(VILLAGE_CROSS+k,z+5.6) for z in JARDIM_STREETS for k in (-44,-28,-10,10,28,44)]
SEEDS=[(round(x,2),round(z,2)) for x,z in SEEDS]
KINDS="cafe market cafe garage clinic market cafe books fashion lobby office office books lobby gallery gallery cafe garden lobby office cinema market cafe gym market clinic gym cinema cafe police books lobby cafe gym gallery garage cafe garden cafe garden cafe cafe cafe market garage gallery cafe gym books garden cafe cafe market garage gallery cafe gym books garden cafe gallery cafe market".split()
assert len(KINDS)==len(STORES)
# Where building materials are sold.
SUPPLY=[j for j,s in enumerate(STORES) if s[2] in ('Construção','Madeireira')]
for j in SUPPLY:KINDS[j]='build'
assert len(SUPPLY)==2
# Things on the pavements: [model of game/objects.gd, x, z, turn, radius of what stops people, size].
# The residents walk along x=+-23.6 and z=-29.3, -18 and 9.3 of each block (EDGES in routine.py): keep those free.
OBJECTS=[]
for i,(x,z) in enumerate(BLOCKS):
    a=1 if i%2 else -1
    OBJECTS+=[['hidrante',x+25.2*a,z-6,1.57*a,.24,1],['lixeira',x+25.2,z-13.2,1.57,.36,.95],['lixeira',x-25.2,z-16.5,-1.57,.36,.95],
              ['lixeira',x+12.75*a,z-13,0,.34,.95],['jardineira',x+25.2,z-24,1.57,.4,1],['jardineira',x-25.2,z-9.5,1.57,.4,1],
              ['caixa_fibra',x-25.25*a,z+4.6,-1.57*a,.42,1]]
for i,(x,z,_,_) in enumerate(STORES):
    if i%3<2:
        # The alley between two shops, against the wall of the second.
        w=x+9.1
        OBJECTS+=[['caixa_luz',w+.1,z+2.2,-1.57,.3,1]]
        if i%2:OBJECTS+=[['lixeira',w-.05,z-.2,-1.57,.36,.95],['saco',w,z-.95,i*1.1,.26,1],['saco',w-.1,z-1.5,i*2.3,.24,.85]]
        else:OBJECTS+=[['papelao',w,z-.6,i*.9,.24,1.15],['papelao',w-.04,z-1.2,i*1.7,.24,1],['saco',w,z-1.9,i*.7,.26,1]]
    if KINDS[i]=='cafe':
        for d in (-3.6,3.6):OBJECTS+=[['mesa',x+d,z+7.3,0,.36,1],['cadeira',x+d-.72,z+7.3,1.57,.26,1],['cadeira',x+d+.72,z+7.3,-1.57,.26,1]]
for k in (0,4,8):OBJECTS.append(['carrinho',CENTRES[k][0]-7.2,CENTRES[k][1]-11.2,0,.9,1])
OBJECTS=[[n,round(x,2),round(z,2),round(t,2),r,s] for n,x,z,t,r,s in OBJECTS]
ROOMS=[]
for kind in KINDS:
    fixtures=[['counter',0,-1.8,3.6,.95],['cabinet',0,-4.45,5.1,.61]]
    if kind=='police':
        # The cell takes the back right corner. Prisoners are held by its bars.
        ROOMS.append(fixtures+[['bars',4.3,-1.2,3.0,.1],['barside',2.8,-2.75,.1,3.0],['cot',5.25,-3.3,.8,1.9],
            ['sofa',-3.92,1.52,2.62,1.4],['plant',-5.33,3.84,.69,.69],['plant',5.33,3.84,.69,.69]])
        continue
    for d in (-1,1):
        fixtures+=[['plant',d*5.33,3.84,.69,.69]]
        if kind in ('market','books','garden'):
            fixtures+=[['shelf',d*3.66,z,2.88,.73] for z in (-2.15,.16,2.47)]
        elif kind in ('cafe','lobby','office','clinic'):
            fixtures+=[['table' if kind=='cafe' else 'sofa',d*3.92,z,2.62,1.4] for z in (-1.74,1.52)]
        elif kind=='build':
            fixtures+=[['lumber' if d<0 else 'bricks',d*4.25,-2.0,2.9 if d<0 else 2.3,1.1],['timber' if d<0 else 'cement',d*4.25,1.75,2.9 if d<0 else 2.3,1.1]]
        elif kind=='garage':
            fixtures+=[['bench',d*4.3,z,2.4,1.13] for z in (-2.2,1.85)]
        elif kind=='fashion':
            fixtures+=[['rack',d*3.83,z,2.5,.8] for z in (-1.95,.1,2.15)]
        elif kind=='gym':
            fixtures+=[['treadmill',d*3.81,z,1.21,2.2] for z in (-1.95,1.45)]
        elif kind=='cinema':
            fixtures+=[['seats',d*3.83,z,3.3,1] for z in (-.6,1.28,3.1)]
        else:
            fixtures+=[['sculpture',d*3.83,z,1.3,1.3] for z in (-1.95,1.53)]
    ROOMS.append(fixtures)
POLICE=KINDS.index('police')
BANK=next(j for j,s in enumerate(STORES) if s[2]=='Banco')
# The bank has a wide passage to the door of the vault, in the back wall.
ROOMS[BANK]=[i for i in ROOMS[BANK] if not (i[0]=='sofa' and i[1]>0 and i[2]<0)]+[['vault',4.1,-4.5,1.9,.36]]

# ---- the house. Metres from the lot centre; the street is towards +z.
# A line is a wall: x0,z0,x1,z1,thickness,build stage and openings [from,to,bottom,top,kind].
# Kinds: door (hinged leaf), arch (free passage), window. The first door is the entrance.
HIGH=2.75       # ceiling
RISE=3.1        # distance between floors of an apartment building
HOUSE=[-4.3,-6.5,4.3,2.3]
LINES=[
    [-4.3,2.3,4.3,2.3,.18,3,[[.8,2.7,.95,2.15,'window'],[3.7,4.9,0,2.15,'door'],[6.2,7.8,1.15,2.15,'window']]],
    [-4.3,-6.5,4.3,-6.5,.18,2,[[.9,2.3,1.15,2.15,'window'],[4.0,4.6,1.6,2.15,'window'],[6.4,7.7,1.05,2.15,'window']]],
    [-4.3,-6.5,-4.3,2.3,.18,2,[[5.5,7.3,.95,2.15,'window']]],
    [4.3,-6.5,4.3,2.3,.18,2,[[.9,2.2,1.05,2.15,'window'],[3.6,4.1,1.5,2.15,'window']]],
    [1.1,-2.0,1.1,2.3,.12,3,[[.7,2.9,0,2.35,'arch']]],
    [-4.3,-2.0,4.3,-2.0,.12,3,[[3.2,4.6,0,2.35,'arch']]],
    [-4.3,-3.25,4.3,-3.25,.12,3,[[1.8,2.8,0,2.12,'door'],[3.8,4.8,0,2.12,'door'],[6.0,7.0,0,2.12,'door']]],
    [-1.1,-6.5,-1.1,-3.25,.12,3,[]],
    [1.1,-6.5,1.1,-3.25,.12,3,[]],
]
def solids(lines,names):
    """Doors [x,z,width,name,axis] and collision boxes [x,z,half width,half depth,build stage] of a plan.
    Axis 0 is a door in a wall along x, axis 1 in a wall along z."""
    doors,walls=[],[]
    for x0,z0,x1,z1,t,stage,holes in lines:
        along=x1!=x0
        at,end=0,(x1-x0) if along else (z1-z0)
        for a,b,y0,y1,kind in holes+[[end,end,0,0,'']]:
            if kind=='window':continue
            if a-at>.01:
                m=(at+a)/2
                h=(a-at)/2
                walls.append([x0+m,z0,h,t/2,stage] if along else [x0,z0+m,t/2,h,stage])
            if kind=='door':
                m=(a+b)/2
                doors.append([round(x0+m,3) if along else x0,z0 if along else round(z0+m,3),round(b-a,3),names[len(doors)],0 if along else 1])
            at=b
    return doors,walls
DOORS,WALLS=solids(LINES,['Porta de casa','Quarto','Banheiro','Quarto 2'])
ZONES=[['sala',-4.3,-2.0,1.1,2.3],['cozinha',1.1,-2.0,4.3,2.3],['corredor',-4.3,-3.25,4.3,-2.0],
       ['quarto',-4.3,-6.5,-1.1,-3.25],['banheiro',-1.1,-6.5,1.1,-3.25],['quarto2',1.1,-6.5,4.3,-3.25]]
LIFT=[-4.2,-2.62]       # lift doors at the end of the corridor
# id: models as name,x,z,quarter turns,height,box width,box depth. A zero box does not block.
ITEMS={
    'cama':[['bed',-3.18,-5.5,1,0,2.1,1.68],['nightstand',-4.0,-4.42,1,0,.4,.44]],
    'cozinha':[['kitchen',3.9,-.53,-1,0,.66,2.74],['fridge',3.88,1.25,-1,0,.72,.74]],
    'chuveiro':[['shower',.52,-5.88,0,0,1.0,1.02],['toilet',-.62,-6.02,0,0,.42,.72],['vanity',-.77,-4.62,1,0,.5,.9]],
    'tv':[['tv',-2.9,-1.7,0,0,1.8,.44]],
    'estante':[['bookshelf',.86,1.62,-1,0,.34,1.0]],
    'planta':[['plant',-3.85,-1.05,0,0,.36,.36]],
    'sofa':[['sofa',-2.9,1.62,2,0,2.15,.92],['coffee_table',-2.9,.2,0,0,1.05,.55]],
    'mesa':[['dining',2.12,1.22,1,0,1.3,1.35]],
    'guarda_roupa':[['wardrobe',-3.36,-3.63,2,0,1.72,.6]],
    'escrivaninha':[['desk',1.5,-4.95,1,0,.7,1.25]],
    'cama2':[['bed_single',3.16,-5.85,-1,0,2.04,1.1]],
    'lavadora':[['washer',3.9,-2.62,-1,0,.62,.62]],
    'tapete':[['rug',-2.9,.1,0,0,0,0]],
    'quadro':[['picture',1.1,-3.19,0,1.55,0,0],['picture',-4.2,-5.5,1,1.75,0,0]],
    'luminaria':[['floor_lamp',-1.35,1.92,0,0,.3,.3]],
}
FULL=['cama','cozinha','chuveiro','tv','sofa','mesa','guarda_roupa','cama2','estante','tapete','quadro','luminaria','planta','escrivaninha']
# ---- other plans for houses. Same outer box and front as the first one. Buildings only use the first.
SUITE_PLAN=[
    LINES[0],
    [-4.3,-6.5,4.3,-6.5,.18,2,[[4.6,5.3,1.15,2.15,'window'],[6.5,7.7,1.05,2.15,'window']]],
    [-4.3,-6.5,-4.3,2.3,.18,2,[[1.3,2.5,1.15,2.15,'window'],[5.5,7.3,.95,2.15,'window']]],
    [4.3,-6.5,4.3,2.3,.18,2,[[.9,2.2,1.05,2.15,'window'],[3.9,4.4,1.5,2.15,'window'],[6.7,8.1,.95,2.15,'window']]],
    [1.2,-6.5,1.2,2.3,.12,3,[[2.1,3.0,0,2.12,'door'],[5.55,6.45,0,2.12,'door']]],
    [-4.3,-1.9,1.2,-1.9,.12,3,[[2.9,5.2,0,2.35,'arch']]],
    [1.2,-1.3,4.3,-1.3,.12,3,[[.3,1.1,0,2.12,'door']]],
    [1.2,-3.3,4.3,-3.3,.12,3,[]],
]
OPEN_PLAN=[
    LINES[0],
    [-4.3,-6.5,4.3,-6.5,.18,2,[[1.1,2.5,1.15,2.15,'window'],[4.7,5.3,1.6,2.15,'window'],[6.8,8.0,1.05,2.15,'window']]],
    [-4.3,-6.5,-4.3,2.3,.18,2,[[5.5,7.3,.95,2.15,'window']]],
    [4.3,-6.5,4.3,2.3,.18,2,[[.9,2.2,1.05,2.15,'window'],[3.9,4.4,1.5,2.15,'window']]],
    [-4.3,-3.0,4.3,-3.0,.12,3,[[2.4,3.3,0,2.12,'door'],[4.5,5.3,0,2.12,'door'],[6.3,7.2,0,2.12,'door']]],
    [-.3,-6.5,-.3,-3.0,.12,3,[]],
    [1.7,-6.5,1.7,-3.0,.12,3,[]],
]
PLANS=[
    dict(name='Clássica',lines=LINES,doors=DOORS,walls=WALLS,zones=ZONES,items=ITEMS),
    dict(name='Suíte',lines=SUITE_PLAN,
        zones=[['sala',-4.3,-1.9,1.2,2.3],['cozinha',-4.3,-6.5,1.2,-1.9],['quarto',1.2,-1.3,4.3,2.3],['banheiro',1.2,-3.3,4.3,-1.3],['quarto2',1.2,-6.5,4.3,-3.3]],
        items={
            'cama':[['bed',3.16,.9,-1,0,2.1,1.68],['nightstand',4.0,1.98,-1,0,.4,.44]],
            'cozinha':[['kitchen',-2.0,-6.07,0,0,2.74,.66],['fridge',-.2,-6.04,0,0,.74,.72]],
            'chuveiro':[['shower',3.7,-2.72,0,0,1.0,1.02],['toilet',2.55,-2.87,0,0,.42,.72],['vanity',1.78,-2.98,0,0,.9,.5]],
            'tv':[['tv',-2.9,-1.6,0,0,1.8,.44]],
            'estante':[['bookshelf',.96,1.55,-1,0,.34,1.0]],
            'planta':[['plant',-3.85,-.95,0,0,.36,.36]],
            'sofa':ITEMS['sofa'],
            'mesa':[['dining',-1.9,-3.75,1,0,1.3,1.35]],
            'guarda_roupa':[['wardrobe',3.35,-.94,0,0,1.72,.6]],
            'escrivaninha':[['desk',3.2,-3.72,2,0,1.25,.7]],
            'cama2':[['bed_single',3.16,-5.85,-1,0,2.04,1.1]],
            'lavadora':[['washer',-3.9,-3.2,1,0,.62,.62]],
            'tapete':ITEMS['tapete'],
            'quadro':[['picture',-4.2,-2.6,1,1.55,0,0],['picture',1.92,-6.4,0,1.75,0,0]],
            'luminaria':ITEMS['luminaria'],
        }),
    dict(name='Integrada',lines=OPEN_PLAN,
        zones=[['sala',-4.3,-3.0,1.1,2.3],['cozinha',1.1,-3.0,4.3,2.3],['quarto',-4.3,-6.5,-.3,-3.0],['banheiro',-.3,-6.5,1.7,-3.0],['quarto2',1.7,-6.5,4.3,-3.0]],
        items={
            'cama':[['bed',-2.5,-5.34,0,0,1.68,2.1],['nightstand',-3.6,-6.17,0,0,.44,.4]],
            'cozinha':ITEMS['cozinha'],
            'chuveiro':[['shower',1.12,-5.88,0,0,1.0,1.02],['toilet',.15,-6.02,0,0,.42,.72],['vanity',1.37,-4.3,-1,0,.5,.9]],
            'tv':[['tv',-3.2,-2.7,0,0,1.8,.44]],
            'estante':[['bookshelf',-4.02,1.6,1,0,.34,1.0]],
            'planta':[['plant',-.4,-2.72,0,0,.36,.36]],
            'sofa':[['sofa',-3.0,.6,2,0,2.15,.92],['coffee_table',-3.0,-.8,0,0,1.05,.55]],
            'mesa':[['dining',1.75,1.0,1,0,1.3,1.35]],
            'guarda_roupa':[['wardrobe',-3.9,-4.0,1,0,.6,1.72]],
            'escrivaninha':[['desk',3.84,-4.1,-1,0,.7,1.25]],
            'cama2':[['bed_single',3.16,-5.85,-1,0,2.04,1.1]],
            'lavadora':[['washer',3.9,-2.62,-1,0,.62,.62]],
            'tapete':[['rug',-3.0,-.8,0,0,0,0]],
            'quadro':[['picture',1.5,-2.94,0,1.55,0,0],['picture',-4.2,-5.6,1,1.75,0,0]],
            'luminaria':[['floor_lamp',-1.5,.9,0,0,.3,.3]],
        }),
]
for _p,_names in zip(PLANS[1:],(['Porta de casa','Quarto 2','Quarto','Banheiro'],['Porta de casa','Quarto','Banheiro','Quarto 2'])):
    _p['doors'],_p['walls']=solids(_p['lines'],_names)
    assert set(_p['items'])==set(ITEMS)
TOWER=3         # the building style

def plan(lot):
    """The plan of a lot: what the owner drew, or one of PLANS. Upper floors always use the first one."""
    if lot['style']==TOWER:return PLANS[0]
    if lot.get('draw'):return draw.plan(lot['draw'])
    return PLANS[lot.get('plan',0)]

# A piece is written "cama.0": the furniture and its position in the list. lot['put'] keeps
# [x,z,quarter turns] of what the owner moved.
def spots(lot,k,moved=True):
    """Pieces of one furniture where they stand now: [model,x,z,turn,height,width,depth]."""
    out=[]
    for n,(model,x,z,turn,y,w,d) in enumerate(plan(lot)['items'][k]):
        at=lot.get('put',{}).get(f'{k}.{n}') if moved else None
        if at:
            if (at[2]-turn)%2:w,d=d,w
            x,z,turn=at
        out.append([model,x,z,turn,y,w,d])
    return out

# ---- hotel rooms, on top of the hotel. Metres from the shop centre, same format as LINES.
LAND=2500                               # price of a building lot
HOTELS=[[9,250],[13,150],[31,200]]      # shop and price of a stay
assert all(KINDS[j]=='lobby' for j,_ in HOTELS)
SUITE=10                                # first level number of a room
SUITE_Y=15.3                            # floor height
SUITE_DOOR=[1.75,-2.6]
SUITE_LINES=[
    [-3.2,4.35,3.2,4.35,.18,0,[[.5,1.8,.75,2.2,'window'],[2.55,3.85,.75,2.2,'window'],[4.6,5.9,.75,2.2,'window']]],
    [-3.2,-2.6,3.2,-2.6,.18,0,[[4.5,5.4,0,2.12,'door']]],
    [-3.2,-2.6,-3.2,4.35,.18,0,[]],
    [3.2,-2.6,3.2,4.35,.18,0,[]],
    [-3.2,-.2,-.5,-.2,.12,0,[]],
    [-.5,-2.6,-.5,-.2,.12,0,[[1.25,2.15,0,2.12,'arch']]],
]
SUITE_WALLS=[]
for x0,z0,x1,z1,t,_,holes in SUITE_LINES:
    along=x1!=x0
    at=0
    for a,b in [h[:2] for h in holes if h[4]=='arch']+[[(x1-x0)+(z1-z0)]*2]:
        if a-at>.01:
            m,h=(at+a)/2,(a-at)/2
            SUITE_WALLS.append([x0+m,z0,h,t/2] if along else [x0,z0+m,t/2,h])
        at=b
# The bed comes first: hotel.py uses it.
SUITE_ITEMS=[['bed',-2.08,1.7,1,0,2.1,1.68],['nightstand',-2.9,.55,1,0,.4,.44],['nightstand',-2.9,2.85,1,0,.4,.44],
    ['shower',-2.62,-1.98,0,0,1.0,1.02],['toilet',-1.42,-2.12,0,0,.42,.72],['vanity',-2.87,-.8,1,0,.5,.9],
    ['tv',2.94,2.02,-1,0,.44,1.8],['wardrobe',2.86,.2,-1,0,.6,1.72],['desk',2.8,3.6,-1,0,.7,1.25],
    ['rug',.35,1.7,0,0,0,0],['floor_lamp',-2.8,3.95,0,0,.3,.3],['picture',-3.08,1.7,1,1.6,0,0],['plant',1.3,3.95,0,0,.36,.36]]
# ---- floors with rooms, over the hotels and the clinics: a hallway, a lift and four rooms with doors and keys.
# Everybody in the same floor has the same level: SUITE + STORIES * place + storey.
FLOOR_AT=[j for j,_ in HOTELS]+[j for j,k in enumerate(KINDS) if k=='clinic']
WARD=len(HOTELS)                        # from this place on it is a hospital
STORIES=8
HALLWAY=[-8.2,-1.3,8.2,1.3]
BAYS=[[-3.35,3.9,1],[3.35,3.9,1],[3.35,-3.9,-1],[-3.35,-3.9,-1]]    # centre of each room and its sign: -1 is turned around
LIFT_SPOT=[-7.55,0]
DESK=[7.1,0,.8,1.7]                     # reception of the ward: x, z and box
# The hospital bed comes first: medic.py uses it.
WARD_ITEMS=[['hbed',-2.02,1.7,1,0,2.1,1.0],['nightstand',-2.9,2.75,1,0,.4,.44],['monitor',-2.85,.72,1,0,.4,.44],
    ['shower',-2.62,-1.98,0,0,1.0,1.02],['toilet',-1.42,-2.12,0,0,.42,.72],['vanity',-2.87,-.8,1,0,.5,.9],
    ['armchair',2.5,2.9,-1,0,.8,.8],['cabinet',2.95,.3,-1,0,.4,1.3],['picture',3.08,1.7,-1,1.6,0,0],['plant',1.3,3.95,0,0,.36,.36]]
FLOOR_WALLS=[]
for ox,oz,s in BAYS:
    for wx,wz,hw,hd in SUITE_WALLS:
        # The wall with the door is cut: the door itself opens (tools/floors.py).
        if hw>3:
            if wz<0:
                cut=[[-3.2,SUITE_DOOR[0]-.45],[SUITE_DOOR[0]+.45,3.2]]
                FLOOR_WALLS+=[[ox+s*(a+b)/2,oz+s*wz,(b-a)/2,hd] for a,b in cut]
                continue
        FLOOR_WALLS.append([ox+s*wx,oz+s*wz,hw,hd])
FLOOR_WALLS+=[[s*8.2,0,.09,1.4] for s in (-1,1)]+[[x,s*1.3,h,.09] for s in (-1,1) for x,h in ((-7.4,.86),(0,.2),(7.4,.86))]
# ---- the prison: an island of its own, far from the city. Metres from its centre.
PRISON=[700,-12]
EDGE=500                                # east of this x everything belongs to the prison
PRISON_LAND=[-46,-38,56,38]             # shore
FENCE=[-30,-25,30,25]
GATE=[30,2,2.2]                         # x, z and half width of the gate in the east fence
HOLE=[-30,19.5,1.0]                     # where the fence can be cut
PIER=[52,8]
CELL_W=3.0
CELLS=[[-26+CELL_W*i,-22,-23+CELL_W*i,-17.8] for i in range(8)]
PRISON_HIGH=3.3
# x0,z0,x1,z1 and openings [from,to] along the line
PRISON_LINES=[
    [-26,-22,8,-22,[]],[-26,-22,-26,-4,[]],[8,-22,8,-4,[[5.4,7.2]]],
    [-26,-4,8,-4,[[13.2,15.6]]],
    [-26,-14.6,8,-14.6,[[3.2,4.8],[13.6,16.4],[27.2,28.8]]],
    [-18,-14.6,-18,-4,[]],[-4,-14.6,-4,-4,[]],
    [-2,-22,-2,-17.8,[]],[-2,-17.8,8,-17.8,[[4.2,5.4]]],
]+[[-26+CELL_W*i,-22,-26+CELL_W*i,-17.8,[]] for i in range(1,8)]
CELL_DOOR=[1.7,.55]                     # centre from the left wall and half width
PRISON_ZONES=[['recepcao',-2,-22,8,-17.8],['corredor',-26,-17.8,8,-14.6],['chuveiros',-26,-14.6,-18,-4],['refeitorio',-18,-14.6,-4,-4],['oficina',-4,-14.6,8,-4]]
# name, x, z, quarter turns, box width, box depth
PRISON_ITEMS=[['bunk',-25.35+CELL_W*i,-20.75,0,.95,2.1] for i in range(8)]+[['toilet',-23.55+CELL_W*i,-21.6,0,.45,.6] for i in range(8)]
PRISON_ITEMS+=[['mess',x,z,0,2.5,1.5] for x in (-15,-9.5) for z in (-11.6,-7.8)]+[['food',-5.0,-9.4,0,1.0,4.2]]
PRISON_ITEMS+=[['workbench',x,z,0,2.4,1.0] for x in (-.6,4.8) for z in (-11.2,-7.2)]
PRISON_ITEMS+=[['spray',-25.4,-13.2+1.75*i,0,.3,.3] for i in range(5)]
PRISON_ITEMS+=[['desk',4.6,-20.2,0,2.4,.9],['phonebox',7.5,-16.2,0,.4,.6],
    ['weights',-20,8,0,1.6,1.9],['weights',-16.6,8,0,1.6,1.9],['hoop',22,14.0,0,.4,.4],['yardbench',-8,3.2,0,3.0,.6],['yardbench',2,3.2,0,3.0,.6],
    ['yardtable',-2,13,0,1.9,1.9],['yardtable',4,13,0,1.9,1.9],['beds',17,-13,0,8.0,1.6],['beds',17,-9,0,8.0,1.6],['booth',27.4,-4.6,0,2.6,2.6]]
TOWERS=[[-33.4,-28.4],[33.4,-28.4],[33.4,28.4],[-33.4,28.4]]
PRISON_WALLS=[]
for x0,z0,x1,z1,holes in PRISON_LINES:
    along=x1!=x0
    at=0
    for a,b in holes+[[(x1-x0)+(z1-z0)]*2]:
        if a-at>.01:
            m,h=(at+a)/2,(a-at)/2
            PRISON_WALLS.append([x0+m,z0,h,.11] if along else [x0,z0+m,.11,h])
        at=b
for i in range(8):
    # The bars of a cell, on both sides of its door.
    x0=-26+CELL_W*i
    for a,b in ((0,CELL_DOOR[0]-CELL_DOOR[1]),(CELL_DOOR[0]+CELL_DOOR[1],CELL_W)):PRISON_WALLS.append([x0+(a+b)/2,-17.8,(b-a)/2,.05])

# ---- the cameras of the city, watched at the police station: x, z, height, angle, tilt, name
CAMS=[[-20.2,17.6,5.2,-.8,-.32,'Avenida e calçadão'],[39.6,17.6,5.2,-.8,-.32,'Rua do porto'],[0.0,-27.0,5.4,3.14,-.34,'Padaria e mercado'],
    [-60.0,-27.2,5.4,3.14,-.34,'Rua do hotel'],[60.0,-77.2,5.4,3.14,-.34,'Teatro e praça'],[-50.0,33.0,5.4,.0,-.3,'Cinema e delegacia']]

# ---- the projection room of the cinemas, above the shop. Everybody with a ticket is in the same one.
CINE=5                                  # first level number
CINEMAS=[j for j,k in enumerate(KINDS) if k=='cinema']
HALL=[-6,-8,6,6]
HALL_HIGH=4.6
SCREEN=[0,-7.8,2.5,8.4,3.5]             # x, z, height of the centre, width, height
SEATS=[[(-3.85 if c<4 else .55)+1.1*(c%4),-2.2+1.45*r] for r in range(4) for c in range(8)]
HALL_DOOR=[-5.2,-6.2]
MACHINE=[0,5.05]
HALL_WALLS=[[0,-8,6,.1],[0,6,6,.1],[-6,-1,.1,7],[6,-1,.1,7],[-2.05,3.95,3.95,.08],[4.6,3.95,1.4,.08]]     # a door between 1.9 and 3.2
# ---- the courtroom above the city hall
COURT=7                                 # its level number
COURT_AT=KINDS.index('office')
COURT_ROOM=[-6,-8,6,6]
COURT_HIGH=4.4
# x, z, angle: judge, defendant, defence, prosecution and five jurors
COURT_SPOTS=[[0,-7.0,3.1416],[-3.2,-2.5,0],[-1.7,-2.5,0],[1.7,-2.5,0],[4.35,-4.9,1.5708],[4.35,-3.8,1.5708],[4.35,-2.7,1.5708],[5.35,-4.35,1.5708],[5.35,-3.25,1.5708]]
COURT_BOXES=[[0,-6.1,1.95,.42],[-2.45,-3.4,1.5,.35],[1.7,-3.4,1.0,.35],[3.6,-3.8,.08,1.95]]+[[x,z,.26,.26] for x,z,_ in COURT_SPOTS]+[[s*3.5,-.5,2.5,.06] for s in (-1,1)]+[[s*3.3,z,1.9,.3] for s in (-1,1) for z in (1.0,2.3,3.6)]
HALL_BOXES=[[x,z,.42,.36] for x,z in SEATS]+[[MACHINE[0],MACHINE[1],.55,.45],[-4.7,5.5,1.0,.35]]

# ---- the vault under the bank. Metres from the centre of the shop, like the courtroom.
VAULT=8                                 # its level number
VAULT_ROOM=[-5,-7,5,5]
VAULT_HIGH=3.2
BANK_DOOR=[4.1,-3.75]                   # where people stand to go down
BANK_GUARD=[2.75,3.45]                  # the guard of the hall, on the right of the entrance
BANK_FOLK=[[-2.0,.7],[-3.3,-.1],[2.3,.5]]    # customers
BANK_MATE=[-2.5,2.6]                    # the hired partner
VAULT_STAIRS=[3.9,4.1]
VAULT_EXIT=[-4.4,2.6]                   # service door that leads to the street behind
VAULT_DOOR=[0,-1,1.0]                   # the round door: x, z and half width
VAULT_PILES=[[x,z] for z in (-2.6,-4.2,-5.8) for x in (-3.9,3.9)]+[[-1.5,-6.2],[1.5,-6.2],[-1.5,-3.6],[1.5,-3.6]]
VAULT_WALLS=[[0,-7,5,.1],[0,5,5,.1],[-5,-1,.1,6],[5,-1,.1,6],[-3,-1,2,.22],[3,-1,2,.22]]
VAULT_BOXES=[[x,z,.62,.36] for x,z in VAULT_PILES]+[[-3.2,4.3,.9,.4]]

# ---- the bay: a wooden quay on the south shore, with a landing pad at its end
QUAY=[6,72,98,1.7]                      # x of the centre, from z, to z, half width
PAD=[6,104,6]                           # centre and half size
LIGHTHOUSE=[30,126,7,24]                # rocks in the bay: x, z, radius, height (light.gd)
PARK=[44,72,86,98]                      # the amusement pier: x0, z0, x1, z1 (park.py, fun.gd)
BAY=[-25,-37,184]                         # circle of water inside the mountains
COAST=[-161,-154,111,79.5]              # land inside it: x0, z0, x1, z1
# ---- the beach, west of the quay. The bottom goes down in a straight line from FLAT, the same in game/beach.gd.
BEACH=[-93,71,-4,122]                   # x0, z0, x1 and the rope of buoys
FLAT,SLOPE,SEA=82,.1,-.85               # where the slope begins, how steep it is and the level of the water
SURF=90.8                               # where the water begins
DEEP=103.8                              # from here on people swim
KIOSKS=[[-84,75.2],[-66,75.2],[-48,75.2],[-12,75.2]]
CHAIRS=[[x,82.6] for x in (-90,-83,-76,-69,-62,-55,-39,-34,-16,-9)]
BUOYS=[[-34,112],[-52,116],[-70,112]]   # the crossing goes around them
# Vehicles anybody can use besides the cars: kind, x, z, angle. Kinds: 1 motorbike, 2 bus, 3 boat, 4 helicopter, 5 ambulance, 6 police car.
RIDES=[[1,7,8.54,1.5708],[1,-53,8.54,1.5708],[1,67,8.54,1.5708],[1,7,-41.46,1.5708],[1,7,58.54,1.5708],
    [2,-90.1,-12,3.1416],[2,100.1,38,0],[3,9.05,84,0],[3,2.95,84,0],[3,9.05,92,0],[4,6,104,0],
    [5,-55,-32.4,1.5708],[5,65,17.6,1.5708],[6,-39.5,-41.46,1.5708],[6,-39.5,-32.4,1.5708],
    [7,2.5,4.9,1.5708],[7,-57.5,4.9,1.5708],[7,62.5,4.9,1.5708],[7,2.5,-45.1,1.5708],[7,2.5,54.9,1.5708],[7,-57.5,54.9,1.5708],
    [8,-71,67.9,1.5708],[8,55,67.9,1.5708],[8,82,-91.9,1.5708],
    [1,13,-91.46,1.5708],[1,56.4,-91.46,1.5708],[7,-57.5,-95.1,1.5708],[1,-63.6,-91.46,1.5708],[7,2.5,-95.1,1.5708],[7,62.5,-95.1,1.5708],
    [0,-123.6,8.54,1.5708],[0,-107,-91.46,1.5708],[0,-123.6,-41.46,1.5708],[1,-107,8.54,1.5708],[1,-107,58.54,1.5708],[7,-117.5,-45.1,1.5708],
    [9,360,144,-1.5708]]
# Bus stops on the outer kerb, in the order of the line.
STOPS=[[-89.6,38],[-55,67.6],[5,67.6],[65,67.6],[99.6,38],[430,8.4],[99.6,-12],[65,-91.6],[5,-91.6],[-55,-91.6],[-89.6,-12]]
# Looks of the drivers of the traffic, by car number (indexes of style.py). tools/riders.gd makes their bodies.
RIDERS=[[0,2,1,1,1,1,14,0,0,0],[1,1,5,3,2,0,3,1,2,0],[0,5,0,0,0,2,9,2,1,0],[1,4,3,0,1,0,10,0,3,0],[0,3,2,6,5,3,7,1,1,0],[1,6,4,1,0,0,13,3,2,0]]
STAGE=[11.6,-17.9,2.5,1.25]             # stage of the concerts: centre and half sizes
RACE=[[35,13],[95,13],[95,-37],[35,-37],[35,-87],[-25,-87],[-25,-37],[-85,-37],[-85,13],[-85,63],[-25,63],[-25,13],[-5,13]]
GRID=[-7,15]                            # start of the race
def deck(x,z):
    return abs(x-QUAY[0])<QUAY[3]-.15 and QUAY[1]-.2<=z<=QUAY[2]+.2 or abs(x-PAD[0])<PAD[2]-.2 and abs(z-PAD[1])<PAD[2]-.2 or PARK[0]+.25<x<PARK[2]-.25 and PARK[1]-.6<=z<PARK[3]-.25

if __name__=='__main__':
    import style
    out=Path(__file__).resolve().parents[1]/'game'/'plan.gd'
    with out.open('w',encoding='utf8') as f:
        f.write('extends RefCounted\n# Generated by tools/plan.py\n')
        for k in ('LIGHTHOUSE','JARDIM','JARDIM_STREETS','FACTORY_STREET','FACTORIES','FACTORY','ECO_POST','SEEDS','CENTRES','NORTH','BLOCKS','PLOTS','VILLAGE_STREETS','VILLAGE_CROSS','VILLAGE_STATION','ROADS_Z','ROADS_X','LOTS','SUPPLY','STREETS_X','STREETS_Z','LANES_X','LANES_Z','STORES','BENCHES','TREES','LIGHTS','OBJECTS','KINDS','ROOMS','POLICE','HIGH','RISE','HOUSE','PLANS','TOWER','LIFT','FULL','LAND','HOTELS','SUITE','SUITE_Y','SUITE_DOOR','SUITE_LINES','SUITE_ITEMS','FLOOR_AT','WARD','STORIES','HALLWAY','BAYS','LIFT_SPOT','DESK','WARD_ITEMS','PRISON','EDGE','PRISON_LAND','FENCE','GATE','HOLE','PIER','CELLS','CELL_W','CELL_DOOR','PRISON_HIGH','PRISON_LINES','PRISON_ZONES','PRISON_ITEMS','TOWERS','CAMS','CINE','CINEMAS','HALL','HALL_HIGH','SCREEN','SEATS','HALL_DOOR','MACHINE','HALL_WALLS','COURT','COURT_AT','COURT_ROOM','COURT_HIGH','COURT_SPOTS','BANK','VAULT','VAULT_ROOM','VAULT_HIGH','BANK_DOOR','BANK_GUARD','BANK_FOLK','BANK_MATE','VAULT_STAIRS','VAULT_EXIT','VAULT_DOOR','VAULT_PILES','QUAY','PAD','PARK','BAY','COAST','BEACH','FLAT','SLOPE','SEA','SURF','DEEP','KIOSKS','CHAIRS','BUOYS','RIDES','RIDERS','STOPS','STAGE','RACE','GRID','MUSICIANS','PIGEONS','DROPPED','VALE','ROAD','TUNEL','RIO','PASSARELA','VALE_TREES','FARMS','STALL','FIELD','MORRO','TRILHA','PAREDE','CAMP_FIRE','TENTS','PESCA','RUNWAY','HANGAR','AIR_DESK'):
            f.write('const '+k+' = '+json.dumps(globals()[k],ensure_ascii=False)+'\n')
        f.write('const TEMPLATES = '+json.dumps(draw.TEMPLATES,ensure_ascii=False)+'\n')
        f.write('const SHOP_TEMPLATES = '+json.dumps(draw.SHOP_TEMPLATES,ensure_ascii=False)+'\n')
        # Clothes and hairstyles shared with the client.
        for k in ('SLOTS','CLOSET','SHOP'):
            f.write('const '+k+' = '+json.dumps(getattr(style,k),ensure_ascii=False)+'\n')
