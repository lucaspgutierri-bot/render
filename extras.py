"""What was added after 5.6: every activity is a small class with the functions below, and the city calls all
of them in the same places (server.py, life.py and phone.py). A new activity only needs a line in CLASSES."""

class Extra:
    key=''                              # name of what it sends to everybody, inside `fun`
    first=False        # True: its E button wins over castles, shells and the ball
    def __init__(self,world):self.w=world
    def setup(self,u):pass              # an account of an older city gets the new fields
    def enter(self,p):pass              # fields of whoever is online
    def leave(self,name):pass
    def advance(self,dt):pass
    # A place outside the shops with a menu (R)
    def at(self,p):return None
    def menu(self,name,k):return None
    def act(self,name,what,k):return ''
    # Rows at the counter of a shop; shop() answers None for the rows of the others
    def rows(self,name,j):return []
    def shop(self,name,what,j):return None
    # The E button
    def prompt(self,name):return ''
    def use(self,name):return ''
    # The phone
    def apps(self,name):return []
    def owns(self,at):return False
    def screen(self,name,at):return '','',[]
    def tap(self,name,at,what):return ''
    def back(self,name,at):return 'mais'
    # What the page receives: for everybody, for one player, and the goal on the screen
    def wire(self):return None
    def snapshot(self,name):return None
    def task(self,name):return None
    def solid(self,x,z):return False
    def guise(self,name,look):return look
    # Shortcuts
    def user(self,name):return self.w.data['accounts'][name]
    def tell(self,name,text):self.w.crime.tell(name,text)
    def day(self):return int(self.w.data['seconds']//3600)
    def busy(self,name):
        """Why a new job cannot start now, or ''."""
        p,u=self.w.online[name],self.user(name)
        if p['small']:return 'Você ainda é criança para este trabalho.'
        if p['gig'] or p['work']>=0 or p['duty'] or p['cop'] or p['job2']:return 'Termine o outro trabalho antes.'
        if u['heat']>=1:return 'Ninguém contrata alguém procurado pela polícia.'
        if self.w.life.empty(u):return 'Você está sem forças. Coma, beba ou durma antes.'
        return ''

def goal(title,text,x,z,note='',pay=0,prop='',left=-1,n=1,of=1):
    return dict(title=title,text=text,prop=prop,x=round(x,2),z=round(z,2),left=left,n=n,of=of,pay=pay,note=note)

def build(world):
    from fire import Fire
    from ball import Ball
    from travel import Travel
    from badges import Badges
    from guide import Guide
    from tune import Tune
    from park import Park
    from auction import Auction
    from sleuth import Sleuth
    from gang import Gang
    from story import Story,Lighthouse
    from daily import Daily
    from treasure import Treasure
    from table import Table
    from eco import Eco
    return [c(world) for c in (Fire,Ball,Travel,Badges,Guide,Tune,Park,Auction,Sleuth,Gang,Story,Lighthouse,Daily,Treasure,Table,Eco)]
