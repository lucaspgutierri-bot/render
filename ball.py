"""Beach football: one ball, two goals and whoever is there. Walking into the ball pushes it and E kicks it the way
the player looks. The side of a player is where they came in from; the score restarts when the field empties."""
import math,random
from extras import Extra
FIELD=[-37.7,77.1,7.8,4.3]          # centre and half sizes; the goals are on the short sides
GOAL=1.5                         # half width of a goal
HIGH=1.9
R=.17
PRIZE,DAILY=6,10                 # EC for a goal, and goals paid per city day

class Ball(Extra):
    key='ball'
    def __init__(self,world):
        super().__init__(world)
        self.score=[0,0]
        self.random=random.Random()
        self.reset()

    def reset(self):
        self.x,self.z,self.y=FIELD[0],FIELD[1],R
        self.v=[0.0,0.0,0.0]
        self.last=''
        self.wait=0.0
    def setup(self,u):u.setdefault('gols',0)
    def enter(self,p):p.update(kick=0.0,side=-1)

    def near(self,p,more=2.0):return p['car']<0 and not p['level'] and p['down']<=0 and not p['fly'] and abs(p['x']-FIELD[0])<FIELD[2]+more and abs(p['z']-FIELD[1])<FIELD[3]+more
    def players(self):return [n for n,p in self.w.online.items() if self.near(p)]
    def reach(self,p):return self.near(p,4) and self.y<1.2 and math.hypot(self.x-p['x'],self.z-p['z'])<1.35 and self.wait<=0

    def prompt(self,name):
        p=self.w.online[name]
        return 'Chutar a bola' if self.reach(p) and not p['carry'] else ''

    def use(self,name):
        p=self.w.online[name]
        if p['kick']>0:return ''
        a=p['a']
        power=13.0 if p['running'] or p['walk'] else 9.5
        dx,dz=-math.sin(a),-math.cos(a)
        self.v=[dx*power,3.2 if power>10 else 2.2,dz*power]
        self.last=name
        p.update(kick=.5,gesture='chutar',duration=.45)
        self.w.life.add(self.user(name),{4:.6})
        return ''

    def advance(self,dt):
        crowd=self.players()
        for n,p in self.w.online.items():
            p['kick']=max(0,p['kick']-dt)
            if n in crowd:
                if p['side']<0:p['side']=0 if p['x']<FIELD[0] else 1
            elif not self.near(p,9):p['side']=-1
        if not crowd and not any(self.near(p,9) for p in self.w.online.values()):
            if self.score!=[0,0] or self.x!=FIELD[0]:
                self.score=[0,0]
                self.reset()
            return
        if self.wait>0:
            self.wait-=dt
            if self.wait<=0:self.reset()
            return
        # Feet: the ball leaves a little faster than who touches it.
        for n in crowd:
            p=self.w.online[n]
            dx,dz=self.x-p['x'],self.z-p['z']
            d=math.hypot(dx,dz)
            if d<.62 and self.y<1 and p['kick']<=0:
                d=max(d,.01)
                push=7.2 if p['running'] else 4.8 if p['walk'] else 1.2
                # Somebody walking takes the ball along instead of only bouncing it away.
                hx,hz=-math.sin(p['a']),-math.cos(p['a'])
                ux,uz=(dx/d*.45+hx*.55,dz/d*.45+hz*.55) if p['walk'] else (dx/d,dz/d)
                self.v[0],self.v[2]=ux*push,uz*push
                self.x,self.z=p['x']+dx/d*.63,p['z']+dz/d*.63
                self.last=n
        self.x+=self.v[0]*dt
        self.z+=self.v[2]*dt
        self.y+=self.v[1]*dt
        self.v[1]-=14*dt
        if self.y<R:
            self.y=R
            self.v[1]=-self.v[1]*.45 if self.v[1]<-1.2 else 0.0
        k=math.exp(-dt*(1.9 if self.y<=R+.02 else .25))       # sand holds the ball
        self.v[0]*=k
        self.v[2]*=k
        rx,rz=self.x-FIELD[0],self.z-FIELD[1]
        if abs(rx)>FIELD[2]:
            if abs(rz)<GOAL and self.y<HIGH:return self.goal(0 if rx>0 else 1)
            self.x=FIELD[0]+math.copysign(FIELD[2],rx)
            self.v[0]*=-.5
        if abs(rz)>FIELD[3]:
            self.z=FIELD[1]+math.copysign(FIELD[3],rz)
            self.v[2]*=-.5

    def goal(self,side):
        """side: who scored, 0 for those who attack to the east."""
        self.score[side]+=1
        self.wait=3.0
        n=self.last
        own=n in self.w.online and self.w.online[n]['side']==1-side
        text='GOL!' if n not in self.w.online else f'Gol contra de {n}!' if own else f'GOL de {n}!'
        text+=f' {self.score[0]} a {self.score[1]}'
        if n in self.w.online and not own:
            u=self.user(n)
            u['gols']+=1
            today=u.get('gols_hoje',[-1,0])
            if today[0]!=self.day():today=[self.day(),0]
            if today[1]<DAILY and len(self.players())>1:
                today[1]+=1
                u['cash']+=PRIZE
            u['gols_hoje']=today
            self.w.life.add(u,{4:6,5:4})
            self.w.online[n].update(gesture='dancar',duration=2.6)
        for m,p in self.w.online.items():
            if self.near(p,9):self.tell(m,text)

    def wire(self):return [round(self.x,2),round(self.y,2),round(self.z,2),round(self.v[0],1),round(self.v[2],1),*self.score]
