"""Pets: adoption, food, play, tricks and the dog that guards the house. game/pet.gd draws them.

One dog or cat per account, in u['pet']. It never gets hurt and never dies: a neglected pet becomes sad,
does no tricks and loves its owner a little less. The body in the street (self.bodies) follows the steps
of the owner, so it passes where the owner passed and never goes through a wall. Left at home it stays in
the living room, and a dog there wakes the street when somebody breaks in, even with the owner away.
Three residents walk with their own dogs.
"""
import math,random,time
import guard
from plan import KINDS,LOTS,SURF,HOUSE,BEACH

FOME,SEDE,SONO,HIGIENE,DIVERSAO,SOCIAL=range(6)
KIND=['Cachorro','Gato']
FEE=[120,90]
COATS=[['caramelo','preto','branco','malhado'],['rajado','preto','laranja','cinza']]
CALL=[['Rex','Pipoca','Thor','Mel','Paçoca','Luna','Bolota','Farofa'],['Mia','Tom','Frajola','Nina','Pudim','Amora','Félix','Lili']]
FOOD,MEALS,BAG=22,5,15              # price of a bag, meals in it and how many fit in the backpack
# love needed: id, label, seconds. A cat has its own idea of tricks.
TRICKS=[(15,'sentar','Senta!',4.0),(30,'deitar','Deita!',5.0),(50,'pata','Dá a pata!',4.0),(70,'rolar','Rola!',2.6)]
BONDS=[(75,'Inseparáveis'),(45,'Muito amigos'),(20,'Amigos'),(0,'Ainda se conhecendo')]
WALKERS={29:0,33:3,36:2}            # resident: coat of the dog
HUNGRY,DULL=5400.0,3800.0           # seconds until an empty bowl and until boredom
SIDE=2.1                            # how close it stops
NAME=14

def hypot(a,b):return math.hypot(a,b)

class Body:
    """A pet in the city. pose: '', sentar, deitar, pata, rolar, feliz, comer, latir."""
    def __init__(self,kind,coat,x,z,a=0.0):
        self.kind,self.coat,self.x,self.z,self.a=kind,coat,x,z,a
        self.speed=self.still=self.clock=0.0
        self.pose=''
        self.trail=[]
        self.ball=None              # [x, z, stage, seconds]: 1 flying, 2 on the ground, 3 in the mouth
        self.lot=-1                 # at home
    def show(self,pose,seconds):self.pose,self.clock,self.still=pose,seconds,0.0
    def wire(self):
        row=[round(self.x,2),round(self.z,2),round(self.a,2),round(self.speed,1),self.kind,self.coat,self.pose]
        return row+[[round(self.ball[0],2),round(self.ball[1],2),self.ball[2]]] if self.ball else row

