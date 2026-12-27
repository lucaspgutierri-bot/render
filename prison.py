"""The prison: an island with a timetable, guards, inmates to befriend and ways to escape.

Everything is in metres from PRISON (tools/plan.py). The sentence runs only while connected.
u['inside'] is the friendship with each inmate, u['kit'] the forbidden things, u['selos'] the stamps
earned in the workshop, u['tunnel'] how much of the tunnel is dug and u['fuga'] marks a fugitive,
who keeps the uniform until changing clothes.
"""
import math,random
from collections import deque
from plan import PRISON,PRISON_LAND,PRISON_WALLS,PRISON_ITEMS,PRISON_ZONES,FENCE,GATE,HOLE,PIER,CELLS,CELL_W,CELL_DOOR,TOWERS

# id, name, seconds, zone everybody should be in
PHASES=[('patio','Pátio',70),('refeitorio','Refeitório',50),('oficina','Oficina',60),('chuveiros','Banho',40),('cela','Recolher às celas',45)]
CYCLE=sum(p[2] for p in PHASES)
GRACE=18
NAMES=['Zé Colher','Bino','Magrão','Professor','Bruto','Tião','Catatau','Seu Nonô']
MANNERS=['Cava, cava e nunca chega.','Fala pouco e vende de tudo.','Adora uma confusão.','Lê o dia inteiro.','Pavio curto.','Conta causos.','Ri de qualquer coisa.','Está aqui há 30 anos.']
CELL_OF=[0,1,2,3,4,0,1,2]      # 5 to 7 are for players
LIKES=['historia','negocio','piada','historia','respeito','historia','piada','conversa']
TALK={'conversa':'Conversar','piada':'Contar uma piada','historia':'Ouvir uma história','respeito':'Mostrar respeito','negocio':'Falar de negócios'}
LINES={
    'conversa':['Aqui o dia tem cinquenta horas.','Sinto falta do calçadão de Porto Aurora.','O feijão de hoje está quase bom.'],
    'piada':['Hahaha! Essa eu conto na cela!','Para, que o guarda vai ouvir!','Boa! Faz tempo que eu não ria.'],
    'historia':['Uma vez o mar trouxe um barco até o cais, vazio.','A cerca do canto oeste enferruja com a maresia.','Já vi gente sair pelo chão. Só precisa de uma colher.'],
    'respeito':['Hum. Você sabe chegar.','Tá certo. Ninguém mexe com você hoje.'],
    'negocio':['Tudo tem preço. Aqui a moeda é selo.','Trabalhe na oficina. Selo compra silêncio.'],
}
# inmate: thing, name, stamps, friendship needed
SELLS={0:('colher','Colher de aço',2,25),1:('alicate','Alicate',4,35),2:('briga','Armar uma confusão',3,30),3:('planta','Planta da prisão',1,20)}
THINGS={'colher':'Colher de aço','alicate':'Alicate','planta':'Planta da prisão'}
IDLE=['Quem jogou meu dominó fora?','Falta pouco, falta pouco.','Você viu o novato?','O mar está bravo hoje.','Hoje tem sopa.','Olha o guarda.','Me passa a bola!']
SPOTS={'patio':[(-18.3,10.6),(-14.8,10.6),(-8,4.4),(2,4.4),(-2,14.6),(4,14.6),(20,12),(18,15)],
       'refeitorio':[(-15,-13),(-9.5,-13),(-15,-9.8),(-9.5,-9.8),(-15,-6),(-9.5,-6),(-7.4,-10),(-7.4,-7.6)],
       'oficina':[(-.6,-9.9),(4.8,-9.9),(-.6,-6),(4.8,-6),(2,-12.8),(6.8,-12.8),(-3,-6),(2.2,-5.2)],
       'chuveiros':[(-24.6,-13.2),(-24.6,-11.45),(-24.6,-9.7),(-24.6,-7.95),(-24.6,-6.2),(-20,-12),(-20,-9),(-20,-6)]}
ROUTES=[[(-22,-16),(-12,-16),(-1,-16),(-12,-16)],[(-12,-14),(-12,-5),(-11,6),(-24,6),(-24,18),(-11,6),(-12,-5)],
        [(10,0),(24,-1),(24,22),(-4,22),(-4,8),(24,-1)],[(27,1),(27,4)]]
