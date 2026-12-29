"""The stock exchange of Porto Aurora, inside the bank app: five companies of the city whose prices follow
chance and what happens in town. data['market'] = {company: [last prices]}, u['stocks'] = {company: [shares, spent]}."""
import random

# name, usual price, how much it swings
FIRMS={'mar':('Hotéis da Enseada',40,.030),'pao':('Mercado Avenida',24,.016),'obra':('Construtora Serra',55,.036),
       'luz':('Energia Aurora',70,.012),'filme':('Cine Aurora',18,.045)}
EVERY,KEEP,MOST,FEE=60.0,24,200,.01

class Stocks:
    def __init__(self,world):
        self.w=world
        self.random=random.Random()
        self.m=world.data.setdefault('market',{})
        for k,(_,base,_) in FIRMS.items():self.m.setdefault(k,[float(base)])
        self.left=EVERY

    def setup(self,u):u.setdefault('stocks',{})
    def enter(self,p):pass
    def user(self,name):return self.w.data['accounts'][name]
    def price(self,k):return max(1,round(self.m[k][-1]))
    def change(self,k):
        h=self.m[k]
        return 100*(h[-1]/h[0]-1)
    def arrow(self,k):
        c=self.change(k)
        return f"{'▲' if c>=0 else '▼'} {abs(c):.1f}%".replace('.',',')

    def owns(self,at):return at=='bolsa' or at[:2]=='e_'
    def back(self,name,at):return 'banco' if at=='bolsa' else 'bolsa'

    def screen(self,name,at):
        u=self.user(name)
        if at=='bolsa':
            total=sum(q*self.price(k) for k,(q,_) in u['stocks'].items() if k in FIRMS)
            return 'Bolsa de valores',f'Suas ações valem {total} EC. O preço sobe e desce: só invista o que pode perder.',[['e_'+k,FIRMS[k][0]+(f" • {u['stocks'][k][0]}" if k in u['stocks'] else ''),f'{self.price(k)} EC {self.arrow(k)}'] for k in FIRMS]
        k=at[2:]
        q,spent=u['stocks'].get(k,[0,0])
        h=self.m[k]
        note=f'Agora: {self.price(k)} EC • {self.arrow(k)}\nMenor {round(min(h))} e maior {round(max(h))} nos últimos {len(h)} minutos.'
        if q:note+=f'\nVocê tem {q} ações. Pagou {spent} EC e elas valem {q*self.price(k)} EC.'
        rows=[[f'c_{n}',f'Comprar {n}',f'{self.cost(k,n)} EC'] for n in (1,10)]
        if q:rows+=[['d_1','Vender 1',f'{self.worth(k,1)} EC'],['d_tudo','Vender tudo',f'{self.worth(k,q)} EC']]
        return FIRMS[k][0],note,rows

    def cost(self,k,n):return n*self.price(k)+max(1,round(n*self.price(k)*FEE))
    def worth(self,k,n):return max(0,n*self.price(k)-max(1,round(n*self.price(k)*FEE)))

    def act(self,name,at,what):
        p,u=self.w.online[name],self.user(name)
        if at=='bolsa':
            p['phone']=what
            return ''
        k=at[2:]
        have=u['stocks'].get(k,[0,0])
        if what[:2]=='c_':
            n=int(what[2:])
            if have[0]+n>MOST:return f'O limite é de {MOST} ações por empresa.'
            price=self.cost(k,n)
            if not self.w.life.pay(u,price):return 'Saldo insuficiente.'
            u['stocks'][k]=[have[0]+n,have[1]+price]
            return f'{n} '+('ação comprada' if n==1 else 'ações compradas')+f' • -{price} EC'
        n=have[0] if what=='d_tudo' else 1
        gain=self.worth(k,n)
        u['cash']+=gain
        left=have[0]-n
        if left:u['stocks'][k]=[left,round(have[1]*left/have[0])]
        else:u['stocks'].pop(k)
        return f'Venda feita • +{gain} EC'

    def mood(self,k):
        """What the city does to each company, per minute."""
        w=self.w
        clean=w.town.snapshot()['clean']
        return {'mar':(clean-75)/9000-.004*w.weather.snapshot()[0],
                'pao':.0015 if w.election.rules('salario') else 0,'obra':.0006*sum(l['job']!='' or 0<l['step']<5 for l in w.data['lots']),
                'luz':.0002*sum(l['step']>=5 for l in w.data['lots']),'filme':.0015 if w.election.rules('festas') else 0}[k]

    def advance(self,dt):
        if not self.w.online:return
        self.left-=dt
        if self.left>0:return
        self.left=EVERY
        for k,(name,base,swing) in FIRMS.items():
            h=self.m[k]
            old=h[-1]
            new=old*(1+self.random.gauss(0,swing)+self.mood(k)+.012*(base-old)/base)
            if self.random.random()<.012:
                jump=self.random.choice([-.22,-.15,.15,.22])
                new*=1+jump
                self.w.town.report(f"Ações: {name} {'dispara' if jump>0 else 'despenca'} na bolsa")
            self.m[k]=(h+[round(max(base*.25,min(base*4,new)),2)])[-KEEP:]
