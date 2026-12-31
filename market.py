"""Locked cars, picklocks and the black market. Phone screen 'mercado', which only exists after meeting the dealer.

Cars belong to somebody: the city's residents, or a player who bought one at a garage (u['carro'] = number in the
fleet). Opening another's needs a picklock (u['gazua']), sold by the dealer. He waits in one alley (SPOT) at night;
the first talk saves the contact (u['contato']). What is ordered is left in another alley (u['pacote']).
A stolen car is worth money at DROP. Bicycles, motorbikes, buses, boats, trucks and ambulances are free to use.
"""
import math,random
from mobility import SQUAD
CAR=0
from plan import STORES,KINDS,ROADS_X as STREETS_X,ROADS_Z as STREETS_Z
from crime import road

SHOP=KINDS.index('garage')              # the alley beside this garage
SPOT=(STORES[SHOP][0]+8.0,STORES[SHOP][1]-2.6)
ALLEYS=[(s[0]+7.7,s[1]-2.2) for i,s in enumerate(STORES) if i%3<2 and i!=SHOP]
DROP=(-85.0,38.0)                       # where the stolen cars go, on the west avenue
OPEN,SHUT=21,4                          # hours of the dealer
CAR_PRICE,TOW=1200,30
PICK=6.0                                # seconds to open a door
BREAK=.35
FORGET=150.0                            # seconds until a car left alone is locked again
REST=600.0                              # between two cars sold by the same player
GOODS={'gazua':('Gazua: abre a porta de um carro',140),'gazua3':('Três gazuas',360),'mascara':('Máscara para o rosto',55),
    'municao':('Munição sem registro',45),'radio':('Despistar a polícia: uma estrela a menos',160)}
HELLO=['Psiu. Você não me viu aqui.','Salva o meu contato e apaga a conversa.']

