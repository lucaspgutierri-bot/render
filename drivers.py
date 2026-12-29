"""People who drive the cars of the traffic. Knock on the window, stand in front of the car or hit it
and the driver complains, gets out, argues and goes back. A gun or a fire makes them run.

wire(): {car: [x, z, walking, state, angle, words]}. State 9 is somebody still inside, who only talks;
the others are the same as in Walker. The client draws person RIDERS[car % len(RIDERS)] of plan.py.
"""
from math import hypot,atan2
from mobility import Walker
from plan import RIDERS

MOST=3            # drivers in the street at the same time
REST=70           # seconds before the same driver loses the temper again
INSIDE=['Que foi?','Tá precisando de alguma coisa?','Ei, cuidado com o vidro!','Não encosta no carro, por favor!']
HONKS=['Sai da frente!','Vai ficar parado aí?','Tenho hora pra chegar!','Anda, pessoa!']
ANGRY=[['Qual é o seu problema?','Você acha isso engraçado?','Me deixa trabalhar em paz!'],
       ['Pronto, desci. O que você quer?','Fica batendo no carro dos outros!','Que falta de educação!'],
       ['Você quer conversar? Então fala!','Já estou atrasado por sua causa.','Vê se cresce!']]
CRASH=[['Olha o que você fez no meu carro!','Quem vai pagar esse conserto?','Você tirou a carteira onde?'],
       ['Você não olha pra frente, não?','Esse carro nem está pago ainda!','E agora, como fica?'],
       ['Meu carro novinho!','Presta atenção no trânsito!','Vai pagar ou vou ter que chamar alguém?']]
SAY=2.9           # seconds of each line

class Driver(Walker):
    def __init__(self,car,i,x,z,who,kind):
        super().__init__(0)
        # Even numbers scream with a man's voice, odd ones with a woman's.
        self.i=200+RIDERS[i%len(RIDERS)][0]
        self.car,self.who,self.kind=car,who,kind
        self.x,self.z=x,z
        self.act,self.age,self.lines,self.words='anda',0.0,[],''
        self.room=('rua',i)      # makes the client use the angle while standing

