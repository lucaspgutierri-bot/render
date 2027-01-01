"""The environment (6.0): the air and the sea of the city, the jobs that take care of them and the factories.

data['eco'] keeps it. air and sea go from 0 (clean) to 100. Both move slowly towards what the city is doing now: cars
on petrol, factories and dirty streets on one side; trees, filters and rain on the other. Dirty air makes haze for
everybody (city.gd), tires who stays outside and may make them ill; a dirty sea gives old boots to who fishes.
Five jobs start at the post on the quay; p['eco'] is the one in progress. The factories of the Valley belong to the
city or to players: raw material goes in, crates come out, and somebody has to carry them to the quay.
"""
import math,random,time
from extras import Extra,goal
import vale
from plan import (STORES,KINDS,BLOCKS,QUAY,PAD,BAY,LIGHTHOUSE,FACTORIES,FACTORY,FACTORY_STREET,ECO_POST,SEEDS)
from routine import EDGES,NODES

SLOW=420.0                     # seconds for the air to get two thirds of the way
DAY=3600.0
HAZE,BAD=45,65                 # from here people notice it, and from here it does harm
TREES=len(SEEDS)
GROW=(1,3,7)                   # city days until each size
LEAF=(.10,.22,.42,.65)         # how much each size takes from the air
DOCK=(QUAY[0],60.0)            # where the crates are left, in the street of the quay
FALSE=-1
# id: name, what for, pay for each stop, stops, needs the Technical diploma
JOBS={'catar':('Reciclagem','Recolha e separe na lixeira da cor certa',12,6,False),
      'plantar':('Plantar árvores','Elas crescem e limpam o ar de verdade',24,4,False),
      'baia':('Limpar a baía','De barco ou a nado, recolha o lixo da água',30,5,False),
      'solar':('Instalar placas solares','Decore a ordem dos fios e ligue',34,3,False),
      'fiscal':('Fiscal ambiental','Meça a fumaça e decida o que fazer',38,3,True)}
BINS=[('papel','Azul • papel'),('plastico','Vermelha • plástico'),('vidro','Verde • vidro'),('metal','Amarela • metal'),('organico','Marrom • orgânico')]
TRASH=[('um jornal velho',0),('uma caixa de papelão',0),('um envelope rasgado',0),('uma garrafa PET',1),('um copinho de iogurte',1),('uma sacola',1),('um pote de geleia',2),
       ('uma garrafa de suco de vidro',2),('uma latinha',3),('uma tampa de panela',3),('uma lata de milho',3),('uma casca de banana',4),('um resto de maçã',4),('borra de café',4)]
WIRES=['azul','vermelho','amarelo','verde']
# id: name, price of the works, smoke, sewage, price of a crate, cost of its material
KIND={'recicla':('Recicladora',2200,1.5,.5,3.0,.5),
      'moveis':('Fábrica de móveis',2600,6,2,3.6,1.1),
      'cafe':('Torrefação de café',2300,4,1,3.2,1.0),
      'plastico':('Fábrica de plástico',2500,13,10,4.6,1.2),
      'solar':('Usina solar',3400,0,0,0,0)}
LAND,FILTER,FINE,OWNED=1500,900,150,2
RATE=7.0                       # crates a minute at rhythm 1
RHYTHM=[('Devagar',1.0,1.0),('Normal',1.6,1.8),('No talo',2.3,3.2)]      # name, crates, smoke
FULL,LOT=120,60                # crates and material that fit, and one purchase
DIG,RARE=10,.07                # a look in the scrap yard, and the chance of the rare engine
WAGE=4                         # a round on the line, and what it makes
MADE=3
SUN=6.5                        # EC a minute of the solar plant by day
CITY=[(0,'recicla',True),(1,'moveis',False),(3,'plastico',False)]        # the factories that stand from the start
AWAY=21*86400
SPILL,OIL=9,22                 # blobs of an oil spill and the pay for each

def many(n,a,b):return f'{n} {a if n==1 else b}'
def word(v):return 'ótimo' if v<20 else 'bom' if v<35 else 'regular' if v<50 else 'ruim' if v<70 else 'péssimo'

