"""Living in a hotel: rent every five city days, a private room, and what happens without payment.

A stay is u['hotel']: hotel index, seconds left, automatic renewal and whether it is overdue.
Time counts only while the guest is connected, like every other deadline of the city.
Inside a room p['level'] is SUITE plus a number of its own, so nobody else is ever there.
"""
import math
from plan import STORES,HOTELS,SUITE,SUITE_WALLS,SUITE_ITEMS,SUITE_DOOR,LAND

DAY=3600
DAYS=5
STAY=DAYS*DAY
PRICE=dict((j,v) for j,v in HOTELS)
LOBBY=2.56              # where the guest stands after coming down
# The eviction, in seconds: carried through the door, swung, and the guards go back in.
CARRY,SWING,DUST,BACK=2.6,1.0,1.5,2.4
INSIDE,OUTSIDE=2.7,6.5  # metres from the shop centre

class Hotel:
    def __init__(self,world):
        self.w=world
        self.scenes={}      # name: hotel and time of a running eviction

    def setup(self,u):u.setdefault('hotel',None)
    def enter(self,p):p['evict']=False
    def user(self,name):return self.w.data['accounts'][name]
    def title(self,j):return STORES[j][2]

    def refund(self,h):
        """Whole days that were paid and not used."""
        return PRICE[h['at']]*max(0,int(h['left']//DAY))//DAYS

    def days(self,h):return max(0,math.ceil(h['left']/DAY))

    # ------------------------------------------------------------------ menus
    def rows(self,name,j):
        """Rows of the reception. Empty in every other shop."""
        if j not in PRICE:return []
        h=self.user(name)['hotel']
        if not h:return [['hospedar',f'Morar aqui por {DAYS} dias',f'{PRICE[j]} EC']]
        if h['at']!=j:return [['hospedar',f'Mudar para cá por {DAYS} dias',f'{PRICE[j]} EC']]
        if h['late']:return [['hospedar',f'Pagar mais {DAYS} dias',f'{PRICE[j]} EC'],['subir','Subir sem pagar','Vencido'],['sair_hotel','Encerrar a estadia','']]
        return [['subir','Subir para o quarto',self.left(h)]]+self.contract(h)

    def left(self,h):return '1 dia' if self.days(h)==1 else f'{self.days(h)} dias'

    def contract(self,h):
        back=self.refund(h)
        return [['renovar','Renovar a cada 5 dias','Sim' if h['auto'] else 'Não'],
                ['sair_hotel','Encerrar a estadia',f'Devolve {back} EC' if back else '']]

    def menu(self,name):
        h=self.user(name)['hotel']
        if not h:return None
        rows=[['dormir','Dormir','Recupera o sono'],['ducha','Tomar banho','Higiene'],['tv','Ver televisão','Diversão'],
              ['provador','Trocar de roupa','Suas peças'],['descer','Descer à recepção','']]+self.contract(h)
        return dict(id='q',title=f"{self.title(h['at'])} • seu quarto",hint='Seu quarto',rows=rows)

    # ---------------------------------------------------------------- actions
    def act(self,name,what,kind,j):
        """Runs a row from here. Returns None when the id belongs to another module."""
        if kind not in ('shop','quarto'):return None
        rows=self.rows(name,j) if kind=='shop' else self.menu(name)['rows']
        if what not in [r[0] for r in rows]:return '' if kind=='quarto' else None
        p,u=self.w.online[name],self.user(name)
        h=u['hotel']
        life=self.w.life
        if what=='hospedar':
            price=PRICE[j]
            back=self.refund(h) if h and h['at']!=j else 0
            if u['cash']+back<price:return f"Faltam {price-back-u['cash']} EC para a hospedagem."
            u['cash']+=back-price
            u['hotel']=dict(at=j,left=float(STAY),auto=True,late=False)
            return f'Bem-vindo! O quarto é seu por {DAYS} dias.'
        if what=='subir':
            if h['late']:
                self.evict(name)
                return 'Segurança! Tem alguém tentando subir sem pagar.'
            if p['carry']:return 'Deixe os materiais lá fora.'
            self.climb(name)
            return ''
        if what=='renovar':
            h['auto']=not h['auto']
            return 'A estadia será renovada sozinha.' if h['auto'] else 'A estadia não será renovada. Saia antes do fim.'
        if what=='sair_hotel':
            back=self.refund(h)
            u['cash']+=back
            if p['level']>=SUITE:self.descend(name)
            u['hotel']=None
            return 'Estadia encerrada.'+(f' {back} EC devolvidos.' if back else '')
        if what=='descer':
            self.descend(name)
            return ''
        if what=='dormir':
            if u['needs'][2]>92:return 'Você não está com sono.'
            _,x,z,turn,*_=SUITE_ITEMS[0]
            sx,sz=STORES[j][:2]
            p.update(busy=7,back=(p['x'],p['z']),gesture='sleep',duration=7,x=sx+x,z=sz+z,a=math.pi+turn*math.pi/2)
            return 'Bons sonhos...'+life.wish(name,'dormir')
        if what=='ducha':
            life.add(u,{3:100})
            self.w.scenes.play(name,'banho')
            return 'Banho tomado!'+life.wish(name,'banho')
        if what=='tv':
            if p['spoke']>0:return 'Aproveite mais um pouco.'
            p['spoke']=6
            life.add(u,{4:18})
            return 'Que programa bom!'+life.wish(name,'lazer')
        return ''

    def climb(self,name):
        p=self.w.online[name]
        sx,sz=STORES[self.user(name)['hotel']['at']][:2]
        used={q['level'] for q in self.w.online.values()}
        p.update(level=next(n for n in range(SUITE,SUITE+999) if n not in used),
            x=sx+SUITE_DOOR[0],z=sz+SUITE_DOOR[1]+.9,move=(0,0,False),talk=-1,tab='')

    def descend(self,name):
        p,u=self.w.online[name],self.user(name)
        sx,sz=STORES[u['hotel']['at']][:2]
        p.update(level=0,x=sx,z=sz+LOBBY,move=(0,0,False),busy=0,back=None,gesture='',duration=0)
        u.update(x=p['x'],z=p['z'])

    def at_door(self,p):
        h=self.user(p['name'])['hotel']
        if p['level']<SUITE or not h:return False
        sx,sz=STORES[h['at']][:2]
        return math.hypot(p['x']-sx-SUITE_DOOR[0],p['z']-sz-SUITE_DOOR[1])<1.25

    def solid(self,x,z):
        """Walls and furniture of a room. Every hotel has the same floor plan."""
        j=min(PRICE,key=lambda k:math.hypot(x-STORES[k][0],z-STORES[k][1]))
        dx,dz=x-STORES[j][0],z-STORES[j][1]
        return any(abs(dx-wx)<hw+.18 and abs(dz-wz)<hd+.18 for wx,wz,hw,hd in SUITE_WALLS) or \
            any(w and abs(dx-fx)<w/2+.17 and abs(dz-fz)<d/2+.17 for _,fx,fz,_,_,w,d in SUITE_ITEMS)

    # --------------------------------------------------------------- eviction
    def evict(self,name):
        """Two guards carry the guest out and throw them on the pavement."""
        p,u=self.w.online[name],self.user(name)
        j=u['hotel']['at']
        u['hotel']=None
        sx,sz=STORES[j][:2]
        p.update(level=0,x=sx,z=sz+INSIDE,a=math.pi,evict=True,move=(0,0,False),busy=0,back=None,shift=None,talk=-1,
            phone=None,tab='',gesture='',duration=0,walk=False,running=False)
        self.scenes[name]=dict(at=j,t=0.0)
        self.w.town.report(f'{name} saiu do {self.title(j)} no colo dos seguranças')

    def path(self,t):return INSIDE+(OUTSIDE-INSIDE)*max(0,min(1,t))

    def play(self,dt):
        for name,s in list(self.scenes.items()):
            p=self.w.online.get(name)
            before=s['t']
            s['t']+=dt
            if s['t']>CARRY+SWING+DUST+BACK or not p:
                del self.scenes[name]
                continue
            if not p['evict']:continue
            u=self.user(name)
            if u['jail']>0 or p['down']>0:
                # Arrested or hit by a car on the way out.
                p['evict']=False
                del self.scenes[name]
                continue
            sx,sz=STORES[s['at']][:2]
            p.update(x=sx,z=sz+self.path(s['t']/CARRY),a=math.pi)
            if s['t']>=CARRY+SWING:
                # Sideways, away from the fountain and from the trees in front of the hotels.
                v=[-9.0,2.0]
                p.update(evict=False,down=4.6,v=v,fall=math.atan2(-v[0],-v[1]),msg='Expulso por falta de pagamento!',seq=p['seq']+1)
                self.w.mobility.emit('scream',p['x'],p['z'],1,0,sum(map(ord,name)))
            u.update(x=p['x'],z=p['z'])

    def guards(self):
        """[x, z, heading, walking, pose] of every guard outside. Poses: 0 none, 1 right hand, 2 left hand, 3 dusting."""
        out=[]
        for s in self.scenes.values():
            sx,sz=STORES[s['at']][:2]
            t=s['t']
            for side in (1,-1):
                hold=1 if side>0 else 2
                x=round(sx+side*.6,2)
                if t<CARRY:out.append([x,round(sz+self.path(t/CARRY),3),math.pi,True,hold])
                elif t<CARRY+SWING:out.append([x,sz+OUTSIDE,math.pi,False,hold])
                elif t<CARRY+SWING+DUST:out.append([x,sz+OUTSIDE,math.pi,False,3])
                else:out.append([x,round(sz+self.path(1-(t-CARRY-SWING-DUST)/BACK),3),0,True,0])
        return out

    # ------------------------------------------------------------------- time
    def advance(self,dt):
        self.play(dt)
        for name,p in self.w.online.items():
            u=self.user(name)
            h=u['hotel']
            if not h:continue
            sx,sz=STORES[h['at']][:2]
            # The save keeps the lobby, because the room exists only while connected.
            if p['level']>=SUITE:u.update(x=sx,z=sz+LOBBY)
            old=h['left']
            h['left']-=dt
            price=PRICE[h['at']]
            text=''
            if h['late']:
                if h['left']<-DAY:
                    u['hotel']=None
                    text='O hotel entregou o seu quarto a outra pessoa.'
            elif h['left']<=0:
                if h['auto'] and self.w.life.pay(u,price):
                    h['left']+=STAY
                    text=f'Hotel renovado por {DAYS} dias • -{price} EC'
                else:
                    h['late']=True
                    if p['level']>=SUITE:
                        self.evict(name)
                        text='A estadia venceu e os seguranças chegaram.'
                    else:text='Sua estadia venceu. Pague na recepção do hotel.'
                self.w.save()
            elif old>DAY>=h['left']:
                if not h['auto']:text='Último dia no hotel. A renovação está desligada.'
                elif u['cash']<price:text=f'Último dia no hotel. Faltam {price-u["cash"]} EC para renovar.'
            if text:p.update(msg=text,seq=p['seq']+1)

    def snapshot(self,name):
        h=self.user(name)['hotel']
        return dict(at=h['at'] if h else -1,days=self.days(h) if h else 0,late=bool(h and h['late']))
