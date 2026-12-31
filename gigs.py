"""Street jobs: a list of places to visit, taken at the counter of some shops.

p['gig'] holds the job in progress. Every stop is reached on foot and finished with E,
except the taxi, whose passengers get in and out when the car stops nearby.
"""
import math,random
from plan import STORES,KINDS,LIGHTS,BLOCKS as CENTRES,LOTS
from routine import EDGES,NODES,block
from crime import road

def dist(a,b):return math.hypot(a[0]-b[0],a[1]-b[1])
# id: title, shops that offer it, instruction, prop drawn at the stop
GIGS={
    'gari':('Gari','market garden','Recolha o lixo','trash'),
    'carteiro':('Carteiro','office books','Entregue a correspondência','parcel'),
    'eletricista':('Eletricista','garage','Conserte o poste','toolbox'),
    'taxi':('Taxista','lobby','Busque o passageiro','pessoa'),
    'fiscal':('Fiscal','office','Vistorie o local','cone'),
    'jardineiro':('Jardineiro','garden','Regue as plantas','toolbox'),
    'encanador':('Encanador','build','Feche o vazamento','toolbox'),
    'panfletos':('Panfleteiro','cinema gym fashion','Entregue o panfleto','pessoa'),
    'entregador':('Entregador de comida','cafe pizza','Entregue o pedido','pessoa'),
    'fotografo':('Fotógrafo','gallery','Tire a foto do lugar','cone'),
    'mutirao':('Mutirão','','Recolha o lixo','trash'),
    'carga':('Carga da loja','','Pegue as caixas','parcel'),
    'pericia':('Investigação','','Procure pistas aqui','cone'),
    'ambulante':('Vendedor de praia','','Ofereça água de coco','pessoa'),
    'salva':('Salva-vidas','','Nade até quem pediu ajuda','pessoa'),
    'travessia':('Travessia a nado','','Contorne a boia',''),
    'vila':('Entregas da vila','','Entregue na porta','parcel'),
    'estrelas':('Caça às estrelas','','Pegue a estrela','estrela'),
    'guia':('Guia da montanha','','Leve o grupo até este ponto','pessoa'),
    'passeio':('Passeio panorâmico','','Voe até este ponto',''),
    'cargaaerea':('Carga aérea','','Passe voando baixo e largue a carga',''),
    'patrulha':('Policial','police','Verifique o local','cone'),
}
AREA={'carteiro':24.0}
PAY={'gari':13,'mutirao':5,'fiscal':25,'carteiro':19,'patrulha':19,'jardineiro':14,'encanador':22,'panfletos':11,'entregador':20,'fotografo':18,'guia':12,'passeio':28,'cargaaerea':32,'vila':14}
DOES={'gari':'build','mutirao':'build','jardineiro':'mexer','encanador':'mexer','fotografo':'foto'}
# Something unexpected at one stop in four: text and what it is worth (0 to 2 times the stop); None adds a stop.
SURPRISE={
    'gari':[('Tinha uma moeda antiga no lixo!',2.2),('Um cachorro espalhou tudo: tem mais lixo adiante!',None)],
    'carteiro':[('Era aniversário da pessoa e você ganhou bolo!',1.6),('Endereço errado! A pessoa se mudou para mais adiante.',None)],
    'jardineiro':[('Uma roseira abriu na hora! O dono adorou.',1.7),('A mangueira furou e molhou você todo!',.7)],
    'encanador':[('O cano estourou! Você tomou um banho, mas resolveu.',1.8),('O vazamento continua mais adiante!',None)],
    'panfletos':[('A pessoa pediu dez para os amigos!',2),('A pessoa fez um aviãozinho com o panfleto.',.6)],
    'entregador':[('Gorjeta gorda!',2.2),('O cliente saiu correndo sem pagar!',0),('Trocaram o pedido! Leve a outra pessoa também.',None)],
    'fotografo':[('Um passarinho pousou bem na frente. Foto premiada!',2.2),('Alguém passou na frente. Saiu tremida.',.6)],
    'fiscal':[('Você achou uma irregularidade grave!',1.8),('Ofereceram um cafezinho e você recusou. Muito bem!',1.2)]}

