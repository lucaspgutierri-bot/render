"""The floor plan a player draws: 16 x 16 squares painted with rooms, plus openings in the walls.

A drawing is a text: 256 letters (rows from the back to the street) and, after a bar, openings of four
characters: kind (d door, a wide passage, w window), axis (0 wall along x, 1 along z), line and position,
both in base 17. An opening is centred on a corner of the grid and is two squares wide at most.
game/plan_ui.gd edits it. The server turns it into walls, doors and places of furniture (wire()), and
game/homes.gd builds what it receives, as it does with PLANS.
"""
import itertools,json,re
from functools import lru_cache

N=16
X0,Z0,X1,Z1=-4.3,-6.5,4.3,2.3
CW,CD=(X1-X0)/N,(Z1-Z0)/N
DIGITS='0123456789abcdefg'
ROOMS=dict(s='sala',c='cozinha',q='quarto',b='banheiro',r='quarto2',h='corredor')
LABELS=dict(s='a sala',c='a cozinha',q='o quarto',b='o banheiro',r='o quarto 2',h='o corredor')
DOORS=dict(s='Sala',c='Cozinha',q='Quarto',b='Banheiro',r='Quarto 2',h='Corredor')
# The shops of the players: the same squares with other rooms (plots.py).
SHOP_LABELS=dict(s='o salão',c='o estoque',q='o escritório',b='o banheiro')
SHOP_DOORS=dict(s='Salão',c='Estoque',q='Escritório',b='Banheiro')
PRIVATE='bqrchs'            # a door is named after the most private of its two rooms
# Just inside the entrance one room is needed for whoever arrives: columns 6 to 9, rows 11 to 15.
HALL=[(i,j) for j in range(11,16) for i in range(6,10)]
FORM=re.compile(r'[scqbrh]{256}(?:\|(?:[daw][01][0-9a-g][1-9a-f])*)?')
MOST=60
WIDE=dict(d=.86,a=2*CW,w=1.0)
# Each piece facing the street, with its back to the rear wall: model, height, width, depth.
PIECES={
    'cama':[('bed',0,1.68,2.1),('nightstand',0,.44,.4)],
    'cozinha':[('kitchen',0,2.74,.66),('fridge',0,.74,.72)],
    'chuveiro':[('shower',0,1.0,1.02),('toilet',0,.42,.72),('vanity',0,.9,.5)],
    'tv':[('tv',0,1.8,.44)],
    'estante':[('bookshelf',0,1.0,.34)],
    'planta':[('plant',0,.36,.36)],
    'sofa':[('sofa',0,2.15,.92),('coffee_table',0,1.05,.55)],
    'mesa':[('dining',0,1.35,1.3)],
    'guarda_roupa':[('wardrobe',0,1.72,.6)],
    'escrivaninha':[('desk',0,1.25,.7)],
    'cama2':[('bed_single',0,1.1,2.04)],
    'lavadora':[('washer',0,.62,.62)],
    'tapete':[('rug',0,0,0)],
    'quadro':[('picture',1.55,0,0),('picture',1.75,0,0)],
    'luminaria':[('floor_lamp',0,.3,.3)],
}

def split(text):
    cells,_,rest=text.partition('|')
    return cells,sorted((rest[k],int(rest[k+1]),DIGITS.index(rest[k+2]),DIGITS.index(rest[k+3])) for k in range(0,len(rest),4))

def at(cells,i,j):return cells[j*N+i] if 0<=i<N and 0<=j<N else '.'

def beside(cells,axis,line,pos):
    """The rooms on both sides of an opening, or None when it does not lie in one straight wall."""
    if axis:a,b,c,d=at(cells,line-1,pos-1),at(cells,line-1,pos),at(cells,line,pos-1),at(cells,line,pos)
    else:a,b,c,d=at(cells,pos-1,line-1),at(cells,pos,line-1),at(cells,pos-1,line),at(cells,pos,line)
    return (a,c) if a==b and c==d and a!=c else None

