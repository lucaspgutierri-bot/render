"""The cinemas: one film at a time, the same for everybody in the hall.

A player may run the machine. It needs hands: focus, a new reel. When the picture is bad or stops,
the audience (players and residents) complains to the boss.
"""
import math,random
from plan import STORES,CINE,CINEMAS,HALL,HALL_WALLS,HALL_BOXES,HALL_DOOR,SEATS,MACHINE

FILMS=['O Último Farol','Corrida em Aurora','Planeta Verde']
LONG=150.0
FAIR=5.0            # seconds of a bad picture before a complaint is fair
LIMIT=3
CROWD=['Ô projecionista!','Cadê o filme?','Paguei para ver um filme!','Foco! Foco!','Acorda aí em cima!']

class Hall:
    def __init__(self,k):
        self.k=k
        self.film,self.t=k,0.0
        self.run=True
        self.blur=0.0
        self.reel=0.0        # seconds left to change the reel, 0 when there is no need
        self.op=''
        self.next=20.0
        self.bad=0.0         # seconds of trouble
        self.after=0.0       # a complaint stays fair for some seconds after the repair
        self.angry=0
        self.told=[]
        self.pay=0.0
        self.say=''
        self.say_for=0.0
        self.grumble=0.0

class Cinema:
    def __init__(self,world):
        self.w=world
        self.random=random.Random()
        self.halls=[Hall(k) for k in range(len(CINEMAS))]

    def enter(self,p):p['seat']=-1
    def user(self,name):return self.w.data['accounts'][name]
    def at(self,p):return CINE<=p['level']<CINE+len(CINEMAS)
    def hall(self,p):return self.halls[p['level']-CINE]
    def rel(self,p):
        j=CINEMAS[p['level']-CINE]
        return p['x']-STORES[j][0],p['z']-STORES[j][1]
    def people(self,h):return [(n,p) for n,p in self.w.online.items() if p['level']==CINE+h.k]

    def solid(self,x,z,level):
        sx,sz=STORES[CINEMAS[level-CINE]][:2]
        dx,dz=x-sx,z-sz
        if not (HALL[0]+.3<dx<HALL[2]-.3 and HALL[1]+.6<dz<HALL[3]-.3):return True
        return any(abs(dx-bx)<hw+.18 and abs(dz-bz)<hd+.18 for bx,bz,hw,hd in HALL_WALLS+HALL_BOXES)

    def climb(self,name,k,machine=False):
        p=self.w.online[name]
        sx,sz=STORES[CINEMAS[k]][:2]
        x,z=(MACHINE[0]+1.2,MACHINE[1]) if machine else (HALL_DOOR[0]+.1,HALL_DOOR[1]+2.9)
        p.update(level=CINE+k,x=sx+x,z=sz+z,move=(0,0,False),talk=-1,tab='',seat=-1,armed=False)

    def leave(self,name):
        p,u=self.w.online[name],self.user(name)
        if not self.at(p):return
        h=self.hall(p)
        sx,sz=STORES[CINEMAS[h.k]][:2]
        p.update(level=0,x=sx,z=sz+2.56,seat=-1,move=(0,0,False),gesture='',duration=0)
        u.update(x=p['x'],z=p['z'])
        if h.op==name:return self.quit(name)
        return 'Obrigado pela visita!'

    # ------------------------------------------------------------- operating
    def operate(self,name,j):
        k=CINEMAS.index(j)
        h=self.halls[k]
        u=self.user(name)
        if self.w.service.banned(u,'cinema'):return 'O gerente dispensou você hoje. Volte amanhã.'
        if h.op:return f'{h.op} já está na máquina.'
        if self.w.online[name]['duty'] or self.w.online[name]['gig'] or self.w.online[name]['cop'] or self.w.online[name]['work']>=0:return 'Termine o outro trabalho antes.'
        h.op,h.angry,h.pay,h.told,h.next=name,0,0.0,[],14.0
        self.climb(name,k,True)
        return 'A máquina é sua. Cuide do foco e troque os rolos.'

    def quit(self,name,why=''):
        h=next(h for h in self.halls if h.op==name)
        u=self.user(name)
        pay=round(h.pay*(1-.25*min(LIMIT,h.angry))*self.w.town.bonus(u))
        u['cash']+=pay
        u['jobs']['cinema']=u['jobs'].get('cinema',0)+min(24,round(h.pay/3))
        text=(why or 'Você deixou a máquina')+f' • +{pay} EC.'+(self.w.life.wish(name,'trabalho') if pay>=25 else '')
        # The usual employee takes over.
        h.op,h.run,h.blur,h.reel,h.bad,h.angry='',True,0.0,0.0,0.0,0
        self.w.save()
        return text

    def complain(self,h,text):
        h.angry+=1
        if h.angry<LIMIT:
            self.w.crime.tell(h.op,f'{text}. {h.angry} de {LIMIT}: o chefe está de olho.')
            return
        name=h.op
        self.user(name)['fired']['cinema']=self.w.service.day()
        out=self.quit(name,f'{text}. O chefe dispensou você')
        p=self.w.online[name]
        if self.at(p):self.leave_quiet(name)
        self.w.crime.tell(name,out)

    def leave_quiet(self,name):
        p=self.w.online[name]
        sx,sz=STORES[CINEMAS[p['level']-CINE]][:2]
        p.update(level=0,x=sx,z=sz+2.56,seat=-1,move=(0,0,False))

    # ---------------------------------------------------------------- menus
    def free_seat(self,p):
        x,z=self.rel(p)
        used=[q['seat'] for _,q in self.people(self.hall(p))]
        near=[(math.hypot(sx-x,sz-z),i) for i,(sx,sz) in enumerate(SEATS) if i not in used]
        d,i=min(near,default=(9,-1))
        return i if d<1.35 else -1

    def menu(self,name):
        p=self.w.online[name]
        h=self.hall(p)
        x,z=self.rel(p)
        rows=[]
        if h.op==name:
            if math.hypot(x-MACHINE[0],z-MACHINE[1])<2.0:
                if h.reel:rows.append(['rolo','Trocar o rolo',f'{math.ceil(h.reel)} s'])
                if h.blur:rows.append(['foco','Ajustar o foco','Embaçado'])
                rows.append(['parar_maquina','Parar a máquina',''] if h.run else ['ligar','Ligar a máquina','Parada'])
                rows.append(['trocar_filme','Passar para o próximo filme',''])
            rows.append(['sair_sala','Largar o trabalho e descer',f'{round(h.pay)} EC'])
            title='Cabine de projeção'
        else:
            if p['seat']>=0:rows.append(['levantar','Levantar',''])
            elif self.free_seat(p)>=0:rows.append(['sentar','Sentar e assistir',''])
            if h.op and (h.bad>0 or h.after>0) and name not in h.told:rows.append(['reclamar_filme','Reclamar com o chefe',h.op])
            rows.append(['sair_sala','Sair da sala',''])
            title=FILMS[h.film]
        return dict(id=f'k{h.k}{h.op==name}',title=title,hint='Cabine' if h.op==name else 'Cinema',rows=rows)

    def first(self,name):
        """What the E key does: never stops a good film or leaves the room by accident."""
        p=self.w.online[name]
        row=self.menu(name)['rows'][0]
        if row[0]=='parar_maquina':return None
        if row[0]=='sair_sala' and (self.hall(p).op==name or math.dist(self.rel(p),HALL_DOOR)>1.8):return None
        return row

    def act(self,name,what):
        p=self.w.online[name]
        h=self.hall(p)
        if what not in [r[0] for r in self.menu(name)['rows']]:return ''
        if what=='sair_sala':return self.leave(name)
        if what=='sentar':
            p['seat']=self.free_seat(p)
            x,z=SEATS[p['seat']]
            sx,sz=STORES[CINEMAS[h.k]][:2]
            p.update(x=sx+x,z=sz+z,a=0.0,move=(0,0,False))
            return ''
        if what=='levantar':
            x,z=SEATS[p['seat']]
            sx,sz=STORES[CINEMAS[h.k]][:2]
            p.update(seat=-1,x=sx+x,z=sz+z-.72)
            return ''
        if what=='reclamar_filme':
            if not (h.bad>FAIR or h.after>0):return 'O chefe pediu um instante.'
            h.told.append(name)
            who=h.op
            self.complain(h,f'{name} reclamou do filme')
            return f'O chefe foi falar com {who}.'
        if what=='ligar':h.run=True
        elif what=='parar_maquina':h.run=False
        elif what=='trocar_filme':h.film,h.t=(h.film+1)%len(FILMS),0.0
        elif what in ('foco','rolo'):
            def done(n):
                if h.op!=n:return ''
                if what=='foco':h.blur=0.0
                else:h.reel,h.run=0.0,True
                h.next=self.random.uniform(18,32)
                return 'Imagem perfeita.' if what=='foco' else 'Rolo novo rodando.'
            return self.w.scenes.work(name,what,'Ajustando o foco' if what=='foco' else 'Trocando o rolo',1.8 if what=='foco' else 3.4,done)
        return ''

    # ----------------------------------------------------------------- time
    def advance(self,dt):
        for h in self.halls:
            here=self.people(h)
            if h.op and h.op not in [n for n,_ in here]:
                # Left without notice: arrested, disconnected or fell.
                if h.op in self.w.online:self.w.crime.tell(h.op,self.quit(h.op,'Você largou a máquina'))
                else:h.op,h.run,h.blur,h.reel='',True,0.0,0.0
            h.say_for=max(0,h.say_for-dt)
            if h.say_for==0:h.say=''
            if h.run:
                h.t+=dt
                if h.t>=LONG:h.film,h.t=(h.film+1)%len(FILMS),0.0
            if not here:continue
            if h.op:
                if h.run and not h.blur:h.pay+=dt*(.28+.1*sum(p['seat']>=0 for _,p in here))
                if h.reel:
                    h.reel=max(0,h.reel-dt)
                    if h.reel==0:h.run,h.reel=False,.01
                elif not h.blur:
                    h.next-=dt
                    if h.next<=0:
                        if self.random.random()<.5:h.blur=1.0
                        else:h.reel=11.0
                        self.w.crime.tell(h.op,'A imagem saiu de foco!' if h.blur else 'O rolo está acabando. Troque logo!')
                trouble=not h.run or h.blur>0
                if trouble:
                    h.bad+=dt
                    h.grumble+=dt
                    if h.bad>4 and h.say_for<=0 and h.grumble%6<dt:h.say,h.say_for=self.random.choice(CROWD),3.0
                    if h.grumble>16:
                        h.grumble=0.0
                        self.complain(h,'O público reclamou da sessão')
                elif h.bad:
                    h.after=12.0 if h.bad>FAIR else 0.0
                    h.bad=h.grumble=0.0
                else:
                    h.after=max(0,h.after-dt)
                    if h.after==0:h.told=[]
            for n,p in here:
                if p['seat']>=0:
                    p['walk']=False
                    if h.run and not h.blur:self.w.life.add(self.user(n),{4:1.1*dt,5:.15*dt})

    def snapshot(self,name):
        p=self.w.online[name]
        if not self.at(p):return None
        h=self.hall(p)
        return dict(k=h.k,film=h.film,title=FILMS[h.film],t=round(h.t),run=h.run,blur=h.blur>0,op=h.op,say=h.say,seat=p['seat'])
