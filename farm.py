"""Farms of the Valley: six to buy, four beds each, hens and cows, the market stall and a field where anybody
earns a day's pay. Nothing is slaughtered. game/farm.gd draws it; the places are in plan.py."""
import math
from plan import FARMS,STALL,FIELD,farm_spots
from mount import FISH,TENT

PRICE,BACK=1800,1200                  # to buy a farm, and what the stall pays to take it back
# seed: name, price of the seed, seconds to grow, what the harvest sells for
CROPS={'alface':('Alface',5,180,14),'milho':('Milho',10,360,30),'tomate':('Tomate',18,540,55),'abobora':('Abóbora',30,780,95)}
GOODS={k:(v[0],v[3]) for k,v in CROPS.items()}|{'ovo':('Ovo',4),'leite':('Leite',12)}|{k:(v[0],v[1]) for k,v in FISH.items()}
HEN,COW,HENS,COWS=60,250,6,3
HEN_FEED,COW_FEED,FED=1,5,600         # a meal for each animal, and how long it lasts
LAY,MILK,HOLD=300,600,20
WATER,DIE=300,600                     # a watering lasts this long; a dry bed dies after this much more
REGROW,ROW_PAY=90,8

def empty():
    return dict(owner='',beds=[[0,'',0.0,0.0,0.0] for _ in range(4)],hens=0,cows=0,hfed=0.0,cfed=0.0,eggs=0.0,milk=0.0)

