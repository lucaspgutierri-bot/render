"""Vila do Rio, in the Valley: the six people who live there. They walk their streets, stop to talk and, once a
city day, ask a favour: carry something to three doors. The streets and the plots are in plan.py; the market, the
café and the fuel station of the village are shops of plots.py. game/village.gd draws it."""
import math,random
from plan import VILLAGE

SPEED=1.0          # metres a second
TALK=5.0           # seconds somebody stands still to talk
NEAR=1.9
# name, from, to, look (the 11 numbers of style.py plus the ready body), what they say
FOLK=[
    ('Dona Nair',(212,98),(244,98),[1,2,0,4,1,0,11,5,1,0,2],
        ['Antes aqui só tinha mato. Agora tem até café!','O pão do mercadinho acaba cedo, viu?','Meu neto pesca no rio todo domingo.']),
    ('Seu Bento',(260,98),(292,98),[0,3,1,2,0,1,5,2,0,1,1],
        ['Já subiu no mirante? Dá para ver a cidade inteira.','Carro parado perto do posto a gente abastece.','Quem tem pressa não vem morar na vila.']),
    ('Lia',(212,120),(244,120),[1,4,0,1,0,2,9,4,1,1,0],
        ['Quero abrir uma loja num desses terrenos.','O avião passa bem em cima da minha casa!','Se chover, o rio sobe o cheiro de terra.']),
    ('Tião',(260,120),(292,120),[0,1,2,3,0,2,7,1,0,0,3],
        ['Os sítios precisam de gente para colher.','Acampei perto do rio e dormi feito pedra.','Trabalho bom é o que a gente faz com calma.']),
    ('Rosa',(252,74),(252,138),[1,2,0,4,1,0,11,5,1,0,4],
        ['Da feira até aqui é um pulo.','Tem gente comprando terreno sem parar.','Bom te ver por estas bandas!']),
    ('Nico',(214,142),(292,142),[0,3,1,2,0,1,5,2,0,1,5],
        ['Eu toco a padaria dos sonhos, só falta o dinheiro.','Os vizinhos são gente boa. A maioria.','Quer conhecer a vila? É só andar.'])]
# The doorsteps a parcel can go to: the front of the plots of the village.
DOORS=[(x+d,z+4.4) for x,z in VILLAGE for d in (-15,-5,5,15)]

class Village:
    def __init__(self,world):
        self.w=world
        self.random=random.Random()
        self.clock=[i*17.0 for i in range(len(FOLK))]
        self.talk=[0.0]*len(FOLK)
        self.words=['']*len(FOLK)
        self.facing=[(0.0,0.0)]*len(FOLK)

    def place(self,i):
        """(x, z, direction of the way) of one of them."""
        _,a,b,_,_=FOLK[i]
        length=math.dist(a,b)
        s=self.clock[i]*SPEED%(2*length)
        back=s>length
        if back:s=2*length-s
        dx,dz=(b[0]-a[0])/length,(b[1]-a[1])/length
        x,z=a[0]+dx*s,a[1]+dz*s
        return (x,z,-dx,-dz) if back else (x,z,dx,dz)

    def who(self,p):
        if p['level'] or p['car']>=0 or p['x']<190 or p['z']<60:return -1
        for i in range(len(FOLK)):
            x,z,_,_=self.place(i)
            if math.hypot(p['x']-x,p['z']-z)<NEAR:return i
        return -1

    def prompt(self,name):
        i=self.who(self.w.online[name])
        return f'Conversar com {FOLK[i][0]}' if i>=0 else ''

    def use(self,name):
        p,u=self.w.online[name],self.w.data['accounts'][name]
        i=self.who(p)
        if i<0:return ''
        x,z,_,_=self.place(i)
        self.talk[i]=TALK
        self.facing[i]=(p['x']-x,p['z']-z)
        p.update(gesture='wave',duration=1.2)
        day=int(self.w.data['seconds']//3600)
        done=u.get('village',[-1,0,0])
        if done[0]!=day:done=[day,0,0]              # city day, chats, favour asked
        u['village']=done
        if done[1]<6:
            done[1]+=1
            self.w.life.add(u,{5:7,4:2})
        if not done[2] and not p['gig'] and p['work']<0 and not p['duty'] and not p['cop'] and not p['carry'] and u['heat']<1 and done[1]>1:
            done[2]=1
            p['gig']=dict(kind='vila',points=self.random.sample(DOORS,3),i=0,left=240.0,pay=0,hits=0,aboard=False)
            self.words[i]='Leva estes pães na porta dos vizinhos para mim?'
        else:
            self.words[i]=self.random.choice(FOLK[i][4])
        self.w.save()
        return f'{FOLK[i][0]}: {self.words[i]}'

    def advance(self,dt):
        for i in range(len(FOLK)):
            if self.talk[i]>0:self.talk[i]=max(0.0,self.talk[i]-dt)
            else:self.clock[i]+=dt

    def snapshot(self,name):
        """For somebody near the village: [x, z, dir x, dir z, walking, name, look, words] of each."""
        p=self.w.online[name]
        if p['level'] or p['x']<170 or p['z']<30:return None
        out=[]
        for i,row in enumerate(FOLK):
            x,z,dx,dz=self.place(i)
            stopped=self.talk[i]>0
            if stopped:dx,dz=self.facing[i]
            out.append([round(x,2),round(z,2),round(dx,2),round(dz,2),0 if stopped else 1,row[0],row[3],self.words[i] if stopped else ''])
        return out
