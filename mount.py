"""The hill of the Valley with its lookout and trail, the climbing wall, the camp and fishing in the river.
game/mount.gd draws it; the places are in plan.py. Nobody dies: who lets go of the wall goes to the hospital."""
import math,random,time
from plan import PAREDE,CAMP_FIRE,TENTS,PESCA,TRILHA,MORRO

TENT=120
# name, price at the stall, weight
FISH={'lambari':('Lambari',6,55),'traira':('Traíra',14,28),'pintado':('Pintado',30,13),'dourado':('Dourado',60,4)}
WALL_HIGH=12.0
LEDGES=(4.0,8.0)                      # places to rest
RISE=1.1                              # meters a second
DRAIN,REST,HANG=11.0,12.0,2.5         # breath a second
PRIZE=25                              # for the top, once a city day
FIRE_FOR=600.0
BASE=(PAREDE[0],PAREDE[1]+PAREDE[3]+.45)

class Mount:
    def __init__(self,world):
        self.w=world
        self.random=random.Random()
        self.tents=['']*len(TENTS)     # not saved: a tent is taken down when its owner leaves
        self.fire=0.0

    def day(self):return int(self.w.data['seconds']//3600)

    def at(self,p):
        """What the player stands at: 0.. fishing spot, 10.. tent place, 20 fire, 30 wall, 40 lookout, 50 trail."""
        if p['level'] or p['car']>=0 or p['x']<200 or p['climb'] is not None:return None
        x,z=p['x'],p['z']
        near=lambda s,r:math.hypot(x-s[0],z-s[1])<r
        for i,s in enumerate(PESCA):
            if near(s,2.2):return i
        for i,s in enumerate(TENTS):
            if near(s,2.0):return 10+i
        if near(CAMP_FIRE,2.6):return 20
        if near(BASE,1.8):return 30
        if near(MORRO,5.5):return 40
        if near(TRILHA[0],3.0):return 50
        return None

    def menu(self,name,k):
        p,u=self.w.online[name],self.w.data['accounts'][name]
        stock=u.get('colheita',{})
        fish=sum(n for f,n in stock.items() if f in FISH)
        rows=[]
        if k<10:
            title,hint='Beira do rio','Pescar'
            rows.append(['pescar','Pescar',f'tem {fish}' if fish else ''])
        elif k<20:
            i=k-10
            title,hint='Acampamento','Barraca'
            if not self.tents[i]:rows.append(['armar','Montar a barraca','' if u.get('barraca') else 'Compre na feira'])
            elif self.tents[i]==name:rows+=[['dormir','Dormir na barraca',''],['desarmar','Desmontar','']]
            else:return None
        elif k==20:
            title,hint='Fogueira','Fogueira'
            if self.fire<=0:rows.append(['fogueira','Acender a fogueira',''])
            else:rows+=[['assar','Assar um peixe',f'tem {fish}' if fish else 'Pesque no rio'],['aquecer','Sentar perto do fogo','']]
        elif k==30:
            title,hint='Paredão','Escalar'
            paid=u.get('topo')==self.day()
            rows.append(['escalar','Escalar (ande para subir)','' if paid else f'+{PRIZE} EC no topo'])
        elif k==40:
            title,hint='Mirante do Vale','Mirante'
            rows.append(['vista','Olhar a vista',''])
        else:
            title,hint='Trilha do mirante','Trilha'
            if p['gig']:
                if p['gig']['kind']!='guia':return None
                rows.append(['largar_guia','Largar o trabalho de guia',''])
            else:rows.append(['guia','Trabalhar de guia',f"Nível {self.w.life.level(u,'guia')}"])
        return dict(id=f'm{k}',title=title,hint=hint,rows=rows)

    def act(self,name,what,k):
        p,u=self.w.online[name],self.w.data['accounts'][name]
        m=self.menu(name,k)
        if not m or what not in [r[0] for r in m['rows']]:return ''
        add=self.w.life.add
        work=lambda label,seconds,done,gesture:self.w.scenes.work(name,'monte',label,seconds,done,gesture=gesture)
        if what=='pescar':
            def done(n):
                v=self.w.data['accounts'][n]
                if self.random.random()<.2:return 'O peixe escapou.'
                fish=self.random.choices(list(FISH),[f[2] for f in FISH.values()])[0]
                stock=v.setdefault('colheita',{})
                stock[fish]=stock.get(fish,0)+1
                add(v,{4:10})
                self.w.save()
                return f'Você pescou um {FISH[fish][0].lower()}! Venda na feira ou asse na fogueira.'
            return work('Pescando',self.random.uniform(5,10),done,'holdR')
        if what=='armar':
            if not u.get('barraca'):return 'Compre uma barraca na feira do Vale.'
            if name in self.tents:return 'Sua barraca já está montada em outro lugar.'
            def done(n):
                if self.tents[k-10] or n in self.tents:return 'O lugar foi ocupado.'
                self.tents[k-10]=n
                return 'Barraca montada.'
            return work('Montando a barraca',5,done,'build')
        if what=='desarmar':
            self.tents[k-10]=''
            return 'Barraca guardada.'
        if what=='dormir':
            def done(n):
                v=self.w.data['accounts'][n]
                add(v,{2:70,4:5})
                self.w.save()
                return 'Você dormiu ouvindo o rio.'
            return work('Dormindo',9,done,'deitado')
        if what=='fogueira':
            def done(n):
                self.fire=FIRE_FOR
                return 'Fogueira acesa.'
            return work('Acendendo a fogueira',4,done,'build')
        if what=='assar':
            stock=u.get('colheita',{})
            have=[f for f in FISH if stock.get(f)]
            if not have:return 'Você não tem peixe. Pesque no rio.'
            def done(n):
                v=self.w.data['accounts'][n]
                box=v.get('colheita',{})
                if not box.get(have[0]):return ''
                box[have[0]]-=1
                if not box[have[0]]:del box[have[0]]
                add(v,{0:50,4:8})
                self.w.save()
                return f'{FISH[have[0]][0]} assado na brasa. Que delícia!'
            return work('Assando o peixe',6,done,'mexer')
        if what=='aquecer':
            add(u,{4:5,5:6})
            p.update(gesture='chao',duration=20)
            return 'O fogo estala. Bom para conversar.'
        if what=='escalar':
            if p['energy']<40:return 'Recupere o fôlego antes de escalar.'
            if p['carry'] or p['gig']:return 'Termine o que está fazendo antes.'
            p.update(climb=0.0,x=float(BASE[0]),z=float(BASE[1]),gesture='',duration=0,a=0.0)
            return 'Ande para subir. Pare nas saliências para descansar.'
        if what=='vista':
            if u.get('vista')!=self.day():
                u['vista']=self.day()
                add(u,{4:20})
                p.update(gesture='wave',duration=1.5)
                return 'Dá para ver o rio, os sítios e o túnel.'+self.w.life.wish(name,'rua')
            p.update(gesture='wave',duration=1.5)
            return 'Que vista!'
        if what=='largar_guia':
            p['gig']=None
            return 'Trabalho encerrado sem pagamento.'
        if what=='guia':
            if p['work']>=0 or p['duty'] or p['cop']:return 'Termine o outro trabalho antes.'
            if p['carry']:return 'Suas mãos estão ocupadas.'
            if u['heat']>=1:return 'Ninguém contrata alguém procurado pela polícia.'
            p['gig']=dict(kind='guia',points=[tuple(s) for s in TRILHA[1:]],i=0,left=200.0,pay=0,hits=0,aboard=False)
            return 'Leve o grupo pela trilha: siga a marca até o mirante.'
        return ''

    # ------------------------------------------------------------ time
    def advance(self,dt):
        self.fire=max(0.0,self.fire-dt)
        self.tents=[t if t in self.w.online else '' for t in self.tents]
        for name,p in list(self.w.online.items()):
            h=p['climb']
            if h is None:continue
            if p['down']>0 or p['car']>=0 or math.hypot(p['x']-BASE[0],p['z']-BASE[1])>1.5:
                p['climb']=None
                continue
            dx,dz,_=p['move']
            moving=dx*dx+dz*dz>.01 and time.monotonic()-p['last']<=.45
            ledge=any(abs(h-l)<.35 for l in LEDGES)
            if moving:
                h+=RISE*dt
                p['energy']=max(0.0,p['energy']-DRAIN*dt)
            elif ledge:p['energy']=min(100.0,p['energy']+REST*dt)
            else:p['energy']=max(0.0,p['energy']-HANG*dt)
            p['climb']=h
            if h>=WALL_HIGH:
                p['climb']=None
                u=self.w.data['accounts'][name]
                first=u.get('topo')!=self.day()
                if first:
                    u['topo']=self.day()
                    u['cash']+=PRIZE
                    self.w.life.add(u,{4:25})
                    self.w.save()
                self.w.crime.tell(name,'Você chegou ao topo e desceu de corda.'+(f' +{PRIZE} EC' if first else '')+self.w.life.wish(name,'rua'))
            elif p['energy']<=0:
                p['climb']=None
                if h<1.5:self.w.crime.tell(name,'Os braços cansaram. Você soltou perto do chão.')
                elif not self.w.medic.fall(name):
                    p.update(down=3.0,msg='Você escorregou da parede!',seq=p['seq']+1)

    def snapshot(self):
        return dict(climb={n:[round(p['climb'],1),int(any(abs(p['climb']-l)<.35 for l in LEDGES))] for n,p in self.w.online.items() if p['climb'] is not None},tents=list(self.tents),fire=int(self.fire>0))