class Eco(Extra):
    key='eco'
    def __init__(self,world):
        super().__init__(world)
        world.eco=self
        self.random=random.Random()
        self.e=e=world.data.setdefault('eco',dict(air=30.0,sea=18.0,trees={},spill=[],next=DAY*1.5,sites=[]))
        while len(e['sites'])<len(FACTORIES):
            i=len(e['sites']);first=next((c for c in CITY if c[0]==i),None)
            e['sites'].append(self.blank()|(dict(kind=first[1],step=100,filter=first[2],out=30.0,mat=80.0) if first else {}))
        self.tick=self.long=0.0
        self.trucks=e.setdefault('trucks',[])      # [site, seconds, crates] on the way with the driver of the city; saved
        self.walls()

    def blank(self):return dict(owner='',kind='',step=0,mat=0.0,out=0.0,box=0,level=0,filter=False,fined=-1,seen=time.time(),name='')
    def setup(self,u):
        for k in ('arvores','reciclou','baia'):u.setdefault(k,0)
        u.setdefault('solar',False);u.setdefault('tem',[]);u.setdefault('pecas',[])
    def enter(self,p):p.update(eco=None,cough=0.0)
    def walls(self):vale.BUILT[:]=[(FACTORIES[i][0],FACTORIES[i][1],FACTORY[0],FACTORY[1]) for i,s in enumerate(self.e['sites']) if s['step']]
    def name(self,i):
        s=self.e['sites'][i]
        return (s['name'] or KIND[s['kind']][0]) if s['kind'] else 'Terreno industrial'
    def door(self,i):
        """In front of the gate, on the side of the street."""
        x,z=FACTORIES[i]
        return x+(FACTORY[0]+1.6)*(1 if x<FACTORY_STREET[0] else -1),z

    # ------------------------------------------------------------ the air and the sea
    def runs(self,s):
        """A factory of the city always works; one of a player needs the owner in the city."""
        return s['step']>=100 and s['kind'] and (not s['owner'] or s['owner'] in self.w.online)
    def smoke(self,s):
        """Smoke and sewage of a factory now."""
        if not self.runs(s) or s['out']>=FULL or s['mat']<=0 and s['owner']:return 0.0,0.0
        k=KIND[s['kind']];r=RHYTHM[s['level']][2]*(.3 if s['filter'] else 1)
        return k[2]*r,k[3]*r
    def trade(self):return 1-max(0,self.e['air']-HAZE)/160      # dirty air keeps customers at home (firms.py)
    def green(self):return self.w.election.rules('verde')
    def sources(self):
        """What makes the air worse now, largest first: [name, points]."""
        out=[(self.name(i),self.smoke(s)[0]) for i,s in enumerate(self.e['sites'])]
        cars=sum(c.exhaust for c in self.w.mobility.fleet if c.seat and c.kind not in (3,7) and abs(c.speed)>1)
        return sorted([q for q in out if q[1]>.4]+[('Carros dos jogadores',cars),('Trânsito da cidade',9.0),('Ruas sujas',self.w.town.t['dirt']*.12)],key=lambda q:-q[1])
    def leaves(self):return sum(LEAF[self.size(d)] for d in self.e['trees'].values())*(1.6 if self.green() else 1)
    def size(self,born):return sum(self.day()-born>=g for g in GROW)
    def advance(self,dt):
        self.tick+=dt
        if self.tick<.5:return
        dt,self.tick=self.tick,0.0
        e,w=self.e,self.w
        rain=w.weather.now()[0]
        want=6+sum(v for _,v in self.sources())-self.leaves()-rain*9
        e['air']+=(max(0,min(100,want))-e['air'])*min(1,dt/SLOW)
        foul=8+sum(self.smoke(s)[1] for s in e['sites'])+w.town.t['dirt']*.12+3.5*len(e['spill'])
        e['sea']+=(max(0,min(100,foul))-e['sea'])*min(1,dt/SLOW)
        self.factories(dt)
        for n,p in w.online.items():self.person(n,p,dt)
        e['next']-=dt if w.online else 0
        if e['next']<=0:self.leak()
        self.long+=dt
        if self.long>30:
            self.long=0.0
            self.daily()

    def person(self,n,p,dt):
        u=self.user(n)
        j=p['eco']
        if j:
            if p['down']>0 or u['jail']>0 or p['small']:self.stop(n,'O trabalho ambiental acabou.')
            else:
                j['left']-=dt
                if j.get('show',0)>0:j['show']-=dt
                if j['left']<=0:self.stop(n,'O tempo do trabalho acabou.')
        air=self.e['air']
        if air<BAD or p['level'] or p['car']>=0 or u['jail']>0:return
        self.w.life.add(u,{2:-.012*dt,3:-.03*dt})
        p['cough']-=dt
        if p['cough']<=0:
            p['cough']=self.random.uniform(150,240)
            if air>78 and not u['sick'] and not p['small'] and self.random.random()<.35:
                u['sick']=True
                self.tell(n,'A fumaça fez você adoecer. Procure a clínica.')
            else:self.tell(n,'O ar está pesado de fumaça. Você tossiu.')

    def leak(self):
        """An oil spill in the bay: everybody can help."""
        e=self.e
        e['next']=self.random.uniform(1.5,3)*DAY
        if e['spill']:return
        spots=self.waters(SPILL,(QUAY[0],PAD[1]+12),24)
        if len(spots)<4:return
        e['spill']=[[round(x,1),round(z,1)] for x,z in spots]
        self.w.town.report('Vazamento de óleo na baía. A cidade pede ajuda')
        for n in self.w.online:self.tell(n,f'Vazou óleo na baía! Vá de barco ou a nado e ajude a limpar: {OIL} EC por mancha.')

    def daily(self):
        """Once a city day for each: the law of the mayor and factories left behind."""
        for i,s in enumerate(self.e['sites']):
            if not s['owner']:
                # The city keeps its own going.
                if s['step']>=100:s['mat']=max(s['mat'],60.0)
                continue
            if s['owner'] in self.w.online:s['seen']=time.time()
            if s['owner'] not in self.w.data['accounts'] or time.time()-s['seen']>AWAY:
                u=self.w.data['accounts'].get(s['owner'])
                if u:u['cash']+=self.worth(i)
                s.update(owner='',name='',box=0)
                continue
            if self.green() and s['step']>=100 and not s['filter'] and KIND[s['kind']][2]>2 and s['fined']!=self.day() and s['owner'] in self.w.online:self.fine(i,'A prefeitura')

    def fine(self,i,who):
        s=self.e['sites'][i]
        s['fined']=self.day()
        self.w.election.e['chest']=min(3000,self.w.election.e['chest']+(FINE if s['owner'] else 0))
        if not s['owner']:return
        u=self.user(s['owner']);u['cash']=max(0,u['cash']-FINE)
        if s['owner'] in self.w.online:self.tell(s['owner'],f'{who} multou a sua fábrica sem filtro: -{FINE} EC.')

    # ------------------------------------------------------------ factories
    def worth(self,i):
        s=self.e['sites'][i]
        return round((LAND+KIND[s['kind']][1]*s['step']/100+(FILTER if s['filter'] else 0))*.6) if s['kind'] else round(LAND*.6)
    def factories(self,dt):
        hour=(8+self.w.data['seconds']/150)%24
        for i,s in enumerate(self.e['sites']):
            if 0<s['step']<100:
                s['step']=min(100,s['step']+dt/3)
                if s['step']>=100 and s['owner'] in self.w.online:self.tell(s['owner'],f'{self.name(i)}: a obra terminou!')
                continue
            if not self.runs(s):continue
            if s['kind']=='solar':
                if 6<hour<18.5 and s['owner']:s['box']+=SUN*dt/60*(1-.6*self.w.weather.now()[2])*(1-self.e['air']/300)
                continue
            made=min(s['mat'],FULL-s['out'],RATE*RHYTHM[s['level']][1]*dt/60)
            if made>0:
                s['mat']-=made
                s['out']+=made
            elif not s['owner'] and s['out']>=FULL:s['out']=40.0      # the ship of the city came
        for t in list(self.trucks):
            t[1]-=dt
            if t[1]>0:continue
            self.trucks.remove(t)
            s=self.e['sites'][t[0]]
            if s['owner'] and s['kind']:
                gain=round(t[2]*KIND[s['kind']][4]*.8)
                s['box']+=gain
                if s['owner'] in self.w.online:self.tell(s['owner'],f'{self.name(t[0])}: carga vendida • +{gain} EC no caixa')

    def site_menu(self,name,i):
        s,u=self.e['sites'][i],self.user(name)
        rows=[]
        mine=s['owner']==name
        if self.w.online[name]['small']:return dict(id=f'fab{i}',title=self.name(i),hint='Fábrica',rows=[['nada','Lugar de adulto. Volte quando crescer!','']])
        if not s['kind']:
            if not s['owner']:return dict(id=f'fab{i}',title='Terreno industrial',hint='Terreno à venda',rows=[['f_terra','Comprar o terreno',f'{LAND} EC']])
            if not mine:return dict(id=f'fab{i}',title='Terreno de '+s['owner'],hint='Terreno',rows=[['nada','A obra ainda não começou','']])
            return dict(id=f'fab{i}',title='O que construir?',hint='Seu terreno',rows=[['f_faz_'+k,v[0],f"{v[1]} EC • "+('limpa' if v[2]<2 else 'polui pouco' if v[2]<7 else 'polui muito')] for k,v in KIND.items()]+[['f_vender','Devolver o terreno',f'+{self.worth(i)} EC']])
        if s['step']<100:return dict(id=f'fab{i}',title=f"{KIND[s['kind']][0]} • {int(s['step'])}% pronta",hint='Obra',rows=[['f_obra','Ajudar na obra',f'+{WAGE} EC']])
        sun=s['kind']=='solar'
        if not sun:
            rows.append(['f_linha','Trabalhar na linha',f'+{WAGE} EC por rodada'])
            if s['kind']=='recicla':rows.append(['f_peca','Procurar peça no ferro-velho',f'{DIG} EC'])
            if s['out']>=10:rows.append(['f_levar','Levar caixas até o cais',f"{self.room(name)} de {int(s['out'])} • frete"])
        if mine:
            if s['box']>=1:rows.insert(0,['f_caixa','Tirar o dinheiro do caixa',f"{int(s['box'])} EC"])
            if not sun:
                rows.append(['f_mat',f'Comprar {LOT} de material',f"{round(LOT*KIND[s['kind']][5])} EC • tem {int(s['mat'])}"])
                rows.append(['f_ritmo','Ritmo: '+RHYTHM[s['level']][0],'Trocar'])
                if s['out']>=10:rows.append(['f_frete','Mandar pelo caminhão da cidade','20% de frete'])
                if not s['filter']:rows.append(['f_filtro','Instalar filtro na chaminé',f'{FILTER} EC'])
            rows.append(['f_vender','Vender para a cidade',f'+{self.worth(i)} EC'])
        elif not s['owner']:rows.append(['f_comprar','Comprar a fábrica',f"{self.price(i)} EC"])
        note='sem fumaça' if KIND[s['kind']][2]<2 else 'com filtro' if s['filter'] else 'SEM filtro'
        return dict(id=f'fab{i}',title=f'{self.name(i)} • {note}',hint='Fábrica',rows=rows[:9])
    def price(self,i):
        s=self.e['sites'][i]
        return LAND+KIND[s['kind']][1]+(FILTER if s['filter'] else 0)
    def vehicle(self,name):
        """The car or truck of this player near them, or the one that they drive."""
        p=self.w.online[name];m=self.w.mobility
        if p['car']>=0:return m.fleet[p['car']]
        near=[c for c in m.fleet if c.kind in (0,8) and not c.wreck and c.seat in ('',None) and math.hypot(c.box.x-p['x'],c.box.z-p['z'])<16]
        return min(near,key=lambda c:(c.kind!=8,math.hypot(c.box.x-p['x'],c.box.z-p['z'])),default=None)
    def room(self,name):
        c=self.vehicle(name)
        return 60 if c and c.kind==8 else 20

    def site_act(self,name,what,i):
        s,u,p=self.e['sites'][i],self.user(name),self.w.online[name]
        if p['small'] or p['task']:return ''
        w=self.w;mine=s['owner']==name
        if what=='f_terra' and not s['owner'] and not s['kind'] or what=='f_comprar' and not s['owner'] and s['step']>=100:
            if sum(q['owner']==name for q in self.e['sites'])>=OWNED:return f'Cada pessoa pode ter até {OWNED} fábricas.'
            cost=self.price(i) if s['kind'] else LAND
            if not w.life.pay(u,cost):return 'Saldo insuficiente.'
            s.update(owner=name,seen=time.time(),box=0)
            w.town.report(f'{name} '+('comprou a '+self.name(i) if s['kind'] else 'vai abrir uma fábrica no Vale'))
            return 'A fábrica é sua! Compre material e venda as caixas.' if s['kind'] else 'O terreno é seu. Escolha o que construir.'
        if what[:6]=='f_faz_' and mine and not s['kind'] and what[6:] in KIND:
            from mobility import Box
            x,z=FACTORIES[i];spot=Box(x,z,0,FACTORY[0]+.3,FACTORY[1]+.3)
            if any(c.box.overlaps(spot) for c in w.mobility.fleet) or any(abs(q['x']-x)<FACTORY[0]+.5 and abs(q['z']-z)<FACTORY[1]+.5 for q in w.online.values()):return 'Tire as pessoas e os veículos do terreno antes.'
            if not w.life.pay(u,KIND[what[6:]][1]):return 'Saldo insuficiente.'
            s.update(kind=what[6:],step=1)
            self.walls()
            return 'Obra começada! Ela anda sozinha; ajudar acelera.'
        if what=='f_obra' and 0<s['step']<100:
            def built(n):
                s['step']=min(100,s['step']+6);self.user(n)['cash']+=WAGE
                return f'+{WAGE} EC'
            return w.scenes.work(name,'obra','Trabalhando na obra',4,built,gesture='build')
        if what=='f_linha' and s['step']>=100 and s['kind']!='solar':
            if s['mat']<MADE:return 'Falta material na fábrica.'
            if s['out']>FULL-MADE:return 'O depósito está cheio. Alguém precisa levar as caixas.'
            if w.life.empty(u):return 'Você está sem forças. Coma, beba ou durma antes.'
            def made(n):
                v=self.user(n)
                if s['mat']<MADE or s['out']>FULL-MADE:return 'A linha parou.'
                s['mat']-=MADE;s['out']+=MADE
                pay=round(WAGE*(w.town.bonus(v) if not s['owner'] else 1)*(.9+.1*w.life.level(v,'fabrica')))
                if s['owner']==n:pay=0
                elif s['owner']:
                    if s['box']<pay:return 'O caixa da fábrica está vazio. O dono precisa pagar.'
                    s['box']-=pay
                v['cash']+=pay
                v['jobs']['fabrica']=v['jobs'].get('fabrica',0)+3
                w.life.add(v,{2:-1.5,3:-1.5})
                return f'{MADE} caixas prontas • +{pay} EC' if pay else f'{MADE} caixas prontas'
            return w.scenes.work(name,'linha','Montando na linha',5.5,made,gesture='build')
        if what=='f_levar' and s['out']>=10 and s['step']>=100:
            why=self.busy(name)
            if why or p['eco']:return why or 'Termine o outro trabalho antes.'
            c=self.vehicle(name)
            if not c or c.kind not in (0,8):return 'Traga um carro ou caminhão para perto do portão.'
            n=min(60 if c.kind==8 else 20,int(s['out']))
            s['out']-=n
            p['eco']=dict(kind='carga',site=i,n=n,pts=[DOCK],i=0,pay=0,left=420.0)
            p['job2']='eco'
            return f'{n} caixas a bordo. Leve até o cais!'
        if what=='f_peca' and s['kind']=='recicla' and s['step']>=100:
            if not w.life.pay(u,DIG):return 'Saldo insuficiente.'
            def dug(n):
                v=self.user(n)
                if 'v8' not in v['tem'] and self.random.random()<RARE:
                    v['tem'].append('v8')
                    w.town.report(f'{n} achou um motor V8 raro no ferro-velho')
                    return 'Você achou um MOTOR V8 RARO! Instale em uma oficina.'
                got=self.random.choice((0,4,6,9,12,16,22));v['cash']+=got
                return f'Sucata boa: +{got} EC' if got else 'Só ferrugem desta vez.'
            return w.scenes.work(name,'peca','Revirando a sucata',5,dug,gesture='build')
        if not mine:return ''
        if what=='f_caixa' and s['box']>=1:
            got=int(s['box']);s['box']-=got;u['cash']+=got
            return f'+{got} EC'
        if what=='f_mat':
            if s['mat']>FULL-LOT/2:return 'O depósito de material está cheio.'
            if not w.life.pay(u,round(LOT*KIND[s['kind']][5])):return 'Saldo insuficiente.'
            s['mat']=min(FULL,s['mat']+LOT)
            return 'Material entregue.'
        if what=='f_ritmo':
            s['level']=(s['level']+1)%len(RHYTHM)
            return 'Ritmo no talo: produz mais e suja muito mais.' if s['level']==2 else ''
        if what=='f_frete' and s['out']>=10:
            n=int(s['out']);s['out']-=n
            self.trucks.append([i,60.0,n])
            return f'O caminhão levou {n} caixas. O dinheiro chega em um minuto.'
        if what=='f_filtro' and not s['filter']:
            if not w.life.pay(u,FILTER):return 'Saldo insuficiente.'
            s['filter']=True
            return 'Filtro instalado! A fumaça caiu muito.'
        if what=='f_vender':
            if p['x'] is None:return ''
            got=self.worth(i)+int(s['box'])
            u['cash']+=got
            if s['kind'] and s['step']>=100:s.update(owner='',name='',box=0,level=0)
            else:
                s.update(self.blank())
                self.walls()
            return f'Vendida • +{got} EC'
        return ''

    # ------------------------------------------------------------ the post and the jobs
    def at(self,p):
        if p['level'] or p['car']>=0:return None
        j=p['eco']
        if j and (j.get('hold') is not None or j.get('wires') or j.get('found')):return 90
        if math.hypot(p['x']-ECO_POST[0],p['z']-ECO_POST[1]+1.5)<1.9:return 99
        if p['x']>395:
            for i in range(len(FACTORIES)):
                x,z=self.door(i)
                if abs(p['x']-x)<2.1 and abs(p['z']-z)<4:return i
        return None
    def solid(self,x,z):return abs(x-ECO_POST[0])<1.5 and abs(z-ECO_POST[1])<.75
    def menu(self,name,k):
        p=self.w.online[name];j=p['eco']
        if k<90:return self.site_menu(name,k)
        if k==90:
            if not j:return None
            if j.get('hold') is not None:return dict(id='lixeiras',title=f"Você pegou {TRASH[j['hold']][0]}",hint='Em qual lixeira?',rows=[[f'b_{i}',b[1],''] for i,b in enumerate(BINS)])
            if j.get('wires'):
                if j['show']>0:return dict(id='fios',title='Decore a ordem dos fios',hint='Fios',rows=[['nada',', '.join(WIRES[c] for c in j['wires']),'']])
                return dict(id='fios',title=f"Ligue o {j['done']+1}º fio de {len(j['wires'])}",hint='Fios',rows=[[f'w_{i}','Fio '+c,''] for i,c in enumerate(WIRES)])
            f=j['found']
            return dict(id='multa',title=f"{f['name']}: fumaça {f['smoke']}, o limite é 40",hint='O que fazer?',rows=[['m_multar','Multar',f'{FINE} EC'],['m_prazo','Dar um prazo para arrumar','']]+([['m_propina',f"Aceitar {f['bribe']} EC do dono para esquecer",'crime']] if f['bribe'] else []))
        if p['small']:return dict(id='ambiente',title='Posto Ambiental',hint='Meio ambiente',rows=[['nada','Peça a um adulto para plantar com você!','']])
        head=f"Ar {word(self.e['air'])} • mar {word(self.e['sea'])}"
        if j:return dict(id='ambiente',title=head,hint='Meio ambiente',rows=[['e_parar','Encerrar: '+(JOBS[j['kind']][0] if j['kind'] in JOBS else 'frete'),'']])
        u=self.user(name)
        return dict(id='ambiente',title=head,hint='Meio ambiente',rows=[['e_'+q,v[0],'Exige Técnico' if v[4] and not u['diploma'] else f'Nível {self.w.life.level(u,q)}'] for q,v in JOBS.items()]
            +([] if u['solar'] or self.w.estate.home(name)<0 else [['e_casa','Placa solar na minha casa','700 EC • conta 70% menor']]))

    def act(self,name,what,k):
        p,u=self.w.online[name],self.user(name)
        j=p['eco']
        if k<90:return self.site_act(name,what,k)
        if k==90:return self.answer(name,what) if j else ''
        if p['small']:return ''
        if what=='e_parar' and j:return self.stop(name) or 'Trabalho encerrado.'
        if what=='e_casa' and not u['solar'] and self.w.estate.home(name)>=0:
            if not self.w.life.pay(u,700):return 'Saldo insuficiente.'
            u['solar']=True
            return 'Placa instalada! A conta de luz da sua casa vai cair.'
        if what[2:] not in JOBS or what[:2]!='e_' or j:return ''
        return self.start(name,what[2:])

    def start(self,name,kind):
        p,u,r=self.w.online[name],self.user(name),self.random
        title,note,pay,n,school=JOBS[kind]
        why=self.busy(name)
        if why:return why
        if school and not u['diploma']:return 'Exige diploma Técnico. Estude na Faculdade, em uma livraria.'
        here=(p['x'],p['z'])
        if kind=='catar':
            b=min(BLOCKS,key=lambda c:math.dist(c,here));pts=[]
            for _ in range(80):
                a,c=r.choice(EDGES);t=r.random()
                q=self.w.gigs.spot(b[0]+NODES[a][0]*(1-t)+NODES[c][0]*t+r.uniform(-.8,.8),b[1]+NODES[a][1]*(1-t)+NODES[c][1]*t+r.uniform(-.5,.5))
                if all(math.dist(q,o)>6 for o in pts):pts.append(q)
                if len(pts)==n:break
        elif kind=='plantar':
            free=sorted((q for i,q in enumerate(SEEDS) if str(i) not in self.e['trees']),key=lambda q:math.dist(q,here))[:n]
            # Everything planted: then they are watered, or the job and its challenge would end for good.
            if not free:free=sorted(SEEDS,key=lambda q:math.dist(q,here))[1:n+1]
            pts=[(x,z+1.0) for x,z in free]
        elif kind=='baia':
            pts=self.waters(n,(QUAY[0],PAD[1]),16)
            if len(pts)<3:return 'A baía está limpa agora.'
        elif kind=='solar':
            doors=sorted(((x,z+6.4) for x,z,*_ in STORES),key=lambda q:math.dist(q,here))[2:14]
            pts=[self.w.gigs.spot(*q) for q in r.sample(doors,n)]
        else:
            pts=[(x+3.4,z+6.2,j) for j,(x,z,*_) in enumerate(STORES) if KINDS[j]=='garage']
            sites=[(*self.door(i),1000+i) for i,s in enumerate(self.e['sites']) if s['step']>=100 and s['kind']!='solar']
            pts=r.sample(pts,min(2,len(pts)))+r.sample(sites,min(1,len(sites)))
        order,at=[],here
        while pts:
            q=min(pts,key=lambda o:math.dist(o[:2],at));pts.remove(q);order.append(q);at=q[:2]
        way=sum(math.dist(a[:2],b[:2]) for a,b in zip([here]+order,order))
        p['eco']=dict(kind=kind,pts=order,i=0,pay=0,chain=0,left=80+way/(3.2 if kind in('baia','fiscal') else 2.2)+25*len(order))
        p['job2']='eco'
        return f'{title}: {note.lower()}.'

    def waters(self,n,middle,far):
        """Open places in the bay, away from the decks, the rocks and the bathers."""
        from mobility import Box,ashore
        out=[]
        for _ in range(500):
            a,d=self.random.uniform(0,math.tau),self.random.uniform(5,far+18)
            x,z=middle[0]+math.cos(a)*d,middle[1]+math.sin(a)*d
            if z<92 or math.hypot(x-LIGHTHOUSE[0],z-LIGHTHOUSE[1])<LIGHTHOUSE[2]+6 or math.hypot(x-BAY[0],z-BAY[1])>BAY[2]-10 or ashore(Box(x,z,0,2.5,2.5)):continue
            if all(math.dist((x,z),q)>6 for q in out):out.append((round(x,1),round(z,1)))
            if len(out)==n:break
        return out

    def stop(self,name,text=''):
        p=self.w.online[name];j=p['eco']
        if not j:return ''
        if j['kind']=='carga':self.e['sites'][j['site']]['out']=min(FULL,self.e['sites'][j['site']]['out']+j['n'])
        p['eco']=None
        if p['job2']=='eco':p['job2']=''
        if text:self.tell(name,text)
        return ''
    def leave(self,name):
        j=self.w.online[name]['eco']
        if j and j['kind']=='carga':self.stop(name)

    def close(self,p):
        """True when E finishes the current stop."""
        j=p['eco']
        if not j or p['level'] or p['task'] or j.get('hold') is not None or j.get('wires') or j.get('found'):return False
        d=math.dist(j['pts'][j['i']][:2],(p['x'],p['z']))
        if j['kind']=='baia':return d<(7 if p['car']>=0 and self.w.mobility.fleet[p['car']].kind==3 else 2.6)
        if j['kind']=='carga':return d<9 and p['car']>=0 and self.w.mobility.fleet[p['car']].kind in (0,8)
        return d<2.2 and p['car']<0
    def oil(self,p):
        if p['level'] or p['z']<90:return -1
        reach=7 if p['car']>=0 and self.w.mobility.fleet[p['car']].kind==3 else 2.6
        return next((i for i,(x,z) in enumerate(self.e['spill']) if math.hypot(p['x']-x,p['z']-z)<reach),-1)
    def prompt(self,name):
        p=self.w.online[name]
        if self.oil(p)>=0:return 'Recolher o óleo'
        if not self.close(p):return ''
        return {'catar':'Pegar o lixo','plantar':'Plantar a árvore','baia':'Recolher da água','solar':'Abrir a caixa de fios','fiscal':'Medir a fumaça','carga':'Entregar as caixas'}[p['eco']['kind']]

    def use(self,name):
        p,u=self.w.online[name],self.user(name)
        k=self.oil(p)
        if k>=0:
            self.e['spill'].pop(k)
            u['cash']+=OIL;u['baia']+=1
            self.e['sea']=max(0,self.e['sea']-2)
            if not self.e['spill']:
                self.w.town.report(f'A baía está limpa de novo. {name} recolheu a última mancha')
                for n in self.w.online:self.tell(n,'A última mancha de óleo saiu da baía. Obrigado a quem ajudou!')
            return f'Mancha recolhida • +{OIL} EC'
        j=p['eco']
        if not self.close(p):return ''
        if j['kind']=='catar':
            p.update(gesture='build',duration=.9)
            j['hold']=self.random.randrange(len(TRASH))
            return ''
        if j['kind']=='baia':
            u['baia']+=1;self.e['sea']=max(0,self.e['sea']-.5)
            return self.done(name,JOBS['baia'][2],'Lixo recolhido')
        if j['kind']=='plantar':
            def grown(n):
                q=self.w.online[n]['eco']
                if not q or q['kind']!='plantar':return ''
                x,z=q['pts'][q['i']][:2]
                i=min(range(TREES),key=lambda i:math.dist(SEEDS[i],(x,z-1.0)))
                new=str(i) not in self.e['trees'];self.user(n)['arvores']+=1
                if new:self.e['trees'][str(i)]=self.day()
                self.w.life.add(self.user(n),{4:6})
                return self.done(n,JOBS['plantar'][2],'Árvore plantada' if new else 'Árvore regada')
            return self.w.scenes.work(name,'cavar','Cuidando da árvore',4.5,grown)
        if j['kind']=='solar':
            j.update(wires=[self.random.randrange(len(WIRES)) for _ in range(3+min(2,self.w.life.level(u,'solar')//2))],done=0,show=4.5)
            return ''
        if j['kind']=='carga':
            s=self.e['sites'][j['site']]
            value=round(j['n']*KIND[s['kind']][4]) if s['kind'] else 0
            fee=round(20+j['n']*1.3)
            if s['owner'] and s['owner']!=name:s['box']+=max(0,value-fee)
            elif s['owner']==name:fee=value
            p['eco']=None;p['job2']=''
            u['cash']+=fee
            u['jobs']['frete']=u['jobs'].get('frete',0)+10
            self.w.save()
            return f"{j['n']} caixas entregues no cais • +{fee} EC"
        # The inspector: a garage smokes by chance, a factory by what it is.
        def read(n):
            q=self.w.online[n]['eco']
            if not q or q['kind']!='fiscal':return ''
            place=q['pts'][q['i']][2]
            if place>=1000:
                s=self.e['sites'][place-1000]
                level=round(8+self.smoke(s)[0]*4+self.random.uniform(0,8));title=self.name(place-1000)
            else:level,title=round(self.random.choice((18,26,33,52,61,70))+self.random.uniform(0,6)),self.w.firms.name(place)
            if level<=40:return self.done(n,JOBS['fiscal'][2],f'{title}: fumaça {level}, dentro do limite')
            q['found']=dict(name=title,smoke=level,place=place,bribe=self.random.choice((0,90,140)) if place<1000 or not self.e['sites'][place-1000]['owner'] else 0)
            return f'{title} passou do limite! O que você vai fazer?'
        return self.w.scenes.work(name,'medir','Medindo a fumaça',4,read)

    def answer(self,name,what):
        p,u=self.w.online[name],self.user(name)
        j=p['eco']
        if what[:2]=='b_' and j.get('hold') is not None and what[2:].isdigit():
            item,bin=TRASH[j['hold']];j['hold']=None
            if int(what[2:])!=bin:
                j['chain']=0
                return self.done(name,4,f'Era na lixeira de {BINS[bin][0]}'.replace('plastico','plástico').replace('organico','orgânico'))
            j['chain']+=1;u['reciclou']+=1
            self.w.town.dirty(name,-.5)
            return self.done(name,JOBS['catar'][2]+min(10,2*(j['chain']-1)),'Certo!'+(f" {j['chain']} seguidas!" if j['chain']>1 else ''))
        if what[:2]=='w_' and j.get('wires') and j['show']<=0 and what[2:].isdigit():
            if int(what[2:])!=j['wires'][j['done']]:
                j.update(done=0,show=3.5);j['left']-=6
                self.w.mobility.emit('thud',p['x'],p['z'],.4)
                return 'Faísca! A ordem estava errada. Olhe de novo.'
            j['done']+=1
            if j['done']<len(j['wires']):return ''
            j['wires']=None
            self.e['air']=max(0,self.e['air']-.4)
            return self.done(name,JOBS['solar'][2],'Placa ligada')
        f=j.get('found')
        if f and what in ('m_multar','m_prazo','m_propina'):
            if what=='m_propina' and not f['bribe']:return ''
            j['found']=None
            if what=='m_multar':
                if f['place']>=1000:
                    s=self.e['sites'][f['place']-1000]
                    if s['owner']!=name and s['fined']!=self.day():
                        self.fine(f['place']-1000,name+', fiscal,')
                        if not s['owner'] and self.random.random()<.35:
                            s['filter']=True
                            self.w.town.report(f'Multada, a {self.name(f["place"]-1000)} instalou um filtro')
                self.e['air']=max(0,self.e['air']-1)
                return self.done(name,JOBS['fiscal'][2]+16,'Multa aplicada')
            if what=='m_prazo':return self.done(name,JOBS['fiscal'][2],'Você deu trinta dias')
            u['cash']+=f['bribe']
            if self.random.random()<.4:
                self.stop(name)
                self.w.crime.raise_heat(name,1.2)
                return f"Era uma armadilha da polícia! Você pegou {f['bribe']} EC, mas foi visto."
            return self.done(name,0,f"Você aceitou {f['bribe']} EC e fechou os olhos")
        return ''

    def done(self,name,pay,text):
        p,u=self.w.online[name],self.user(name)
        j=p['eco'];kind=j['kind']
        got=round(pay*(.9+.1*self.w.life.level(u,kind))*self.w.town.bonus(u))
        u['cash']+=got;j['pay']+=got;j['i']+=1
        if j['i']<len(j['pts']):return f"{text} • +{got} EC • {j['i']} de {len(j['pts'])}"
        u['jobs'][kind]=u['jobs'].get(kind,0)+16
        total=j['pay'];p['eco']=None;p['job2']=''
        self.w.life.add(u,{4:4})
        self.w.save()
        return f'{text} • trabalho completo: {total} EC'

    # ------------------------------------------------------------ the phone and the page
    def apps(self,name):return [['ambiente','Meio ambiente',word(self.e['air'])]]
    def owns(self,at):return at=='ambiente'
    def screen(self,name,at):
        e=self.e;n=len(e['trees'])
        rows=[['info_ar','Ar da cidade',f"{word(e['air'])} • {round(e['air'])}"],['info_mar','Água da baía',f"{word(e['sea'])} • {round(e['sea'])}"],['info_arv','Árvores plantadas',f'{n} de {TREES}']]
        rows+=[[f'info_s{i}','Suja o ar: '+q[0],str(round(q[1]))] for i,q in enumerate(self.sources()[:3])]
        rows+=[[f'info_f{i}','Sua fábrica: '+self.name(i),f"{int(s['out'])} caixas • {int(s['box'])} EC"] for i,s in enumerate(e['sites']) if s['owner']==name and s['kind']]
        note='Há óleo na baía! Ajude a limpar.' if e['spill'] else 'Vale o programa Cidade verde: fábrica sem filtro paga multa.' if self.green() else 'Trabalhos no Posto Ambiental, no cais. Fábricas no fim da estrada do Vale.'
        return 'Meio ambiente',note,rows

    def wire(self):
        e=self.e
        return dict(air=round(e['air']),sea=round(e['sea']),trees=[[int(i),self.size(d)] for i,d in e['trees'].items()],spill=e['spill'],
            sites=[[s['kind'],int(s['step']),s['owner'],self.name(i),round(self.smoke(s)[0]*2)/2,int(s['filter']),int(s['out']//20)] for i,s in enumerate(e['sites'])])
    def snapshot(self,name):
        j=self.w.online[name]['eco']
        if not j:return None
        q=j['pts'][j['i']]
        return [j['kind'],q[0],q[1]]
    def task(self,name):
        p=self.w.online[name];j=p['eco']
        if not j:return None
        x,z=j['pts'][j['i']][:2]
        if j['kind']=='carga':return goal('Frete da fábrica',f"Leve {j['n']} caixas até o cais",x,z,left=math.ceil(j['left']))
        text={'catar':'Pegue o próximo lixo','plantar':'Vá até o lugar da muda','baia':'Chegue ao lixo que boia','solar':'Vá até a próxima placa','fiscal':'Meça a fumaça deste lugar'}[j['kind']]
        if j.get('hold') is not None:text='Escolha a lixeira certa'
        if j.get('wires'):text='Ligue os fios na ordem'
        return goal(JOBS[j['kind']][0],text,x,z,left=math.ceil(j['left']),n=j['i']+1,of=len(j['pts']),pay=j['pay'])