CUT=100.0      # seconds a hole in the fence stays open

def dist(a,b):return math.hypot(a[0]-b[0],a[1]-b[1])

class Man:
    def __init__(self,i,guard,x,z):
        self.i,self.guard,self.x,self.z=i,guard,x,z
        self.a=0.0
        self.moving=False
        self.step=0
        self.rest=0.0
        self.hunt=''        # prisoner a guard is after
        self.say=''
        self.say_for=0.0
        self.down=0.0
    def speak(self,text,seconds=3.4):self.say,self.say_for=text,seconds
    def wire(self):return [round(self.x+PRISON[0],2),round(self.z+PRISON[1],2),round(self.a,2),self.moving,int(self.guard),self.i,self.down>0,self.say]

class Prison:
    def __init__(self,world):
        self.w=world
        self.random=random.Random()
        self.boxes={}
        self.maps={}
        self.free={}
        self.links={}
        self.men=[Man(k,False,CELLS[CELL_OF[k]][0]+(2.1 if k<5 else 1.5),-19.4+.9*(k>4)) for k in range(8)]+[Man(k,True,*ROUTES[k][0]) for k in range(4)]
        self.hole=0.0       # seconds the cut fence stays open
        self.gate=0.0
        self.riot=0.0
        self.chat=4.0
        self.bell=''

    def setup(self,u):
        for k,v in (('inside',{}),('kit',[]),('selos',0),('tunnel',0),('fuga',False)):u.setdefault(k,v)
    def enter(self,p):p.update(cell=-1,late=0.0,out=0.0,chatted=0.0)
    def user(self,name):return self.w.data['accounts'][name]
    def inside(self,p):return p['x']>500 and p['car']<0
    def rel(self,p):return p['x']-PRISON[0],p['z']-PRISON[1]

    def phase(self):
        t=self.w.data['seconds']%CYCLE
        for id_,title,n in PHASES:
            if t<n:return id_,title,n-t,t
            t-=n

    # ------------------------------------------------------------- the place
    def near(self,x,z):
        key=(int(x//4),int(z//4))
        if key not in self.boxes:
            boxes=PRISON_WALLS+[[i[1],i[2],i[4]/2,i[5]/2] for i in PRISON_ITEMS]+[[tx,tz,1.2,1.2] for tx,tz in TOWERS]
            x0,z0,x1,z1=FENCE
            boxes=boxes+[[0,z0,x1,.08],[0,z1,x1,.08],[x0,(z0+HOLE[1]-HOLE[2])/2,.08,(HOLE[1]-HOLE[2]-z0)/2],[x0,(z1+HOLE[1]+HOLE[2])/2,.08,(z1-HOLE[1]-HOLE[2])/2],
                [x1,(z0+GATE[1]-GATE[2])/2,.08,(GATE[1]-GATE[2]-z0)/2],[x1,(z1+GATE[1]+GATE[2])/2,.08,(z1-GATE[1]-GATE[2])/2]]
            cx,cz=key[0]*4+2,key[1]*4+2
            self.boxes[key]=[b for b in boxes if abs(b[0]-cx)<b[2]+2.3 and abs(b[1]-cz)<b[3]+2.3]
        return self.boxes[key]

    def wall(self,x,z,pad=.2):
        """Walls, fence and furniture; the doors count as open."""
        x0,z0,x1,z1=PRISON_LAND
        if not (x0+1<x<x1-1 and z0+1<z<z1-1):return True
        return any(abs(x-bx)<hw+pad and abs(z-bz)<hd+pad for bx,bz,hw,hd in self.near(x,z))

    def solid(self,wx,wz):
        x,z=wx-PRISON[0],wz-PRISON[1]
        if self.wall(x,z):return True
        if self.hole<=0 and abs(x-HOLE[0])<.28 and abs(z-HOLE[1])<HOLE[2]:return True
        if self.gate<=0 and abs(x-GATE[0])<.28 and abs(z-GATE[1])<GATE[2]:return True
        # Cell doors slide shut at lock-up, after the time to walk back.
        if self.locked() and abs(z+17.8)<.25 and -26<x<-2:return True
        return False

    def locked(self):
        id_,_,_,t=self.phase()
        return id_=='cela' and t>GRACE

    def zone(self,x,z):
        for i,(x0,z0,x1,z1) in enumerate(CELLS):
            if x0<=x<=x1 and z0<=z<=z1:return 'cela',i
        for k,x0,z0,x1,z1 in PRISON_ZONES:
            if x0<=x<=x1 and z0<=z<=z1:return k,0
        x0,z0,x1,z1=FENCE
        return ('patio' if x0<x<x1 and z0<z<z1 else 'fora'),0

    def cell(self,i):return CELLS[i][0]+CELL_DOOR[0],-19.2

    def world(self,x,z):return PRISON[0]+x,PRISON[1]+z

    # ------------------------------------------------------------- arriving
    def admit(self,name):
        """After the photograph: uniform on, and a cell."""
        p,u=self.w.online[name],self.user(name)
        used=[q['cell'] for q in self.w.online.values()]
        i=min((7,6,5),key=used.count)
        x,z=self.world(*self.cell(i))
        p.update(cell=i,x=x,z=z,level=0,dress=True,cuffs=False,late=0.0,out=0.0,a=math.pi,shirt=True)
        u.update(x=x,z=z)
        return f"Esta é a sua cela. Pena: {math.ceil(u['jail'])} s. Siga o sino e faça amigos."

    def reception(self):return self.world(.6,-19.0)

    def free_now(self,name,text):
        p,u=self.w.online[name],self.user(name)
        from crime import EXIT
        u.update(jail=0.0,x=EXIT[0],z=EXIT[1],kit=[],tunnel=0,fuga=False)
        p.update(x=EXIT[0],z=EXIT[1],cell=-1,dress=False,cuffs=False,task=None,shift=None,talk=-1,msg=text,seq=p['seq']+1)
        self.w.save()

    # ---------------------------------------------------------------- menus
    def beside(self,p):
        x,z=self.rel(p)
        near=[(dist((m.x,m.z),(x,z)),m.i) for m in self.men if not m.guard and m.down<=0]
        d,i=min(near)
        # Not through a wall.
        m=self.men[i]
        return i if d<2.0 and not any(abs(x+(m.x-x)*t/12-w[0])<w[2] and abs(z+(m.z-z)*t/12-w[1])<w[3] for w in PRISON_WALLS for t in range(13)) else -1

    def bail(self,u):return 40+int(u['jail'])*3

    def menu(self,name):
        p,u=self.w.online[name],self.user(name)
        x,z=self.rel(p)
        i=self.beside(p)
        if i>=0:
            v=u['inside'].get(str(i),0)
            rows=[[k,t,''] for k,t in TALK.items()]
            if i in SELLS:
                k,label,cost,need=SELLS[i]
                if k not in u['kit']:rows.append(['trocar',label if k=='briga' else 'Pedir: '+label,f'{cost} selos' if v>=need else 'Ainda não confia'])
            return dict(id=f'd{i}',title=NAMES[i]+' • '+('Aliado' if v>=60 else 'Parceiro' if v>=25 else 'Preso'),hint='Falar com '+NAMES[i],rows=rows,bond=v,note=MANNERS[i])
        zone,k=self.zone(x,z)
        id_,title,left,_=self.phase()
        rows=[]
        if zone=='cela' and k==p['cell']:
            if u['tunnel']>=100:rows.append(['tunel','Entrar no túnel','Fuga'])
            elif 'colher' in u['kit']:rows.append(['cavar',f"Cavar atrás da cama ({u['tunnel']}%)",'Escondido'])
            rows.append(['deitar','Deitar um pouco','Sono'])
        if zone=='refeitorio' and dist((x,z),(-6.6,-9.4))<2.6:rows.append(['bandeja','Pegar a bandeja','Comida e água'])
        if zone=='oficina':rows.append(['oficina','Trabalhar na bancada','-8 s e 1 selo'])
        if zone=='chuveiros':rows.append(['banho_preso','Tomar banho','Higiene'])
        if zone=='patio':
            if min(dist((x,z),(-20,8)),dist((x,z),(-16.6,8)))<2.6:rows.append(['ferro','Levantar peso','Preparo'])
            if dist((x,z),(HOLE[0]+.8,HOLE[1]))<2.2:rows.append(['cortar','Cortar a cerca','Fuga'] if 'alicate' in u['kit'] else ['info_cerca','A cerca está enferrujada aqui','Falta um alicate'])
        if dist((x,z),(7.5,-16.2))<1.9:rows+=[['ligar','Ligar para os amigos',''],['fianca','Pagar a fiança',f'{self.bail(u)} EC']]
        if (zone=='cela' or dist((x,z),(7.5,-16.2))<1.9) and u['autos'] and not u['julgado']:rows.append(['julgar','Pedir um julgamento','Júri de jogadores'])
        if zone=='cela':rows.append(['fianca','Chamar o advogado: fiança',f'{self.bail(u)} EC'])
        kit=', '.join(THINGS[t] for t in u['kit']) or 'nada'
        rows.append(['info_kit','Escondido com você: '+kit,f"{u['selos']} selos"])
        if 'planta' in u['kit']:rows.append(['info_planta','Planta: cerca fraca a oeste, barco no cais a leste',''])
        return dict(id=f'j{zone}{k}',title=f'{title} • faltam {math.ceil(left/5)*5} s',hint={'cela':'Sua cela','oficina':'Oficina','refeitorio':'Refeitório','chuveiros':'Chuveiros','patio':'Pátio'}.get(zone,'Prisão'),rows=rows[:9])

    # -------------------------------------------------------------- actions
    def act(self,name,what):
        p,u=self.w.online[name],self.user(name)
        menu=self.menu(name)
        if what not in [r[0] for r in menu['rows']] or what.startswith('info_') or p['task']:return ''
        go=self.w.scenes.work
        life=self.w.life
        x,z=self.rel(p)
        if menu['id'][0]=='d':return self.talk(p,u,int(menu['id'][1:]),what)
        if what=='fianca':
            if not life.pay(u,self.bail(u)):return 'Saldo insuficiente para a fiança.'
            self.free_now(name,'Fiança paga. Você está livre.')
            return p['msg']
        if what=='julgar':return self.w.justice.ask(name)
        if what=='ligar':
            for n,q in self.w.online.items():
                if n!=name:self.w.crime.tell(n,f'{name} ligou da prisão. Dá para pagar a fiança na Delegacia.')
            life.add(u,{5:12})
            return 'Você avisou quem está na cidade.' if len(self.w.online)>1 else 'Ninguém atendeu.'
        if what=='oficina':
            def done(n):
                u['jail']=max(1,u['jail']-8)
                u['selos']+=1
                return f"Peça pronta: menos 8 s de pena e 1 selo. Você tem {u['selos']}."
            return go(name,what,'Montando uma cadeira',7,done,gesture='build')
        if what=='bandeja':
            def done(n):
                life.add(u,{0:45,1:45})
                return 'Arroz, feijão e suco. Podia ser pior.'
            return go(name,what,'Comendo',4,done)
        if what=='ferro':
            def done(n):
                u['fit']=min(10,u['fit']+1)
                life.add(u,{4:8,3:-8})
                return f"Preparo físico {u['fit']}/10."
            return go(name,what,'Levantando peso',6,done,gesture='peso')
        if what=='deitar':
            def done(n):
                life.add(u,{2:30})
                return 'O colchão é fino, mas ajudou.'
            return go(name,what,'Descansando',5,done)
        if what=='banho_preso':
            def done(n):
                life.add(u,{3:100})
                return 'Banho tomado!'
            # Under the closest shower, facing the room.
            s=min((i for i in PRISON_ITEMS if i[0]=='spray'),key=lambda i:dist((x,z),i[1:3]))
            wx,wz=self.world(s[1]+.75,s[2])
            p.update(x=wx,z=wz,a=-math.pi/2)
            self.w.scenes.play(name,'banho',done)
            return ''
        if what=='cavar':
            def done(n):
                u['tunnel']=min(100,u['tunnel']+20)
                return 'O túnel chegou do outro lado!' if u['tunnel']>=100 else f"Túnel: {u['tunnel']}%. Esconda a terra."
            return go(name,what,'Cavando com a colher',6,done,self.spotted,'build')
        if what=='cortar':
            def done(n):
                self.hole=CUT
                self.w.mobility.emit('scrape',*self.world(*HOLE[:2]),.4)
                return 'A cerca abriu! O barco fica do outro lado da ilha, a leste.'
            return go(name,what,'Cortando a cerca',8,done,self.spotted)
        if what=='tunel':
            x,z=self.world(-31.6,-20)
            p.update(x=x,z=z)
            u['tunnel']=0
            return 'Você saiu por trás do muro. Corra até o barco, a leste!'
        return ''

    def talk(self,p,u,i,what):
        m=self.men[i]
        key=str(i)
        v=u['inside'].get(key,0)
        if p['chatted']>0:return ''
        p['chatted']=1.6
        m.a=self.face(m,*self.rel(p))
        m.rest=6
        if what=='trocar':
            k,label,cost,need=SELLS[i]
            if v<need:
                m.speak('Mal te conheço. Volta depois.')
                return ''
            if u['selos']<cost:
                m.speak('Sem selo, sem conversa.')
                return f'Faltam {cost-u["selos"]} selos. Trabalhe na oficina.'
            u['selos']-=cost
            if k=='briga':
                self.riot=26
                m.speak('Agora vai! Ei, seu feioso!')
                self.w.mobility.emit('scream',*self.world(m.x,m.z),.8,0,m.i)
                return 'Os guardas correram para separar a briga. O portão ficou aberto!'
            u['kit'].append(k)
            m.speak('Esconde isso direito.')
            return f'Você recebeu: {label}.'
        loved=LIKES[i]==what
        same=p.get('inside_subject')==(i,what)
        gain=-2 if same else 14 if loved else 6 if what!='negocio' else 2
        p['inside_subject']=(i,what)
        u['inside'][key]=max(0,min(100,v+gain))
        self.w.life.add(u,{5:9,4:3})
        m.speak('Você já disse isso.' if same else self.random.choice(LINES[what]))
        return f'{NAMES[i]} {"+" if gain>0 else ""}{gain}'

    # -------------------------------------------------------------- escaping
    def sees(self,g,x,z,reach=10.0):
        d=dist((g.x,g.z),(x,z))
        if d<1.3:return True
        if d>reach or self.riot>0 or g.down>0:return False
        turn=(self.face(g,x,z)-g.a+math.pi)%(2*math.pi)-math.pi
        if abs(turn)>1.0:return False
        n=int(d/.5)
        return not any(any(abs(g.x+(x-g.x)*k/n-bx)<hw+.02 and abs(g.z+(z-g.z)*k/n-bz)<hd+.02 for bx,bz,hw,hd in self.near(g.x+(x-g.x)*k/n,g.z+(z-g.z)*k/n) if hw<.12 or hd<.12) for k in range(1,n))

    def spotted(self,name,dt):
        """While digging or cutting. A guard who sees it comes running."""
        x,z=self.rel(self.w.online[name])
        for g in self.men:
            if g.guard and self.sees(g,x,z):
                g.hunt,g.rest=name,0.0
                g.speak('Ei! O que é isso aí?')
                return 'O guarda viu! Disfarce ou corra.'
        return ''

    def caught(self,name):
        p,u=self.w.online[name],self.user(name)
        lost=', '.join(THINGS[t].lower() for t in u['kit'])
        u.update(kit=[],tunnel=u['tunnel']//2,jail=u['jail']+30)
        x,z=self.world(*self.cell(max(0,p['cell'])))
        p.update(x=x,z=z,task=None,late=0.0,out=0.0,msg='Pego! Mais 30 s de pena'+(f' e levaram: {lost}.' if lost else '.'),seq=p['seq']+1)
        self.hole=0.0

    def here(self,p):return self.inside(p) and dist(self.rel(p),PIER)<3.0

    def use(self,name):
        """The boat at the pier."""
        p,u=self.w.online[name],self.user(name)
        x,z=next((x,z) for x in range(100,60,-1) for z in (13,12,14,-10) if not self.w.blocked(x,z) and not self.w.mobility.blocked(x,z))
        u.update(jail=0.0,heat=3.0,fuga=True,kit=[],tunnel=0,x=x,z=z)
        p.update(x=x,z=z,cell=-1,out=0.0,calm=0,alert=6,trace=(x,z),task=None,dress=True)
        self.w.town.report(name+' fugiu da prisão de barco')
        self.w.save()
        return 'Você fugiu! Troque o uniforme para a polícia parar de te reconhecer.'

    def disguise(self,name):
        """New clothes end the search by the uniform."""
        p,u=self.w.online[name],self.user(name)
        if u['jail']>0:return
        p['dress']=u['fuga']=False

    # ------------------------------------------------------------- movement
    def face(self,m,x,z):return math.atan2(m.x-x,m.z-z)

    def link(self,a,b):
        """Nothing between two neighbour squares. The walls are thinner than the distance between them."""
        k=(a,b) if a<b else (b,a)
        if k not in self.links:self.links[k]=not any(self.wall(a[0]+(b[0]-a[0])*t/5,a[1]+(b[1]-a[1])*t/5) for t in range(6))
        return self.links[k]

    def field(self,x,z):
        """Steps to a place from every square metre. The island does not change, so each place is kept."""
        key=(round(x),round(z))
        if key in self.maps:return self.maps[key]
        def open_(c):
            if c not in self.free:self.free[c]=not self.wall(*c)
            return self.free[c]
        start=min((c for c in ((key[0]+a,key[1]+b) for a in (-1,0,1) for b in (-1,0,1)) if open_(c)),key=lambda c:dist(c,(x,z)),default=key)
        seen={start:0}
        queue=deque([start])
        while queue:
            c=queue.popleft()
            for a,b in ((1,0),(-1,0),(0,1),(0,-1)):
                q=(c[0]+a,c[1]+b)
                if q not in seen and self.link(c,q):
                    seen[q]=seen[c]+1
                    queue.append(q)
        if len(self.maps)>160:self.maps.clear()
        self.maps[key]=seen
        return seen

    def walk(self,m,x,z,speed,dt):
        """One step towards a place, around the walls. True on arrival."""
        m.moving=False
        if dist((m.x,m.z),(x,z))<.12:return True
        tx,tz=x,z
        steps=self.field(x,z)
        c=(round(m.x),round(m.z))
        if steps.get(c)!=0:
            def cost(q):
                return steps[q]+dist(q,(m.x,m.z))*.3
            near=[q for q in ((c[0]+a,c[1]+b) for a in (-1,0,1) for b in (-1,0,1)) if q in steps and q!=c and (c not in steps or self.link(c,q))]
            if not near:return True
            near.sort(key=cost)
            # Men stand off the centre of the squares beside tables: the best square with a clear way.
            tx,tz=next((q for q in near if not any(self.wall(m.x+(q[0]-m.x)*t/5,m.z+(q[1]-m.z)*t/5,.1) for t in range(1,6))),near[0])
        d=dist((tx,tz),(m.x,m.z))
        if d<.01:return True
        k=min(1,speed*dt/d)
        m.a=self.face(m,tx,tz)
        m.x+=(tx-m.x)*k
        m.z+=(tz-m.z)*k
        m.moving=True
        return False

    # ----------------------------------------------------------------- time
    def advance(self,dt):
        for k in ('hole','riot','gate'):setattr(self,k,max(0.0,getattr(self,k)-dt))
        if self.riot>0:self.gate=max(self.gate,.5)
        here=[(n,p) for n,p in self.w.online.items() if self.inside(p)]
        if not here:return
        id_,title,left,t=self.phase()
        if self.bell!=id_:
            self.bell=id_
            self.w.mobility.emit('bell',PRISON[0],PRISON[1]-10,1)
            for n,p in here:
                if self.user(n)['jail']>0 and not p['scene']:self.w.crime.tell(n,'Sino: '+title+'.')
        for n,p in here:self.prisoner(n,p,id_,t,dt)
        self.chat-=dt
        if self.chat<=0:
            self.chat=self.random.uniform(3,7)
            self.random.choice(self.men[:8]).speak(self.random.choice(IDLE))
        for m in self.men:
            m.say_for=max(0,m.say_for-dt)
            if m.say_for==0:m.say=''
            m.down=max(0,m.down-dt)
            m.rest=max(0,m.rest-dt)
            if m.down>0:m.moving=False
            elif m.guard:self.guard(m,dt)
            else:self.inmate(m,id_,here,dt)

    def prisoner(self,n,p,id_,t,dt):
        u=self.user(n)
        p['chatted']=max(0,p['chatted']-dt)
        if u['jail']<=0 or p['scene']:return
        x,z=self.rel(p)
        zone,k=self.zone(x,z)
        if zone=='fora':
            before=p['out']
            p['out']+=dt
            if before<6<=p['out']:
                self.w.crime.tell(n,'A sirene tocou! Corra até o barco.')
                for g in self.men[8:10]:g.hunt,g.rest=n,0.0
            if p['out']>6 and int(p['out']/3)!=int(before/3):self.w.mobility.emit('alarm',PRISON[0],PRISON[1],1)
            return
        p['out']=0.0
        # Out of the cell after lock-up: a guard comes to take the prisoner back.
        p['late']=p['late']+dt if id_=='cela' and t>GRACE and zone!='cela' else 0.0
        if p['late']>5 and not any(g.hunt==n for g in self.men):
            g=min(self.men[8:],key=lambda g:dist((g.x,g.z),(x,z)))
            g.hunt,g.rest=n,0.0
            g.speak('Já para a cela!')

    def guard(self,g,dt):
        p=self.w.online.get(g.hunt)
        if g.hunt and (not p or not self.inside(p) or self.user(g.hunt)['jail']<=0):g.hunt=''
        if g.hunt:
            x,z=self.rel(p)
            illegal=p['task'] and p['task']['kind'] in ('cavar','cortar') or self.zone(x,z)[0]=='fora' or p['late']>0
            g.rest+=dt*2
            self.walk(g,x,z,4.9,dt)
            if dist((g.x,g.z),(x,z))<1.25:
                name,g.hunt=g.hunt,''
                g.rest=0
                self.caught(name)
            elif not illegal and g.rest>12:
                # Whoever hides the tools in time gets away with a warning.
                g.hunt=''
                g.rest=0
                g.speak('Estou de olho em você.')
            return
        if self.riot>0:
            self.walk(g,-6+g.i*2,9,4.4,dt)
            return
        if g.rest>0:
            g.moving=False
            return
        route=ROUTES[g.i]
        if self.walk(g,*route[g.step%len(route)],1.35,dt):
            g.step+=1
            g.rest=self.random.uniform(1,3)

    def inmate(self,m,id_,here,dt):
        if m.rest>0:
            m.moving=False
            return
        if self.riot>0 and m.i in (2,4,6):
            if self.walk(m,-4+m.i,8.2,4,dt):m.a+=dt*5
            return
        if id_=='cela':x,z=CELLS[CELL_OF[m.i]][0]+(2.1 if m.i<5 else 1.5),-19.4+.9*(m.i>4)
        else:x,z=SPOTS[id_][m.i]
        if not self.walk(m,x,z,2.0,dt):return
        # Settled. Looks at whoever comes close; Bruto pushes strangers.
        for n,p in here:
            px,pz=self.rel(p)
            if dist((px,pz),(m.x,m.z))<2.2:
                m.a=self.face(m,px,pz)
                if m.i==4 and not p['scene'] and self.user(n)['inside'].get('4',0)<15 and p['down']<=0 and self.random.random()<dt/14:
                    m.speak('Tá olhando o quê?')
                    d=max(.2,dist((px,pz),(m.x,m.z)))
                    self.w.knock(p,(px-m.x)/d*3,(pz-m.z)/d*3)
                    self.w.mobility.emit('thud',p['x'],p['z'],.4)
                    p['down']=2.4
                return

    def snapshot(self,name):
        p,u=self.w.online[name],self.user(name)
        if not self.inside(p):return None
        _,title,left,_=self.phase()
        return dict(phase=title,left=math.ceil(left),men=[m.wire() for m in self.men],hole=self.hole>0,gate=self.gate>0,shut=self.locked(),out=p['out']>6,cell=p['cell'])
