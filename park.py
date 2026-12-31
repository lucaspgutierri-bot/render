"""The amusement pier: Ferris wheel, bumper cars, the duck stall, prizes, and the karaoke stage with its dance floor.
Whoever is on a ride has p['riding']: the server moves them, and `lift` tells the page how high they are."""
import math,random
from extras import Extra
from plan import PARK
WHEEL=(77.0,88.0,9.0,10.6)          # x, z, radius, height of the axle
CABINS,TURN=8,64.0                  # seconds for one turn
ARENA=(54.5,90.5,7.5,5.0)           # x, z and half sizes
KARTS,ROUND,JOIN=6,50.0,8.0
KART=.78                            # radius
STALL=(50.5,78.0,3.0,2.4)           # x, z and half sizes; the player throws from the north
SHELF,DUCKS=79.6,5
PRIZES=(57.6,77.0)                  # the prize counter
KARAOKE=(67.0,80.6,4.2,1.7)         # x, z and half sizes of the stage
HIGH=.55
FLOOR=(67.0,76.0,4.6,2.6)           # the dance floor in front of it
PRICE=dict(roda=8,bate=10,pato=5,dj=5)
TRACKS=['Maré Alta','Noite de Neon','Estrada de Terra','Sol de Domingo']
# Own verses: the blank, and the words offered (the first one is right).
SONGS=[('Farol da Praia',0,[('O farol acendeu na beira do ___','mar','chão','trem'),('e a noite chegou devagar, sem ___','pressa','sapato','feijão'),
        ('eu guardei teu recado na palma da ___','mão','panela','rua'),('e a cidade inteira virou ___','canção','goteira','semáforo')]),
       ('Fusca Azul',2,[('Meu fusca azul não pega na ___','subida','sopa','cama'),('mas desce a serra que é uma ___','beleza','cadeira','gripe'),
        ('leva a família e leva o ___','cachorro','telhado','inverno'),('e ainda sobra lugar pra ___','saudade','geladeira','girafa')]),
       ('Segunda-feira',1,[('Segunda-feira, me deixa ___','dormir','chover','fritar'),('o despertador só sabe ___','gritar','costurar','nadar'),
        ('se o fim de semana quiser ___','voltar','ferver','latir'),('eu deixo a porta sem ___','trancar','comer','piscar')]),
       ('Pão com Manteiga',3,[('Cheiro de café subindo a ___','ladeira','gravata','antena'),('pão com manteiga na ___','chapa','gaveta','piscina'),
        ('quem tem amigo tem festa a semana ___','inteira','redonda','torta'),('e quem não tem, puxa uma ___','cadeira','nuvem','baleia')])]
LINE=8.0
PAID=3                              # paid shows a city day

# Benches, bins, plants and barrels (THINGS and BARRELS in game/park.gd), with half sizes.
THINGS=[(48.1,97.3,1.3,.45),(71.1,97.3,1.3,.45),(83.4,97.3,1.3,.45),(50.2,97.35,.55,.45),(73.4,97.35,.55,.45),(61.6,74.3,.55,.45),(59.6,72.5,.6,.35),(71.1,72.5,1.1,.35),(58.5,72.5,.45,.45),(45.4,96.7,.85,.9),(85.15,83.6,.45,.85),(79.7,85.05,.7,.6)]

