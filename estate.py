"""Houses between players: bills, sale and rent. Everything happens on the phone (screens 'imoveis', 'venda',
'aluguel' and 'i_<lot>').

data['estate'][lot] = sale (price or 0), rent (price per day or 0), tenant ('' or a player or '~resident'),
due (seconds until the next rent), wait (seconds advertised). The bills belong to who lives there:
u['bill'] = [EC owed, days without paying, seconds until the next one, automatic payment].
"""
from plan import LAND

DAY,WAIT=3600.0,20*60.0
WALL=60                         # what each finished stage adds to the price
CITY=.6                         # the city buys any house for this part of its value
CUT=3                           # days without paying until the energy is cut
POWER=('cozinha','chuveiro','tv','escrivaninha','lavadora')
SALES={'baixo':(.85,'Preço baixo'),'justo':(1.0,'Preço justo'),'alto':(1.3,'Preço alto')}
RENTS={'baixo':(.02,'Aluguel baixo'),'justo':(.03,'Aluguel justo'),'alto':(.045,'Aluguel alto')}

class Estate:
    def __init__(self,world):
        self.w=world
        self.d=world.data.setdefault('estate',{})

    def setup(self,u):
        u.setdefault('bill',[0,0,DAY,True])
        u.setdefault('letters',[])
    def enter(self,p):
        u=self.user(p['name'])
        if u['letters']:
            p.update(msg=' '.join(u['letters'][-3:]),seq=p['seq']+1)
            u['letters']=[]
    def user(self,name):return self.w.data['accounts'][name]
    def of(self,i):return self.d.setdefault(str(i),dict(sale=0,rent=0,tenant='',due=DAY,wait=0.0))
    def lot(self,i):return self.w.data['lots'][i]
    def write(self,name,text):
        """Tells now, or when the player comes back."""
        if name in self.w.online:self.w.crime.tell(name,text)
        elif name in self.w.data['accounts']:self.user(name).setdefault('letters',[]).append(text)

    # ------------------------------------------------------------ who lives where
    def resident(self,i):
        """Who has the key: the tenant when there is one, or the owner."""
        e=self.d.get(str(i))
        return e['tenant'] if e and e['tenant'] else self.lot(i)['owner']
    def home(self,name):
        """The rented house comes first, so its key can always be given back."""
        mine=[i for i,l in enumerate(self.w.data['lots']) if l['step']>=5 and self.resident(i)==name]
        return min(mine,key=lambda i:self.lot(i)['owner']==name,default=-1)
    def owned(self,name):return next((i for i,l in enumerate(self.w.data['lots']) if l['owner']==name),-1)
    def value(self,i):
        from life import FURNITURE,FLOOR_PRICE
        l=self.lot(i)
        return round(LAND+l['step']*WALL+sum(FURNITURE[k][1] for k in l['furn'] if k in FURNITURE)*.7+(l['floors']-1)*FLOOR_PRICE*.8)
    def cost(self,i):
        l=self.lot(i)
        return 14+2*len(l['furn'])+8*(l['floors']-1)
    def dark(self,name):return self.user(name)['bill'][1]>=CUT

    # ------------------------------------------------------------ screens
    def owns(self,at):return at in ('imoveis','venda','aluguel') or at[:2]=='i_'
    def back(self,name,at):return 'perfil' if at=='imoveis' else 'imoveis'

    def market(self,name):
        out=[]
        for k,e in self.d.items():
            i=int(k);l=self.lot(i)
            if l['owner'] in ('',name) or e['tenant'] or not (e['sale'] or e['rent']):continue
            out.append([f'i_{i}',f"Lote {i+1:02d} • {l['owner']}",f"{e['sale']} EC" if e['sale'] else f"{e['rent']} EC por dia"])
        return out

    def screen(self,name,at):
        u=self.user(name)
        i,live=self.owned(name),self.home(name)
        if at[:2]=='i_':
            k=int(at[2:]);e,l=self.of(k),self.lot(k)
            if l['owner'] in ('',name) or e['tenant'] or not (e['sale'] or e['rent']):return 'Imóvel','Este anúncio saiu do ar.',[]
            note=f"Casa de {l['owner']}, com {len(l['furn'])} móveis. Contas de cerca de {self.cost(k)} EC por dia."
            rows=[['comprar_casa','Comprar a casa com os móveis',f"{e['sale']} EC"]] if e['sale'] else []
            if e['rent']:rows.append(['alugar_casa','Alugar e pegar a chave',f"{e['rent']} EC por dia"])
            return f'Lote {k+1:02d}',note,rows
        if at=='venda' and i>=0:
            v=self.value(i)
            return 'Vender a casa',f'Sua casa vale {v} EC. Quem comprar fica com os móveis.',[['v_'+k,t,f'{round(v*m)} EC'] for k,(m,t) in SALES.items()]+[['v_cidade','Vender agora para a prefeitura',f'{round(v*CITY)} EC']]
        if at=='aluguel' and i>=0:
            v=self.value(i)
            return 'Alugar a casa','Enquanto estiver alugada, a chave fica com o inquilino. Sem jogador interessado, um morador da cidade aluga depois de um tempo.',[['r_'+k,t,f'{round(v*m)} EC por dia'] for k,(m,t) in RENTS.items()]
        rows=[]
        notes=[]
        if live>=0:
            owed,days,left,auto=u['bill']
            notes.append(f'Você mora no lote {live+1:02d}. '+(f'Contas atrasadas: {owed} EC.'+(' A luz foi cortada!' if days>=CUT else '') if owed else f'Contas em dia: cerca de {self.cost(live)} EC por dia.'))
            if owed:rows.append(['pagar','Pagar luz e água',f'{owed} EC'])
            rows.append(['auto','Pagar as contas sozinho','Sim' if auto else 'Não'])
        if live>=0 and live!=i:rows.append(['sair_casa','Devolver a chave',f"{self.of(live)['rent']} EC por dia"])
        if i>=0 and self.lot(i)['step']>=5:
            e=self.of(i)
            if e['tenant']:
                notes.append(f"{e['tenant'].lstrip('~')} aluga a sua casa por {e['rent']} EC por dia.")
                rows.append(['despejar','Encerrar o aluguel',''])
            elif e['sale'] or e['rent']:rows.append(['tirar','Tirar o anúncio',f"{e['sale'] or e['rent']} EC"])
            else:rows+=[['venda','Vender a casa',f'Vale {self.value(i)} EC'],['aluguel','Alugar para alguém','']]
        room=8-len(rows)
        rows+=self.market(name)[:room]
        return 'Imóveis',' '.join(notes) or ('Casas à venda e para alugar na cidade.' if rows else 'Nenhuma casa anunciada agora. Compre um terreno ou volte mais tarde.'),rows

    # ------------------------------------------------------------ actions
    def clear(self,i):self.d[str(i)]=dict(sale=0,rent=0,tenant='',due=DAY,wait=0.0)
    def busy(self,i):
        l=self.lot(i)
        return bool(l['job'] or l['due']) or any(self.w.life.home(q)==i and (q['fit'] or q['busy']>0 or q['shift'] or q['scene'] or q['task']) for q in self.w.online.values())

    def act(self,name,at,what):
        p,u=self.w.online[name],self.user(name)
        i,live=self.owned(name),self.home(name)
        if what in ('venda','aluguel') or what[:2]=='i_':
            p['phone']=what
            return ''
        if what=='pagar':
            if not self.w.life.pay(u,u['bill'][0]):return 'Saldo insuficiente.'
            u['bill'][:2]=[0,0]
            return 'Contas pagas. A luz está ligada.'
        if what=='auto':
            u['bill'][3]=not u['bill'][3]
            return ''
        if what=='sair_casa':
            owner=self.lot(live)['owner']
            self.clear(live)
            self.write(owner,f'{name} devolveu a chave da sua casa.')
            return 'Chave devolvida.'
        if at[:2]=='i_':
            k=int(at[2:]);e,l=self.of(k),self.lot(k)
            seller=l['owner']
            if what=='alugar_casa':
                if live>=0:return 'Você já tem onde morar.'
                if not self.w.life.pay(u,e['rent']):return 'Saldo insuficiente.'
                self.user(seller)['cash']+=e['rent']
                e.update(tenant=name,sale=0,due=DAY)
                p['phone']='imoveis'
                self.write(seller,f'{name} alugou a sua casa.')
                self.w.town.report(f'{name} alugou a casa de {seller}')
                return f'A chave do lote {k+1:02d} é sua!'
            if i>=0:return 'Você já tem um terreno.'
            if live>=0:return 'Devolva a chave da casa alugada primeiro.'
            if self.busy(k):return 'A casa está em uso agora. Tente daqui a pouco.'
            price=e['sale']
            if not self.w.life.pay(u,price):return f"Faltam {price-u['cash']} EC."
            self.user(seller)['cash']+=price
            l['owner']=name
            self.clear(k)
            p['phone']='imoveis'
            self.write(seller,f'{name} comprou a sua casa: +{price} EC.')
            self.w.town.report(f'{name} comprou a casa de {seller}')
            return 'A casa é sua, com tudo dentro!'
        if i<0 or self.lot(i)['step']<5:return ''
        e=self.of(i)
        if what=='despejar':
            who=e['tenant']
            self.clear(i)
            self.write(who,f'{name} encerrou o seu aluguel.')
            return 'Aluguel encerrado. A casa voltou para você.'
        if e['tenant']:return ''
        if what=='tirar':
            self.clear(i)
            return 'Anúncio retirado.'
        if self.lot(i)['floors']>1:return 'Um prédio com inquilinos não pode ser vendido nem alugado inteiro.'
        if what=='v_cidade':
            if self.busy(i):return 'A casa está em uso agora. Tente daqui a pouco.'
            price=round(self.value(i)*CITY)
            u['cash']+=price
            self.clear(i)
            self.lot(i).update(owner='',step=0,job='',worker=[],style=0,work=0,furn=[],floors=1,locked=False,paid=-1,plan=0,put={},draw=[],stock=0,due=[],open=[0])
            p['phone']='imoveis'
            self.w.town.report(f'{name} vendeu a casa para a prefeitura')
            return f'Casa vendida • +{price} EC.'
        v,k=self.value(i),what[2:]
        if what[:2]=='v_' and k in SALES:e.update(sale=round(v*SALES[k][0]),rent=0,wait=0.0)
        elif what[:2]=='r_' and k in RENTS:e.update(rent=round(v*RENTS[k][0]),sale=0,wait=0.0)
        else:return ''
        p['phone']='imoveis'
        return 'Anúncio no ar! Toda a cidade pode ver.'

    # ------------------------------------------------------------ time
    def advance(self,dt):
        for i,l in enumerate(self.w.data['lots']):
            e=self.d.get(str(i))
            if not e or not (e['tenant'] or e['rent']):continue
            owner=l['owner']
            if owner not in self.w.data['accounts'] or l['step']<5:
                self.clear(i)
                continue
            who=e['tenant']
            if not who:
                if owner not in self.w.online:continue
                e['wait']+=dt
                # An expensive house waits longer for somebody.
                if e['wait']>WAIT*(e['rent']/max(1,self.value(i)*.03))**2:
                    from life import NAMES
                    e.update(tenant='~'+NAMES[27+i%13],due=DAY)
                    self.write(owner,f"{NAMES[27+i%13]} alugou a sua casa por {e['rent']} EC por dia.")
                continue
            if who[0]=='~':
                if owner not in self.w.online:continue
                e['due']-=dt
                if e['due']<=0:
                    e['due']=DAY
                    self.user(owner)['cash']+=e['rent']
                    self.write(owner,f"Aluguel recebido: +{e['rent']} EC.")
                continue
            if who not in self.w.data['accounts']:
                self.clear(i)
                continue
            if who not in self.w.online:continue
            e['due']-=dt
            if e['due']>0:continue
            u=self.user(who)
            if self.w.life.pay(u,e['rent']):
                e['due']=DAY
                self.user(owner)['cash']+=e['rent']
                self.write(who,f"Aluguel pago: -{e['rent']} EC.")
                self.write(owner,f"{who} pagou o aluguel: +{e['rent']} EC.")
            elif e['due']+dt>0:self.write(who,f"Você não tem {e['rent']} EC para o aluguel. Pague em 10 minutos ou perde a chave.")
            elif e['due']<-600:
                self.clear(i)
                self.write(who,'O contrato acabou por falta de pagamento.')
                self.write(owner,f'{who} não pagou e devolveu a sua casa.')
        for name in self.w.online:
            i=self.home(name)
            if i<0:continue
            u=self.user(name)
            b=u['bill']
            b[2]-=dt
            if b[2]>0:continue
            b[2]=DAY
            b[0]+=round(self.cost(i)*(.3 if u.get('solar') else 1))
            if b[3] and self.w.life.pay(u,b[0]):
                self.write(name,f'Luz e água pagas: -{b[0]} EC.')
                b[:2]=[0,0]
            else:
                b[1]+=1
                b[0]=min(b[0],400)
                self.write(name,'A luz e a água da sua casa foram cortadas. Pague em Perfil, no celular.' if b[1]>=CUT else f'Chegou a conta de luz e água: {b[0]} EC. Pague em Perfil, no celular.')