def parts(cells):
    """Number of the room each square belongs to. Two bedrooms with the same letter are two rooms."""
    out=[-1]*(N*N)
    count=0
    for first in range(N*N):
        if out[first]>=0:continue
        out[first]=count
        todo=[first]
        while todo:
            k=todo.pop()
            i,j=k%N,k//N
            for a,b in ((i+1,j),(i-1,j),(i,j+1),(i,j-1)):
                if 0<=a<N and 0<=b<N and out[b*N+a]<0 and cells[b*N+a]==cells[k]:
                    out[b*N+a]=count
                    todo.append(b*N+a)
        count+=1
    return out,count

def wrong(text,shop=False):
    LABELS=SHOP_LABELS if shop else globals()['LABELS']
    """Why a drawing cannot be built, or ''."""
    if not isinstance(text,str) or len(text)>257+4*MOST or not FORM.fullmatch(text):return 'Desenho inválido.'
    cells,holes=split(text)
    if len({at(cells,i,j) for i,j in HALL})>1:return 'A entrada precisa ficar em um cômodo só.'
    if shop and set(cells)-set(LABELS):return 'Desenho inválido.'
    if shop and at(cells,*HALL[0])!='s':return 'Quem entra precisa chegar no salão.'
    for k in 'sc' if shop else 'scqb':
        if k not in cells:return f'Falta {LABELS[k]}.'
    for j in range(N):
        for i in range(N):
            k=at(cells,i,j)
            if not any(all(at(cells,i+a+u,j+b+v)==k for u in (0,1) for v in (0,1)) for a in (-1,0) for b in (-1,0)):
                return f'Tem um pedaço estreito demais: {LABELS[k][2:]}. Use pelo menos dois quadrados de largura.'
    if sum(h[0]=='d' for h in holes)>12:return 'Use no máximo 12 portas.'
    number,count=parts(cells)
    near={k:set() for k in range(count)}
    last={}
    for kind,axis,line,pos in sorted(holes,key=lambda h:h[1:]):
        sides=beside(cells,axis,line,pos)
        if not sides:return 'Uma abertura ficou fora da parede.'
        outer='.' in sides
        if outer!=(kind=='w'):return 'Janelas ficam nas paredes de fora; portas e passagens, nas de dentro.'
        if axis==0 and line==N and 6<=pos<=10:return 'A porta da rua fica no meio da frente.'
        before=last.get((axis,line))
        if before and pos-before[1]<(1 if kind==before[0]=='a' else 2):return 'Duas aberturas ficaram uma em cima da outra.'
        last[axis,line]=(kind,pos)
        if not outer:
            a,b=((line-1,pos),(line,pos)) if axis else ((pos,line-1),(pos,line))
            a,b=number[a[1]*N+a[0]],number[b[1]*N+b[0]]
            near[a].add(b)
            near[b].add(a)
    seen,todo={number[HALL[0][1]*N+HALL[0][0]]},[number[HALL[0][1]*N+HALL[0][0]]]
    while todo:
        for k in near[todo.pop()]-seen:
            seen.add(k)
            todo.append(k)
    for k in range(count):
        if k not in seen:return f'Não dá para chegar: ponha uma porta para {LABELS[cells[number.index(k)]]}.'
    return ''

def openings(cells,holes,axis,line,start):
    """Openings of one wall as [from,to,bottom,top,kind], measured from its start. Passages side by side join."""
    size=CD if axis else CW
    out=[]
    for kind,a,l,pos in holes:
        if a!=axis or l!=line:continue
        w=2*size if kind=='a' else WIDE[kind]
        c=pos*size-start
        if kind=='w':
            small='b' in beside(cells,axis,line,pos)
            out.append([c-(.3 if small else w/2),c+(.3 if small else w/2),1.55 if small else 1.0,2.15,'window'])
        elif kind=='d':out.append([c-w/2,c+w/2,0,2.12,'door'])
        else:out.append([c-w/2,c+w/2,0,2.35,'arch'])
    out.sort()
    joined=[]
    for h in out:
        if joined and h[4]=='arch'==joined[-1][4] and h[0]<joined[-1][1]+.01:joined[-1][1]=h[1]
        else:joined.append(h)
    return [[round(h[0],3),round(h[1],3)]+h[2:] for h in joined]

