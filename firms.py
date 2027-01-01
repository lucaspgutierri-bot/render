"""Shops owned by players: buying, stock, prices, hiring real people and sharing the sales.

data['firms'][shop] is a business. The city keeps the shops of the kinds that are not in PRICE.
Everything is managed on the phone (screens f_, g_, n_ and v_ of phone.py) and starts at the counter.
A shop only sells while its owner or somebody of the team is in the city.
"""
import math,random,time
import guard
from places import SHOPS,PRICES
from plan import STORES,KINDS,QUAY,PLOTS

PRICE={'cafe':3500,'market':4200,'gym':4000,'gallery':3200,'garden':3200,'garage':4800,'build':4600}
OWNED,TEAM,ASKING=4,6,8           # shops per person, workers and requests per shop
STOCK,LOT=120,40
UNIT=.4                           # cost of an item, as part of the usual price
FAST,CHEAP,TRUCK=1.25,.75,120     # ordering, fetching at the quay, seconds until the truck comes
CARRIER=35                        # what the shop pays to a worker who fetches the goods
LEVELS=[('Promoção',.8),('Normal',1.0),('Caro',1.3),('Luxo',1.6)]
SHARES=[0,10,20,30,40]
SALE=14.0                         # seconds between residents, at the normal price and reputation 50
DAY,BILLS=3600,240                # rent, taxes and the attendant, per city day with the shop running
BACK=.6                           # what the city returns for a shop
AWAY=21*86400                     # an owner who disappears for three weeks loses the shop, paid as a sale
NAME=18
PLOT=1000                         # shop 1000+n is the one on plot n
OFFERS=[0,.8,1,1.5,2]             # asking price for other players, as part of the value

def many(ask):return f"{len(ask)} pedido"+('s' if len(ask)>1 else '')