class Market:
    def __init__(self,world):
        self.w=world
        self.random=random.Random()
        self.say,self.left='',0.0
        for c in world.mobility.fleet:c.owner,c.open,c.alone='','',0.0
        world.data['rules'].setdefault('trava',True)

    def setup(self,u):
        for k,v in (('gazua',0),('contato',False),('pacote',None),('carro',-1),('desmanche',-REST)):u.setdefault(k,v)
    def user(self,name):return self.w.data['accounts'][name]
    def fleet(self):return self.w.mobility.fleet
    def enter(self,p):
        name=p['name'];u=self.user(name)
        if u['carro']<0:return
        c=self.fleet()[u['carro']]
        if c.owner and c.owner!=name:
            # Two owners of the same place in the fleet: the second gets another car while both are here.
            i=self.free()
            if i<0:return
            u['carro']=i
            c=self.fleet()[i]
        c.owner=name

    def free(self):
        """A car of the city that nobody bought, or that belongs to nobody who is here."""
        kept={u.get('carro',-1) for u in self.w.data['accounts'].values()}
        some=[i for i,c in enumerate(self.fleet()) if c.kind==CAR and not c.owner and not c.seat and not c.wreck and not c.fire]
        return min(some,key=lambda i:(i in kept,i),default=-1)

    def mine(self,name):
        i=self.user(name)['carro']
        return self.fleet()[i] if i>=0 and self.fleet()[i].owner==name else None

    # ------------------------------------------------------------ the doors
    def locked(self,name,car):
        if not self.w.data['rules']['trava'] or car.seat or car.kind not in (CAR,SQUAD):return False
        if car.kind==SQUAD and self.w.online[name]['cop']=='policia':return False
        return name not in (car.owner,car.open)

    def pick(self,name,car):
        """Answer to F beside a locked car."""
        w,u=self.w,self.user(name)
        if not u['gazua']:
            return 'Trancado. Precisa de uma gazua.' if u['contato'] else 'Trancado. Dizem que um sujeito vende gazuas à noite, em um beco ao lado da '+self.w.firms.title(SHOP)+'.'
        low=w.online[name]['gesture']=='agachar'
        def seen(n):
            w.crime.raise_heat(n,1)
            p=w.online[n]
            w.cases.add('carro','rua',0,p['x'],p['z'],car.owner,n,not p['mask'])
        def watch(n,dt):
            if car.seat or car.fire or car.wreck:return 'Tarde demais.'
            if w.crime.watched(n,6 if low else 10) and self.random.random()<dt*.1:
                seen(n)
                return 'Viram você mexendo no carro e chamaram a polícia!'
            return ''
        def done(n):
            if self.random.random()<BREAK:
                u['gazua']-=1
                if self.random.random()<.5:return f"A gazua quebrou. Restam {u['gazua']}."
            car.open,car.alone=n,0.0
            if car.owner:w.estate.write(car.owner,'O alarme do seu carro disparou: alguém abriu a porta!')
            if car.owner or self.random.random()<.25:
                w.mobility.emit('alarm',car.box.x,car.box.z,1)
                seen(n)
            return w.mobility.board(w,n)
        return w.scenes.work(name,'gazua','Abrindo a porta com a gazua',PICK,done,watch)

    # ------------------------------------------------------------ garage: a car of your own
    def desk(self,name):
        u=self.user(name)
        if u['carro']<0:return [['carro','Comprar um carro',f'{CAR_PRICE} EC']]
        return [['guincho','Trazer o meu carro até aqui',f'{TOW} EC'],['vender_carro','Vender o meu carro',f'+{CAR_PRICE//2} EC']]

    def deal(self,name,what,shop):
        u,x,z=self.user(name),STORES[shop][0],STORES[shop][1]+8
        if what=='carro':
            i=self.free()
            if i<0:return 'Nenhum carro à venda agora. Volte depois.'
            if not self.w.life.pay(u,CAR_PRICE):return 'Saldo insuficiente.'
            u['carro']=i
            self.fleet()[i].owner=name
            self.bring(self.fleet()[i],x,z)
            self.w.town.report(f'{name} comprou um carro')
            return 'O carro é seu! Está na rua, em frente à oficina.'
        c=self.mine(name)
        if what=='guincho':
            if not c or c.seat:return 'O seu carro está sendo usado agora.'
            if u['cash']<TOW:return 'Saldo insuficiente.'
            if not self.bring(c,x,z):return 'Não há vaga na rua agora.'
            u['cash']-=TOW
            return 'O guincho deixou o seu carro na rua.'
        if c and c.seat:return 'O seu carro está sendo usado agora.'
        if c:c.owner=''
        u['carro']=-1
        u['cash']+=CAR_PRICE//2
        return f'Carro vendido • +{CAR_PRICE//2} EC'

    def bring(self,c,x,z):
        """Parks by the kerb of the nearest street with room."""
        from mobility import solid
        sx,sz,along=road(x,z)
        a=math.pi/2 if along else 0.0
        for d in (0,6,-6,12,-12,18,-18,24,-24):
            for side in (2.9,-2.9):
                px,pz=(sx+d,sz+side) if along else (sx+side,sz+d)
                if any(abs((px if along else pz)-s)<8 for s in (STREETS_X if along else STREETS_Z)):continue
                b=c.at(px,pz,a)
                if solid(b,self.w.data['lots']) or self.w.mobility.contact(b,[(p['x'],p['z']) for p in self.w.online.values()],ignore=c):continue
                c.place(px,pz,a)
                c.open=''
                return True
        return False

    # ------------------------------------------------------------ the dealer
    def out(self):
        h=(8+self.w.data['seconds']/150)%24
        return h>=OPEN or h<SHUT
    def here(self,name,p):
        return self.out() and p['car']<0 and not p['level'] and math.hypot(p['x']-SPOT[0],p['z']-SPOT[1])<2.1
    def bag(self,name,p):
        b=self.user(name)['pacote']
        return bool(b) and p['car']<0 and not p['level'] and math.hypot(p['x']-b[0],p['z']-b[1])<1.9
    def prompt(self,name,p):
        return 'Pegar o pacote' if self.bag(name,p) else 'Falar com o sujeito' if self.here(name,p) else ''

    def use(self,name):
        p,u=self.w.online[name],self.user(name)
        if self.bag(name,p):
            what=u['pacote'][2]
            u['pacote']=None
            p.update(gesture='build',duration=.9)
            if what[:5]=='gazua':
                u['gazua']+=3 if what=='gazua3' else 1
                return f"Gazua no bolso ({u['gazua']}). Chegue ao lado de um carro e aperte F."
            if what=='mascara':
                u['mask']=True
                return 'Máscara guardada. Ela esconde o rosto das câmeras.'
            from holdup import ROUNDS
            u['ammo']+=ROUNDS
            return f"Você tem {u['ammo']} balas."
        if p['cop']=='policia' or u['heat']>=1:
            self.talk('Polícia? Nunca vi essa pessoa.' if p['cop'] else 'Você está trazendo a polícia. Some daqui!')
            return ''
        first=not u['contato']
        u['contato']=True
        self.talk(HELLO[1] if first else 'Pede pelo celular. Eu deixo escondido.')
        return 'Contato novo no celular: Sombra.' if first else ''
    def talk(self,text):self.say,self.left=text,4.0

    def wire(self):
        """Drawn like the drivers who left their cars, with its own look."""
        if not self.out():return {}
        return {'sombra':[*SPOT,False,0,math.pi,self.say,[0,3,1,1,0,2,18,3,1,5],1.0]}

    # ------------------------------------------------------------ the phone
    def owns(self,at):return at=='mercado'
    def back(self,name,at):return 'home'
    def screen(self,name,at):
        u,p=self.user(name),self.w.online[name]
        note=f"Gazuas no bolso: {u['gazua']}."
        if u['pacote']:note+=' Tem um pacote esperando por você: siga a marca no mapa.'
        note+=' Também compro carros "achados": pare na avenida do oeste e chame.'
        rows=[] if u['pacote'] else [[k,t,f'{c} EC'] for k,(t,c) in GOODS.items() if (k!='mascara' or not u['mask']) and (k!='municao' or u['gun']) and (k!='radio' or u['heat']>=1)]
        if self.stolen(name):rows.insert(0,['desmanche','Vender o carro que está na avenida',f'{self.worth(self.stolen(name))} EC'])
        return 'Sombra',note,rows

    def stolen(self,name):
        """The car this player opened with a picklock, parked at the drop."""
        return next((c for c in self.fleet() if c.open==name and c.owner!=name and c.kind==CAR and not c.seat and not c.wreck and not c.fire and math.hypot(c.box.x-DROP[0],c.box.z-DROP[1])<13),None)
    def worth(self,c):return round(max(90,300-c.damage*2.2))

    def act(self,name,at,what):
        u,p=self.user(name),self.w.online[name]
        if p['cop']=='policia':return 'O contato não responde.'
        if what=='desmanche':
            c=self.stolen(name)
            if not c:return ''
            wait=REST-(self.w.data['seconds']-u['desmanche'])
            if wait>0:return f'Sombra: Muita polícia na rua. Volte em {math.ceil(wait/60)} min.'
            pay=self.worth(c)
            u['desmanche']=self.w.data['seconds']
            u['cash']+=pay
            u['loot']+=pay
            c.open=''
            home=c.at(*c.home)
            # It comes back to its old place, repaired, as after a wreck.
            if self.w.mobility.contact(home,[(q['x'],q['z']) for q in self.w.online.values()],ignore=c):c.wreck=4
            else:c.place(*c.home)
            return f'Sombra: Belo achado. +{pay} EC'
        if what not in GOODS or u['pacote']:return ''
        if not self.w.life.pay(u,GOODS[what][1]):return 'Saldo insuficiente.'
        if what=='radio':
            u['heat']=max(0.0,u['heat']-1)
            return 'Sombra: Mandei a viatura para o outro lado da cidade.'
        near=sorted(ALLEYS,key=lambda q:math.hypot(q[0]-p['x'],q[1]-p['z']))[1:6]
        x,z=self.w.gigs.spot(*self.random.choice(near))
        u['pacote']=[round(x,2),round(z,2),what]
        p['phone']=None
        return 'Sombra: Deixei em um beco. Siga a marca.'

    def task(self,name):
        b=self.user(name)['pacote']
        if not b or self.w.online[name]['gig']:return None
        return dict(title='Encomenda',text='Pegue o pacote no beco',prop='parcel',x=b[0],z=b[1],left=-1,n=1,of=1,pay=0,note='Sombra')

    def advance(self,dt):
        self.left-=dt
        if self.left<=0:
            self.say=''
            if self.out() and any(self.here(n,p) and not self.user(n)['contato'] for n,p in self.w.online.items()):self.talk(HELLO[0])
        for c in self.fleet():
            if c.owner and c.owner not in self.w.online:c.owner=''
            if not c.open:continue
            c.alone=0.0 if c.seat else c.alone+dt
            if c.alone>FORGET or c.wreck or c.open not in self.w.online:c.open=''
