"""The custom shop of the garages (paint, wheels, neon and plate of one's own car) and the tattoo studio of the
pier. game/fun.gd draws both; what somebody bought stays in the account and goes along to the other city."""
import math
from extras import Extra
from plan import STORES,KINDS
PAINTS=[('Original',0,''),('Preto fosco',180,'101113'),('Branco pérola',180,'e8e6df'),('Vermelho corrida',220,'b3140f'),('Azul elétrico',220,'1244c4'),
        ('Verde limão',220,'6fb51c'),('Laranja',220,'d9600f'),('Roxo',220,'56208f'),('Rosa',220,'d2487f'),('Turquesa',220,'0f9a97')]
GOLD=len(PAINTS)                    # only from the auction
RIMS=[('Originais',0),('Pretas',140),('Douradas',260),('Vermelhas',200)]
NEONS=[('Sem neon',0),('Azul',240),('Verde',240),('Rosa',240),('Roxo',240),('Branco',240)]
PLATE=90
STUDIO=(82.6,75.0)                  # the booth on the pier; the customer stands to the north of it
INKS=[('Âncora',60),('Coração',50),('Raio',50),('Rosa dos ventos',90),('Onda',70),('Tribal',110)]
LASER=80
# What goes inside the car: id, name, price, note. The V8 is not sold: somebody finds it in the scrap yard (eco.py).
PARTS=[('turbo','Turbo',700,'Mais velocidade'),('nitro','Nitro',450,'Aperte E correndo'),('chuva','Pneu de chuva',260,'Freia no molhado'),('blindagem','Blindagem',600,'Amassa menos'),
       ('catalisador','Catalisador',320,'Pouca fumaça'),('eletrico','Kit elétrico',1500,'Sem gasolina nem fumaça'),('v8','Motor V8 raro',0,'Do ferro-velho')]
BOOST,REST=3.0,25.0                 # seconds of nitro and until the next one

