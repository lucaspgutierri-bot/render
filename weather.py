"""Rain shared by the whole city. Everything is a function of the city clock, so nothing is saved.

One city hour is 150 connected seconds and day one starts at 8:00. Each day draws zero to two showers.
"""
from random import Random
HOUR=150
FADE=30        # seconds for the rain to grow or stop
CLOUDS=110     # the sky closes before the rain and opens after it
DRY=260        # seconds until the ground is dry again
FIRST=(11.0,12.5,.8)   # every city shows its first rain on day one

def showers(day):
    """[(start, end, strength)] in city hours of that day. Starts stay between 1:00 and 22:00."""
    if day<0:return []
    if day==0:return [FIRST]
    r=Random(day*7919+13)
    count=r.choices((0,1,2),(35,45,20))[0]
    out=[]
    for k in range(count):
        a=1+21*(k+r.random())/count
        out.append((a,min(a+r.uniform(1.2,3.6),1+21*(k+1)/count+1),r.uniform(.45,1)))
    return out

def around(seconds):
    """Showers near this moment as (start, end, strength) in connected seconds."""
    day=int((8+seconds/HOUR)//24)
    for d in (day-1,day,day+1):
        for a,b,k in showers(d):yield ((d*24+a-8)*HOUR,(d*24+b-8)*HOUR,k)

def ramp(x):return max(0.0,min(1.0,x))

def now(seconds):
    """rain, wet ground and clouds, from 0 to 1."""
    rain=wet=cloud=0.0
    for a,b,k in around(seconds):
        rain=max(rain,k*ramp(min((seconds-a)/FADE,(b-seconds)/FADE)))
        wet=max(wet,ramp((seconds-a)/70) if seconds<b else ramp(1-(seconds-b)/DRY))
        cloud=max(cloud,ramp(min((seconds-a)/CLOUDS+1,1-(seconds-b)/CLOUDS)))
    return rain,wet,cloud

def clock(seconds):
    h=(8+seconds/HOUR)%24
    return f'{int(h):02}:{int(h%1*60):02}'

def forecast(seconds):
    """Short text for the next 24 city hours."""
    for a,b,k in sorted(around(seconds)):
        if a<=seconds<b:return f'Chuva até {clock(b)}'
        if seconds<a<seconds+24*HOUR:
            later=int((8+a/HOUR)//24)>int((8+seconds/HOUR)//24)
            return f'Chuva amanhã às {clock(a)}' if later else f'Chuva às {clock(a)}'
    return 'Tempo firme'

class Weather:
    def __init__(self,world):
        self.w=world
        self.force=None     # (rain, wet, clouds) in tests
    def now(self):return self.force or now(self.w.data['seconds'])
    def snapshot(self):return [round(v,3) for v in self.now()]+[forecast(self.w.data['seconds'])]
