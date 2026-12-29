"""The Services app of the phone (screens 'servicos', 'taxi' and 'cardapio'): taxi, food delivery and fuel."""
import math
from plan import CENTRES,STORES,KINDS,LOTS,QUAY,BEACH

FOOD={'pizza':('Pizza',38,{0:60,4:8}),'marmita':('Marmita caseira',30,{0:55,1:10}),'acai':('Açaí na tigela',24,{0:30,1:15,4:8}),'suco':('Suco e água',14,{1:60})}
TRIP,FILL=35.0,25

class Services:
    def __init__(self,world):self.w=world
    def setup(self,u):pass
    def enter(self,p):p.update(meal=None)
    def user(self,name):return self.w.data['accounts'][name]

    def places(self,name):
        shop=lambda kind:next((s[0],s[1]+7.5) for s,k in zip(STORES,KINDS) if k==kind)
        out=[['praca','Praça central',(CENTRES[0][0],CENTRES[0][1]+9)],['clinica','Clínica',shop('clinic')],['banco','Banco',shop('office')] if 'office' in KINDS else None,
             ['mercado','Mercado',shop('market')],['cafe','Café',shop('cafe')],['pier','Píer',(QUAY[0],QUAY[1]-3)],['praia','Praia',(BEACH[0]+20,BEACH[1]-3)]]
        i=self.w.estate.home(name)
        if i>=0:out.insert(0,['casa','Minha casa',(LOTS[i][0],LOTS[i][1]+5)])
        return [q for q in out if q][:8]
    def fare(self,p,at):return 8+round(math.hypot(p['x']-at[0],p['z']-at[1])*.16)

    def near(self,p):
        """A parked car close enough for the attendant to fill."""
        some=[c for c in self.w.mobility.fleet if c.kind in (0,1,5,6) and not c.seat and not c.wreck and not c.fire and c.fuel<95 and math.hypot(c.box.x-p['x'],c.box.z-p['z'])<8]
        return min(some,key=lambda c:math.hypot(c.box.x-p['x'],c.box.z-p['z']),default=None)

    def owns(self,at):return at in ('servicos','taxi','cardapio')
    def back(self,name,at):return 'home' if at=='servicos' else 'servicos'
    def screen(self,name,at):
        p=self.w.online[name]
        if at=='taxi':return 'Táxi','Para onde vamos? Espere parado até o carro chegar.',[['t_'+k,t,f'{self.fare(p,q)} EC'] for k,t,q in self.places(name)]
        if at=='cardapio':return 'Entrega de comida','Chega em menos de um minuto, onde você estiver.',[['f_'+k,t,f'{c} EC'] for k,(t,c,_) in FOOD.items()]
        note=f"{FOOD[p['meal'][0]][0]} a caminho: {max(1,round(p['meal'][1]))} s." if p['meal'] else ''
        rows=[['taxi','Chamar um táxi',''],['cardapio','Pedir comida','']]
        if self.near(p):rows.append(['encher','Encher o tanque do carro ao lado',f'{FILL} EC'])
        return 'Serviços',note,rows

    def act(self,name,at,what):
        p,u=self.w.online[name],self.user(name)
        if what in ('taxi','cardapio'):
            p['phone']=what
            return ''
        if what=='encher':
            c=self.near(p)
            if not c:return 'Fique ao lado de um carro estacionado.'
            if not self.w.life.pay(u,FILL):return 'Saldo insuficiente.'
            c.fuel=100.0
            return f'Tanque cheio • -{FILL} EC'
        if what[:2]=='f_':
            if p['meal']:return 'O seu pedido já está a caminho.'
            t,c,_=FOOD[what[2:]]
            if not self.w.life.pay(u,c):return 'Saldo insuficiente.'
            p.update(meal=[what[2:],TRIP],phone=None)
            return f'{t} a caminho • -{c} EC'
        if u.get('heat',0)>0 or self.w.crime.snapshot(name)['stars']>0:return 'Nenhum motorista aceita a corrida com a polícia atrás de você.'
        if p['level'] or p['x']>=100:return 'Vá para a rua primeiro.'
        place=next((q for q in self.places(name) if q[0]==what[2:]),None)
        if not place:return ''
        price=self.fare(p,place[2])
        if u['cash']<price:return 'Saldo insuficiente.'
        p['phone']=None
        def ride(n):
            if not self.w.life.pay(self.user(n),price):return 'Saldo insuficiente.'
            self.w.admin.place(n,*place[2])
            return f'Chegamos: {place[1]} • -{price} EC'
        return self.w.scenes.work(name,'taxi','O táxi está chegando',7,ride,gesture='wave')

    def advance(self,dt):
        for name,p in self.w.online.items():
            m=p['meal']
            if not m:continue
            m[1]-=dt
            if m[1]>0:continue
            t,_,gain=FOOD[m[0]]
            p['meal']=None
            self.w.life.add(self.user(name),gain)
            self.w.crime.tell(name,f'O entregador chegou: {t}. Bom apetite!')