class Tune(Extra):
    key='tuned'
    def setup(self,u):
        u.setdefault('tuning',[0,0,0,0])        # paint, wheels, neon, plate
        u.setdefault('ouro',False)
        u.setdefault('tattoo',[-1,-1])          # left and right arm
        u.setdefault('pecas',[])                # parts in the car
        u.setdefault('tem',[])                  # parts that this player owns
    def enter(self,p):p.update(bench='',arm=0,nitro=0.0)
    def __init__(self,world):
        super().__init__(world)
        world.tune=self
        self.tick=0.0

    def mine(self,name):
        """The own car, when this player drives it."""
        i=self.w.online[name]['car']
        return self.w.mobility.fleet[i] if i>=0 and self.user(name)['carro']==i and self.w.mobility.fleet[i].seat==name else None
    def fit(self,c,bits,fast=False):
        t,v,e='turbo' in bits,'v8' in bits,'eletrico' in bits
        c.parts=((1.12 if t else 1)*(1.14 if v else 1)*(.96 if 'blindagem' in bits else 1)*(1.35 if fast else 1),(1.2 if t else 1)*(1.25 if v else 1)*(1.15 if e else 1)*(2.2 if fast else 1),
                 .45 if 'chuva' in bits else 1.0,.55 if 'blindagem' in bits else 1.0)
        c.electric=e
        if e:c.fuel=max(c.fuel,50.0)
        c.exhaust=0.0 if e else (2.4 if v else 1.4)*(.3 if 'catalisador' in bits else 1)
    def prompt(self,name):
        p=self.w.online[name]
        c=self.mine(name) if p['nitro']<=0 and 'nitro' in self.user(name)['pecas'] else None
        return 'Nitro' if c and c.speed>9 and not c.fire else ''
    def use(self,name):
        if not self.prompt(name):return ''
        p,c=self.w.online[name],self.mine(name)
        p['nitro']=REST+BOOST
        self.fit(c,self.user(name)['pecas'],True)
        self.w.mobility.emit('scrape',c.box.x,c.box.z,.5)
        return ''

    def advance(self,dt):
        fleet=self.w.mobility.fleet
        for n,p in self.w.online.items():
            was=p['nitro'];p['nitro']=max(0.0,was-dt)
            if was>REST>=p['nitro']:self.tick=9
        self.tick+=dt
        if self.tick>1:
            self.tick=0.0
            for i,c in enumerate(fleet):
                u=self.w.data['accounts'].get(c.owner) if c.owner else None
                self.fit(c,u['pecas'] if u and u['carro']==i else (),bool(c.seat) and self.w.online.get(c.seat,{}).get('nitro',0)>REST)
        for p in self.w.online.values():
            if p['bench'] and not any(math.hypot(p['x']-s[0],p['z']-s[1])<9 for s,k in zip(STORES,KINDS) if k=='garage'):p['bench']=''

    # ------------------------------------------------------------ the garage
    def rows(self,name,j):
        if KINDS[j]!='garage':return []
        p,u=self.w.online[name],self.user(name)
        if u['carro']<0:return []
        t,b=u['tuning'],p['bench']
        if b=='':return [['tn_cor','Pintura do carro',PAINTS[t[0]][0] if t[0]<GOLD else 'Dourado'],['tn_roda','Rodas',RIMS[t[1]][0]],['tn_neon','Neon embaixo do carro',NEONS[t[2]][0]],
                          ['tn_placa','Placa original' if t[3] else 'Placa com o meu nome','' if t[3] else f'{PLATE} EC'],
                          ['tn_peca','Peças especiais',f"{len(u['pecas'])} no carro"]]
        if b=='peca':return [['tn_volta','Voltar para a oficina','']]+[[f'tn_peca_{i}',n+(' • tirar' if k in u['pecas'] else ' • instalar' if k in u['tem'] else ''),f'{c} EC' if k not in u['tem'] else note]
                          for i,(k,n,c,note) in enumerate(PARTS) if c or k in u['tem']]
        listed=PAINTS+([('Dourado raro',0,'')] if u['ouro'] else []) if b=='cor' else RIMS if b=='roda' else NEONS
        now=t[('cor','roda','neon').index(b)]
        return [['tn_volta','Voltar para a oficina','']]+[[f'tn_{b}_{i}',r[0],'no carro' if i==now else f'{r[1]} EC' if r[1] else 'grátis'] for i,r in enumerate(listed)]

    def shop(self,name,what,j):
        if not what.startswith('tn_') or KINDS[j]!='garage':return None
        p,u=self.w.online[name],self.user(name)
        if u['carro']<0:return ''
        w=what.split('_')[1:]
        if w[0]=='volta':p['bench']='';return ''
        if w[0]=='placa':
            if not u['tuning'][3]:
                if not self.w.life.pay(u,PLATE):return 'Saldo insuficiente.'
                u['tuning'][3]=1
                return 'Placa nova com o seu nome!'
            u['tuning'][3]=0
            return 'A placa original voltou.'
        if w[0] not in ('cor','roda','neon','peca'):return ''
        if w[0]=='peca' and len(w)==2:
            if not w[1].isdigit() or int(w[1])>=len(PARTS):return ''
            k,label,price,note=PARTS[int(w[1])]
            self.tick=9
            if k in u['pecas']:u['pecas'].remove(k);return f'{label}: retirado e guardado.'
            if k in ('turbo','catalisador') and 'eletrico' in u['pecas']:return 'O kit elétrico não usa essa peça.'
            if k not in u['tem']:
                if not price:return ''
                if not self.w.life.pay(u,price):return 'Saldo insuficiente.'
                u['tem'].append(k)
            # One engine at a time.
            if k in ('eletrico','v8'):u['pecas'][:]=[q for q in u['pecas'] if q not in ('eletrico','v8')+(('turbo','catalisador') if k=='eletrico' else ())]
            u['pecas'].append(k)
            self.w.save()
            return f'{label} no carro! {note}.'
        if len(w)==1:p.update(bench=w[0],page=[-1,0]);return ''
        k,i=('cor','roda','neon').index(w[0]),int(w[1])
        listed=(PAINTS,RIMS,NEONS)[k]
        if k==0 and i==GOLD and u['ouro']:price,label=0,'Dourado raro'
        elif 0<=i<len(listed):label,price=listed[i][:2]
        else:return ''
        if u['tuning'][k]==i:return 'O seu carro já está assim.'
        if not self.w.life.pay(u,price):return 'Saldo insuficiente.'
        u['tuning'][k]=i
        self.w.life.add(u,{4:8})
        self.w.save()
        return f'{label}: ficou ótimo! O seu carro está na rua para todos verem.'

    # ------------------------------------------------------------ the studio
    def at(self,p):return 0 if p['car']<0 and not p['level'] and math.hypot(p['x']-STUDIO[0],p['z']-STUDIO[1]+1.7)<1.7 else None
    def solid(self,x,z):return abs(x-STUDIO[0])<1.75 and abs(z-STUDIO[1])<1.05
    def menu(self,name,k):
        p,u=self.w.online[name],self.user(name)
        if p['small']:return dict(id='tattoo',title='Estúdio de tatuagem',hint='Estúdio',rows=[['nada','Só para adultos. Volte quando crescer!','']])
        arm=p['arm'];now=u['tattoo'][arm]
        rows=[['braco','Braço: '+('direito' if arm else 'esquerdo'),'Trocar']]
        rows+=[[f't_{i}',n,'no braço' if i==now else f'{c} EC'] for i,(n,c) in enumerate(INKS)]
        if now>=0:rows.append(['laser','Apagar com laser',f'{LASER} EC'])
        return dict(id='tattoo',title='Estúdio de tatuagem',hint='Estúdio',rows=rows)

    def act(self,name,what,k):
        p,u=self.w.online[name],self.user(name)
        if p['small'] or p['task']:return ''
        if what=='braco':p['arm']=1-p['arm'];return ''
        i=-1 if what=='laser' else int(what[2:]) if what[:2]=='t_' and what[2:].isdigit() else -2
        if i==-2 or i>=len(INKS) or u['tattoo'][p['arm']]==i:return ''
        price,arm=LASER if i<0 else INKS[i][1],p['arm']
        if u['cash']<price:return 'Saldo insuficiente.'
        def done(n):
            v=self.user(n)
            if not self.w.life.pay(v,price):return 'Saldo insuficiente.'
            v['tattoo'][arm]=i
            self.w.life.add(v,{4:10,5:5})
            return 'Pele limpa de novo.' if i<0 else f'Tatuagem pronta: {INKS[i][0]}! Use manga curta para mostrar.'
        return self.w.scenes.work(name,'tattoo','Apagando com laser' if i<0 else 'Tatuando: '+INKS[i][0],9,done)

    def wire(self):
        cars={};inks={}
        for n in self.w.online:
            u=self.user(n)
            i,t=u['carro'],u['tuning']
            if i>=0 and any(t) and self.w.mobility.fleet[i].owner==n:cars[str(i)]=t[:3]+[n[:8].upper() if t[3] else '']
            if u['tattoo']!=[-1,-1]:inks[n]=u['tattoo']
        return dict(cars=cars,inks=inks,boost=[p['car'] for p in self.w.online.values() if p['nitro']>REST and p['car']>=0])