class Park(Extra):
    key='park'
    def __init__(self,world):
        super().__init__(world)
        self.random=random.Random()
        self.cabins={}              # name: [cabin, seconds left]
        self.karts=[]
        self.round=0.0
        self.bumps=0
        self.down=[0.0]*DUCKS
        self.throws=[]              # [x0, x1, z1, seconds]
        self.thrown=0
        self.show=None
        self.dj=[-1,0.0]
        self.balloons={}
        self.lift={}
        self.park()

    def park(self):
        x,z=ARENA[:2]
        self.karts=[dict(x=x-5.2+2.1*i,z=z+3.6,vx=0.0,vz=0.0,a=0.0,who='',hits=0,bump=0.0,turn=0.0) for i in range(KARTS)]

    def setup(self,u):
        for k,v in (('fichas',0),('ursos',0),('shows',[-1,0]),('palmas',0)):u.setdefault(k,v)
    def enter(self,p):p.update(riding='',balls=0,bear=False)
    def leave(self,name):
        self.free(name)
        self.balloons.pop(name,None)
        if self.show and self.show['who']==name:self.show=None

    # ------------------------------------------------------------ places
    def at(self,p):
        if p['level'] or p['car']>=0 or p['z']<PARK[1]-3 or p['z']>PARK[3]+1 or not PARK[0]-2<p['x']<PARK[2]+2:return None
        if p['riding']:return 9 if p['riding']=='palco' else None
        x,z=p['x'],p['z']
        near=lambda a,b,r:math.hypot(x-a,z-b)<r
        if near(WHEEL[0],WHEEL[1]-3.2,2.6):return 0
        if near(ARENA[0],ARENA[1]-ARENA[3]-1.2,2.6):return 1
        if abs(x-STALL[0])<STALL[2] and 0<STALL[1]-STALL[3]-z<1.7:return 2
        if near(PRIZES[0],PRIZES[1]-1.6,1.7):return 3
        if abs(x-FLOOR[0])<FLOOR[2] and abs(z-FLOOR[1])<FLOOR[3]:return 4
        return None

    def solid(self,x,z):
        if not (PARK[0]<x<PARK[2] and PARK[1]<z<PARK[3]):return False
        return abs(x-WHEEL[0])<3.4 and abs(z-WHEEL[1])<1.7 or any(abs(x-a)<w+.25 and abs(z-b)<d+.25 for a,b,w,d in (ARENA,STALL,KARAOKE,(*PRIZES,1.3,.8))) or any(abs(x-a)<w and abs(z-b)<d for a,b,w,d in THINGS)

    def tickets(self,u):return f"{u['fichas']} fichas"

    def menu(self,name,k):
        p,u=self.w.online[name],self.user(name)
        if k==0:return dict(id='p0',title='Roda-gigante',hint='Roda-gigante',rows=[['roda','Dar uma volta (1 minuto, com vista)',f"{PRICE['roda']} EC"]])
        if k==1:
            left=math.ceil(self.round)
            note='Entre já!' if self.round>JOIN else f'Próxima em {left} s' if self.round>0 else f"{PRICE['bate']} EC"
            return dict(id='p1',title='Bate-bate',hint='Bate-bate',rows=[['bate','Entrar em um carrinho',note]])
        if k==2:return dict(id='p2',title='Pato no alvo',hint='Pato no alvo',rows=[['pato',f"Comprar 5 bolas (E joga)",f"{PRICE['pato']} EC"]])
        if k==3:
            rows=[['doce','Algodão-doce','5 fichas'],['balao','Balão colorido','8 fichas'],['urso','Urso gigante','40 fichas']]
            if u['ursos']:rows.append(['levar','Guardar o urso' if p['bear'] else 'Levar o urso nas costas',f"tem {u['ursos']}"])
            return dict(id='p3',title='Prêmios • '+self.tickets(u),hint='Prêmios',rows=rows)
        s=self.show
        if k==9:
            if not s or s['who']!=name:return None
            line=s['lines'][s['line']]
            rows=[] if s['said'] else [[f'verso_{i}',o,''] for i,o in enumerate(s['words'])]
            return dict(id=f"p9{s['line']}",title=line[0],hint='Completar o verso',rows=rows+[['descer','Descer do palco','']])
        rows=[]
        if s:rows+=[['palmas','Aplaudir '+s['who'],''],['gorjeta','Jogar uma gorjeta no palco','5 EC']]
        else:rows+=[[f'cantar_{i}','Cantar: '+t[0],'karaokê'] for i,t in enumerate(SONGS)]
        rows.append(['dancar','Dançar',''])
        if not s:rows+=[[f'dj_{i}','Tocar: '+t,'tocando' if self.dj[0]==i else f"{PRICE['dj']} EC"] for i,t in enumerate(TRACKS)]
        return dict(id='p4',title='Pista e karaokê',hint='Pista e karaokê',rows=rows[:9])

    def act(self,name,what,k):
        p,u=self.w.online[name],self.user(name)
        if p['cuffs'] or p['down']>0:return ''
        pay=self.w.life.pay
        if k==0 and what=='roda':
            if p['carry']:return 'Largue o que está carregando antes.'
            if not pay(u,PRICE['roda']):return 'Saldo insuficiente.'
            i=min(range(CABINS),key=lambda c:abs(self.turn(c)))
            self.cabins[name]=[i,TURN]
            p.update(riding='roda',gesture='sentado',duration=TURN+3)
            return 'Segure firme e aproveite a vista!'
        if k==1 and what=='bate':
            if self.round and self.round<=JOIN:return 'Esta rodada está acabando. Espere a próxima.'
            free=[c for c in self.karts if not c['who']]
            if not free:return 'Todos os carrinhos estão ocupados.'
            if not pay(u,PRICE['bate']):return 'Saldo insuficiente.'
            if not self.round:self.round=ROUND
            free[0].update(who=name,hits=0)
            p.update(riding='bate',gesture='sentado',duration=ROUND+3)
            return 'Dirija com as teclas de andar e bata nos outros!'
        if k==2 and what=='pato':
            if p['balls']:return f"Você ainda tem {p['balls']} bolas. Olhe para os patos e aperte E."
            if not pay(u,PRICE['pato']):return 'Saldo insuficiente.'
            p.update(balls=5,ducks=0)
            return 'Cinco bolas! Olhe para os patos e aperte E.'
        if k==3:return self.prize(name,p,u,what)
        s=self.show
        if k==9 and s and s['who']==name:
            if what=='descer':return self.end('Você desceu do palco.')
            if what.startswith('verso_') and not s['said'] and what[6:].isdigit() and int(what[6:])<3:
                word=s['words'][int(what[6:])]
                good=word==s['lines'][s['line']][1]
                s.update(said=word,good=good,right=s['right']+good)
                p.update(said=s['lines'][s['line']][0].replace('___',word),said_for=5)
                return 'A plateia adorou!' if good else 'Ops... a plateia riu.'
            return ''
        if k!=4:return ''
        if what=='dancar':
            p.update(gesture='dancar',duration=8)
            return ''
        if s:
            if what=='palmas' and s['who']!=name:
                p.update(gesture='aplaudir',duration=3)
                s['claps'].add(name)
            if what=='gorjeta' and s['who']!=name and s['who'] in self.w.online:
                if not pay(u,5):return 'Saldo insuficiente.'
                self.user(s['who'])['cash']+=5
                self.tell(s['who'],f'{name} jogou 5 EC no palco!')
                return 'Você jogou 5 EC no palco.'
            return ''
        if what.startswith('cantar_') and what[7:].isdigit() and int(what[7:])<len(SONGS):
            title,track,lines=SONGS[int(what[7:])]
            self.show=dict(who=name,title=title,track=track,lines=lines,line=0,left=LINE+2,said='',good=False,right=0,claps=set(),words=self.mix(lines[0]))
            self.dj=[-1,0.0]
            p.update(riding='palco',gesture='cantar',duration=99,x=KARAOKE[0],z=KARAOKE[1]-.5,a=0.0)
            return 'Você está no palco! Abra o menu e complete o verso.'
        if what.startswith('dj_') and what[3:].isdigit() and int(what[3:])<len(TRACKS):
            if self.dj[0]==int(what[3:]):return 'Esta já está tocando.'
            if not pay(u,PRICE['dj']):return 'Saldo insuficiente.'
            self.dj=[int(what[3:]),150.0]
            return 'Tocando: '+TRACKS[self.dj[0]]
        return ''

    def mix(self,line):
        words=list(line[1:])
        self.random.shuffle(words)
        return words

    def prize(self,name,p,u,what):
        if what=='levar' and u['ursos']:
            p['bear']=not p['bear']
            return 'O urso vai com você!' if p['bear'] else 'Urso guardado.'
        cost=dict(doce=5,balao=8,urso=40).get(what)
        if not cost:return ''
        if u['fichas']<cost:return f"Faltam {cost-u['fichas']} fichas. Jogue no pato no alvo ou no bate-bate."
        u['fichas']-=cost
        if what=='doce':
            self.w.life.add(u,{0:14,4:8})
            return 'Que doce! Grudou tudo nos dedos.'
        if what=='balao':
            self.balloons[name]=self.random.randrange(6)
            return 'Segure bem o balão!'
        u['ursos']+=1
        p['bear']=True
        self.w.town.report(f'{name} ganhou o urso gigante do parque')
        return 'O URSO GIGANTE é seu! Todo mundo vai ver.'

    # ------------------------------------------------------------ the duck stall
    def duck(self,i,ahead=0.0):
        """x of a duck on the shelf."""
        return STALL[0]-2.5+(i*5.0/DUCKS+(self.w.data['seconds']+ahead)*.85)%5.0
    def prompt(self,name):
        p=self.w.online[name]
        return f"Jogar a bola ({p['balls']})" if p['balls'] and self.at(p)==2 else ''
    def use(self,name):
        p,u=self.w.online[name],self.user(name)
        if p.get('kick',0)>0:return ''
        p.update(balls=p['balls']-1,kick=.6,gesture='wave',duration=.5)
        gap=SHELF-p['z']
        dz=-math.cos(p['a'])
        x=p['x']-math.sin(p['a'])*gap/dz if dz>.3 else -99
        t=gap/dz/13 if dz>.3 else .2
        self.thrown+=1
        self.throws=(self.throws+[[self.thrown,round(p['x'],2),round(p['z'],2),round(max(STALL[0]-6,min(STALL[0]+6,x)),2)]])[-4:]
        hit=min((i for i in range(DUCKS) if self.down[i]<=0),key=lambda i:abs(self.duck(i,t)-x),default=-1)
        text='Passou longe!'
        if hit>=0 and abs(self.duck(hit,t)-x)<.3:
            self.down[hit]=4.0
            p['ducks']+=1
            u['patos']+=1
            u['fichas']+=2
            text='QUACK! Acertou! +2 fichas'
        if not p['balls']:
            if p['ducks']==5:
                u['fichas']+=6
                text='CINCO EM CINCO! +6 fichas de bônus'
            text+=f" • {p['ducks']} de 5"
            self.w.life.add(u,{4:3+2*p['ducks']})
        return text

    # ------------------------------------------------------------ rides
    def turn(self,i):
        """Angle of a cabin from the lowest point, from -pi to pi."""
        return (self.w.data['seconds']*math.tau/TURN+i*math.tau/CABINS+math.pi)%math.tau-math.pi
    def free(self,name):
        """Down from whatever it is, to firm boards."""
        p=self.w.online.get(name)
        self.cabins.pop(name,None)
        self.lift.pop(name,None)
        for c in self.karts:
            if c['who']==name:c['who']=''
        if p and p['riding']:
            x,z={'roda':(WHEEL[0],WHEEL[1]-3.2),'bate':(ARENA[0],ARENA[1]-ARENA[3]-1.2),'palco':(FLOOR[0],FLOOR[1])}[p['riding']]
            p.update(riding='',gesture='',duration=0,x=x,z=z)
            self.user(name).update(x=x,z=z)

    def advance(self,dt):
        for n,p in list(self.w.online.items()):
            if p['riding'] and (p['down']>0 or p['level'] or p['car']>=0 or p['evict'] or p['scene'] or p['cuffs']):
                # Taken away by something else: only the ride forgets them.
                self.cabins.pop(n,None);self.lift.pop(n,None)
                for c in self.karts:
                    if c['who']==n:c['who']=''
                if p['riding']=='palco':self.show=None
                p['riding']=''
        for n,c in list(self.cabins.items()):
            p=self.w.online.get(n)
            c[1]-=dt
            a=self.turn(c[0])
            if not p or c[1]<=0:
                if p:
                    self.w.life.add(self.user(n),{4:22,5:8})
                    self.user(n)['voltas']+=1
                    self.tell(n,'Que vista! Você está de volta ao píer.')
                self.free(n)
                continue
            p.update(x=WHEEL[0]+WHEEL[2]*math.sin(a),z=WHEEL[1],a=0.0,gesture='sentado',duration=2)
            self.lift[n]=round(WHEEL[3]-WHEEL[2]*math.cos(a)-1.35,2)
        self.down=[max(0,d-dt) for d in self.down]
        self.bump(dt)
        if self.dj[1]>0:
            self.dj[1]-=dt
            if self.dj[1]<=0:self.dj=[-1,0.0]
        if self.dj[0]>=0 or self.show:
            for n,p in self.w.online.items():
                if p['gesture']=='dancar' and self.at(p)==4:self.w.life.add(self.user(n),{4:1.2*dt,5:.5*dt})
        self.sing(dt)

    def sing(self,dt):
        s=self.show
        if not s:return
        p=self.w.online.get(s['who'])
        if not p or p['riding']!='palco':
            self.show=None
            return
        p.update(gesture='cantar',duration=2)
        self.lift[s['who']]=HIGH+.05
        s['left']-=dt
        if s['left']>0:return
        s['line']+=1
        if s['line']>=len(s['lines']):
            u=self.user(s['who'])
            if u['shows'][0]!=self.day():u['shows']=[self.day(),0]
            crowd=len(s['claps'])
            pay=s['right']*6+min(5,crowd)*8 if u['shows'][1]<PAID else 0
            u['shows'][1]+=1
            u['cantou']+=1
            u['palmas']+=s['right']+crowd
            u['cash']+=pay
            self.w.life.add(u,{4:6+4*s['right'],5:10})
            if s['right']==len(s['lines']):self.w.town.report(f"{s['who']} cantou “{s['title']}” sem errar um verso")
            return self.tell(s['who'],self.end(f"Fim da música! {s['right']} de {len(s['lines'])} versos • +{pay} EC"))
        s.update(left=LINE,said='',good=False,words=self.mix(s['lines'][s['line']]))

    def end(self,text):
        n=self.show['who']
        self.show=None
        self.free(n)
        return text

    def bump(self,dt):
        riders=[c for c in self.karts if c['who']]
        if not riders:
            if self.round:
                self.round=0.0
                self.park()
            return
        self.round-=dt
        x0,z0,w,d=ARENA
        if self.round<=0:
            for c in riders:
                n,win=c['who'],min(12,c['hits'])
                u=self.user(n)
                u['fichas']+=win
                self.w.life.add(u,{4:18,5:6})
                self.free(n)
                self.tell(n,f"Fim da rodada! {c['hits']} batidas • +{win} fichas")
            self.round=0.0
            self.park()
            return
        for c in self.karts:
            if c['who']:
                p=self.w.online[c['who']]
                mx,mz=p['move'][:2]
            else:
                # The others drive by themselves: after somebody, with a wandering hand.
                c['turn']-=dt
                if c['turn']<=0:c.update(turn=self.random.uniform(.6,1.8),aim=self.random.choice(riders+self.karts),off=self.random.uniform(-.9,.9))
                a=math.atan2(c['aim']['z']-c['z'],c['aim']['x']-c['x'])+c['off']
                mx,mz=(math.cos(a)*.75,math.sin(a)*.75) if c['aim'] is not c else (0,0)
            n=max(1,math.hypot(mx,mz))
            k=math.exp(-dt*1.7)
            c['vx'],c['vz']=c['vx']*k+mx/n*9.5*dt,c['vz']*k+mz/n*9.5*dt
            c['x']+=c['vx']*dt
            c['z']+=c['vz']*dt
            for q,o,h,v in (('x',x0,w,'vx'),('z',z0,d,'vz')):
                if abs(c[q]-o)>h-KART:
                    c[q]=o+math.copysign(h-KART,c[q]-o)
                    c[v]*=-.6
            if mx*mx+mz*mz>.04:
                want=math.atan2(-mx,-mz)
                c['a']+=((want-c['a']+math.pi)%math.tau-math.pi)*min(1,dt*5)
            c['bump']=max(0,c['bump']-dt)
        for i,a in enumerate(self.karts):
            for b in self.karts[i+1:]:
                dx,dz=b['x']-a['x'],b['z']-a['z']
                g=math.hypot(dx,dz) or .01
                if g>=KART*2:continue
                nx,nz=dx/g,dz/g
                push=(KART*2-g)/2
                a['x']-=nx*push;a['z']-=nz*push;b['x']+=nx*push;b['z']+=nz*push
                ua,ub=a['vx']*nx+a['vz']*nz,-(b['vx']*nx+b['vz']*nz)
                close=ua+ub
                if close<=0:continue
                hard=close*.95
                a['vx']-=nx*hard;a['vz']-=nz*hard;b['vx']+=nx*hard;b['vz']+=nz*hard
                if close>1.6:
                    self.bumps+=1
                    for c,own in ((a,ua),(b,ub)):
                        if own>close*.5 and c['bump']<=0 and c['who']:c.update(hits=c['hits']+1,bump=.5)
        for c in riders:
            p=self.w.online[c['who']]
            p.update(x=c['x'],z=c['z'],a=c['a'],gesture='sentado',duration=2)
            self.lift[c['who']]=.12

    def task(self,name):
        from extras import goal
        c=next((c for c in self.karts if c['who']==name),None)
        if c:return goal('Bate-bate',f"{c['hits']} batidas",c['x'],c['z'],left=math.ceil(self.round))
        s=self.show
        if s and s['who']==name:return goal(s['title'],s['lines'][s['line']][0],KARAOKE[0],KARAOKE[1],'R completa o verso' if not s['said'] else '',left=math.ceil(s['left']),n=s['line']+1,of=len(s['lines']))
        return None

    def wire(self):
        w=self.w
        if not any(p['x']<PARK[2]+90 and p['x']>PARK[0]-90 and p['z']>-20 for p in w.online.values()):return None
        s=self.show
        return dict(lift=self.lift,karts=[[round(c['x'],2),round(c['z'],2),round(c['a'],2),c['who']] for c in self.karts],bumps=self.bumps,
            ducks=[int(d>0) for d in self.down],throws=self.throws,balloons=self.balloons,bears=[n for n,p in w.online.items() if p['bear']],
            dj=self.dj[0],show=s and dict(who=s['who'],title=s['title'],track=s['track'],line=s['lines'][s['line']][0].replace('___',s['said'] or '______'),good=int(s['good']),left=round(s['left'],1)))
