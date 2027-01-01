"""Shops the players build: buying a plot, the plan, the works, selling and the implosion.

data['plots'] has one row for each place of PLOTS in plan.py. While a shop stands and has an owner, its business is
shop 1000+n of firms.py, so stock, team, prices and sales are the same as in the shops of the city. The plan uses
the squares of draw.py with other rooms; stock() finds where the counter and the furniture go.
The row leaves for the pages in two parts: wire() (small, changes often) and plan() (large, changes rarely).
"""
import json,math,random,time
import draw
from decor import reachable
from firms import PLOT
from plan import PLOTS,LOTS

LAND=1200
JARDIM_FROM=52                   # and from this one on, in Jardim Aurora
VILLAGE_FROM=28                  # plots from this one on are in Vila do Rio
# kind of goods (GOODS in life.py): name, price of the works
TYPES={'cafe':('Café',900),'pizza':('Pizzaria',1300),'sorvete':('Sorveteria',1000),'market':('Mercadinho',1200),'barbearia':('Barbearia',1000),
       'books':('Livraria',900),'gym':('Academia',1500),'gallery':('Galeria de arte',1100),'garden':('Floricultura',900),'garage':('Oficina',1700)}
STYLES=['Clássica','Moderna','Tijolinho']
STAGES,EFFORT=5,4               # a stage takes four rounds of work
ROUND,WAGE=4.0,12               # seconds and pay of a round
CREW,PACE=250,5.0               # a hired crew, and seconds for each of its rounds
BLOW,COUNT,RUBBLE=400,20.0,60.0 # price of the implosion, warning and cleaning
NEAR=8.5                        # nobody stays this close when it falls
AWAY=21*86400
# What stands in each shop: model, width, depth, room, against a wall, how many at most
STAFF=.95
FURN={
 'cafe':[('vitrine',1.3,.6,'s',1,1),('fridge',.74,.72,'c',1,1),('dining',1.35,1.3,'s',0,4),('plant',.36,.36,'s',1,2)],
 'pizza':[('forno',1.3,.95,'sc',1,1),('fridge',.74,.72,'c',1,1),('dining',1.35,1.3,'s',0,4),('plant',.36,.36,'s',1,1)],
 'sorvete':[('freezer',1.7,.75,'s',1,2),('dining',1.35,1.3,'s',0,3),('plant',.36,.36,'s',1,2)],
 'market':[('gondola',1.6,.62,'s',0,4),('freezer',1.7,.75,'s',1,1),('prateleira',1.5,.42,'s',1,3)],
 'barbearia':[('barbeiro',1.0,1.5,'s',1,3),('sofa',2.15,.92,'s',1,1),('plant',.36,.36,'s',1,2)],
 'books':[('bookshelf',1.0,.34,'s',1,7),('gondola',1.6,.62,'s',0,2),('floor_lamp',.3,.3,'s',1,1)],
 'gym':[('esteira',.85,1.8,'s',1,3),('halteres',1.5,.5,'s',1,2),('banco',.6,1.4,'s',0,2)],
 'gallery':[('quadro',1.5,.12,'s',1,5),('pedestal',.6,.6,'s',0,4),('floor_lamp',.3,.3,'s',1,1)],
 'garden':[('canteiro',1.5,.62,'s',0,3),('canteiro',1.5,.62,'s',1,3),('plant',.36,.36,'s',1,3)],
 'garage':[('ferramentas',1.8,.62,'s',1,2),('pneus',.75,.75,'s',1,2),('motor',1.0,.8,'s',0,1)]}
COMMON=[('caixas',1.2,.7,'c',1,2),('prateleira',1.5,.42,'c',1,1),('toilet',.42,.72,'b',1,1),('vanity',.9,.5,'b',1,1),('desk',1.25,.7,'q',1,1),('plant',.36,.36,'q',1,1)]
OUT=[(0,1),(1,0),(0,-1),(-1,0)]     # where a piece faces, by quarter turns