class Drivers:
    def __init__(self,world):
        self.w=world
        self.out={}          # car number: Driver
        self.talk={}         # car number: [words, seconds left] of who is still inside
        self.nag={}          # car number: [who, how annoyed, kind]
        self.rest={}

    def cars(self):return self.w.mobility.traffic

    # ------------------------------------------------------------- what players do
    def near(self,p):
        """Number of the stopped car within reach of somebody on foot, or -1."""
        if p['level'] or p['car']>=0:return -1
        best=(1.25,-1)
        for i,c in enumerate(self.cars()):
            dx,dz=p['x']-c.box.x,p['z']-c.box.z
            if abs(dx)>4 or abs(dz)>4 or c.wreck or c.fire or c.speed>.8 or i in self.out:continue
            side,along=abs(dx*c.box.c-dz*c.box.s)-c.box.w,abs(dx*c.box.s+dz*c.box.c)-c.box.l
            best=min(best,(hypot(max(0,side),max(0,along)),i))
        return best[1]

    def facing(self,name,p):
        """The driver in the street who is angry with this player and close enough to listen."""
        for i,d in self.out.items():
            if d.who==name and d.act=='fala' and hypot(p['x']-d.x,p['z']-d.z)<2.6:return i
        return -1

    def cost(self,i):return 20+int(self.cars()[i].damage*.8)

    def prompt(self,name,p):
        i=self.facing(name,p)
        if i>=0:return f'Pagar o conserto • {self.cost(i)} EC' if self.out[i].kind=='batida' else 'Pedir desculpas'
        return 'Bater no vidro' if self.near(p)>=0 else ''

    def use(self,name):
        p,u=self.w.online[name],self.w.data['accounts'][name]
        i=self.facing(name,p)
        if i>=0:
            d=self.out[i]
            if d.kind=='batida':
                price=0 if self.w.motor.insured(name) else self.cost(i)
                if u['cash']<price:return f'Faltam {price-u["cash"]} EC para o conserto.'
                u['cash']-=price
                self.cars()[i].heal()
                self.leave(d,'Tá certo. Assim a gente se entende.')
                self.w.save()
                return f'Conserto pago • -{price} EC' if price else 'O seguro pagou o conserto.'
            self.leave(d,'Tudo bem. Mas presta mais atenção.')
            p.update(gesture='wave',duration=1.2)
            return 'Você pediu desculpas.'
        i=self.near(p)
        if i<0:return ''
        c=self.cars()[i]
        p.update(gesture='mexer',duration=.7,a=atan2(p['x']-c.box.x,p['z']-c.box.z))
        self.w.mobility.emit('knock',p['x'],p['z'],1)
        if self.rest.get(i,-1)>self.w.mobility.age:
            self.say(i,'De novo você? Me deixa!')
            return ''
        self.annoy(i,name,.42,'vidro')
        if i not in self.out:self.say(i,INSIDE[self.pick(i,len(INSIDE))])
        return ''

    def annoy(self,i,name,amount,kind):
        n=self.nag.get(i)
        if not n or n[0]!=name:n=self.nag[i]=[name,0.0,kind]
        n[1]+=amount*(max(1.0,.8+.5*self.cars()[i].temper) if kind=='batida' else .8+.5*self.cars()[i].temper)
        if kind=='batida' or n[2]!='batida':n[2]=kind

    def struck(self,car,name,force):
        """A player's car hit one of the traffic."""
        if force>2.2:self.annoy(self.cars().index(car),name,.35+force*.09,'batida')

    def pick(self,i,n):return (i*7+int(self.w.mobility.age*.5))%n
    def say(self,i,words):self.talk[i]=[words,2.6]

    # ------------------------------------------------------------- the driver
    def door(self,c):
        """Free place beside the driver's door, or the other one."""
        w,m=self.w,self.w.mobility
        near=[(p['x'],p['z']) for p in w.online.values() if abs(p['x']-c.box.x)<4 and abs(p['z']-c.box.z)<4]
        # A place where a player stands is only the last choice.
        for alone in (True,False):
            for side in (-1,1):
                for along in (-.2,.7):
                    k=side*(c.box.w+.62)
                    x,z=c.box.x+c.box.c*k-c.box.s*along,c.box.z-c.box.s*k-c.box.c*along
                    if alone and any(hypot(x-px,z-pz)<.55 for px,pz in near):continue
                    if not w.blocked(x,z) and not m.blocked(x,z):return x,z
        return None

    def step_out(self,i,name,kind):
        c=self.cars()[i]
        at=self.door(c)
        if not at or len(self.out)>=MOST:return False
        d=Driver(c,i,*at,name,kind)
        d.a=c.a+c.yaw
        d.lines=list((CRASH if kind=='batida' else ANGRY)[self.pick(i,3)])
        self.out[i]=d
        c.out=True
        self.w.mobility.out=list(self.out.values())
        return True

    def leave(self,d,words):
        d.act,d.age,d.lines,d.words='volta',0.0,[],words

    def flee(self,d,words):
        if d.act!='foge':self.w.mobility.emit('scream',d.x,d.z,.8,0,d.i)
        d.act,d.age,d.lines,d.words='foge',0.0,[],words

    def back(self,i):
        d=self.out.pop(i)
        d.car.out=False
        self.nag.pop(i,None)
        self.rest[i]=self.w.mobility.age+REST
        self.w.mobility.out=list(self.out.values())

    def advance(self,dt):
        m=self.w.mobility
        for i in list(self.talk):
            self.talk[i][1]-=dt
            if self.talk[i][1]<=0:del self.talk[i]
        self.blocked(dt)
        for i in list(self.nag):
            name,much,kind=n=self.nag[i]
            c=self.cars()[i]
            n[1]-=dt*.025
            if n[1]<=0 or name not in self.w.online or c.wreck:
                if i not in self.out:del self.nag[i]
            elif much>=1 and i not in self.out and not c.fire and c.speed<.3 and abs(c.push[0])+abs(c.push[1])<.3 and c.stun<=0 and self.rest.get(i,-1)<=m.age:
                p=self.w.online[name]
                if hypot(p['x']-c.box.x,p['z']-c.box.z)<14 and not p['level']:self.step_out(i,name,kind)
        for i,c in enumerate(self.cars()):
            if c.fire and i not in self.out and self.step_out(i,'','fogo'):self.flee(self.out[i],'Tá pegando fogo! Sai de perto!')
        for i in list(self.out):self.live(i,self.out[i],dt)

    def blocked(self,dt):
        """Whoever stands or parks in front of a car that could go."""
        for name,p in self.w.online.items():
            if p['level'] or p['down']>0 or p['fly'] or p['x']>=100:continue
            if p['car']>=0 and (self.w.mobility.fleet[p['car']].seat!=name or abs(self.w.mobility.fleet[p['car']].speed)>.5):continue
            for i,c in enumerate(self.cars()):
                if c.speed>.2 or c.wait<.8 or i in self.out or abs(p['x']-c.box.x)>8 or abs(p['z']-c.box.z)>8:continue
                f,l=c.relative(p['x'],p['z'])
                if 0<f<7.5 and abs(l-c.off)<1.5 and self.rest.get(i,-1)<=self.w.mobility.age:
                    self.annoy(i,name,dt*.22,'parado')
                    if i not in self.talk and int(c.wait*4)%22==0:self.say(i,HONKS[self.pick(i,len(HONKS))])

    def live(self,i,d,dt):
        w,m,c=self.w,self.w.mobility,d.car
        d.age+=dt
        if d.state in (1,2):
            Walker.advance(d,m,w,0,dt)
            # Never the route of a resident: this one only goes back to the car.
            if d.state==3 or d.state==0:
                d.state=0
                self.leave(d,'Ai... Alguém anotou a placa?')
            return
        if c.wreck and d.act!='foge':self.flee(d,'Meu carro!')
        p=w.online.get(d.who)
        gone=not p or p['level'] or p['fly'] or hypot(p['x']-d.x,p['z']-d.z)>13
        for n,q in w.online.items():
            if q['armed'] and q['car']<0 and not q['level'] and hypot(q['x']-d.x,q['z']-d.z)<9:
                if d.act!='foge':d.who=n
                self.flee(d,'Socorro! Está armado!') if d.act!='foge' else None
                p,d.age=q,min(d.age,2.0)
                break
        d.moving=False
        if d.act=='anda':
            if gone or d.age>9:
                self.leave(d,'Isso, vai embora mesmo!') if gone else setattr(d,'act','fala')
                return
            far=hypot(p['x']-d.x,p['z']-d.z)
            if far<1.7:d.act,d.age='fala',0.0
            elif not self.walk(d,p['x'],p['z'],1.9,dt) and d.stuck>.6:d.act,d.age='fala',0.0
        elif d.act=='fala':
            if gone:return self.leave(d,'Isso, vai embora mesmo!')
            d.a=atan2(d.x-p['x'],d.z-p['z'])
            k=int(d.age/SAY)
            if k<len(d.lines):d.words=d.lines[k]
            elif d.kind=='batida' and c.temper>.45:
                w.crime.raise_heat(d.who,1.0)
                w.crime.tell(d.who,'O motorista chamou a polícia.')
                self.leave(d,'Alô, polícia? Bateram no meu carro!')
            else:self.leave(d,'Ah, quer saber? Tenho mais o que fazer.')
        elif d.act=='foge':
            d.state=4
            x,z=(p['x'],p['z']) if p and not c.fire and not c.wreck else (c.box.x,c.box.z)
            far=hypot(d.x-x,d.z-z)
            if far<.2:x,z,far=c.box.x,c.box.z,hypot(d.x-c.box.x,d.z-c.box.z) or 1
            if far<16:
                # Straight away from the danger, or along the first free side.
                for turn in ((1,0),(.7,.7),(.7,-.7),(0,1),(0,-1)):
                    dx,dz=(d.x-x)/far,(d.z-z)/far
                    dx,dz=dx*turn[0]-dz*turn[1],dz*turn[0]+dx*turn[1]
                    if not w.blocked(d.x+dx*.7,d.z+dz*.7) and self.walk(d,d.x+dx,d.z+dz,3.6,dt):break
            if d.age>3:d.words=''
            if d.age>7 and not c.fire and not c.wreck:
                d.state=0
                self.leave(d,'')
        elif d.act=='volta':
            if d.age>3:d.words=''
            at=self.door(c)
            if d.age>24 or not at and d.age>4 or at and hypot(at[0]-d.x,at[1]-d.z)<.35:return self.back(i)
            if at:self.walk(d,*at,1.8,dt)
        if c.wreck and c.wreck<1 or not c.out:self.back(i)

    def walk(self,d,x,z,pace,dt):
        """A step towards a place, around the own car when it is in the way."""
        w,m,b=self.w,self.w.mobility,d.car.box
        far=hypot(x-d.x,z-d.z)
        if far<.05:return True
        side=lambda px,pz:(px-b.x)*b.c-(pz-b.z)*b.s
        along=lambda px,pz:(px-b.x)*b.s+(pz-b.z)*b.c
        if side(d.x,d.z)*side(x,z)<0 and abs(along(d.x,d.z))<b.l+.55:
            # The nearer end of the car first.
            end=(b.l+.75)*(1 if along(d.x,d.z)+along(x,z)>0 else -1)
            s=(b.w+.62)*(1 if side(d.x,d.z)>0 else -1)
            x,z=b.x+b.c*s+b.s*end,b.z-b.s*s+b.c*end
            far=hypot(x-d.x,z-d.z) or 1
        k=min(1,pace*dt/far)
        nx,nz=d.x+(x-d.x)*k,d.z+(z-d.z)*k
        if m.blocked(nx,nz) or w.blocked(nx,nz):
            for tx,tz in ((nx,d.z),(d.x,nz)):
                if hypot(tx-d.x,tz-d.z)>pace*dt*.3 and not m.blocked(tx,tz) and not w.blocked(tx,tz):nx,nz=tx,tz;break
            else:
                d.stuck+=dt
                return False
        d.stuck=0
        d.a=atan2(d.x-nx,d.z-nz)
        d.x,d.z,d.moving=nx,nz,True
        return True

    def wire(self):
        out={str(i):d.wire()+[d.words] for i,d in self.out.items()}
        for i,(words,_) in self.talk.items():
            if i not in self.out:
                c=self.cars()[i]
                out[str(i)]=[round(c.box.x,1),round(c.box.z,1),False,9,0,words]
        return out
