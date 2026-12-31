"""Rain shared by the whole city. Everything is a function of the city clock, so nothing is saved.

One city hour is 150 connected seconds and day one starts at 8:00. Each day draws zero to two showers.
"""
from random import Random
from math import hypot
from plan import OBJECTS
from places import RAIN
HOUR=150
FADE=30        # seconds for the rain to grow or stop
CLOUDS=110     # the sky closes before the rain and opens after it
DRY=260        # seconds until the ground is dry again
HARD=.85      # showers stronger than this are storms: thunder, flooded streets and sometimes no power
DRAIN=220      # seconds for the streets to empty
OUT=170        # seconds without power, unless somebody repairs it
REPAIR=90      # pay for the repair
BOXES=[(o[1],o[2]) for o in OBJECTS if o[0]=='caixa_luz']
FIRST=(11.0,12.5,.8)   # every city shows its first rain on day one

def showers(day,place=0):
    """[(start, end, strength)] in city hours of that day. Starts stay between 1:00 and 22:00."""
    if day<0:return []
    if day==0:return [FIRST]
    r=Random(day*7919+13+place*50021)
    count=r.choices((0,1,2),RAIN[place])[0]
    out=[]
    for k in range(count):
        a=1+21*(k+r.random())/count
        out.append((a,min(a+r.uniform(1.2,3.6),1+21*(k+1)/count+1),r.uniform(.45,1)))
    return out

def around(seconds,place=0):
    """Showers near this moment as (start, end, strength) in connected seconds."""
    day=int((8+seconds/HOUR)//24)
    for d in (day-1,day,day+1):
        for a,b,k in showers(d,place):yield ((d*24+a-8)*HOUR,(d*24+b-8)*HOUR,k)

def ramp(x):return max(0.0,min(1.0,x))

def now(seconds,place=0):
    """rain, wet ground and clouds, from 0 to 1."""
    rain=wet=cloud=0.0
    for a,b,k in around(seconds,place):
        rain=max(rain,k*ramp(min((seconds-a)/FADE,(b-seconds)/FADE)))
        wet=max(wet,ramp((seconds-a)/70) if seconds<b else ramp(1-(seconds-b)/DRY))
        cloud=max(cloud,ramp(min((seconds-a)/CLOUDS+1,1-(seconds-b)/CLOUDS)))
    return rain,wet,cloud

def storm(seconds,place=0):
    """Strength of the storm and water in the streets from 0 to 1, and the outage: None or (id, index in BOXES)."""
    hard=flood=0.0
    out=None
    for a,b,k in around(seconds,place):
        if k<HARD:continue
        hard=max(hard,ramp(min((seconds-a-20)/40,(b-seconds)/40)))
        top=ramp((min(seconds,b)-a-50)/130)
        flood=max(flood,top if seconds<b else ramp(top-(seconds-b)/DRAIN))
        r=Random(int(a)*31+7)
        dark=a+(b-a)*r.uniform(.3,.5)
        box=r.randrange(len(BOXES))
        if r.random()<.75 and dark<=seconds<dark+OUT:out=(int(a),box)
    return hard,flood,out

def clock(seconds):
    h=(8+seconds/HOUR)%24
    return f'{int(h):02}:{int(h%1*60):02}'

def forecast(seconds,place=0):
    """Short text for the next 24 city hours."""
    for a,b,k in sorted(around(seconds,place)):
        what='Temporal' if k>=HARD else 'Chuva'
        if a<=seconds<b:return f'{what} até {clock(b)}'
        if seconds<a<seconds+24*HOUR:
            later=int((8+a/HOUR)//24)>int((8+seconds/HOUR)//24)
            return f'{what} amanhã às {clock(a)}' if later else f'{what} às {clock(a)}'
    return 'Tempo firme'

class Weather:
    def __init__(self,world):
        self.w=world
        self.force=None     # (rain, wet, clouds) in tests and in the panel, also with (storm, flood, outage)
        self.fixed=None     # outage already repaired
        self.hard=self.flood=0.0
        self.out=None       # place of the broken box, or None
        self.said=''
    def now(self):return self.force[:3] if self.force else now(self.w.data['seconds'],self.w.place)

    def advance(self,dt):
        hard,flood,out=(self.force+(0.0,0.0,None))[3:6] if self.force else storm(self.w.data['seconds'],self.w.place)
        self.hard,self.flood=hard,flood
        if not out:self.fixed=None
        was,self.out=self.out,BOXES[out[1]] if out and out!=self.fixed else None
        if self.out and not was:self.tell('Acabou a luz na cidade! Quem consertar a caixa de luz recebe. Ela está no mapa.')
        elif was and not self.out and out!=self.fixed:self.tell('A luz voltou.')
        level='cheia' if flood>.6 else '' if flood<.2 else self.said
        if level!=self.said:
            self.said=level
            if level:self.tell('As ruas alagaram. Dirija devagar ou o motor afoga.')

    def tell(self,text):
        for name in self.w.online:self.w.crime.tell(name,text)

    def here(self,p):return bool(self.out) and not p['level'] and p['car']<0 and hypot(p['x']-self.out[0],p['z']-self.out[1])<1.9
    def repair(self,name):
        def done(n):
            if not self.out:return 'A luz já voltou.'
            self.fixed=self.force[5] if self.force else storm(self.w.data['seconds'],self.w.place)[2]
            self.out=None
            u=self.w.data['accounts'][n]
            u['cash']+=REPAIR
            for other in self.w.online:
                if other!=n:self.w.crime.tell(other,f'{n} religou a luz da cidade!')
            self.w.town.report(f'{n} religou a luz da cidade no meio do temporal')
            return f'Luz de volta! +{REPAIR} EC'
        return self.w.scenes.work(name,'luz','Religando a energia',9,done)

    def snapshot(self):return [round(v,3) for v in self.now()]+[forecast(self.w.data['seconds'],self.w.place),round(self.hard,2),round(self.flood,2),self.out]