class Gigs:
    def __init__(self,world):
        self.w=world
        self.random=random.Random()
        self.luck=.25

    def rows(self,name,shop):
        """Menu rows of a shop."""
        p=self.w.online[name]
        if p['cop']=='policia':return [['largar','Encerrar o plantão policial','']]
        if p['gig']:return [['largar','Largar o trabalho de '+GIGS[p['gig']['kind']][0].lower(),'']]
        u=self.w.data['accounts'][name]
        return [['rua_'+k,'Trabalho na rua: '+g[0],'Exige Técnico' if k=='fiscal' and not u['diploma'] else f'Nível {self.w.life.level(u,k)}'] for k,g in GIGS.items() if KINDS[shop] in g[1].split()]

    def spot(self,x,z):
        """A free place next to a point."""
        for r in (0,.9,1.4,2.0):
            for k in range(8 if r else 1):
                q=(x+math.cos(k*.785)*r,z+math.sin(k*.785)*r)
                if not self.w.blocked(*q) and not any(c.box.touches(*q,.8) for c in self.w.mobility.fleet):return q
        return x,z

    def start(self,name,kind,shop):
        p,u=self.w.online[name],self.w.data['accounts'][name]
        r=self.random
        sx,sz=STORES[shop][:2]
        if kind=='patrulha' and u['ficha']:return 'A polícia só contrata quem tem a ficha limpa.'
        if kind=='fiscal' and not u['diploma']:return 'Exige diploma Técnico. Estude na Faculdade, em uma livraria.'
        if p['work']>=0:return 'Termine o atendimento antes.'
        if p['duty'] or p['job2'] or p['cop'] and (kind!='patrulha' or p['cop']!='policia'):return 'Encerre o plantão antes.'
        if self.w.life.empty(u):return 'Você está sem forças. Coma, beba ou durma antes.'
        if u['heat']>=1:return 'Ninguém contrata alguém procurado pela polícia.'
        b=block(sx,sz)
        doors=[(x,z+6.4) for x,z,*_ in STORES]
        if kind in ('gari','mutirao'):
            cx,cz=CENTRES[b]
            points=[]
            for _ in range(60):
                m,n=r.choice(EDGES)
                t=r.random()
                q=self.spot(cx+NODES[m][0]*(1-t)+NODES[n][0]*t+r.uniform(-.9,.9),cz+NODES[m][1]*(1-t)+NODES[n][1]*t+r.uniform(-.6,.6))
                if all(dist(q,o)>7 for o in points):points.append(q)
                if len(points)==5:break
        elif kind=='eletricista':
            near=sorted(LIGHTS,key=lambda l:dist(l,(p['x'],p['z'])))[:9]
            points=[self.spot(*l) for l in r.sample(near,3)]
        elif kind=='taxi':
            pick=r.sample(range(len(STORES)),4)
            points=[road(*doors[j])[:2] for j in pick]
            # Passengers wait on the pavement, never at a crossing.
            points=[self.curb(*q) for q in points]
        else:
            near=sorted((d for j,d in enumerate(doors) if j!=shop),key=lambda d:dist(d,(sx,sz)))[:14]
            points=[self.spot(*q) for q in r.sample(near,4 if kind in ('carteiro','encanador','fotografo') else 5)]
        # Visits the closest stop first.
        if kind!='taxi':
            order,at=[],(p['x'],p['z'])
            while points:
                q=min(points,key=lambda o:dist(o,at))
                points.remove(q)
                order.append(q)
                at=q
            points=order
        way=sum(dist(a,b) for a,b in zip([(p['x'],p['z'])]+points,points))
        speed=4.2 if kind=='taxi' else 2.3
        p['gig']=dict(kind=kind,points=points,i=0,left=45+way/speed+18*len(points),pay=0,hits=0,aboard=False)
        if kind=='patrulha' and not p['cop']:return self.w.cops.start(name)
        return f'{GIGS[kind][0]}: siga a marca no mapa.'

    def curb(self,x,z):
        sx,sz,along=road(x,z)
        # Moves away from crossings and to the pavement.
        for d in (0,12,-12,18,-18):
            q=(sx+d,sz) if along else (sx,sz+d)
            ex,ez,al=road(*q)
            crossing=any(abs(ex-a)<9 for a in (-85,-25,35,95)) and any(abs(ez-b)<9 for b in (-137,-87,-37,13,63))
            if not crossing:
                for s in (5.2,-5.2):
                    c=(ex,ez+s) if al else (ex+s,ez)
                    if not self.w.blocked(*c):return c
        return self.spot(sx+5.2,sz+5.2)

    def here(self,p):
        """True when E finishes the current stop."""
        g=p['gig']
        return bool(g) and g['kind'] not in ('taxi','travessia','estrelas','passeio','cargaaerea') and p['car']<0 and not p['level'] and dist(g['points'][g['i']],(p['x'],p['z']))<1.9

    def use(self,name):
        p,u=self.w.online[name],self.w.data['accounts'][name]
        g=p['gig']
        if g['kind']=='carga':return self.w.firms.haul(name)
        if g['kind']=='pericia':return self.w.justice.clue(name)
        if g['kind'] in ('ambulante','salva'):return self.w.beach.use(name)
        if g['kind']=='eletricista':
            self.w.life.start(p,'poste',g['i'],3,self.w.life.level(u,'eletricista'))
            return 'Conserte a fiação!'
        kind=g['kind']
        p.update(gesture=DOES.get(kind,'wave'),duration=1.2)
        pay=PAY[kind]*(1.25 if kind=='gari' and self.w.town.built('reciclagem') else 1)
        odd=self.random.choice(SURPRISE[kind]) if kind in SURPRISE and self.random.random()<self.luck else None
        if not odd:return self.done(name,pay)
        text,times=odd
        if times is None:
            if len(g['points'])>6:return self.done(name,pay)
            x,z=g['points'][g['i']]
            q=max((self.spot(x+a,z+b) for a,b in ((14,0),(-14,0),(0,14),(0,-14))),key=lambda q:min(dist(q,o) for o in g['points']))
            if dist(q,(x,z))>6 and not self.w.blocked(*q):
                g['points'].insert(g['i']+1,q)
                g['left']+=20
            times=1
        return text+' '+self.done(name,pay*times)

    def done(self,name,pay):
        p,u=self.w.online[name],self.w.data['accounts'][name]
        g=p['gig']
        level=self.w.life.level(u,g['kind'])
        g['pay']+=round(pay*(.9+.1*level)*self.w.town.bonus(u)*(.8 if u['needs'][4]<15 else 1))
        clean={'gari':.5,'fiscal':.8,'mutirao':.8}.get(g['kind'],0)
        if clean:self.w.town.dirty(name,-clean)
        g['i']+=1
        if g['i']<len(g['points']):return f"{g['i']} de {len(g['points'])} • até agora {g['pay']} EC"
        bonus=min(40,int(g['left']*.35))
        total=g['pay']+bonus
        u['cash']+=total
        u['jobs'][g['kind']]=u['jobs'].get(g['kind'],0)+16
        self.w.life.add(u,{0:-6,1:-7,2:-6,3:-8 if g['kind'] in ('gari','mutirao') else -4,4:-3,5:20 if g['kind']=='mutirao' else 0})
        p['gig']=None
        text=f"{GIGS[g['kind']][0]}: trabalho concluído, +{total} EC"+(f' (rapidez {bonus})' if bonus else '')+'.'
        new=self.w.life.level(u,g['kind'])
        if new>level:text+=f' Subiu para o nível {new}!'
        text+=self.w.life.wish(name,'rua','trabalho')
        self.w.save()
        return text

    def advance(self,dt):
        for name,p in self.w.online.items():
            g=p['gig']
            if not g:continue
            g['left']-=dt
            text=''
            if g['left']<=0:
                pay=g['pay']//2
                self.w.data['accounts'][name]['cash']+=pay
                p['gig']=None
                text=f'O tempo acabou. Você recebeu {pay} EC pelo que fez.'
                if g['kind']=='estrelas':text='O tempo acabou. Tente de novo quando quiser!'
            elif g['kind']=='taxi':text=self.taxi(name,p,g)
            if text:p.update(msg=text,seq=p['seq']+1)

    def taxi(self,name,p,g):
        if p['car']<0:return ''
        car=self.w.mobility.fleet[p['car']]
        if car.kind or name in car.riders:return ''
        if g['aboard'] and car.impact>g['impact']:
            g['hits']+=car.impact-g['impact']
            g['impact']=car.impact
            return 'Cuidado! O passageiro se assustou.'
        q=g['points'][g['i']]
        if dist(q,(car.box.x,car.box.z))>6.5 or abs(car.speed)>.8:return ''
        if not g['aboard']:
            g.update(aboard=True,impact=car.impact,hits=0)
            g['from']=q
            g['i']+=1
            if g['i']>=len(g['points']):return self.finish_ride(name,g,0)
            return 'Passageiro a bordo. Leve ao destino!'
        fare=14+.3*dist(g['from'],q)
        g['aboard']=False
        return self.finish_ride(name,g,max(6,fare*(1-.22*g['hits'])))

    def finish_ride(self,name,g,fare):
        text=self.done(name,fare)
        return text if g['i']>=len(g['points']) else f'Corrida paga! Próximo passageiro no mapa. Total {g["pay"]} EC.'

    def snapshot(self,name):
        g=self.w.online[name]['gig']
        if not g:return None
        x,z=g['points'][g['i']]
        title,_,text,prop=GIGS[g['kind']]
        if g['kind']=='salva' and g['i']%2:text,prop='Leve a pessoa até a areia',''
        if g['kind']=='travessia' and g['i']==len(g['points'])-1:text='Volte nadando para a areia'
        if g['kind']=='carga' and g['i']:text='Entregue em '+self.w.firms.name(g['firm'])
        if g['kind'] in ('passeio','cargaaerea') and g['i']==len(g['points'])-1:text='Pouse na pista e pare'
        if g['kind']=='taxi':
            if g['aboard']:text,prop='Leve ao destino',''
            elif self.w.online[name]['car']<0:text='Pegue um carro • F'
        return dict(title=title,text=text,prop=prop,x=round(x,2),z=round(z,2),left=math.ceil(g['left']),n=g['i']+1,of=len(g['points']),pay=g['pay'])
