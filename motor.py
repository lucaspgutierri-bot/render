"""Everything around driving: fuel, licence, points, fines and insurance. Phone screens 'transito' and 'prova'.

car.fuel goes from 100 to 0 while somebody drives. u['cnh'] is the licence, u['points'] fall with time and at LIMIT
the licence is suspended, u['cover'] is how many seconds of insurance are left.
"""
import random
from mobility import CAR,SPECS,MOTO,AMBULANCE,SQUAD,BIKE,PLANE

DAY=3600.0
EXAM,COVER,FINE,TOW,LIMIT=80,90,50,45,20
DAYS=3
TANK=(0,MOTO,AMBULANCE,SQUAD,PLANE)
QUIZ=[('O sinal ficou amarelo e dá para parar com segurança. O que fazer?',['Parar','Acelerar','Buzinar']),
      ('Uma pessoa está na faixa, começando a atravessar. De quem é a vez?',['Da pessoa','Do carro','De quem buzinar']),
      ('Começou a chover forte. O que muda?',['Mais distância e menos velocidade','Nada','Só ligar o rádio']),
      ('Você bebeu em uma festa. Como volta para casa?',['De táxi ou a pé','Dirigindo devagar','Dirigindo pela calçada']),
      ('O motor está pegando fogo. O que fazer?',['Parar, sair e se afastar','Continuar até a oficina','Jogar água dirigindo']),
      ('Ouviu a sirene de uma ambulância atrás de você. O que fazer?',['Dar passagem','Correr na frente dela','Parar no meio da rua']),
      ('Para que serve o cinto de segurança?',['Proteger em uma batida','Segurar a roupa','Enfeitar o banco']),
      ('Chegou uma mensagem no celular enquanto você dirige. O que fazer?',['Ler depois de estacionar','Ler no sinal verde','Responder rápido'])]
ASK,PASS=5,4