class Pets:
    def __init__(self,world):
        self.w=world
        self.random=random.Random()
        self.bodies={}

    def setup(self,u):u.setdefault('pet',None)
    def enter(self,p):p.update(ball=0.0)
    def user(self,name):return self.w.data['accounts'][name]
    def body(self,name):return self.bodies.get(name)

    # ------------------------------------------------------------ the shop
    def rows(self,i):return [['bichos','Animais','Adoção e ração']] if KINDS[i]=='garden' else []

    def menu(self,name,i):
        p,u=self.w.online[name],self.user(name)
        if p['tab']!='bichos' or KINDS[i]!='garden':return None
        pet=u['pet']
        if pet:
            title=f"{pet['name']} • ração para {pet['bag']} refeições"
            rows=[['racao',f'Ração para {MEALS} refeições',f'{FOOD} EC'],['doar',f"Procurar outra família para {pet['name']}",'']]
        else:
            title='Adotar um amigo'
            rows=[[f'ad_{k}_{c}',f'{KIND[k]} {coat}',f'{FEE[k]} EC'] for k in (0,1) for c,coat in enumerate(COATS[k])]
        return dict(id=f's{i}',title=title,hint='Serviços',rows=rows+[['sair_tab','Voltar','']])

    def act(self,name,what,i):
        """Runs a row of the shop. None when it is not from here."""
        p,u=self.w.online[name],self.user(name)
        if KINDS[i]!='garden':return None
        if what=='bichos':
            p['tab']='bichos'
            return ''
        if p['tab']!='bichos' or what not in [r[0] for r in self.menu(name,i)['rows']]:return None
        pet=u['pet']
        if what=='sair_tab':
            p['tab']=''
            return ''
        if what=='racao':
            if pet['bag']+MEALS>BAG:return 'Não cabe mais ração na mochila.'
            if not self.w.life.pay(u,FOOD):return 'Saldo insuficiente.'
            pet['bag']+=MEALS
            return 'Ração na mochila.'
        if what=='doar':
            # A second press confirms, so nobody loses a friend by mistake.
            if time.monotonic()-p.get('goodbye',-9)>6:
                p['goodbye']=time.monotonic()
                return f"Tem certeza? Escolha de novo para se despedir de {pet['name']}."
            u['pet']=None
            self.bodies.pop(name,None)
            return f"{pet['name']} foi para uma família com quintal."
        kind,coat=(int(t) for t in what[3:].split('_'))
        if not self.w.life.pay(u,FEE[kind]):return 'Saldo insuficiente.'
        u['pet']=dict(kind=kind,coat=coat,name=self.random.choice(CALL[kind]),food=70.0,fun=70.0,love=5.0,bag=2,home=False)
        p['tab']=''
        self.w.town.report(f'{name} adotou um '+KIND[kind].lower())
        return f"{u['pet']['name']} agora é da família! Cuide dele pelo celular, em Animal."

    # ------------------------------------------------------------ the phone
    def bond(self,pet):return next(l for v,l in BONDS if pet['love']>=v)
    def mood(self,pet):return 'com fome' if pet['food']<25 else 'entediado' if pet['fun']<25 else 'feliz'

    def screen(self,name):
        """title, note and rows of the app 'bicho'."""
        pet=self.user(name)['pet']
        if not pet:return 'Animal','Você ainda não tem um animal. A adoção fica na loja de plantas.',[]
        note=f"{KIND[pet['kind']]} {COATS[pet['kind']][pet['coat']]}, {self.mood(pet)}. {self.bond(pet)}.\nComida {round(pet['food'])}% • Diversão {round(pet['fun'])}% • Carinho {round(pet['love'])}%"
        rows=[['comida','Dar comida',f"{pet['bag']} na mochila"],['carinho','Fazer carinho',''],['bola','Jogar a bolinha','']]
        rows+=[[f't_{k}',label,''] for need,k,label,_ in TRICKS if pet['love']>=need]
        rows.append(['passear','Chamar para passear',''] if pet['home'] else ['ficar','Deixar em casa','Um cachorro vigia a casa' if pet['kind']==0 else ''])
        return pet['name'],note,rows

    def do(self,name,what):
        p,u=self.w.online[name],self.user(name)
        pet,b=u['pet'],self.body(name)
        if not pet:return ''
        n=pet['name']
        if what=='passear':
            pet['home']=False
            self.bodies.pop(name,None)
            return f'{n} vem com você.'
        if what=='ficar':
            i=self.w.mobility.routine.lot_of(name)
            if i<0:return 'Você precisa de uma casa pronta para deixar o seu animal.'
            pet['home']=True
            self.bodies.pop(name,None)
            return f'{n} vai ficar em casa.'
        if not b or p['level'] or hypot(b.x-p['x'],b.z-p['z'])>6:return f'{n} está longe de você.'
        if b.ball:return f'{n} está atrás da bolinha.'
        turn=lambda:setattr(b,'a',math.atan2(b.x-p['x'],b.z-p['z']))
        if what=='comida':
            if pet['food']>85:return f'{n} está sem fome.'
            if not pet['bag']:return 'A ração acabou. Compre mais na loja de plantas.'
            pet['bag']-=1
            pet['food']=min(100.0,pet['food']+45)
            self.like(pet,2)
            b.show('comer',4.0)
            p.update(gesture='build',duration=.9)
            return f'{n} está comendo.'
        if what=='carinho':
            turn()
            p.update(gesture='build',duration=1.4)
            b.show('feliz',3.0)
            if pet.get('petted',-999)>self.w.data['seconds']-60:return f'{n} gostou!'
            pet['petted']=self.w.data['seconds']
            self.like(pet,2)
            self.w.life.add(u,{SOCIAL:5,DIVERSAO:3})
            return f'{n} adorou o carinho.'
        if self.mood(pet)!='feliz' and what!='bola' or pet['food']<10:return f'{n} está {self.mood(pet)} e não quer brincar.'
        if what=='bola':return self.throw(p,b,n)
        for need,k,_,seconds in TRICKS:
            if what=='t_'+k and pet['love']>=need:
                turn()
                # Cats obey when they want to.
                if pet['kind'] and self.random.random()<.35:
                    b.show('deitar',4.0)
                    return f'{n} olhou para você e deitou.'
                b.show(k,seconds)
                pet['fun']=min(100.0,pet['fun']+4)
                self.w.life.add(u,{DIVERSAO:3})
                return f'Muito bem, {n}!'
        return ''

    def like(self,pet,much):pet['love']=max(0.0,min(100.0,pet['love']+much))

    def rename(self,name,text):
        pet=self.user(name)['pet']
        text=' '.join(text.split())
        if not pet:return ''
        if not 2<=len(text)<=NAME:return f'O nome precisa ter de 2 a {NAME} letras.'
        if guard.rude(text) or guard.mask(text)!=text:return 'Escolha outro nome.'
        pet['name']=text
        return f'Agora ele se chama {text}.'

    # ------------------------------------------------------------ the ball
    def throw(self,p,b,n):
        fx,fz=-math.sin(p['a']),-math.cos(p['a'])
        far=0.0
        while far<10 and self.free(p['x']+fx*(far+.5),p['z']+fz*(far+.5)):far+=.5
        if far<3:return 'Não há espaço para jogar a bolinha aqui.'
        b.ball=[p['x']+fx*far,p['z']+fz*far,1,.35+far*.06]
        b.pose=''
        b.trail=[]
        p.update(gesture='wave',duration=.6)
        return f'Pega, {n}!'

    def free(self,x,z):
        beach=BEACH[0]<x<BEACH[2] and z>=SURF
        return not beach and not self.w.blocked(x,z) and not self.w.mobility.blocked(x,z)

    def fetch(self,name,p,b,pet,dt):
        ball=b.ball
        ball[3]-=dt
        if ball[2]==1 and ball[3]<=0:ball[2:]=[2,12.0]
        goal=(ball[0],ball[1]) if ball[2]<3 else (p['x'],p['z'])
        d=hypot(goal[0]-b.x,goal[1]-b.z)
        if ball[2]==3:ball[0],ball[1]=b.x,b.z
        if ball[2]==2 and d<.45:ball[2:]=[3,12.0]
        elif ball[2]==3 and d<1.5:
            b.ball=None
            b.show('feliz',2.0)
            pet['fun']=min(100.0,pet['fun']+30)
            self.like(pet,1.5)
            self.w.life.add(self.user(name),{DIVERSAO:8,SOCIAL:3})
            p.update(msg=f"{pet['name']} trouxe a bolinha!",seq=p['seq']+1)
        elif ball[3]<=0 and ball[2]!=1:b.ball=None         # something is in the way
        else:self.run(b,goal,6.4 if d>1 else 3.0,dt)

    # ------------------------------------------------------------ moving
    def run(self,b,goal,speed,dt):
        dx,dz=goal[0]-b.x,goal[1]-b.z
        d=hypot(dx,dz)
        if d<.02:
            b.speed=0.0
            return
        step=min(d,speed*dt)
        b.x+=dx/d*step
        b.z+=dz/d*step
        b.speed=speed
        want=math.atan2(-dx,-dz)
        turn=(want-b.a+math.pi)%math.tau-math.pi
        b.a=(b.a+max(-9*dt,min(9*dt,turn)))%math.tau

    def follow(self,b,x,z,dt,wait=False):
        """Steps on the trail of the owner. wait: the owner is where it cannot go."""
        last=b.trail[-1] if b.trail else (b.x,b.z)
        if not wait and hypot(x-last[0],z-last[1])>.45:
            b.trail.append((x,z))
            if len(b.trail)>60:b.trail.pop(0)
        d=hypot(x-b.x,z-b.z)
        if not wait and d>26:
            b.x,b.z,b.trail=x,z,[]
        b.clock=max(0.0,b.clock-dt)
        if b.clock==0 and b.pose:b.pose=''
        while b.trail and hypot(b.trail[0][0]-b.x,b.trail[0][1]-b.z)<.35:b.trail.pop(0)
        if d>SIDE and b.trail and b.pose in ('','sentar','deitar'):
            b.pose=''
            b.still=0.0
            self.run(b,b.trail[0],min(7.6,1.6+(d-SIDE)*1.9),dt)
            return
        b.speed=0.0
        b.still+=dt
        # Close to a quiet owner it sits, and then lies down.
        if not b.pose:b.pose='deitar' if b.still>24 else 'sentar' if b.still>5 else ''

    def room(self,i):
        """A free place of the living room of lot i, relative to it."""
        lot=self.w.data['lots'][i]
        spots=[(x*.4,z*.4) for x in range(-10,11) for z in range(-15,6)]
        for x,z in sorted(spots,key=lambda s:hypot(s[0]+1.6,s[1]-.4)):
            if HOUSE[0]+.6<x<HOUSE[2]-.6 and HOUSE[1]+.6<z<HOUSE[3]-.6 and not any(self.w.house(lot,0,x+dx,z+dz) for dx,dz in ((0,0),(.35,0),(-.35,0),(0,.35),(0,-.35))):return x,z
        return 0.0,-1.0

    def ready(self,i):return i>=0 and self.w.data['lots'][i]['step']>=5

    # ------------------------------------------------------------ guarding
    def guards(self,owner):
        """The dog waiting in the house of this player, or None."""
        pet=self.w.data['accounts'].get(owner,{}).get('pet')
        return pet if pet and pet['kind']==0 and pet['home'] else None

    def alarm(self,i,x,z):
        """Somebody broke into lot i. Returns what the thief reads, or ''."""
        owner=self.w.data['lots'][i]['owner']
        pet=self.guards(owner)
        if not pet:return ''
        self.w.mobility.emit('bark',x,z,1)
        b=self.body(owner)
        if b:b.show('latir',12.0)
        self.w.crime.tell(owner,f"{pet['name']} está latindo: alguém entrou na sua casa!")
        self.like(pet,3)
        return f"{pet['name']} começou a latir e acordou a rua!"

    # ------------------------------------------------------------ each step
    def advance(self,dt):
        w=self.w
        now=set()
        for i,lot in enumerate(w.data['lots']):
            u=w.data['accounts'].get(lot['owner']) if lot['owner'] else None
            pet=u and u.get('pet')
            if not pet or not pet['home'] or lot['step']<5:continue
            name=lot['owner']
            now.add(name)
            b=self.bodies.get(name)
            if not b or b.lot!=i:
                x,z=self.room(i)
                b=self.bodies[name]=Body(pet['kind'],pet['coat'],LOTS[i][0]+x,LOTS[i][1]+z,math.pi)
                b.lot=i
            b.clock=max(0.0,b.clock-dt)
            if b.clock==0:b.show(self.random.choice(['deitar','deitar','sentar','']),self.random.uniform(8,30))
            if b.pose=='latir' and self.random.random()<dt*.8:w.mobility.emit('bark',b.x,b.z,.9)
        for name,p in w.online.items():
            u=self.user(name)
            pet=u['pet']
            if not pet:continue
            if pet['home'] and name not in now:pet['home']=False          # the house was sold
            slow=.5 if pet['home'] else 1.0
            before=pet['food']
            pet['food']=max(0.0,pet['food']-dt*100/HUNGRY*slow)
            pet['fun']=max(0.0,pet['fun']-dt*100/DULL*slow)
            if before>=25>pet['food']:p.update(msg=f"{pet['name']} está com fome.",seq=p['seq']+1)
            if pet['food']==0:self.like(pet,-dt*.01)
            if pet['home'] or p['car']>=0 or p['level'] or p['fly'] or p['evict'] or u['jail']>0 or p['x']>=100:continue
            now.add(name)
            b=self.bodies.get(name)
            if not b or b.lot>=0:
                b=self.bodies[name]=Body(pet['kind'],pet['coat'],p['x'],p['z'],p['a'])
            if b.ball:self.fetch(name,p,b,pet,dt)
            else:self.follow(b,p['x'],p['z'],dt,p['z']>SURF and w.beach.at(p))
            if p['walk'] and self.mood(pet)=='feliz':
                self.like(pet,dt*.012)
                w.life.add(u,{DIVERSAO:dt*.02,SOCIAL:dt*.025})
            # A dog talks now and then, and complains about guns.
            if pet['kind']==0 and self.random.random()<dt*(.4 if self.threat(p,name) else .012):
                w.mobility.emit('bark',b.x,b.z,.8,2)
                if not b.pose and b.speed==0:b.show('latir',1.2)
            elif pet['kind'] and self.random.random()<dt*.012:w.mobility.emit('meow',b.x,b.z,.6,2)
        for i,coat in WALKERS.items():
            c=w.mobility.crowd[i]
            key=f'#{i}'
            if c.state==5:continue
            now.add(key)
            b=self.bodies.get(key)
            if not b:b=self.bodies[key]=Body(0,coat,c.x,c.z)
            self.follow(b,c.x,c.z,dt)
        for k in [k for k in self.bodies if k not in now]:del self.bodies[k]

    def threat(self,p,name):
        return any(q['armed'] and n!=name and not q['level'] and hypot(q['x']-p['x'],q['z']-p['z'])<11 for n,q in self.w.online.items())
