"""Floors with rooms over the hotels and the clinics: hallway, lift, four rooms, doors and keys.

Everybody in the same storey shares one level (SUITE + STORIES*place + storey), so guests meet and visit.
A room is known by rid = (level-SUITE)*4 + k. Doors close by themselves and only open with a key from the
hallway; from inside anybody can open, so nobody is ever locked in. Who has a key: the guest, whoever got
a copy (u['hotel']['copies']), a visitor of the ward (p['keys'], while in the building) and the staff.
"""
import math
from plan import STORES,SUITE,SUITE_ITEMS,SUITE_DOOR,FLOOR_AT,WARD,STORIES,BAYS,LIFT_SPOT,DESK,WARD_ITEMS,FLOOR_WALLS

LOBBY=2.56              # where people stand after coming down
OPEN=5.0                # seconds a door stays open
REACH=1.35

class Floors:
    def __init__(self,world):
        self.w=world
        self.open={}        # rid: seconds left
        self.guests={}      # rid: guest of a hotel who is in the city
        self.beds={}        # rid: patient of a ward, see medic.py
        self.says={}        # level: [k, words, seconds left] of a patient

    def enter(self,p):p.update(keys=set())
    def user(self,name):return self.w.data['accounts'][name]

    # ------------------------------------------------------------ geometry
    def split(self,level):return divmod(level-SUITE,STORIES)
    def centre(self,level):return STORES[FLOOR_AT[self.split(level)[0]]][:2]
    def ward(self,level):return self.split(level)[0]>=WARD
    def level(self,rid):return SUITE+rid//4
    def number(self,rid):return f'{rid//4%STORIES+1}0{rid%4+1}'
    def label(self,rid):return 'Quarto '+self.number(rid)
    def place(self,rid,x,z,a=0.0):
        """From the plan of a room to the city."""
        ox,oz,s=BAYS[rid%4]
        cx,cz=self.centre(self.level(rid))
        return cx+ox+s*x,cz+oz+s*z,a+(0 if s>0 else math.pi)
    def door(self,rid):return self.place(rid,*SUITE_DOOR)[:2]
    def local(self,p):
        x,z=self.centre(p['level'])
        return p['x']-x,p['z']-z

    def room(self,p):
        """rid of the room somebody is in, or -1 in the hallway."""
        dx,dz=self.local(p)
        for k,(ox,oz,s) in enumerate(BAYS):
            if abs(dx-ox)<3.25 and (dz-oz)*s>SUITE_DOOR[1]:return (p['level']-SUITE)*4+k
        return -1

    def solid(self,x,z,level):
        cx,cz=self.centre(level)
        dx,dz=x-cx,z-cz
        if any(abs(dx-wx)<hw+.18 and abs(dz-wz)<hd+.18 for wx,wz,hw,hd in FLOOR_WALLS) or abs(dx)>8.2 or abs(dz)>8.3:return True
        ward=self.ward(level)
        if ward and abs(dx-DESK[0])<DESK[2]/2+.18 and abs(dz-DESK[1])<DESK[3]/2+.18:return True
        for k,(ox,oz,s) in enumerate(BAYS):
            rx,rz=(dx-ox)*s,(dz-oz)*s
            if abs(rx)>3.3 or abs(rz-.87)>3.8:continue
            if (level-SUITE)*4+k not in self.open and abs(rx-SUITE_DOOR[0])<.45+.1 and abs(rz-SUITE_DOOR[1])<.09+.18:return True
            if any(w and abs(rx-fx)<w/2+.17 and abs(rz-fz)<d/2+.17 for _,fx,fz,_,_,w,d in (WARD_ITEMS if ward else SUITE_ITEMS)):return True
        return False

    # --------------------------------------------------------------- rooms
    def owner(self,rid):
        """Name of who lives in the room, a player or a resident with ~, or an empty text."""
        if self.ward(self.level(rid)):
            b=self.beds.get(rid)
            return b['name'] if b else ''
        n=self.guests.get(rid,'')
        h=self.w.online.get(n) and self.user(n)['hotel']
        return n if h and FLOOR_AT.index(h['at'])==rid//4//STORIES else ''

    def mine(self,name):
        """rid of the hotel room of a guest. Rooms are given to whoever is in the city."""
        h=self.user(name)['hotel']
        if not h:return -1
        first=FLOOR_AT.index(h['at'])*STORIES*4
        for rid,n in list(self.guests.items()):
            if n==name:
                if first<=rid<first+STORIES*4:return rid
                del self.guests[rid]
        wanted=h.get('room',-1)
        rid=next((r for r in [first+wanted]*(0<=wanted<STORIES*4)+list(range(first,first+STORIES*4)) if not self.owner(r)),-1)
        if rid>=0:
            self.guests[rid]=name
            h['room']=rid-first
        return rid

    def key(self,name,rid):
        p=self.w.online[name]
        n=self.owner(rid)
        if n==name or rid in p['keys']:return True
        if self.ward(self.level(rid)):return self.staff(name,rid)
        return bool(n) and name in self.user(n)['hotel'].get('copies',[])

    def staff(self,name,rid):
        p=self.w.online[name]
        return p['duty'] or p['work']==FLOOR_AT[rid//4//STORIES]

    # ------------------------------------------------------------- the lift
    def go(self,name,level):
        p=self.w.online[name]
        x,z=self.centre(level)
        p.update(level=level,x=x+LIFT_SPOT[0]+.75,z=z,a=-math.pi/2,move=(0,0,False),talk=-1,tab='',walk=False,running=False)

    def descend(self,name):
        p,u=self.w.online[name],self.user(name)
        x,z=self.centre(p['level'])
        p.update(level=0,x=x,z=z+LOBBY,a=math.pi,move=(0,0,False),busy=0,back=None,gesture='',duration=0,tab='')
        p['keys'].clear()
        u.update(x=p['x'],z=p['z'])

    # -------------------------------------------------------------- the E key
    def near(self,p):
        """What the E key reaches: ('lift',0), ('door',rid), ('bed',rid) or None."""
        dx,dz=self.local(p)
        rid=self.room(p)
        if rid<0 and math.hypot(dx-LIFT_SPOT[0],dz-LIFT_SPOT[1])<1.2:return 'lift',0
        if rid>=0 and self.ward(p['level']) and self.w.medic.examinable(p['name'],rid):
            x,z,_=self.place(rid,*WARD_ITEMS[0][1:3])
            if math.hypot(p['x']-x,p['z']-z)<2:return 'bed',rid
        base=(p['level']-SUITE)*4
        rid,d=min(((r,math.dist(self.door(r),(p['x'],p['z']))) for r in ([rid] if rid>=0 else range(base,base+4))),key=lambda q:q[1])
        return ('door',rid) if d<REACH else None

    def prompt(self,name,p):
        at=self.near(p)
        if not at:return ''
        what,rid=at
        if what=='lift':return 'Elevador • descer'
        if what=='bed':return 'Examinar '+self.owner(rid).lstrip('~')
        if rid in self.open:return 'Fechar a porta'
        if self.room(p)==rid:return 'Abrir a porta'
        return ('Usar a chave • ' if self.key(name,rid) else 'Bater à porta • ' if self.owner(rid) else 'Trancado • ')+self.number(rid)

    def use(self,name):
        p=self.w.online[name]
        at=self.near(p)
        if not at:return ''
        what,rid=at
        if what=='lift':
            self.descend(name)
            return ''
        if what=='bed':return self.w.medic.examine(name,rid)
        x,z=self.door(rid)
        emit=self.w.mobility.emit
        if rid in self.open:
            if self.doorway(rid):return 'Tem alguém na porta.'
            del self.open[rid]
            emit('porta',x,z,.6)
            return ''
        if self.room(p)==rid or self.key(name,rid):
            self.open[rid]=OPEN
            emit('porta',x,z,1)
            return ''
        n=self.owner(rid)
        if not n:return f'{self.label(rid)} está trancado. É preciso ter a chave.'
        emit('toc',x,z,1)
        p.update(gesture='mexer',duration=.7)
        if self.ward(p['level']):return 'Peça a chave de visita na recepção, no fim do corredor.'
        q=self.w.online[n]
        if q['level']==p['level'] and self.room(q)==rid:
            self.w.crime.tell(n,f'{name} está batendo na sua porta.')
            return 'Você bateu. Espere alguém abrir.'
        return 'Ninguém respondeu. Só entra quem tem a chave.'

    def doorway(self,rid):
        x,z=self.door(rid)
        return any(p['level']==self.level(rid) and math.hypot(p['x']-x,p['z']-z)<.65 for p in self.w.online.values())

    # ------------------------------------------------------------- the menus
    def spot(self,p):
        """'quarto', 'balcao' (reception of the ward), 'elevador' or ''."""
        if self.room(p)>=0:return 'quarto'
        dx,dz=self.local(p)
        if self.ward(p['level']) and math.hypot(dx-DESK[0]+.7,dz-DESK[1])<1.6:return 'balcao'
        return 'elevador' if math.hypot(dx-LIFT_SPOT[0],dz-LIFT_SPOT[1])<1.6 else ''

    def storeys(self,b):
        """Storeys of a building with somebody in them, and always the first one."""
        first=b*STORIES
        used={rid//4-first for rid in list(self.guests)+list(self.beds) if first<=rid//4<first+STORIES and self.owner(rid)}
        return sorted(used|{0})

    def menu(self,name):
        p=self.w.online[name]
        spot,level=self.spot(p),p['level']
        b,s=self.split(level)
        base=(level-SUITE)*4
        if spot=='elevador':
            rows=[['descer','Térreo','']]+[[f'andar_{k}',f'{k+1}º andar','Você está aqui' if k==s else ''] for k in self.storeys(b)]
            return dict(id=f'e{level}',title='Elevador',hint='Elevador',rows=rows[:9])
        if spot=='balcao':
            rows=[[f'visita_{r-base}','Visitar '+self.owner(r).lstrip('~'),self.label(r)] for r in range(base,base+4) if self.owner(r) and self.owner(r)!=name]
            return dict(id=f'b{level}',title='Recepção da internação',hint='Recepção',rows=rows+[['descer','Descer ao térreo','']])
        if spot!='quarto':return None
        rid=self.room(p)
        n=self.owner(rid)
        if b>=WARD:return self.w.medic.room_menu(name,rid)
        if n==name:return self.w.hotel.menu(name,rid)
        return dict(id=f'q{rid}',title=f'{self.label(rid)} • '+(f'de {n}' if n else 'vago'),hint=self.label(rid),rows=[['tv','Ver televisão','Diversão'],['ducha','Tomar banho','Higiene'],['descer','Descer à recepção','']])

    def act(self,name,what):
        """A row of these menus."""
        m=self.menu(name)
        if not m or what not in [r[0] for r in m['rows']]:return ''
        p=self.w.online[name]
        base=(p['level']-SUITE)*4
        if what=='descer':
            self.descend(name)
            return ''
        if what[:6]=='andar_':
            self.go(name,p['level']-self.split(p['level'])[1]+int(what[6:]))
            return ''
        if what[:7]=='visita_':
            rid=base+int(what[7:])
            p['keys'].add(rid)
            return f'Chave de visita: {self.label(rid)}. Vale até você descer.'
        if self.ward(p['level']):return self.w.medic.room_act(name,what,self.room(p))
        return self.w.hotel.use_room(name,what,self.room(p))

    # ----------------------------------------------------------------- time
    def advance(self,dt):
        for rid in list(self.open):
            self.open[rid]-=dt
            if self.open[rid]<=0 and not self.doorway(rid):
                del self.open[rid]
                self.w.mobility.emit('porta',*self.door(rid),.6)
        for level in list(self.says):
            self.says[level][2]-=dt
            if self.says[level][2]<=0:del self.says[level]
        for rid in [r for r in self.guests if not self.owner(r)]:del self.guests[rid]
        for name,p in self.w.online.items():
            if self.user(name)['hotel']:self.mine(name)
            if p['level']>=SUITE:
                # The save keeps the lobby, because the floor exists only while connected.
                x,z=self.centre(p['level'])
                self.user(name).update(x=x,z=z+LOBBY)

    def snapshot(self,name):
        p=self.w.online[name]
        if p['level']<SUITE:return None
        b,s=self.split(p['level'])
        base=(p['level']-SUITE)*4
        four=range(base,base+4)
        beds=[self.beds.get(r) for r in four]
        say=self.says.get(p['level'])
        return dict(b=b,storey=s,open=sum(1<<k for k,r in enumerate(four) if r in self.open),keys=sum(1<<k for k,r in enumerate(four) if self.key(name,r)),
            names=[self.owner(r).lstrip('~') for r in four],beds=[q['look'] if q and q['name'][0]=='~' else -1 for q in beds],say=say[:2] if say else None)