def tiles(cells,holes):
    """Tiled walls of the bathrooms: [x,z,length,axis,side,height], without the openings."""
    out=[]
    for axis in (0,1):
        size=CD if axis else CW
        for line in range(N+1):
            for side in (-1,1):
                def wet(n):
                    if not 0<=n<N:return False
                    me,other=(at(cells,line,n),at(cells,line-1,n)) if axis else (at(cells,n,line),at(cells,n,line-1))
                    if side<0:me,other=other,me
                    return me=='b'!=other
                k=0
                while k<N:
                    if not wet(k):
                        k+=1
                        continue
                    first=k
                    while wet(k):k+=1
                    a,b=first*size+.07,k*size-.07
                    here=[h for h in openings(cells,holes,axis,line,0) if a<(h[0]+h[1])/2<b]
                    at_=a
                    for h in here+[[b,b,0,0,'']]:
                        for u,v,tall in ((at_,h[0],2.1),(h[0],h[1],h[2] if h[4]=='window' else 0)):
                            if v-u>.03 and tall:
                                m=(u+v)/2
                                x,z=(X0+line*CW,Z0+m) if axis else (X0+m,Z0+line*CD)
                                out.append([round(x,3),round(z,3),round(v-u,3),axis,side,tall])
                        at_=h[1]
    return out

@lru_cache(512)
def build(text,shop=False):
    """Walls, doors and rooms of a drawing, in the format of PLANS in plan.py."""
    from plan import solids
    cells,holes=split(text)
    front=openings(cells,holes,0,N,0)
    lines=[[X0,Z1,X1,Z1,.18,3,sorted(front+[[3.7,4.9,0,2.15,'door']])],
           [X0,Z0,X1,Z0,.18,2,openings(cells,holes,0,0,0)],
           [X0,Z0,X0,Z1,.18,2,openings(cells,holes,1,0,0)],
           [X1,Z0,X1,Z1,.18,2,openings(cells,holes,1,N,0)]]
    names=['Porta da loja' if shop else 'Porta de casa']
    DOORS=SHOP_DOORS if shop else globals()['DOORS']
    if shop:
        # Shop windows go almost down to the floor.
        for h in lines[0][6]:
            if h[4]=='window':h[2:4]=[.42,2.3]
    for axis in (0,1):
        size=CD if axis else CW
        for line in range(1,N):
            k=0
            while k<N:
                def wall(n):return n<N and (at(cells,line-1,n)!=at(cells,line,n) if axis else at(cells,n,line-1)!=at(cells,n,line))
                if not wall(k):
                    k+=1
                    continue
                first=k
                while wall(k):k+=1
                # Walls along x close the corners.
                a=first*size-(.06 if first and not axis else 0)
                b=k*size+(.06 if k<N and not axis else 0)
                mine=[h for h in holes if first<h[3]<k]
                row=[X0+line*CW,Z0+a,X0+line*CW,Z0+b] if axis else [X0+a,Z0+line*CD,X0+b,Z0+line*CD]
                lines.append([round(v,3) for v in row]+[.12,3,openings(cells,mine,axis,line,a)])
                for kind,ax,l,pos in sorted(mine,key=lambda h:h[3]):
                    if ax==axis and l==line and kind=='d':names.append(DOORS[min(beside(cells,axis,line,pos),key=PRIVATE.index)])
    doors,walls=solids(lines,names)
    zones=[]
    free=[True]*(N*N)
    for j in range(N):
        for i in range(N):
            if not free[j*N+i]:continue
            k=at(cells,i,j)
            w=1
            while i+w<N and free[j*N+i+w] and at(cells,i+w,j)==k:w+=1
            h=1
            while j+h<N and all(free[(j+h)*N+i+n] and at(cells,i+n,j+h)==k for n in range(w)):h+=1
            for b in range(h):
                for a in range(w):free[(j+b)*N+i+a]=False
            zones.append([ROOMS[k]]+[round(v,3) for v in (X0+i*CW,Z0+j*CD,X0+(i+w)*CW,Z0+(j+h)*CD)])
    return dict(name='Sua planta',lines=lines,doors=doors,walls=walls,zones=zones,tiles=tiles(cells,holes))