class Motor:
    def __init__(self,world):
        self.w=world
        self.random=random.Random()
        self.rest={}        # when each player was last fined
        for i,c in enumerate(world.mobility.fleet):c.fuel=55.0+(i*17)%45
        m=world.mobility
        self.crashed,self.struck=m.on_crash,m.on_strike
        m.on_crash,m.on_strike=self.crash,self.strike

    def setup(self,u):
        for k,v in (('cnh',False),('points',0.0),('cover',0.0)):u.setdefault(k,v)
    def enter(self,p):p.update(exam=None,warned=0)
    def user(self,name):return self.w.data['accounts'][name]
    def car(self,name):
        """The vehicle this player drives and that burns fuel, or None."""
        i=self.w.online[name]['car']
        c=self.w.mobility.fleet[i] if i>=0 else None
        return c if c and c.seat==name and c.kind in TANK and not c.wreck and not c.electric else None
    def insured(self,name):return self.user(name)['cover']>0

    # ------------------------------------------------------------ fines
    def crash(self,other,name,force):
        if self.crashed:self.crashed(other,name,force)
        if force>5:self.fault(name,3)
    def strike(self,name):
        if self.struck:self.struck(name)
        self.fault(name,7)
    def fault(self,name,points):
        if name not in self.w.online or not self.car(name) or self.car(name).kind==PLANE:return
        now=self.w.mobility.age
        if now-self.rest.get(name,-99)<45:return
        self.rest[name]=now
        u=self.user(name)
        if self.w.online[name]['cop']=='policia':return
        if not u['cnh']:
            fine=min(FINE,u['cash'])
            u['cash']-=fine
            self.w.crime.tell(name,f'Multa por dirigir sem habilitação: -{fine} EC. Faça a prova pelo celular, em Perfil.')
            return
        u['points']+=points
        if u['points']<LIMIT:self.w.crime.tell(name,f"{points} pontos na carteira ({round(u['points'])} de {LIMIT}).")
        else:
            u.update(cnh=False,points=0.0)
            self.w.crime.tell(name,'Sua habilitação foi suspensa. Refaça a prova para dirigir sem multa.')

    # ------------------------------------------------------------ in the car
    def empty(self,name):
        c=self.car(name)
        return bool(c and c.fuel<=0 and abs(c.speed)<1)
    def prompt(self,name):return f'Chamar o guincho • {TOW} EC' if self.empty(name) else ''
    def use(self,name):
        if not self.empty(name):return ''
        if not self.w.life.pay(self.user(name),0 if self.insured(name) else TOW):return 'Saldo insuficiente para o guincho.'
        self.car(name).fuel=60.0
        return 'O guincho trouxe gasolina.'+(' O seguro pagou.' if self.insured(name) else f' -{TOW} EC')

    # ------------------------------------------------------------ phone
    def owns(self,at):return at in ('transito','prova')
    def back(self,name,at):return 'perfil' if at=='transito' else 'transito'
    def screen(self,name,at):
        p,u=self.w.online[name],self.user(name)
        if at=='prova' and p['exam']:
            e=p['exam']
            q,options=QUIZ[e['ask'][e['n']]]
            return f"Prova • {e['n']+1} de {ASK}",q,[[f'o_{k}',options[k],''] for k in e['mix']]
        note='Habilitado. '+(f"{round(u['points'])} de {LIMIT} pontos." if u['points']>=.5 else 'Nenhum ponto na carteira.') if u['cnh'] else 'Sem habilitação você paga multa a cada batida.'
        note+=f" Seguro ativo por mais {max(1,round(u['cover']/DAY))} dia(s)." if u['cover']>0 else ' Sem seguro.'
        rows=[] if u['cnh'] else [['comecar','Fazer a prova de direção',f'{EXAM} EC']]
        if u['cover']<=0:rows.append(['seguro',f'Seguro por {DAYS} dias: conserto e guincho',f'{COVER} EC'])
        return 'Trânsito',note,rows
    def act(self,name,at,what):
        p,u=self.w.online[name],self.user(name)
        if what=='seguro':
            if not self.w.life.pay(u,COVER):return 'Saldo insuficiente.'
            u['cover']=DAYS*DAY
            return 'Seguro ativo!'
        if what=='comecar':
            if not self.w.life.pay(u,EXAM):return 'Saldo insuficiente.'
            p['exam']=dict(n=0,ok=0,ask=self.random.sample(range(len(QUIZ)),ASK),mix=self.random.sample(range(3),3))
            p['phone']='prova'
            return ''
        e=p['exam']
        if at!='prova' or not e:return ''
        # The right answer is always the first of the list and is shown in a random place.
        right=what=='o_0'
        e.update(n=e['n']+1,ok=e['ok']+right,mix=self.random.sample(range(3),3))
        if e['n']<ASK:return 'Certo!' if right else 'Errado.'
        p.update(exam=None,phone='transito')
        if e['ok']<PASS:return f"Você acertou {e['ok']} de {ASK}. Estude e tente de novo."
        u.update(cnh=True,points=0.0)
        self.w.town.report(f'{name} tirou a carteira de motorista')
        return 'Aprovado! Aqui está a sua habilitação.'

    # ------------------------------------------------------------ time
    def advance(self,dt):
        for name,p in self.w.online.items():
            u=self.user(name)
            if u['points']>0:u['points']=max(0,u['points']-dt*8/DAY)
            if u['cover']>0:
                u['cover']-=dt
                if u['cover']<=0:self.w.crime.tell(name,'O seguro do carro venceu.')
            if p['exam'] and p['phone']!='prova':p['exam']=None
            c=self.car(name)
            if not c:
                p['warned']=0
                continue
            c.fuel=max(0.0,c.fuel-dt*(.008+.0045*abs(c.speed)))
            level=2 if c.fuel<=0 else 1 if c.fuel<15 else 0
            if level>p['warned']:self.w.crime.tell(name,'Acabou a gasolina!' if level==2 else 'Gasolina na reserva. Abasteça em uma oficina ou pelo celular, em Serviços.')
            p['warned']=level

    def snapshot(self,name):
        c=self.car(name)
        return round(c.fuel) if c else -1
