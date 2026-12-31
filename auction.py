"""The auction: now and then something rare is sold on the phone, with live bids between players and collectors of
the city. The money of the best bid is kept in the save (data['leilao']) and goes back when somebody bids more."""
import random
from extras import Extra
from plan import KINDS
from tune import GOLD
EVERY,LENGTH,CALM=1500.0,150.0,20.0
ART=['Farol ao entardecer','Retrato da barqueira','Relógio de bolso de 1910','Violão do Seu Dirceu','Moeda da fundação','Maquete do bonde antigo','Vaso azul do cais','Mapa do tesouro emoldurado']
FURNISHED=['cama','cozinha','chuveiro','tv','sofa','mesa','guarda_roupa']

class Auction(Extra):
    key='auction'
    def __init__(self,world):
        super().__init__(world)
        self.random=random.Random()
        self.wait=self.random.uniform(240,600)
        self.lot=None
        self.last=''

    def setup(self,u):u.setdefault('raros',[])      # [name, real value]
    def bank(self):return self.w.data.setdefault('leilao',{})

    def refund(self):
        """Gives the best bid back."""
        b=self.bank()
        if b.get('who') in self.w.data['accounts']:self.user(b['who'])['cash']+=b['paid']
        b.clear()

    def houses(self):return [i for i,l in enumerate(self.w.data['lots']) if not l['owner'] and not l['step']]

    def open(self,kind=''):
        r=self.random
        kind=kind or r.choice(['carro','arte','arte','casa' if len(self.houses())>4 else 'arte'])
        if kind=='carro':lot=dict(kind=kind,title='Carro dourado raro',note='A pintura dourada não existe na oficina.',price=700,limit=r.randint(900,2200))
        elif kind=='casa':lot=dict(kind=kind,title='Casa pronta e mobiliada',note='Terreno e casa na cidade, com a chave na mão.',price=2600,limit=r.randint(3000,5200),i=r.choice(self.houses()))
        else:
            worth=r.randint(150,900)
            low,high=round(worth*r.uniform(.45,.9)/10)*10,round(worth*r.uniform(1.1,1.9)/10)*10
            lot=dict(kind='arte',title=r.choice(ART),note=f'O perito avalia entre {low} e {high} EC.',price=round(low*.5/10)*10,limit=worth*r.uniform(.5,1.15),worth=worth)
        self.lot=lot|dict(left=LENGTH,who='',think=6.0,bids=0)
        self.w.town.report('Leilão aberto: '+lot['title'])
        for n,p in self.w.online.items():
            if not p['small']:self.tell(n,f"Leilão ao vivo: {lot['title']}! Dê o seu lance no celular, em Mais.")

    def step(self):return max(10,round(self.lot['price']*.06/10)*10)

    def advance(self,dt):
        if self.bank() and not self.lot:self.refund()       # the server stopped in the middle
        if not self.lot:
            self.wait-=dt
            if self.wait<=0:
                self.wait=EVERY
                if any(not p['small'] for p in self.w.online.values()):self.open()
            return
        l=self.lot
        l['left']-=dt
        l['think']-=dt
        if l['think']<=0:
            l['think']=self.random.uniform(4,13)
            nxt=l['price']+self.step()
            if l['who'][:1]!='#' and nxt<=l['limit'] and (l['bids'] or l['left']<LENGTH-25):
                from life import NAMES
                old=self.bank().get('who')
                self.refund()
                l.update(price=nxt,who='#'+self.random.choice(NAMES),bids=l['bids']+1,left=max(l['left'],CALM))
                if old:self.tell(old,f"{l['who'][1:]} cobriu o seu lance: {nxt} EC. O seu dinheiro voltou.")
        if l['left']<=0:self.close()

    def close(self):
        l,b=self.lot,self.bank()
        self.lot=None
        n=b.get('who')
        if not n or n not in self.w.data['accounts']:
            self.refund()
            self.last=f"{l['title']}: "+(f"vendido a {l['who'][1:]} por {l['price']} EC" if l['who'] else 'sem interessados')
            return
        u=self.user(n)
        text='Dou-lhe uma, dou-lhe duas... VENDIDO! '
        if l['kind']=='casa':
            i=l['i']
            if self.w.data['lots'][i]['owner'] or any(q['owner']==n for q in self.w.data['lots']):
                self.refund()
                return self.tell(n,'O terreno não está mais livre. O seu dinheiro voltou.')
            self.w.data['lots'][i].update(owner=n,step=5,job='',worker=[],style=self.random.randrange(3),work=0,furn=list(FURNISHED),floors=1,locked=False,paid=-1,plan=0,put={},draw=[],stock=0,due=[],open=[0])
            text+=f'A casa do lote {i+1:02d} é sua!'
        elif l['kind']=='carro':
            m=self.w.market
            if u['carro']<0:
                i=m.free()
                if i>=0:
                    u['carro']=i
                    m.fleet()[i].owner=n
            u['ouro']=True
            u['tuning'][0]=GOLD
            text+='O dourado é seu. O carro está na rua: use o guincho da oficina para trazê-lo.'
        else:
            u['raros'].append([l['title'],l['worth']])
            text+=f"{l['title']} é seu. Leve à galeria para vender."
        b.clear()
        self.last=f"{l['title']}: vendido a {n} por {l['price']} EC"
        self.w.town.report(f"{n} arrematou {l['title']} por {l['price']} EC")
        self.tell(n,text)
        self.w.save()

    # ------------------------------------------------------------ the phone
    def apps(self,name):return [['leilao','Leilão','ao vivo' if self.lot else '']]
    def owns(self,at):return at=='leilao'
    def screen(self,name,at):
        l,u=self.lot,self.user(name)
        if not l:return 'Leilão',(self.last+'. ' if self.last else '')+'Nenhum leilão agora. Você recebe um aviso quando abrir.',[]
        who='você' if l['who']==name else l['who'].lstrip('#') if l['who'] else 'ninguém ainda'
        s=self.step()
        note=f"{l['note']} Lance atual: {l['price']} EC, de {who}. Fecha em {int(l['left'])} s."
        rows=[] if l['who']==name or self.w.online[name]['small'] else [[f'lance_{k}',f"Dar lance de {l['price']+s*k} EC",''] for k in (1,3,6)]
        return l['title'],note,rows

    def tap(self,name,at,what):
        l,u=self.lot,self.user(name)
        if not l or not what.startswith('lance_') or what[6:] not in ('1','3','6') or l['who']==name or self.w.online[name]['small']:return ''
        if l['kind']=='casa' and (any(q['owner']==name for q in self.w.data['lots']) or self.w.estate.home(name)>=0):return 'Você já tem onde morar.'
        price=l['price']+self.step()*int(what[6:])
        if u['cash']<price:return f"Faltam {price-u['cash']} EC para este lance."
        old=self.bank().get('who')
        self.refund()
        if old and old in self.w.online:self.tell(old,f'{name} cobriu o seu lance: {price} EC. O seu dinheiro voltou.')
        u['cash']-=price
        self.bank().update(who=name,paid=price)
        l.update(price=price,who=name,bids=l['bids']+1,left=max(l['left'],CALM))
        return f'O seu lance é o maior: {price} EC!'

    # ------------------------------------------------------------ the gallery buys what was won
    def rows(self,name,j):
        r=self.user(name)['raros']
        return [['vender_raro','Vender: '+r[-1][0],'Ouvir a oferta']] if r and KINDS[j]=='gallery' else []
    def shop(self,name,what,j):
        u=self.user(name)
        if what!='vender_raro' or KINDS[j]!='gallery' or not u['raros']:return None
        title,worth=u['raros'].pop()
        u['cash']+=worth
        self.w.save()
        return f'A galeria comprou {title} • +{worth} EC'
    def wire(self):return None
