"""Moving furniture and changing the plan of a finished house.

The player walks with a transparent copy of the piece in front of them. p['fit'] is
dict(lot,key,turn) while that happens. Only the final place is written, in lot['put'].
"""
import math
from collections import deque
from plan import LOTS,HOUSE,PLANS,TOWER,plan,spots
from routine import GUEST

REFORM=300
LABELS=dict(bed='Cama de casal',nightstand='Criado-mudo',kitchen='Cozinha',fridge='Geladeira',shower='Chuveiro',toilet='Vaso sanitário',
    vanity='Pia do banheiro',tv='Televisão e rack',bookshelf='Estante',plant='Planta',sofa='Sofá',coffee_table='Mesa de centro',
    dining='Mesa de jantar',wardrobe='Guarda-roupa',desk='Escrivaninha',bed_single='Cama de solteiro',washer='Máquina de lavar',
    rug='Tapete',floor_lamp='Luminária')
FIXED=('picture',)      # hangs on a wall
IN=.09                  # half of an outer wall
SLACK=.04               # pieces may touch each other and the walls
BODY=.18                # half width of a person, as in server.house

class Decor:
    def __init__(self,world):self.w=world

    def pieces(self,lot):
        """(key, model, x, z, turn, height, width, depth) of everything that may be moved."""
        out=[]
        for k in lot.get('furn',[]):
            out+=[(f'{k}.{n}',*q) for n,q in enumerate(spots(lot,k)) if q[0] not in FIXED]
        return out

    def rows(self,p,i,zone):
        """The pieces of the current room, nearest first."""
        lot=self.w.data['lots'][i]
        dx,dz=p['x']-LOTS[i][0],p['z']-LOTS[i][1]
        here=[q for q in self.pieces(lot) if self.w.life.room(lot,q[2],q[3])==zone]
        here.sort(key=lambda q:math.hypot(q[2]-dx,q[3]-dz))
        return [['mover_'+q[0],LABELS[q[1]],''] for q in here[:7]]

    def ghost(self,name):
        """Where the piece in the player's hands would stay: [model,x,z,turn,height,width,depth]."""
        p=self.w.online[name]
        f=p['fit']
        lot=self.w.data['lots'][f['lot']]
        k,n=f['key'].split('.')
        model,_,_,turn,y,w,d=spots(lot,k)[int(n)]
        if (f['turn']-turn)%2:w,d=d,w
        # In front of the player, just out of their reach.
        fx,fz=-math.sin(p['a']),-math.cos(p['a'])
        far=.42+min((w/2)/max(1e-3,abs(fx)),(d/2)/max(1e-3,abs(fz))) if w else 1.0
        x,z=p['x']-LOTS[f['lot']][0]+fx*far,p['z']-LOTS[f['lot']][1]+fz*far
        x,z=self.lean(lot,x,z,w/2,d/2)
        return [model,round(x,2),round(z,2),f['turn'],y,w,d]

    def lean(self,lot,x,z,hw,hd):
        """Pushes a piece out of the walls, so that it is easy to leave it against one."""
        for _ in range(2):
            x=max(HOUSE[0]+IN+hw,min(HOUSE[2]-IN-hw,x))
            z=max(HOUSE[1]+IN+hd,min(HOUSE[3]-IN-hd,z))
            for wx,wz,ww,wd,_ in plan(lot)['walls']:
                ox,oz=hw+ww-abs(x-wx),hd+wd-abs(z-wz)
                if min(ox,oz)<=0:continue
                if ox<oz:x+=ox if x>wx else -ox
                else:z+=oz if z>wz else -oz
        return x,z

    def refuse(self,i,key,x,z,w,d):
        """Why a piece cannot stand here, or ''. Cheap enough to run for every snapshot."""
        lot=self.w.data['lots'][i]
        if not w:return ''
        def hits(ox,oz,hw,hd,gap=SLACK):return abs(x-ox)<w/2+hw-gap and abs(z-oz)<d/2+hd-gap
        if any(hits(*wall[:4]) for wall in plan(lot)['walls']):return 'Não cabe: bate na parede.'
        for q in self.pieces(lot):
            if q[0]!=key and q[6] and hits(q[2],q[3],q[6]/2,q[7]/2):return 'Não cabe: '+LABELS[q[1]].lower()+' no caminho.'
        for dx,dz,wide,_,axis in plan(lot)['doors']:
            if hits(dx,dz,*((wide/2,.4) if not axis else (.4,wide/2)),0):return 'Deixe a porta livre.'
        if hits(0,1.6,.4,.7,0) or hits(*GUEST,.25,.25,0):return 'Deixe a entrada livre.'
        for q in self.w.online.values():
            if not q['level'] and hits(q['x']-LOTS[i][0],q['z']-LOTS[i][1],BODY,BODY,0):return 'Alguém está no lugar do móvel.'
        return ''

    def open(self,lot,bodies=()):
        """True when every room and every person can still be reached from the entrance."""
        step=.1
        x0,z0=HOUSE[0],HOUSE[1]
        nx,nz=round((HOUSE[2]-x0)/step)+1,round((HOUSE[3]-z0)/step)+1
        grid=[bytearray(nx) for _ in range(nz)]
        solid=[w[:4] for w in plan(lot)['walls']]+[(q[2],q[3],q[6]/2,q[7]/2) for q in self.pieces(lot) if q[6]]
        for wx,wz,hw,hd in solid:
            a,b=max(0,math.ceil((wx-hw-BODY-x0)/step)),min(nx-1,math.floor((wx+hw+BODY-x0)/step))
            for r in range(max(0,math.ceil((wz-hd-BODY-z0)/step)),min(nz-1,math.floor((wz+hd+BODY-z0)/step))+1):
                if b>=a:grid[r][a:b+1]=b'\x01'*(b-a+1)
        def cell(x,z):return round((x-x0)/step),round((z-z0)/step)
        first=cell(0,HOUSE[3]-.4)
        if grid[first[1]][first[0]]:return False
        grid[first[1]][first[0]]=2
        todo=deque([first])
        while todo:
            a,b=todo.popleft()
            for c,r in ((a+1,b),(a-1,b),(a,b+1),(a,b-1)):
                if 0<=c<nx and 0<=r<nz and not grid[r][c]:
                    grid[r][c]=2
                    todo.append((c,r))
        for _,ax,az,bx,bz in plan(lot)['zones']:
            (a,b),(c,r)=cell(ax,az),cell(bx,bz)
            if sum(grid[k][a:c+1].count(2) for k in range(b,r+1))<25:return False
        for x,z in bodies:
            a,b=cell(x,z)
            if not any(grid[r][c]==2 for r in range(max(0,b-2),min(nz,b+3)) for c in range(max(0,a-2),min(nx,a+3))):return False
        return True

    def inside(self,i):
        return [(q['x']-LOTS[i][0],q['z']-LOTS[i][1]) for q in self.w.online.values() if not q['level'] and self.w.life.home(q)==i]

    def act(self,name,p,u,i,what):
        """Answers the rows of this file, or None when the action belongs to somebody else."""
        lot=self.w.data['lots'][i]
        if lot['owner']!=name or p['level']:return None
        f=p['fit']
        if what=='largar_movel':
            p['fit']=None
            return ''
        if what=='girar':
            if f:f['turn']=(f['turn']+1)%4
            return ''
        if what=='por':
            if not f or f['lot']!=i:return ''
            _,x,z,turn,_,w,d=self.ghost(name)
            why=self.refuse(i,f['key'],x,z,w,d)
            if why:return why
            put=lot.setdefault('put',{})
            old=put.get(f['key'])
            put[f['key']]=[x,z,turn]
            if not self.open(lot,self.inside(i)):
                if old is None:del put[f['key']]
                else:put[f['key']]=old
                return 'Assim um caminho da casa fica fechado.'
            p['fit']=None
            return 'Móvel no lugar!'
        if what in ('arrumar','reforma'):
            p['tab']=what
            return ''
        if what.startswith('mover_'):
            found=next((q for q in self.pieces(lot) if q[0]==what[6:]),None)
            if not found or p['tab']!='arrumar':return ''
            p.update(tab='',fit=dict(lot=i,key=found[0],turn=found[4]))
            return 'Ande com o móvel, gire e coloque.'
        if what.startswith('planta_') and p['tab']=='reforma':
            n=what[7:]
            if not n.isdigit() or int(n)>=len(PLANS) or int(n)==lot.get('plan',0) or lot['style']==TOWER:return ''
            if len(self.inside(i))>1 or any(c.visit and c.visit['lot']==i for c in self.w.mobility.crowd):return 'Espere as visitas saírem.'
            if not self.w.life.pay(u,REFORM):return f"Faltam {REFORM-u['cash']} EC para a reforma."
            lot.update(plan=int(n),put={},open=[0]*lot['floors'])
            p.update(x=LOTS[i][0],z=LOTS[i][1]+1.6,move=(0,0,False),tab='',fit=None)
            return f"Reforma pronta: planta {PLANS[int(n)]['name']} • -{REFORM} EC."
        return None

    def advance(self):
        for p in self.w.online.values():
            f=p['fit']
            if f and (p['level'] or p['car']>=0 or p['down']>0 or p['shift'] or p['evict'] or self.w.life.home(p)!=f['lot']):p['fit']=None

    def snapshot(self,name):
        f=self.w.online[name]['fit']
        if not f:return None
        model,x,z,turn,y,w,d=self.ghost(name)
        return dict(lot=f['lot'],model=model,x=x,z=z,turn=turn,y=y,ok=not self.refuse(f['lot'],f['key'],x,z,w,d))