@lru_cache(512)
def whole(text,places):
    items={}
    where=json.loads(places)
    for k,row in PIECES.items():
        items[k]=[]
        for n,(model,y,w,d) in enumerate(row):
            x,z,turn=where.get(f'{k}.{n}',(0,-2,0))
            if turn%2:w,d=d,w
            items[k].append([model,x,z,turn,y,w,d])
    return build(text)|dict(items=items)

def plan(draw):
    """draw is what a lot keeps: [drawing, places of the furniture as a JSON text]."""
    return whole(*draw)

@lru_cache(512)
def _wire(text,places):
    p=whole(text,places)
    return json.dumps(dict(text=text,name=p['name'],lines=p['lines'],doors=p['doors'],zones=p['zones'],tiles=p['tiles'],items=p['items']),separators=(',',':'),ensure_ascii=False)
def wire(draw):
    """What the pages receive, already as text."""
    return _wire(*draw)

def _rows(*rows):return ''.join(r*n for r,n in rows)
# Where the editor starts from. The last one is an empty floor.
TEMPLATES=[['Corredor',_rows(('qqqqqqbbbbrrrrrr',6),('h'*16,2),('sssssssssscccccc',8))+'|d063d068d06da083a08da1acw003w008w00dw0g3w0gdw10c'],
    ['Dois ambientes',_rows(('qqqqqqqqbbbbbbbb',7),('sssssssssscccccc',9))+'|d074d079a1acw004w00cw0g3w1gc'],
    ['Aberta',_rows(('qqqqqqqbbbrrrrrr',7),('cccccsssssssssss',9))+'|d076d078d07da15aa15ca15ew003w00dw10cw1gc'],
    ['Vazia','s'*256]]

SHOP_TEMPLATES=[['Balcão ao fundo',_rows(('ccccccccccbbbbbb',5),('s'*16,11))+'|d055d05cw0g3w0g5w0gbw0gdw10a'],
    ['Com escritório',_rows(('cccccccqqqqqbbbb',5),('s'*16,11))+'|d054d05ad05ew0g2w0g4w0gcw0gew10aw1ga'],
    ['Lateral',_rows(('sssssssssssscccc',10),('ssssssssssssbbbb',6))+'|d1c5d1cdw0g2w0g4w0gdw104'],
    ['Vazia','s'*256]]

# ------------------------------------------------------------------ furniture
GUEST=(-.7,-.1)         # as in routine.py
class Full(Exception):
    """A piece did not fit. The text goes to the player."""

def furnish(text,passable):
    """Finds a place for every piece. A generator: it stops often so that the city does not wait.
    passable(places) tells whether every room can still be reached. Returns the places."""
    for careful in (False,True):
        job=Mover(text,passable if careful else None)
        yield from job.run()
        if careful or passable(job.places):return job.places