class Farm:
    def __init__(self,world):
        self.w=world
        rows=world.data.setdefault('farms',[])
        rows.extend(empty() for _ in range(len(FARMS)-len(rows)))
        self.farms=rows
        self.sold={}
        self.field=[0.0]*5            # seconds until each row of the common field can be picked again

    def own(self,name):return next((i for i,f in enumerate(self.farms) if f['owner']==name),-1)

    def at(self,p):
        """The part of a farm the player stands at: farm*10+part (0 gate, 1-4 beds, 5 hens, 6 cows), 100 stall, 101 field."""
        if p['level'] or p['car']>=0 or p['x']<200:return None
        x,z=p['x'],p['z']
        if math.hypot(x-STALL[0],z-STALL[1])<3:return 100
        if abs(x-FIELD[0])<7.5 and abs(z-FIELD[1])<5.5:return 101
        for i,(cx,cz) in enumerate(FARMS):
            if abs(x-cx)>16 or abs(z-cz)>15:continue
            for part,(sx,sz,rx,rz) in enumerate(farm_spots(i)):
                if abs(x-sx)<rx and abs(z-sz)<rz:return i*10+part
        return None

    # ------------------------------------------------------------ prices
    def price(self,item):return max(1,round(GOODS[item][1]*max(.5,1-.02*self.sold.get(item,0))))

    def stock(self,u):return u.setdefault('colheita',{})

    def worth(self,u):return sum(self.price(k)*n for k,n in self.stock(u).items())

    # ------------------------------------------------------------ the panel
    def menu(self,name,k):
        u=self.w.data['accounts'][name]
        rows,hint=[],'Sítio'
        if k==100:
            title='Feira do Vale'
            for c,(label,seed,_,_) in CROPS.items():rows.append(['semente_'+c,'Semente de '+label.lower(),f"{seed} EC • tem {u.get('sementes',{}).get(c,0)}"])
            rows.append(['vender','Vender a colheita',f'{self.worth(u)} EC' if self.stock(u) else 'Nada para vender'])
            if not u.get('barraca'):rows.append(['barraca','Comprar barraca',f'{TENT} EC'])
            i=self.own(name)
            if i>=0:
                rows.append(['galinha','Comprar galinha',f"{HEN} EC • {self.farms[i]['hens']} de {HENS}"])
                rows.append(['vaca','Comprar vaca',f"{COW} EC • {self.farms[i]['cows']} de {COWS}"])
                rows.append(['devolver','Devolver o sítio',f'+{BACK} EC'])
        elif k==101:
            title,hint='Lavoura da cooperativa','Diarista'
            ready=sum(t<=0 for t in self.field)
            rows.append(['diaria','Colher uma fileira',f'+{ROW_PAY} EC • {ready} prontas' if ready else 'Ainda crescendo'])
        else:
            i,part=divmod(k,10)
            f=self.farms[i]
            mine=f['owner']==name
            title=f"Sítio {i+1}"+('' if not f['owner'] else ' • seu' if mine else ' de '+f['owner'])
            if not f['owner']:
                if part!=0:return None
                rows.append(['comprar','Comprar o sítio',f'{PRICE} EC'])
            elif not mine or part==0:return None
            elif part<=4:
                state,crop,grown,wet,_=f['beds'][part-1]
                title+=f' • canteiro {part}'
                if state==0:rows.append(['arar','Arar a terra',''])
                elif state==1:
                    have=u.get('sementes',{})
                    rows+=[['semear_'+c,'Semear '+CROPS[c][0].lower(),f'tem {have[c]}'] for c in CROPS if have.get(c,0)>0]
                    if not rows:rows.append(['nada','Sem sementes','Compre na feira'])
                else:
                    label,_,need,_=CROPS[crop]
                    if grown>=need:rows.append(['colher','Colher '+label.lower(),''])
                    else:
                        rows.append(['nada',label,f'{int(grown*100/need)}%'])
                        rows.append(['regar','Regar',('molhada' if wet>60 else 'seca!' if wet<=0 else 'secando')])
            elif part==5:
                title+=' • galinheiro'
                if not f['hens']:rows.append(['nada','Sem galinhas','Compre na feira'])
                else:
                    rows.append(['racao_g','Dar ração',f"{HEN_FEED*f['hens']} EC" if f['hfed']<=60 else 'Já comeram'])
                    rows.append(['ovos','Recolher ovos',str(int(f['eggs']))])
            else:
                title+=' • curral'
                if not f['cows']:rows.append(['nada','Sem vacas','Compre na feira'])
                else:
                    rows.append(['racao_v','Dar ração',f"{COW_FEED*f['cows']} EC" if f['cfed']<=60 else 'Já comeram'])
                    rows.append(['leite','Tirar leite',str(int(f['milk']))])
        return dict(id=f's{k}',title=title,hint=hint,rows=rows)

    def act(self,name,what,k):
        p,u=self.w.online[name],self.w.data['accounts'][name]
        m=self.menu(name,k)
        if not m or what not in [r[0] for r in m['rows']] or what=='nada':return ''
        pay=self.w.life.pay
        stock=self.stock(u)
        work=lambda label,seconds,done,gesture='mexer':self.w.scenes.work(name,'sitio',label,seconds,done,gesture=gesture)
        if k==100:
            if what.startswith('semente_'):
                c=what[8:]
                if not pay(u,CROPS[c][1]):return 'Saldo insuficiente.'
                have=u.setdefault('sementes',{})
                have[c]=have.get(c,0)+1
                return f'Semente de {CROPS[c][0].lower()} comprada.'
            if what=='vender':
                if not stock:return 'Você não tem colheita para vender.'
                total=self.worth(u)
                for item,n in stock.items():self.sold[item]=self.sold.get(item,0)+n
                u['cash']+=total
                stock.clear()
                return f'A feira comprou tudo por {total} EC.'
            if what=='barraca':
                if not pay(u,TENT):return 'Saldo insuficiente.'
                u['barraca']=True
                return 'Barraca comprada. Monte no acampamento, perto do rio.'
            i=self.own(name)
            f=self.farms[i]
            if what=='devolver':
                self.farms[i]=self.w.data['farms'][i]=empty()
                u['cash']+=BACK
                return f'Sítio devolvido. +{BACK} EC'
            key,cost,most=('hens',HEN,HENS) if what=='galinha' else ('cows',COW,COWS)
            if f[key]>=most:return 'O sítio já está cheio.'
            if not pay(u,cost):return 'Saldo insuficiente.'
            f[key]+=1
            return 'Entregue no sítio. Dê ração para produzir.'
        if k==101:
            row=next((i for i,t in enumerate(self.field) if t<=0),None)
            if row is None:return 'As fileiras ainda estão crescendo.'
            def done(n):
                if self.field[row]>0:return 'Alguém colheu essa fileira antes.'
                self.field[row]=REGROW
                self.w.data['accounts'][n]['cash']+=ROW_PAY
                self.w.save()
                return f'Fileira colhida. +{ROW_PAY} EC'
            return work('Colhendo',6,done,'build')
        i,part=divmod(k,10)
        f=self.farms[i]
        if what=='comprar':
            if self.own(name)>=0:return 'Você já tem um sítio.'
            if not pay(u,PRICE):return f'O sítio custa {PRICE} EC.'
            f['owner']=name
            return 'O sítio é seu! Compre sementes na feira.'
        if what.startswith('racao'):
            key,cost,n=('hfed',HEN_FEED,f['hens']) if what=='racao_g' else ('cfed',COW_FEED,f['cows'])
            if f[key]>60:return 'Os animais já comeram.'
            if not pay(u,cost*n):return 'Saldo insuficiente.'
            f[key]=float(FED)
            p.update(gesture='mexer',duration=1.6)
            return 'Ração servida.'
        if what in ('ovos','leite'):
            key,item=('eggs','ovo') if what=='ovos' else ('milk','leite')
            n=int(f[key])
            if not n:return 'Ainda não há nada. Volte depois.'
            f[key]-=n
            stock[item]=stock.get(item,0)+n
            p.update(gesture='build',duration=1.2)
            return f'Você recolheu {n}. Venda na feira.'
        bed=f['beds'][part-1]
        def step(label,seconds,apply,gesture):
            def done(n):
                if f['owner']!=n:return ''
                text=apply()
                self.w.save()
                return text
            return work(label,seconds,done,gesture)
        if what=='arar':
            def plow():
                bed[:]=[1,'',0.0,0.0,0.0]
                return 'Terra pronta para semear.'
            return step('Arando',5,plow,'build')
        if what.startswith('semear_'):
            c=what[7:]
            def sow():
                have=u.get('sementes',{})
                if bed[0]!=1 or have.get(c,0)<1:return ''
                have[c]-=1
                bed[:]=[2,c,0.0,0.0,0.0]
                return 'Semeado. Agora regue.'
            return step('Semeando',3,sow,'mexer')
        if what=='regar':
            def water():
                bed[3],bed[4]=float(WATER),0.0
                return 'Canteiro regado.'
            return step('Regando',3,water,'holdR')
        def reap():
            if bed[0]!=2 or bed[2]<CROPS[bed[1]][2]:return ''
            crop=bed[1]
            stock[crop]=stock.get(crop,0)+3
            bed[:]=[1,'',0.0,0.0,0.0]
            return f'Colheita de {CROPS[crop][0].lower()}: 3 caixas. Venda na feira.'
        return step('Colhendo',4,reap,'build')

    # ------------------------------------------------------------ time
    def advance(self,dt):
        rain=self.w.weather.now()[0]>.3
        for item in list(self.sold):
            self.sold[item]=max(0.0,self.sold[item]-dt/20)
        self.field=[max(0.0,t-dt) for t in self.field]
        for f in self.farms:
            if not f['owner']:continue
            for bed in f['beds']:
                if bed[0]!=2 or bed[2]>=CROPS[bed[1]][2]:continue
                if rain:bed[3],bed[4]=float(WATER),0.0
                if bed[3]>0:
                    bed[3]=max(0.0,bed[3]-dt)
                    bed[2]+=dt
                else:
                    bed[4]+=dt
                    if bed[4]>DIE:bed[:]=[1,'',0.0,0.0,0.0]
            for fed,out,n,every in (('hfed','eggs','hens',LAY),('cfed','milk','cows',MILK)):
                if f[fed]>0 and f[n]:
                    f[out]=min(float(HOLD),f[out]+f[n]*min(dt,f[fed])/every)
                    f[fed]=max(0.0,f[fed]-dt)

    def snapshot(self,name):
        """Only for who is in the Valley."""
        p=self.w.online[name]
        if p['level'] or p['x']<190 or p['x']>500:return None
        rows=[]
        for f in self.farms:
            beds=[[b[0],b[1],min(3,int(b[2]*3/CROPS[b[1]][2])) if b[1] else 0,int(b[3]>0)] for b in f['beds']]
            rows.append([f['owner'],beds,f['hens'],f['cows'],int(f['eggs']),int(f['milk'])])
        return dict(farms=rows,field=[int(t<=0) for t in self.field])
