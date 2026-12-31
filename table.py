"""The noughts and crosses table of the pier: two players, or one against Seu Nonô, who sometimes gets distracted."""
import math,random
from extras import Extra,goal
TABLE=(67.6,89.4)
CELLS=['Canto de cima, à esquerda','Em cima, no meio','Canto de cima, à direita','No meio, à esquerda','Bem no centro','No meio, à direita','Canto de baixo, à esquerda','Embaixo, no meio','Canto de baixo, à direita']
LINES=[(0,1,2),(3,4,5),(6,7,8),(0,3,6),(1,4,7),(2,5,8),(0,4,8),(2,4,6)]
NONO='Seu Nonô'
THINK,PAID=40.0,8                   # seconds to play, and wins that give tickets a city day

class Table(Extra):
    key='table'
    def __init__(self,world):
        super().__init__(world)
        self.random=random.Random()
        self.clear()
    def clear(self):
        self.who=['','']
        self.board=[-1]*9
        self.turn=0
        self.left=THINK
        self.over=0.0
        self.end=''
    def leave(self,name):
        if name in self.who and not self.over:self.win(1-self.who.index(name),f'{name} saiu da mesa')
    def solid(self,x,z):return math.hypot(x-TABLE[0],z-TABLE[1])<.75
    def close(self,p,far=2.3):return p['car']<0 and not p['level'] and math.hypot(p['x']-TABLE[0],p['z']-TABLE[1])<far
    def at(self,p):return 0 if self.close(p) else None
    def playing(self):return all(self.who) and not self.over

    def menu(self,name,k):
        rows=[]
        if self.playing():
            if name in self.who:
                if self.who[self.turn]==name:rows=[[f'casa_{i}',CELLS[i],''] for i in range(9) if self.board[i]<0]
                title='Sua vez • você é '+'XO'[self.who.index(name)] if rows else 'Vez de '+self.who[self.turn]
                rows=rows or [['desistir','Desistir','']]
            else:title,rows='Jogo da velha',[['torcer','Torcer','']]
        elif self.over:return None
        else:
            title='Jogo da velha'
            if name in self.who:rows=[['nono','Jogar contra o '+NONO,''],['levantar','Levantar da mesa','']]
            else:rows=[['sentar','Jogar contra '+self.who[0] if self.who[0] else 'Jogar','']]
        return dict(id=f'v{sum(c>=0 for c in self.board)}{self.turn}',title=title,hint='Jogo da velha',rows=rows)

    def act(self,name,what,k):
        if what=='sentar' and name not in self.who and not all(self.who) and not self.over:
            self.who[self.who.index('')]=name
            if all(self.who):
                self.left=THINK
                self.tell(self.who[0],f'{name} sentou. O jogo começou, você é o X!')
                return 'O jogo começou! Você é o O.'
            return 'Espere alguém ou chame o Seu Nonô.'
        if name not in self.who:
            if what=='torcer':self.w.online[name].update(gesture='aplaudir',duration=2.5)
            return ''
        me=self.who.index(name)
        if what=='levantar' and not self.playing():self.clear();return ''
        if what=='nono' and not self.playing() and not self.over:
            self.who=[name,NONO];self.left=THINK
            return 'O Seu Nonô aceitou. Você é o X e começa!'
        if what=='desistir' and self.playing():self.win(1-me,f'{name} desistiu');return ''
        if what[:5]=='casa_' and self.playing() and self.turn==me and what[5:] in list('012345678') and self.board[int(what[5:])]<0:
            self.play(int(what[5:]))
        return ''

    def play(self,i):
        t=self.turn
        self.board[i]=t
        if any(all(self.board[c]==t for c in l) for l in LINES):return self.win(t,f'{self.who[t]} ganhou!')
        if all(c>=0 for c in self.board):return self.win(-1,'Deu velha! Empate.')
        self.turn=1-t
        self.left=THINK
        self.pause=self.random.uniform(1.2,2.6)

    def win(self,t,text):
        for k,n in enumerate(self.who):
            if n not in self.w.online:continue
            u=self.user(n)
            self.w.life.add(u,{4:8,5:10})
            more=''
            if k==t:
                u['velha']+=1
                day=u.get('velha_dia',[-1,0])
                if day[0]!=self.day():day=[self.day(),0]
                if day[1]<PAID:
                    day[1]+=1;u['fichas']+=3;more=' • +3 fichas'
                u['velha_dia']=day
                self.w.online[n].update(gesture='dancar',duration=2.5)
            self.tell(n,text+more)
        self.over,self.end=5.0,text

    def think(self):
        """Seu Nonô wins or blocks when he sees it; one time in four he does not."""
        free=[i for i in range(9) if self.board[i]<0]
        if self.random.random()>.25:
            for side in (1,0):
                for l in LINES:
                    row=[self.board[c] for c in l]
                    if row.count(side)==2 and -1 in row:return l[row.index(-1)]
            if 4 in free:return 4
        return self.random.choice(free)

    def advance(self,dt):
        if self.over:
            self.over-=dt
            if self.over<=0:self.clear()
            return
        for n in self.who:
            if n and n!=NONO and (n not in self.w.online or not self.close(self.w.online[n],4)):
                if self.playing():return self.win(1-self.who.index(n),f'{n} saiu da mesa')
                return self.clear()
        if not self.playing():return
        self.left-=dt
        if self.who[self.turn]==NONO:
            self.pause-=dt
            if self.pause<=0:self.play(self.think())
        elif self.left<=0:self.win(1-self.turn,f'{self.who[self.turn]} demorou demais')

    def task(self,name):
        if not self.playing() or name not in self.who:return None
        mine=self.who[self.turn]==name
        return goal('Jogo da velha','Sua vez!' if mine else 'Vez de '+self.who[self.turn],*TABLE,note='R escolhe a casa' if mine else '',left=math.ceil(self.left))
    def wire(self):return [self.board,self.end if self.over else ' x '.join(n for n in self.who if n)]