class Stock(draw.Mover):
    """Counter first, then the furniture that fits. Nothing here fails except the counter."""
    def __init__(self,text,kind):
        super().__init__(text,None)
        # Windows of a shop start low, so tall pieces stay away from them as in houses.
        self.shape=draw.build(text,True)
        self.clear=self.clear[:-1]          # no visitor waits here
        self.kind,self.out,self.people=kind,[],[]

    def open(self):return reachable(self.shape,[(o[0],o[1],o[2],o[3]) for o in self.boxes],self.people)

    def add(self,model,x,z,turn,w,d):
        box=(round(x,2),round(z,2),w/2,d/2)
        self.boxes.append(box)
        if not self.open():
            self.boxes.pop()
            return False
        self.out.append([model,box[0],box[1],turn,round(w,2),round(d,2)])
        return True

    def counter(self):
        deep=STAFF+.62
        spots=self.backs(2.0,deep)
        # Facing the street, in the middle and far from the door is best.
        spots.sort(key=lambda q:((0 if q[2]==0 else 4 if q[2]!=2 else 9)+abs(q[0])*.6+q[1]*.35))
        for x,z,turn,w,d in spots:
            if self.steps%40==39:yield
            if not self.fits(x,z,w,d,'s',0,True):continue
            ux,uz=OUT[turn]
            at=lambda k:(round(x+ux*k,2),round(z+uz*k,2))
            staff,desk,front=at(-deep/2+.47),at(deep/2-.31),at(deep/2+.6)
            if not self.fits(*front,.7,.7,'s'):continue
            self.people=[staff,front]
            a,b=(2.0,.62) if ux==0 else (.62,2.0)
            if self.add('balcao',*desk,turn,a,b):
                self.clear+=[(*staff,.9 if ux==0 else .4,.4 if ux==0 else .9),(*front,.5,.5)]
                self.places=dict(staff=staff,front=front,turn=turn)
                return
            self.people=[]
        raise draw.Full('Não coube o balcão. Deixe o salão maior.')

    def shelf(self):
        """Where the goods are fetched: the first piece of the store room."""
        for x,z,turn,w,d in self.backs(1.2,.7):
            if self.steps%40==39:yield
            if not self.fits(x,z,w,d,'c'):continue
            ux,uz=OUT[turn]
            spot=(round(x+ux*.85,2),round(z+uz*.85,2))
            if not self.inside(*spot,'c') or any(abs(spot[0]-q[0])<q[2]+.2 and abs(spot[1]-q[1])<q[3]+.2 for q in self.shape['walls']):continue
            self.people.append(spot)
            if self.add('caixas',x,z,turn,w,d):
                self.places['goods']=spot
                self.clear.append((*spot,.35,.35))
                return
            self.people.pop()
        raise draw.Full('Não couberam as caixas. Deixe o estoque maior.')

    def run(self):
        yield from self.counter()
        yield from self.shelf()
        for model,w,d,rooms,wall,most in FURN[self.kind]+COMMON:
            n=0
            for room in rooms:
                if room not in self.cells or n>=most:continue
                if wall:spots=self.backs(w,d,.3)
                else:
                    spots=[(draw.X0+i*.3,draw.Z0+j*.3,0,w,d) for j in range(1,29) for i in range(1,28)]
                    spots.sort(key=lambda q:-q[1]*.2-abs(q[0]))
                for x,z,turn,a,b in spots:
                    if n>=most:break
                    if self.steps%40==39:yield
                    if self.fits(x,z,a,b,room,.02 if wall else .42,wall and model not in ('plant','caixas','sofa','desk')) and self.add(model,x,z,turn,a,b):n+=1
        return dict(items=self.out,**self.places)

_ready={}
def arrange(text,kind):
    """The furniture of a plan, at once. The city's first shops and the tests use it."""
    key=text,kind
    if key not in _ready:
        job=Stock(text,kind).run()
        while True:
            try:next(job)
            except StopIteration as e:
                _ready[key]=e.value
                break
    return _ready[key]

# Shops that already stand when the city begins, for sale: plot, kind, template, looks.
FIRST=[(1,'pizza',0,2),(6,'sorvete',1,1),(9,'barbearia',2,0),(13,'cafe',0,1),(18,'books',1,2),(23,'market',2,0)]
# The market, the café and the fuel station of the village, for sale too.
VILLAGE_FIRST=[(31,'market',0,2),(32,'cafe',1,0),(39,'garage',2,1)]

