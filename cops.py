"""Players who work as police officers or as the guard of the bank.

p['cop'] is '', 'policia' or 'vigia'. Both carry a service gun and may arrest whoever is wanted.
The city fills the post when nobody plays it: with officers on duty the patrol cars of crime.py stay
away for BACKUP seconds, so the chase belongs to the players, and only come as help.
"""
import math
from plan import STORES,BANK,VAULT

BACKUP=50.0      # seconds the players have a suspect for themselves
HELP=4           # with this many stars the patrol cars come at once
CHECK=32         # EC for looking at the place of a report
REST=18.0        # seconds between two rounds
SIGHT=16.0

def dist(a,b):return math.hypot(a[0]-b[0],a[1]-b[1])

class Cops:
    def __init__(self,world):
        self.w=world
        self.calls=[]        # places of reports: x, z, age
        self.age={}          # suspect: seconds since the players were called

    def enter(self,p):p.update(cop='',round=0.0,call='')
    def user(self,name):return self.w.data['accounts'][name]
    def tell(self,name,text):self.w.crime.tell(name,text)
    def team(self):return [n for n,p in self.w.online.items() if p['cop']=='policia']

    # ------------------------------------------------------------- the duty
    def start(self,name):
        self.w.online[name].update(cop='policia',round=REST)
        return 'Plantão policial: siga as marcas da ronda. A central avisa dos chamados. X saca a arma de serviço e há viaturas na rua da Delegacia.'

    def stop(self,name,why=''):
        p=self.w.online[name]
        if not p['cop']:return ''
        old,p['cop']=p['cop'],''
        p.update(armed=False,call='')
        if p['gig'] and p['gig']['kind']=='patrulha':p['gig']=None
        return why or ('Plantão policial encerrado.' if old=='policia' else 'Vigilância encerrada.')

    # ------------------------------------------------------------ the calls
    def report(self,x,z):
        """A report for the players. False when the patrol cars have to go."""
        if not self.team():return False
        self.calls.append(dict(x=x,z=z,age=0.0))
        for n in self.team():self.tell(n,'Central: verifique uma ocorrência. Siga a marca.')
        return True

    def covers(self,name):
        """The players on duty are taking care of this suspect."""
        return bool(self.team()) and self.w.crime.stars(name)<HELP and self.age.get(name,0)<BACKUP

    def sees(self,name):
        """An officer on duty has the suspect in view."""
        q=self.w.online[name]
        for n in self.team():
            p=self.w.online[n]
            d=dist((p['x'],p['z']),(q['x'],q['z']))
            if n!=name and p['down']<=0 and p['level']==q['level'] and d<SIGHT and (d<7 or not self.w.sheltered(q)):return True
        return False

    def best(self,name):
        """What this officer should do now: (kind, data, x, z) or None."""
        p=self.w.online[name]
        here=(p['x'],p['z'])
        if self.w.heist.loud():return 'banco','',STORES[BANK][0],STORES[BANK][1]+5.8
        out=[(dist(here,q['trace'])-40*self.w.crime.stars(n),n) for n,q in self.w.online.items()
             if n!=name and self.w.crime.suspect(n) and 'trace' in q]
        if out:
            n=min(out)[1]
            return ('procurado',n)+tuple(self.w.online[n]['trace'])
        if self.calls:
            c=min(self.calls,key=lambda c:dist(here,(c['x'],c['z'])))
            return 'local',c,c['x'],c['z']
        return None

    def task(self,name):
        p=self.w.online[name]
        if p['cop']!='policia':return None
        b=self.best(name)
        if not b:return None
        kind,who,x,z=b
        text={'banco':'Assalto ao banco!','procurado':f'Procure {who}' if kind=='procurado' else '','local':'Verifique a ocorrência'}[kind]
        stars=self.w.crime.stars(who) if kind=='procurado' else 0
        note={'banco':'Prenda os assaltantes','procurado':'Visto aqui • '+'★'*stars,'local':'Chegue ao local a pé'}[kind]
        return dict(title='Chamado',text=text,prop='cone' if kind=='local' else '',x=round(x),z=round(z),left=-1,n=1,of=1,pay=CHECK if kind=='local' else 200 if kind=='banco' else 80+20*stars,note=note)

    # ----------------------------------------------------------- the arrest
    def arrestable(self,name):
        """Whoever is wanted and within reach, or ''."""
        p=self.w.online[name]
        if not p['cop'] or p['car']>=0 or p['down']>0:return ''
        return next((n for n,q in self.w.online.items() if n!=name and self.w.crime.stars(n) and self.user(n)['jail']<=0 and not q['scene'] and q['car']<0
                     and q['level']==p['level'] and dist((p['x'],p['z']),(q['x'],q['z']))<2.3),'')

    def arrest(self,name,wanted):
        q,u=self.w.online[wanted],self.user(name)
        if q['armed'] and not q['hands'] and q['down']<=0:return f'{wanted} está com uma arma na mão. Mande largar ou acerte primeiro!'
        pay=80+20*self.w.crime.stars(wanted)+round(.15*q['bag'])
        self.w.crime.arrest(wanted,.6 if q['hands'] else 1.0)
        u['cash']+=pay
        u['jobs']['patrulha']=u['jobs'].get('patrulha',0)+10
        self.w.save()
        return f'{wanted} foi preso. Recompensa de {pay} EC!'

    # ----------------------------------------------------------------- time
    def advance(self,dt):
        for n,p in self.w.online.items():
            u=self.user(n)
            if p['cop'] and (u['heat']>=1 or u['jail']>0):self.tell(n,self.stop(n,'Você perdeu o posto: agora a polícia procura você.'))
        team=self.team()
        for n in self.w.online:
            if team and self.w.crime.suspect(n):
                if n not in self.age:
                    self.age[n]=0.0
                    for c in team:self.tell(c,f'Central: {n} é procurado. Siga a marca.')
                self.age[n]+=dt
            else:self.age.pop(n,None)
        for n in [n for n in self.age if n not in self.w.online]:del self.age[n]
        for c in list(self.calls):
            c['age']+=dt
            who=next((n for n in team if self.w.online[n]['car']<0 and not self.w.online[n]['level'] and dist((self.w.online[n]['x'],self.w.online[n]['z']),(c['x'],c['z']))<6),'')
            if who:
                self.calls.remove(c)
                self.user(who)['cash']+=CHECK
                self.tell(who,f'Local verificado: +{CHECK} EC.')
            elif not team or c['age']>BACKUP:
                self.calls.remove(c)
                self.w.crime.patrol_to(c['x'],c['z'])
        for n in team:
            p=self.w.online[n]
            if p['gig'] or self.best(n) or p['car']>=0:continue
            p['round']-=dt
            if p['round']<=0:
                p['round']=REST
                from plan import POLICE
                self.w.gigs.start(n,'patrulha',POLICE)
                self.tell(n,'Central: tudo calmo. Faça uma ronda pelas marcas.')