class Mover:
    def __init__(self,text,passable):
        self.cells,self.holes=split(text)
        self.p=build(text)
        self.passable=passable
        self.places,self.boxes={},[]
        self.steps=0
        # What must stay free: in front of doors, in passages, the entrance and the visitor.
        self.clear=[(x,z,w/2,.42) if not axis else (x,z,.42,w/2) for x,z,w,_,axis in self.p['doors']]
        self.panes=[]
        for x0,z0,x1,z1,_,_,holes in self.p['lines']:
            along=x1!=x0
            for a,b,_,_,kind in holes:
                m,h=(a+b)/2,(b-a)/2
                box=(x0+m,z0,h,.42) if along else (x0,z0+m,.42,h)
                if kind=='arch':self.clear.append(box)
                if kind=='window':self.panes.append(box)
        self.clear+=[(0,1.6,.4,.72),(*GUEST,.27,.27)]

    def inside(self,x,z,room):
        i,j=int((x-X0)/CW),int((z-Z0)/CD)
        return X0<x<X1 and Z0<z<Z1 and at(self.cells,i,j)==room

    def fits(self,x,z,w,d,room,gap=.0,tall=False):
        self.steps+=1
        a,b=w/2-.03,d/2-.03
        if not all(self.inside(x+u,z+v,room) for u in (-a,0,a) for v in (-b,0,b)):return False
        def hits(o,more):return abs(x-o[0])<w/2+o[2]+more and abs(z-o[1])<d/2+o[3]+more
        return not (any(hits(q,-.03) for q in self.p['walls']) or any(hits(q,.02+gap) for q in self.boxes)
            or any(hits(q,.01) for q in self.clear) or tall and any(hits(q,-.02) for q in self.panes))

    def put(self,key,x,z,turn,w,d):
        self.places[key]=[round(x,2),round(z,2),turn]
        if w:self.boxes.append((round(x,2),round(z,2),w/2,d/2))
        if self.passable and w and not self.passable(self.places):
            del self.places[key]
            self.boxes.pop()
            return False
        return True

    def backs(self,w,d,step=.16):
        """Places against the walls: x, z, turn, width, depth. Corners come first."""
        out=[]
        for wx,wz,hw,hd,_ in self.p['walls']:
            along=hw>hd
            half=(hw if along else hd)-w/2
            if half<0:continue
            n=max(1,int(2*half/step))
            for side in (1,-1):
                turn=(0 if side>0 else 2) if along else (1 if side>0 else 3)
                for k in range(n+1):
                    m=-half+2*half*k/n
                    off=side*((hd if along else hw)+d/2+.01)
                    x,z=(wx+m,wz+off) if along else (wx+off,wz+m)
                    out.append((min(k,n-k),x,z,turn,*((w,d) if along else (d,w))))
        out.sort(key=lambda q:q[0])
        return [q[1:] for q in out]

    def wall(self,key,rooms,w,d,tall=False,near=None):
        spots=self.backs(w,d)
        if near:spots.sort(key=lambda q:abs(q[0]-near[0])+abs(q[1]-near[1]))
        for room in rooms:
            if room not in self.cells:continue
            for high in ((True,False) if tall else (False,)):
                for x,z,turn,a,b in spots:
                    if self.steps%40==39:yield
                    if self.fits(x,z,a,b,room,0,high) and self.put(key,x,z,turn,a,b):return (x,z,turn,a,b,room)
        return None

    def together(self,rows,room):
        """Small pieces of one room, in any order that fits. rows: key, width, depth."""
        have=dict(self.places),list(self.boxes)
        for order in itertools.permutations(rows):
            for key,w,d in order:
                if not (yield from self.wall(key,room,w,d)):break
            else:return True
            self.places,self.boxes=dict(have[0]),list(have[1])
        return False

    def middle(self,key,rooms,w,d):
        for gap in (.45,.3,.15,.02):
            for room in rooms:
                for j in range(1,34):
                    for i in range(1,33):
                        x,z=X0+i*.26,Z0+j*.26
                        if self.steps%40==39:yield
                        if self.fits(x,z,w,d,room,gap) and self.put(key,x,z,0,w,d):return True
        return False

    def lounge(self):
        """Television, coffee table and sofa facing each other."""
        for far,free in [(n,m) for m in (True,False) for n in (3.3,2.9,2.5,2.15)]:
            for x,z,turn,w,d in self.backs(1.8,.44):
                if self.steps%40==39:yield
                if not self.fits(x,z,w,d,'s',0,free):continue
                ux,uz=[(0,1),(1,0),(0,-1),(-1,0)][turn]
                a,b=(2.15,.92) if ux==0 else (.92,2.15)
                if not self.fits(x+ux*far,z+uz*far,a,b,'s'):continue
                t=max(.95,far-1.4)
                e,f=(1.05,.55) if ux==0 else (.55,1.05)
                if not self.fits(x+ux*t,z+uz*t,e,f,'s'):continue
                have=dict(self.places),list(self.boxes)
                if self.put('tv.0',x,z,turn,w,d) and self.put('sofa.0',x+ux*far,z+uz*far,(turn+2)%4,a,b) and self.put('sofa.1',x+ux*t,z+uz*t,turn,e,f):
                    self.put('tapete.0',x+ux*(t+.1),z+uz*(t+.1),turn,0,0)
                    return True
                self.places,self.boxes=have
        return False

    def run(self):
        def need(done,what,room):
            if not done:raise Full(f'Não coube: {what}. Aumente {room} ou mude uma porta de lugar.')
            return done
        need((yield from self.lounge()),'sofá e televisão','a sala')
        k=need((yield from self.wall('cozinha.0','c',2.74,.66)),'a bancada da cozinha','a cozinha')
        need((yield from self.wall('cozinha.1','c',.74,.72,True,k)),'a geladeira','a cozinha')
        bed=need((yield from self.wall('cama.0','q',1.68,2.1)),'a cama de casal','o quarto')
        need((yield from self.wall('cama.1','q',.44,.4,False,bed)),'o criado-mudo','o quarto')
        need((yield from self.together([('chuveiro.0',1.0,1.02),('chuveiro.1',.42,.72),('chuveiro.2',.9,.5)],'b')),'chuveiro, vaso e pia','o banheiro')
        need((yield from self.wall('guarda_roupa.0','qrhs',1.72,.6,True)),'o guarda-roupa','o quarto')
        need((yield from self.middle('mesa.0','cs',1.35,1.3)),'a mesa de jantar','a cozinha')
        need((yield from self.wall('cama2.0','rqsh',1.1,2.04)),'a cama de solteiro','o quarto 2')
        need((yield from self.wall('escrivaninha.0','rqsh',1.25,.7)),'a escrivaninha','o quarto 2')
        need((yield from self.wall('estante.0','shrq',1.0,.34,True)),'a estante','a sala')
        need((yield from self.wall('lavadora.0','hcbs',.62,.62)),'a máquina de lavar','a cozinha')
        need((yield from self.wall('planta.0','shcrq',.36,.36)),'a planta','a sala')
        need((yield from self.wall('luminaria.0','shcrq',.3,.3)),'a luminária','a sala')
        # Pictures hang where nothing opens and nothing tall stands.
        n=0
        for x,z,turn,w,d in self.backs(1.6,.02,.5):
            room=next((r for r in 'sqrh' if self.inside(x+(.3 if turn==1 else -.3 if turn==3 else 0),z+(.3 if turn==0 else -.3 if turn==2 else 0),r)),'')
            busy=any(abs(x-o[0])<w/2+o[2]+.05 and abs(z-o[1])<d/2+o[3]+.05 for o in self.panes+self.clear+self.boxes)
            if room and not busy and n<2 and all(abs(x-q[0])+abs(z-q[1])>2 for q in [self.places[f'quadro.{m}'] for m in range(n)]):
                self.put(f'quadro.{n}',x,z,turn,0,0)
                n+=1
        # Where there is no bare wall they hang over the television or the bed.
        for m in range(n,2):
            tx,tz,turn=self.places[['tv.0','cama.0'][m]]
            back=.2 if m==0 else 1.04
            self.put(f'quadro.{m}',tx-[0,1,0,-1][turn]*back,tz-[1,0,-1,0][turn]*back,turn,0,0)