class Firms:
    def __init__(self,world):
        self.w=world
        self.random=random.Random()
        self.usual_names={str(j):[n,''] for j,n in SHOPS.items()} if world.place else {}
        self.all=world.data.setdefault('firms',{})
        self.wall=0.0

    def enter(self,p):p.update(buying=-1)
    def user(self,name):return self.w.data['accounts'][name]
    def of(self,j):return self.all.get(str(j))
    def mine(self,name):return [int(j) for j,f in self.all.items() if f['owner']==name]
    def jobs(self,name):return [int(j) for j,f in self.all.items() if name in f['team']]
    def name(self,j):
        f=self.of(j)
        return f['name'] if f else self.title(j)
    def tell(self,name,text):self.w.crime.tell(name,text)

    # ---------------------------------------------------------------- values
    def goods(self,j):
        from life import GOODS,OWN
        return OWN.get(j) or GOODS[self.kind(j)]
    def usual(self,j):
        """Price of an average item, the same everywhere for the residents who only pass by."""
        v=[g[1] for g in self.goods(j).values()]
        return min(26,sum(v)/len(v))
    def unit(self,j):return self.usual(j)*UNIT
    def cost(self,j,way):return round(LOT*self.unit(j)*way)
    def price(self,j,value):
        if self.w.place and j>=0:value=round(value*PRICES.get(self.kind(j),1))
        f=self.of(j)
        return max(1,round(value*LEVELS[f['level']][1])) if f else value
    def rate(self,f):
        """Residents per second. A good reputation makes people care less about the price."""
        good=f['rep']/100
        return LEVELS[f['level']][1]**-(2.6-1.6*good)*(.6+.8*good)/SALE*self.w.eco.trade()
    def signs(self):
        """Names over the shops that are not those of the map: given by an owner or by the second city."""
        return self.usual_names|{j:[f['name'],f['owner']] for j,f in self.all.items() if int(j)<PLOT}

    # ------------------------------------------ the city's shops and those the players built (plots.py)
    def kind(self,j):return self.w.plots.at(j)['kind'] if j>=PLOT else KINDS[j]
    def title(self,j):return self.w.plots.title(j-PLOT) if j>=PLOT else self.usual_names.get(str(j),STORES[j][2:3])[0]
    def place(self,j):return PLOTS[j-PLOT] if j>=PLOT else STORES[j][:2]
    def value(self,j):return self.w.plots.value(j-PLOT) if j>=PLOT else PRICE[KINDS[j]]
    def trade(self,j):return j>=PLOT or KINDS[j] in PRICE
    def asked(self,f,j):return round(self.value(j)*f['sale'])+max(0,round(f['till'])) if f.get('sale') else 0

    # --------------------------------------------------------------- counter
    def rows(self,name,j):
        """Rows of the counter of a shop."""
        if not self.trade(j):return []
        f=self.of(j)
        if not f:return [['loja_venda','Comprar esta loja',f'{self.value(j)} EC']]
        if f['owner']==name:return [['gerir','Administrar a loja',f"Caixa {round(f['till'])} EC"+(f" • {many(f['ask'])}" if f['ask'] else '')]]
        if name in f['team']:return [['gerir','Meu emprego aqui',f"{f['share']}% das vendas"]]
        if self.asked(f,j):return [['loja_venda','Comprar de '+f['owner'],f'{self.asked(f,j)} EC']]
        return [['pedir_vaga','Pedir emprego','Pedido enviado' if name in f['ask'] else 'Loja de '+f['owner']]]

    def menu(self,name,j):
        """Confirmation before spending that much."""
        p=self.w.online[name]
        f=self.of(j)
        if p['buying']!=j or f and not self.asked(f,j):return None
        return dict(id=f's{j}',title='Comprar '+self.name(j)+'?',hint='Serviços',rows=[
            ['loja_sim','Comprar',f'{self.asked(f,j) if f else self.value(j)} EC'],['loja_nao','Voltar','']])

    def act(self,name,what,j):
        p,u=self.w.online[name],self.user(name)
        f=self.of(j)
        if what=='loja_nao':
            p['buying']=-1
            return ''
        if not self.trade(j):return None
        if what=='loja_venda' and (not f or f['owner']!=name and self.asked(f,j)):
            if len(self.mine(name))>=OWNED:return f'Cada pessoa pode ter até {OWNED} lojas.'
            p['buying']=j
            return ''
        if what=='loja_sim' and p['buying']==j:
            p['buying']=-1
            if f:return self.transfer(name,j)
            if len(self.mine(name))>=OWNED:return f'Cada pessoa pode ter até {OWNED} lojas.'
            if not self.w.life.pay(u,self.value(j)):return 'Saldo insuficiente.'
            self.all[str(j)]=self.fresh(name,self.w.plots.free_name(j-PLOT) if j>=PLOT else self.title(j))
            self.w.town.report(f'{name} comprou {self.title(j)}')
            if j>=PLOT:self.w.plots.at(j)['owner']=name
            p['phone']=f'f_{j}'
            return 'A loja é sua! Contrate gente e cuide do estoque pelo celular.'
        if what=='gerir' and f and (f['owner']==name or name in f['team']):
            why=self.w.phone.refuse(name)
            if why:return why
            p['phone']=f'f_{j}'
            return ''
        if what=='pedir_vaga' and f and f['owner']!=name and name not in f['team']:
            if name in f['ask']:return 'O dono ainda não respondeu.'
            if len(f['ask'])>=ASKING or len(f['team'])>=TEAM:return 'A equipe está completa agora.'
            f['ask'].append(name)
            self.tell(f['owner'],f"{name} pediu emprego em {f['name']}. Responda no celular, em Empresa.")
            return f"Pedido enviado a {f['owner']}."
        return None

    def transfer(self,name,j):
        """One player buys the shop of another, with its team, goods and till."""
        f,u=self.of(j),self.user(name)
        cost=self.asked(f,j)
        if not cost or f['owner']==name:return 'Esta loja não está mais à venda.'
        if len(self.mine(name))>=OWNED:return f'Cada pessoa pode ter até {OWNED} lojas.'
        if not self.w.life.pay(u,cost):return 'Saldo insuficiente.'
        old=f['owner']
        self.user(old)['cash']+=cost
        for side in ('team','ask'):
            if name in f[side]:f[side].remove(name)
        f.update(owner=name,sale=0,seen=time.time())
        if j>=PLOT:self.w.plots.at(j)['owner']=name
        self.tell(old,f"{name} comprou {f['name']} por {cost} EC.")
        self.w.town.report(f"{name} comprou {f['name']} de {old}")
        self.w.online[name]['phone']=f'f_{j}'
        return 'A loja é sua, com a equipe e o estoque.'

    def fresh(self,owner,title):
        return dict(owner=owner,name=title,level=1,share=20,team=[],ask=[],free=False,till=0.0,stock=LOT,coming=0.0,
                    rep=50.0,time=0.0,sold=0,made=0.0,last=[0,0],wait=SALE,served={},seen=time.time(),sale=0)

    def refuse_work(self,name,j):
        f=self.of(j)
        return 'Só a equipe trabalha aqui. Peça emprego ao dono.' if f and not f['free'] and name!=f['owner'] and name not in f['team'] else ''

    # ----------------------------------------------------------------- sales
    def short(self,j):
        f=self.of(j)
        return bool(f) and f['stock']<1

    def sale(self,j,value,worker=''):
        """One item left the shop. Returns what the worker got."""
        f=self.of(j)
        if not f or f['stock']<1:return 0
        f['stock']-=1
        part=round(value*f['share']/100) if worker in f['team'] else 0
        f['till']+=value-part
        f['sold']+=1
        f['made']+=value-part
        if worker:
            f['rep']=min(100,f['rep']+.8)
            if worker in f['team']:f['served'][worker]=f['served'].get(worker,0)+1
        if part:self.user(worker)['cash']+=part
        return part

    def praise(self,j,amount):
        f=self.of(j)
        if f:f['rep']=max(0,min(100,f['rep']+amount))

    def robbed(self,j):
        f=self.of(j)
        if f:self.tell(f['owner'],f"Assalto em {f['name']}! O seguro cobre o dinheiro levado.")

    # ----------------------------------------------------------------- phone
    def count(self,name):
        """Requests waiting for an answer, or -1 for people without a business."""
        own=self.mine(name)
        return sum(len(self.of(j)['ask']) for j in own) if own or self.jobs(name) else -1

    def screen(self,name,at):
        """(title, note, rows) of a phone screen."""
        if at=='empresa':
            rows=[[f'f_{j}',self.name(j),f"Caixa {round(self.of(j)['till'])} EC • {self.of(j)['stock']} itens"] for j in self.mine(name)]
            rows+=[[f'f_{j}',self.name(j),f"Trabalho aqui • {self.of(j)['share']}% das vendas"] for j in self.jobs(name)]
            return 'Empresa','' if rows else 'Compre uma loja no balcão dela.',rows[:8]
        kind,j=at[0],int(at[2:])
        f=self.of(j)
        if not f or f['owner']!=name and (kind!='f' or name not in f['team']):return 'Empresa','Você não cuida mais desta loja.',[]
        if kind=='n':return 'Nome da placa','Escreva o nome que vai aparecer na fachada. Não use nome de pessoa nem telefone.',[]
        if kind=='v':
            return 'Vender a loja?',f"A cidade paga {self.worth(j)} EC, já com o caixa. A equipe é dispensada.",[['vender_sim','Vender agora',f'{self.worth(j)} EC']]
        if kind=='z':return self.w.plots.warning(name,j-PLOT) if j>=PLOT else ('Loja','Os prédios antigos da cidade são protegidos.',[])
        if kind=='g':
            rows=[['sim_'+n,'Contratar '+n,'Pediu emprego'] for n in f['ask'][:3]]
            if f['ask']:rows.append(['nao_'+f['ask'][0],'Recusar '+f['ask'][0],''])
            rows+=[['fora_'+n,'Dispensar '+n,f"{f['served'].get(n,0)} atendidos"] for n in f['team']]
            return 'Equipe','' if rows else 'Ninguém ainda. Quem quiser trabalhar pede emprego no balcão da loja.',rows[:9]
        note=f"Estoque {f['stock']} de {STOCK} • Reputação {round(f['rep'])}\nHoje: {f['sold']} vendas, {round(f['made'])} EC"
        busy=self.w.online[name]['gig']
        fetch=['buscar_carga',f'Buscar {LOT} itens no píer','Você já tem um trabalho' if busy else f"{self.cost(j,CHEAP)} EC" if f['owner']==name else f'Você ganha {CARRIER} EC']
        if f['owner']!=name:return f['name'],note+f"\nDono: {f['owner']}. Você fica com {f['share']}% de cada venda sua.",[fetch,['deixar_vaga','Deixar o emprego','']]
        note+=f"\nOntem: {f['last'][0]} vendas, lucro {f['last'][1]} EC\nContas da loja: {BILLS} EC por dia"
        if f['stock']<1:note+='\nSem estoque: a loja não vende.'
        return f['name'],note,[
            ['caixa','Retirar do caixa' if f['till']>=0 else 'Cobrir a dívida',f"{abs(round(f['till']))} EC"],
            ['encomendar',f'Encomendar {LOT} itens',f"Chega em {math.ceil(f['coming']/60)} min" if f['coming']>0 else f'{self.cost(j,FAST)} EC, {TRUCK//60} min'],
            fetch,
            ['preco','Preço: '+LEVELS[f['level']][0],f"{round(LEVELS[f['level']][1]*100)}%"],
            ['parte',f"Parte da equipe: {f['share']}%",'de cada venda'],
            ['vaga','Quem pode trabalhar','Qualquer pessoa' if f['free'] else 'Só a equipe'],
            [f'g_{j}','Equipe',f"{len(f['team'])} de {TEAM}"+(f" • {many(f['ask'])}" if f['ask'] else '')],
            [f'n_{j}','Mudar o nome da placa',''],
            ['anunciar','Anunciar para jogadores',f'{self.asked(f,j)} EC' if f.get('sale') else 'Não está à venda'],
            [f'v_{j}','Vender para a cidade',f'{self.worth(j)} EC']]+([[f'z_{j}','Demolir a loja','Implosão']] if j>=PLOT else [])

    def worth(self,j):return max(0,round(self.value(j)*BACK+self.of(j)['till']))

    def buy_stock(self,j,cost):
        """The till pays first and the owner completes."""
        f,u=self.of(j),self.user(self.of(j)['owner'])
        have=max(0,f['till'])
        if have+u['cash']<cost:return False
        f['till']-=min(have,cost)
        u['cash']-=math.ceil(max(0,cost-have))
        return True

    def manage(self,name,at,what):
        """A row of the phone. Returns the message."""
        p,u=self.w.online[name],self.user(name)
        kind,j=at[0],int(at[2:])
        f=self.of(j)
        if not f:return ''
        if what=='buscar_carga':return self.fetch(name,j)
        if what=='deixar_vaga':
            self.dismiss(j,name)
            p['phone']='empresa'
            self.tell(f['owner'],f"{name} deixou o emprego em {f['name']}.")
            return 'Você deixou o emprego.'
        if f['owner']!=name:return ''
        if what=='caixa':
            v=round(f['till'])
            if v<0:
                if u['cash']<-v:return 'Saldo insuficiente.'
                u['cash']+=v
                f['till']=0.0
                return 'Dívida paga. A loja voltou a vender.'
            if not v:return 'O caixa está vazio.'
            u['cash']+=v
            f['till']-=v
            return f'{v} EC do caixa para você.'
        if what=='encomendar':
            if f['coming']>0:return 'O caminhão já está a caminho.'
            if f['stock']+LOT>STOCK:return 'O estoque está cheio.'
            if not self.buy_stock(j,self.cost(j,FAST)):return 'Saldo insuficiente.'
            f['coming']=float(TRUCK)
            return f'{LOT} itens encomendados.'
        if what=='anunciar':
            f['sale']=OFFERS[(OFFERS.index(f.get('sale',0))+1)%len(OFFERS)]
            return ''
        if kind=='z':return self.w.plots.blow(name,j-PLOT) if what=='implodir' and j>=PLOT else ''
        if what=='preco':
            f['level']=(f['level']+1)%len(LEVELS)
            return ''
        if what=='parte':
            f['share']=SHARES[(SHARES.index(f['share'])+1)%len(SHARES)]
            for n in f['team']:self.tell(n,f"{f['name']}: a sua parte agora é {f['share']}% de cada venda.")
            return ''
        if what=='vaga':
            f['free']=not f['free']
            return ''
        if what[:4] in ('sim_','nao_') and what[4:] in f['ask']:
            who=what[4:]
            f['ask'].remove(who)
            if what[0]=='n':
                self.tell(who,f"{f['name']}: desta vez não há vaga.")
                return ''
            if len(f['team'])>=TEAM:return 'A equipe está completa.'
            f['team'].append(who)
            self.tell(who,f"Você foi contratado em {f['name']}! Comece um turno no balcão.")
            self.w.town.report(f"{who} foi contratado em {f['name']}")
            return f'{who} agora é da equipe.'
        if what.startswith('fora_') and what[5:] in f['team']:
            self.dismiss(j,what[5:])
            self.tell(what[5:],f"Você foi dispensado de {f['name']}.")
            return f'{what[5:]} saiu da equipe.'
        if what=='vender_sim':
            v=self.close(j)
            p['phone']='empresa' if self.count(name)>=0 else 'home'
            return f'Loja vendida por {v} EC.'
        return ''

    def dismiss(self,j,who):
        f=self.of(j)
        if who in f['team']:f['team'].remove(who)
        f['served'].pop(who,None)

    def close(self,j,why=''):
        """The shop goes back to the city, which pays for it."""
        f=self.of(j)
        v=self.worth(j)
        self.user(f['owner'])['cash']+=v
        for n in f['team']:self.tell(n,f"{f['name']} foi vendida. O emprego acabou.")
        if why:self.tell(f['owner'],why)
        del self.all[str(j)]
        if j>=PLOT:self.w.plots.at(j)['owner']=''
        return v

    def rename(self,name,j,text):
        f=self.of(j)
        if not f or f['owner']!=name:return ''
        text=' '.join(text.split())
        if not 3<=len(text)<=NAME:return f'O nome precisa ter de 3 a {NAME} letras.'
        if guard.rude(text) or guard.mask(text)!=text:return 'Escolha outro nome.'
        if any(g['name'].lower()==text.lower() for k,g in self.all.items() if k!=str(j)) or any(s[2].lower()==text.lower() for i,s in enumerate(STORES) if i!=j):return 'Já existe uma loja com esse nome.'
        f['name']=text
        self.w.online[name]['phone']=f'f_{j}'
        return 'Placa trocada.'

    # ------------------------------------------------------ goods by the quay
    def fetch(self,name,j):
        p,f=self.w.online[name],self.of(j)
        if p['gig'] or p['work']>=0 or p['cop']:return 'Termine o outro trabalho antes.'
        if self.user(name)['heat']>=1:return 'Despiste a polícia primeiro.'
        if f['stock']+LOT>STOCK:return 'O estoque está cheio.'
        x,z=self.place(j)
        spot=self.w.gigs.spot
        p['gig']=dict(kind='carga',points=[(QUAY[0],QUAY[1]+4.0),spot(x,z+6.4)],i=0,left=900.0,pay=0,hits=0,aboard=False,firm=j)
        p['phone']=None
        return 'Pegue as caixas no píer, ao sul da cidade. Pode ir de carro.'

    def haul(self,name):
        """E at a stop of the delivery."""
        p,g=self.w.online[name],self.w.online[name]['gig']
        j=g['firm']
        f=self.of(j)
        if not f or f['owner']!=name and name not in f['team']:
            p['gig']=None
            return 'Esta loja mudou de dono.'
        p.update(gesture='build',duration=.9)
        if g['i']==0:
            g['i']=1
            return f"Caixas prontas. Leve para {f['name']}."
        p['gig']=None
        if f['stock']+LOT>STOCK:return 'O estoque já está cheio. As caixas voltaram para o píer.'
        worker=name!=f['owner']
        if not self.buy_stock(j,self.cost(j,CHEAP)+CARRIER*worker):return 'A loja não tem como pagar as caixas agora.'
        f['stock']+=LOT
        if worker:
            self.user(name)['cash']+=CARRIER
            self.tell(f['owner'],f"{name} trouxe {LOT} itens para {f['name']}.")
        self.w.save()
        return f'{LOT} itens no estoque.'+(f' +{CARRIER} EC.' if worker else '')

    # ------------------------------------------------------------------ time
    def advance(self,dt):
        self.wall+=dt
        look=self.wall>=60
        if look:self.wall=0.0
        for p in self.w.online.values():
            if p['buying']>=0 and math.hypot(p['x']-self.place(p['buying'])[0],p['z']-self.place(p['buying'])[1])>9:p['buying']=-1
        for j,f in list(self.all.items()):
            here=f['owner'] in self.w.online
            if look:
                if here:f['seen']=time.time()
                elif time.time()-f['seen']>AWAY:
                    self.close(int(j))
                    continue
            if not here and not any(n in self.w.online for n in f['team']):continue
            if f['coming']>0:
                f['coming']-=dt
                if f['coming']<=0:
                    f['coming']=0.0
                    f['stock']=min(STOCK,f['stock']+LOT)
                    self.tell(f['owner'],f"O caminhão entregou {LOT} itens em {f['name']}.")
            f['time']+=dt
            if f['time']>=DAY:
                f['time']-=DAY
                f['till']-=BILLS
                f['last']=[f['sold'],round(f['made']-BILLS)]
                f.update(sold=0,made=0.0)
                self.tell(f['owner'],f"{f['name']}: {f['last'][0]} vendas hoje. Contas pagas: {BILLS} EC."+(' O caixa ficou no vermelho.' if f['till']<0 else ''))
            if f['till']<0:continue
            f['wait']-=dt*self.rate(f)*SALE
            if f['wait']>0:continue
            f['wait']=SALE*self.random.uniform(.6,1.4)
            if f['stock']<1:
                f['rep']=max(0,f['rep']-.5)
                if not f.get('warned'):
                    f['warned']=True
                    self.tell(f['owner'],f"{f['name']} está sem estoque.")
                continue
            f['warned']=False
            # While somebody attends, the residents are served by that person (service.py).
            if not self.w.service.worker(int(j)):self.sale(int(j),round(self.price(int(j),self.usual(int(j)))))
