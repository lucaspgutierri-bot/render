"""Short scenes played with the camera, and actions that take time in the world.

p['scene'] is a scene: the player stands still, the page moves the camera and at the end `then` runs.
p['task'] is an action done with the body instead of a timing game: it lasts some seconds, moving away
cancels it and `watch` may interrupt it (somebody saw it).
"""
import math
LENGTH=dict(algema=3.4,foto=4.6,banho=7.0,roupa=2.6,tirar=1.9,vestir=1.9)

class Scenes:
    def __init__(self,world):self.w=world
    def enter(self,p):p.update(scene=None,task=None)

    def play(self,name,kind,then=None):
        p=self.w.online[name]
        if p['small'] and kind in ('banho','roupa','tirar'):       # a child never changes on camera
            if then:self.tell(p,then(name))
            return
        p.update(scene=dict(kind=kind,t=0.0,then=then),task=None,shift=None,move=(0,0,False),phone=None,gesture=kind,duration=LENGTH[kind],hands=False)

    def busy(self,p):return bool(p['scene'])

    def work(self,name,kind,label,seconds,done,watch=None,gesture='mexer'):
        """done(name) and watch(name, dt) return the text for the player."""
        p=self.w.online[name]
        p.update(task=dict(kind=kind,label=label,t=0.0,of=float(seconds),x=p['x'],z=p['z'],done=done,watch=watch),gesture=gesture,duration=seconds,move=(0,0,False))
        return label+'...'

    def advance(self,dt):
        for name,p in list(self.w.online.items()):
            s=p['scene']
            if s:
                s['t']+=dt
                p['walk']=p['running']=False
                if s['t']>=LENGTH[s['kind']]:
                    p.update(scene=None,gesture='',duration=0)
                    if s['then']:self.tell(p,s['then'](name))
            k=p['task']
            if not k:continue
            k['t']+=dt
            text=k['watch'](name,dt) if k['watch'] else ''
            if text or p['task'] is not k:
                if p['task'] is k:p.update(task=None,gesture='',duration=0)
                self.tell(p,text)
            elif p['down']>0 or p['car']>=0 or math.hypot(p['x']-k['x'],p['z']-k['z'])>.45:
                p.update(task=None,gesture='',duration=0)
                self.tell(p,'Você parou no meio.')
            elif k['t']>=k['of']:
                p.update(task=None,gesture='',duration=0)
                self.tell(p,k['done'](name))
                self.w.save()

    def tell(self,p,text):
        if text:p.update(msg=text,seq=p['seq']+1)

    def snapshot(self,name):
        p=self.w.online[name]
        s,k=p['scene'],p['task']
        return dict(scene=dict(kind=s['kind'],t=round(s['t'],1)) if s else None,task=dict(label=k['label'],part=round(k['t']/k['of'],2)) if k else None)
