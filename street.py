"""Small things to do in the squares: water and wishes at the fountain, a coin for the guitar player, crumbs for
the pigeons and a hand to somebody who dropped the shopping. Each a few times a city day."""
import math
from plan import BLOCKS,MUSICIANS,PIGEONS,DROPPED,STORES

NEAR=3.9          # the basin is 2.68 m wide
COIN,TIP,THANKS=2,3,5
TURNS=5           # of each, per city day
BAGS=3
EVERY=200         # seconds between one dropped bag and the next

class Street:
    def __init__(self,world):
        self.w=world
        self.helped=-1

    def turn(self):return int(self.w.data['seconds']//EVERY)

    def bag(self):
        """Where the shopping lies on the ground now, or None when it was picked up."""
        k=self.turn()
        return None if k==self.helped else list(DROPPED[k*5%len(DROPPED)])

    def what(self,p):
        """Which of them the player is standing at."""
        if p['level'] or p['car']>=0:return ''
        # A shop door comes first: the fountain is close to some of them.
        if any(abs(p['x']-s[0])<1.72 and 3.1<p['z']-s[1]<7.35 for s in STORES):return ''
        def near(spots,r):return any(math.hypot(p['x']-x,p['z']-z)<r for x,z in spots)
        bag=self.bag()
        if bag and near([bag],1.8):return 'bag'
        if near(MUSICIANS,2):return 'music'
        if near(PIGEONS,2):return 'birds'
        if near([(x,z-14) for x,z in BLOCKS],NEAR):return 'fountain'
        return ''

    def today(self,u):
        """[city day, water, wishes, tips, crumbs, bags]"""
        day=int(self.w.data['seconds']//3600)
        if u.get('street',[-1])[0]!=day:u['street']=[day,0,0,0,0,0]
        return u['street']

    def prompt(self,name):
        p=self.w.online[name]
        what=self.what(p)
        if what=='fountain':
            return 'Beber água' if self.w.data['accounts'][name]['needs'][1]<70 else f'Jogar uma moeda • {COIN} EC'
        return {'bag':'Ajudar a juntar as compras','music':f'Dar uma gorjeta • {TIP} EC','birds':'Dar migalhas aos pombos'}.get(what,'')

    def use(self,name):
        p,u=self.w.online[name],self.w.data['accounts'][name]
        what,done=self.what(p),self.today(u)
        add=self.w.life.add
        def act(gesture,seconds,msg):
            p.update(gesture=gesture,duration=seconds)
            self.w.save()
            return msg
        if what=='bag':
            if done[5]>=BAGS:return 'Você já ajudou bastante gente hoje.'
            done[5]+=1
            self.helped=self.turn()
            u['cash']+=THANKS
            add(u,{5:8})
            return act('mexer',2.0,f'"Muito obrigado!" Você ganhou {THANKS} EC pela ajuda.')
        if what=='music':
            if done[3]>=TURNS:return 'O músico agradece: por hoje está ótimo.'
            if u['cash']<TIP:return 'Você está sem moedas.'
            done[3]+=1
            u['cash']-=TIP
            add(u,{4:8,5:3})
            return act('wave',1.2,'O músico agradece e toca para você.')
        if what=='birds':
            if done[4]>=TURNS:return 'Os pombos já comeram demais hoje.'
            done[4]+=1
            add(u,{4:4})
            return act('mexer',1.6,'Os pombos vieram comer na sua mão.')
        if u['needs'][1]<70:
            if done[1]>=TURNS:return 'Por hoje chega de água da fonte. Compre algo em uma loja.'
            done[1]+=1
            add(u,{1:20})
            return act('mexer',1.6,'Água fresca da fonte.')
        if done[2]>=TURNS:return 'Seus desejos de hoje já foram feitos.'
        if u['cash']<COIN:return 'Você está sem moedas.'
        done[2]+=1
        u['cash']-=COIN
        add(u,{4:5})
        return act('wave',1.2,'A moeda afundou. Você fez um pedido.')