class Plots:
    def __init__(self,world):
        self.w=world
        self.random=random.Random()
        rows=world.data.setdefault('plots',[])
        if not rows:
            rows+=[self.blank() for _ in PLOTS]
            for i,kind,k,style in FIRST:
                text=draw.SHOP_TEMPLATES[k][1]
                rows[i].update(kind=kind,style=style,step=STAGES,draw=text,set=arrange(text,kind))
        while len(rows)<len(PLOTS):rows.append(self.blank())
        # A save from before the village gets its three shops on the plots that are still free.
        if not world.data.get('village'):
            for i,kind,k,style in VILLAGE_FIRST:
                if rows[i]['owner'] or rows[i]['step']:continue
                text=draw.SHOP_TEMPLATES[k][1]
                rows[i].update(kind=kind,style=style,step=STAGES,draw=text,set=arrange(text,kind))
            world.data['village']=True
        self.all=rows
        self.wall=0.0
        self.solids={}
        self.raise_walls()

    def blank(self):return dict(owner='',kind='cafe',style=0,step=0,work=0,draw='',set=None,crew=0.0,busy=False,boom=0.0,dust=0.0,seen=time.time())
    def enter(self,p):p.update(shopdraw=-1)
    def at(self,j):return self.all[j-PLOT]
    def user(self,name):return self.w.data['accounts'][name]
    def tell(self,name,text):self.w.crime.tell(name,text)
    def title(self,i):
        kind=self.all[i]['kind']
        if i>=JARDIM_FROM:return TYPES[kind][0]+' do Jardim'
        if i>=VILLAGE_FROM:return ('Posto' if kind=='garage' else TYPES[kind][0])+' da Vila'
        return TYPES[kind][0]+' da quadra %d'%(i//4+10)
    def sign(self,i):return 'Posto' if JARDIM_FROM>i>=VILLAGE_FROM and self.all[i]['kind']=='garage' else TYPES[self.all[i]['kind']][0]
    def value(self,i):return LAND+TYPES[self.all[i]['kind']][1]+600
    def open_(self,i):return self.all[i]['step']>=STAGES

    # ----------------------------------------------------------------- places
    def raise_walls(self):
        """Boxes that people cannot cross, and the plots that cars cannot enter."""
        import mobility
        mobility.BUILT[:]=[PLOTS[i] for i,l in enumerate(self.all) if l['step']]
        self.solids={}
        for i,l in enumerate(self.all):
            if l['step']<2:continue
            boxes=[(w[0],w[1],w[2]+.18,w[3]+.18) for w in draw.build(l['draw'],True)['walls'] if l['step']>=w[4]]
            if l['step']>=STAGES:boxes+=[(m[1],m[2],m[4]/2+.16,m[5]/2+.16) for m in l['set']['items'] if m[0]!='quadro']
            self.solids[i]=boxes

    def solid(self,x,z):
        for i,boxes in self.solids.items():
            dx,dz=x-PLOTS[i][0],z-PLOTS[i][1]
            if abs(dx)<5 and -7<dz<3:return any(abs(dx-a)<w and abs(dz-b)<d for a,b,w,d in boxes)
        return False

    def inside(self,p):
        """The shop where a player stands, or -1."""
        if p['level']:return -1
        for i,l in enumerate(self.all):
            if l['step']>=STAGES and abs(p['x']-PLOTS[i][0])<draw.X1 and draw.Z0<p['z']-PLOTS[i][1]<draw.Z1:return i
        return -1

    def place(self,p):
        """('loja',shop) by a counter, ('obra',plot) by the sign of a plot, or None."""
        i=self.inside(p)
        if i>=0:
            s=self.all[i]['set']
            dx,dz=p['x']-PLOTS[i][0],p['z']-PLOTS[i][1]
            near=any(math.hypot(dx-x,dz-z)<r for (x,z),r in ((s['front'],1.5),(s['staff'],1.1)))
            return ('loja',PLOT+i) if near and not self.all[i]['boom'] else None
        for i,(x,z) in enumerate(PLOTS):
            if abs(p['x']-x)<3.2 and 1.6<p['z']-z<6.4 and self.all[i]['step']<STAGES and not p['level']:return 'obra',i
        return None

    def stations(self,j):
        """Where the attendant works (service.py): the store room and the pieces of the hall."""
        s=self.at(j)['set']
        return [tuple(s['goods']),tuple(s['staff'])]
    def desk(self,j):return tuple(self.at(j)['set']['staff'])

    # ------------------------------------------------------------------- menu
    def menu(self,name,what,i):
        p=self.w.online[name]
        w=self.w
        if what=='loja':
            from life import GOODS,WORK,TITLES
            sub=w.firms.menu(name,i)
            if sub:return sub
            kind=w.firms.kind(i)
            rows=w.service.rows(name,i)
            firm=w.firms.rows(name,i)
            if firm and firm[0][0]=='gerir':rows+=firm
            busy=w.service.worker(i)
            if p['work']<0:rows.append(['turno',WORK[kind],f'{busy} está aqui' if busy else TITLES[w.life.level(self.user(name),kind)-1]+' • trabalho'])
            rows+=[[k,g[0],f'{w.life.price(k,g[1],i)} EC'] for k,g in GOODS[kind].items()]
            if firm and firm[0][0]!='gerir':rows+=firm
            return dict(id=f's{i}',title=w.firms.name(i),hint='Serviços',rows=rows[:9])
        l=self.all[i]
        if l['dust']>0:return None
        if not l['owner']:
            return dict(id=f't{i}',title='Terreno comercial',hint='Terreno à venda',rows=[['terreno_loja','Comprar e abrir uma loja aqui',f'{LAND} EC']])
        mine=l['owner']==name
        if not l['step']:
            if not mine:return None
            rows=[['tipo_loja','Tipo: '+TYPES[l['kind']][0],'Trocar'],['estilo_loja','Fachada: '+STYLES[l['style']],'Trocar'],
                  ['desenhar_loja','Desenhar a planta','Pronta' if l['draw'] else 'Falta fazer']]
            if l['draw']:rows.append(['obra_loja','Começar a obra',f"{TYPES[l['kind']][1]} EC"])
            return dict(id=f't{i}',title='Sua loja nova',hint='Planejar a loja',rows=rows+[['devolver_loja','Devolver o terreno',f'+{LAND*6//10} EC']])
        done=l['step']*EFFORT+l['work']
        rows=[['martelo','Trabalhar nesta obra',f'+{WAGE} EC']]
        if mine:rows.append(['equipe_loja','Contratar uma equipe','Trabalhando' if l['busy'] else f'{CREW} EC'])
        return dict(id=f't{i}',title=f"Obra • {done*100//(STAGES*EFFORT)}% pronta",hint='Obra',rows=rows)

    def act(self,name,what,kind,i):
        """A row of the menu above. None: not ours."""
        p,u=self.w.online[name],self.user(name)
        w=self.w
        if kind=='loja':
            from life import GOODS
            for part in (w.service,w.firms):
                text=part.act(name,what,i)
                if text is not None:return text
            if what=='turno' or what in GOODS[w.firms.kind(i)]:return w.life.shop(name,p,u,i,what)
            return ''
        l=self.all[i]
        if l['dust']>0:return 'A limpeza do terreno está terminando.'
        if what=='terreno_loja':
            if l['owner']:return 'Alguém comprou este terreno agora há pouco.'
            from firms import OWNED
            if len(w.firms.mine(name))+sum(q['owner']==name and q['step']<STAGES for q in self.all)>=OWNED:return f'Cada pessoa pode ter até {OWNED} lojas.'
            if not w.life.pay(u,LAND):return 'Saldo insuficiente.'
            self.all[i]=self.blank()|dict(owner=name)
            w.town.report(f'{name} vai abrir uma loja')
            return 'O terreno é seu! Escolha o tipo de loja e desenhe a planta.'
        if what=='martelo' and 0<l['step']<STAGES:
            def done(n):
                if not 0<self.all[i]['step']<STAGES:return 'A obra já acabou.'
                self.user(n)['cash']+=WAGE
                self.build(i)
                return f'+{WAGE} EC'
            return w.scenes.work(name,'obra','Trabalhando na obra',ROUND,done,gesture='build')
        if l['owner']!=name:return ''
        if l['step']:
            if what=='equipe_loja' and l['step']<STAGES:
                if l['busy']:return 'A equipe já está trabalhando.'
                if not w.life.pay(u,CREW):return 'Saldo insuficiente.'
                l.update(busy=True,crew=PACE)
                return 'Equipe contratada. Ela vai até o fim da obra.'
            return ''
        if what=='tipo_loja':
            keys=list(TYPES)
            l.update(kind=keys[(keys.index(l['kind'])+1)%len(keys)],draw='',set=None)
            return ''
        if what=='estilo_loja':
            l['style']=(l['style']+1)%len(STYLES)
            return ''
        if what=='devolver_loja':
            self.all[i]=self.blank()
            u['cash']+=LAND*6//10
            return f'Terreno devolvido • +{LAND*6//10} EC'
        if what=='obra_loja' and l['draw']:
            x,z=PLOTS[i]
            from mobility import Box
            if any(c.box.overlaps(Box(x,z-2.1,0,4.46,4.56)) for c in w.mobility.fleet):return 'Tire o veículo do terreno antes.'
            if not w.life.pay(u,TYPES[l['kind']][1]):return 'Saldo insuficiente.'
            l.update(step=1,work=0)
            self.changed(i)
            return 'Obra começada! Trabalhe nela, chame amigos ou contrate uma equipe.'
        return ''

    # ------------------------------------------------------------------ works
    def draft(self,name,text,save):
        """The plan editor (plan_ui.gd), as decor.draft for houses."""
        p=self.w.online[name]
        if text is None:
            p['draft']=None
            return
        i=self.site(name)
        why='Volte para perto do seu terreno.' if i<0 else draw.wrong(text,True)
        p['draft']=dict(note=why or ('Arrumando os móveis...' if save else 'ok'),text=text,job=None)
        if save and not why:
            l=self.all[i]
            def job():
                got=yield from Stock(text,l['kind']).run()
                return i,got
            p['draft']['job']=job()

    def site(self,name):
        at=self.place(self.w.online[name])
        return at[1] if at and at[0]=='obra' and self.all[at[1]]['owner']==name and not self.all[at[1]]['step'] else -1

    def settle(self,name,text,found):
        i,got=found
        if self.site(name)!=i:return 'Volte para perto do seu terreno.'
        self.all[i].update(draw=text,set=got)
        self.w.save()
        self.tell(name,'Planta pronta! Agora comece a obra.')
        return 'pronta'

    def build(self,i):
        l=self.all[i]
        l['work']+=1
        x,z=PLOTS[i]
        self.w.mobility.emit('thud',x,z,.3,2)
        if l['work']<EFFORT:return
        l.update(work=0,step=l['step']+1)
        self.changed(i)
        if l['step']<STAGES:return
        l.update(busy=False,crew=0.0)
        from firms import LOT,SALE
        j=PLOT+i
        self.w.firms.all[str(j)]=self.w.firms.fresh(l['owner'],self.free_name(i))
        self.tell(l['owner'],'A loja está pronta! Mude o nome e contrate gente pelo celular, em Empresa.')
        self.w.town.report(f"{l['owner']} inaugurou uma loja: {TYPES[l['kind']][0]}")

    def free_name(self,i):
        base=TYPES[self.all[i]['kind']][0]
        used={f['name'] for f in self.w.firms.all.values()}
        return next(t for t in [base]+[f'{base} {n}' for n in range(2,99)] if t not in used)

    def changed(self,i):
        self.raise_walls()
        x,z=PLOTS[i]
        for n,p in self.w.online.items():
            if not p['level'] and abs(p['x']-x)<5.2 and -7<p['z']-z<3 and self.solid(p['x'],p['z']):self.w.admin.place(n,x,z+6)
        self.w.save()

    # -------------------------------------------------------------- implosion
    def warning(self,name,i):
        l=self.all[i]
        return 'Demolir a loja?','O prédio cai em uma implosão e o negócio acaba. A equipe é dispensada e você recebe o que está no caixa. O terreno continua seu para uma planta nova.',[['implodir','Implodir agora',f'{BLOW} EC']]

    def blow(self,name,i):
        l=self.all[i]
        if l['boom']:return 'A contagem já começou.'
        if not self.w.life.pay(self.user(name),BLOW):return 'Saldo insuficiente.'
        l['boom']=COUNT
        x,z=PLOTS[i]
        self.w.online[name]['phone']=None
        self.w.mobility.emit('alarm',x,z,1)
        for n,p in self.w.online.items():
            if math.hypot(p['x']-x,p['z']-z)<70:self.tell(n,f"Implosão em {round(COUNT)} segundos! Afaste-se de {self.w.firms.name(PLOT+i)}.")
        self.w.town.report('Implosão: '+self.w.firms.name(PLOT+i))
        return ''

    def fall(self,i):
        l=self.all[i]
        x,z=PLOTS[i]
        self.clear(i)
        j=str(PLOT+i)
        f=self.w.firms.all.pop(j,None)
        if f:
            self.user(f['owner'])['cash']+=max(0,round(f['till']))
            for n in f['team']:self.tell(n,f"{f['name']} foi demolida. O emprego acabou.")
        self.all[i]=self.blank()|dict(owner=l['owner'],kind=l['kind'],style=l['style'],draw=l['draw'],set=l['set'],dust=RUBBLE)
        self.raise_walls()
        self.w.mobility.emit('implosao',x,z-2,1)
        self.w.save()

    def clear(self,i):
        """Nobody gets hurt: whoever is still there is taken to the pavement."""
        x,z=PLOTS[i]
        for n,p in self.w.online.items():
            if not p['level'] and math.hypot(p['x']-x,p['z']-z+2)<NEAR and p['car']<0:
                p.update(task=None,shift=None,phone=None)
                self.w.admin.place(n,x+self.random.uniform(-3,3),z+8.6)
                self.tell(n,'A equipe de segurança tirou você da área da implosão.')

    # ------------------------------------------------------------------- time
    def advance(self,dt):
        self.wall+=dt
        look=self.wall>=60
        if look:self.wall=0.0
        for i,l in enumerate(self.all):
            if l['dust']>0:l['dust']=max(0,l['dust']-dt)
            if l['boom']>0:
                before=l['boom']
                l['boom']=max(0,l['boom']-dt)
                if int(before)!=int(l['boom']):
                    self.w.mobility.emit('toc',*PLOTS[i],1)
                    if l['boom']<6:self.clear(i)
                if not l['boom']:
                    self.fall(i)
                    continue
            if l['busy'] and 0<l['step']<STAGES:
                l['crew']-=dt
                if l['crew']<=0:
                    l['crew']=PACE
                    self.build(i)
            if look and l['owner'] and l['step']<STAGES:
                if l['owner'] in self.w.online:l['seen']=time.time()
                elif time.time()-l['seen']>AWAY or l['owner'] not in self.w.data['accounts']:
                    self.all[i]=self.blank()
                    self.raise_walls()

    def leave(self,name):
        """Everything of an account that is taken away."""
        for i,l in enumerate(self.all):
            if l['owner']==name and l['step']<STAGES:self.all[i]=self.blank()
        self.raise_walls()

    # ------------------------------------------------------------------- wire
    def wire(self,i):
        """owner, name on the front, kind, step, style, crew at work, seconds to the implosion, rubble, has a plan"""
        l=self.all[i]
        f=self.w.firms.of(PLOT+i)
        return [l['owner'],f['name'] if f else self.sign(i) if l['step']>=STAGES else '',l['kind'],l['step'],l['style'],int(l['busy']),math.ceil(l['boom']),int(l['dust']>0),int(bool(l['draw']))]

    def plan(self,i):
        l=self.all[i]
        key=l['draw'],l['kind']
        if key not in _texts:
            p=draw.build(l['draw'],True)
            _texts[key]=json.dumps(dict(text=l['draw'],name=l['kind'],lines=p['lines'],doors=p['doors'],zones=p['zones'],tiles=p['tiles'],set=l['set']),separators=(',',':'),ensure_ascii=False)
        return _texts[key]
_texts={}
