"""Bank, college, city works, sanitation, newspaper and house parties.

Everything here lives in submenus of the shop or home panel (p['tab']).
Deadlines and interest count connected time only: one city day is DAY seconds.
"""
import math,random
from plan import KINDS,STORES,LOTS

DAY=3600
# submenu: shop kind that has it, label, detail
TABS={'banco':('office','Banco','Poupança e crédito'),'prefeitura':('office','Prefeitura','Obras e mutirão'),
      'faculdade':('books','Faculdade','Aulas e diploma'),'jornal':('books','Ler o jornal','Grátis')}
YIELD,YIELD_MAX=.02,60          # savings, per city day
LOANS={300:0,900:1}             # value: diploma required
COST,PARTS,FINE,FINE_MAX=.10,5,.05,.30
CLASS=60
DIPLOMAS=['Sem diploma','Técnico','Superior','Especialização']
POINTS=[4,6,8]                  # study points for the next diploma
BONUS=.08                       # pay per diploma
# id: name, cost, sanitation gained, lasting effect
WORKS={
    'reciclagem':('Central de reciclagem',600,8,'Garis ganham 25% a mais'),
    'arvores':('Mil árvores nas ruas',900,10,'A cidade suja mais devagar'),
    'posto':('Posto de saúde',1200,4,'Consulta pela metade'),
    'esgoto':('Tratamento de esgoto',1500,14,'Menos risco de doença'),
    'solar':('Usina solar',2000,12,'Carros poluem a metade'),
}
GIVE=100
LIMIT=8.0                       # how much one player changes sanitation per city day
RISKY,PATIENCE=60,2*DAY         # dirt level and time before anybody can get sick
PARTY,PARTY_TIME=120,75

class Town:
    def __init__(self,world):
        self.w=world
        self.random=random.Random()
        t=self.t=world.data.setdefault('town',{})
        for k,v in (('dirt',35.0),('bad',0.0),('works',{}),('news',[])):t.setdefault(k,v)
        self.parties={}

    def setup(self,u):
        for k,v in (('savings',0),('grow',0.0),('loan',None),('diploma',0),('study',0),('sick',False),('effect',[-1,0.0]),('party',-1)):u.setdefault(k,v)

    # ----------------------------------------------------------------- shared
    def day(self):return self.w.mobility.routine.day()
    def built(self,k):return self.t['works'].get(k,0)>=WORKS[k][1]
    def bonus(self,u):return (1+BONUS*u['diploma'])*self.w.data['rules']['pay']*self.w.election.wage()

    def report(self,text):
        """Newest first. The newspaper shows eight."""
        self.t['news']=[[self.day()+1,text]]+self.t['news'][:7]

    def dirty(self,name,amount):
        """A player pollutes (+) or cleans (-), up to LIMIT per city day each way in total."""
        e=self.w.data['accounts'][name]['effect']
        if e[0]!=self.day():e[:]=[self.day(),0.0]
        amount=max(-LIMIT-e[1],min(LIMIT-e[1],amount))
        e[1]+=amount
        self.t['dirt']=max(0,min(100,self.t['dirt']+amount))

    # ------------------------------------------------------------------ menus
    def links(self,kind):return [[k,label,detail] for k,(where,label,detail) in TABS.items() if where==kind]

    def menu(self,name,i):
        """Submenu of shop i, or None when the main menu should show."""
        tab=self.w.online[name]['tab']
        if tab not in TABS or TABS[tab][0]!=KINDS[i]:return None
        title,rows=self.page(name,tab)
        return dict(id=f's{i}',title=title,hint='Serviços',rows=rows[:8]+[['sair_tab','Voltar','']])

    def page(self,name,tab):
        """Title and rows of a submenu, also used by the phone."""
        p,u=self.w.online[name],self.w.data['accounts'][name]
        rows=[]
        if tab=='banco':
            title=f"Banco • {u['savings']} EC guardados"
            rows=[['dep_100','Guardar 100 EC','Rende 2% ao dia'],['dep_tudo','Guardar tudo',f"{u['cash']} EC"]]
            if u['savings']:rows+=[['sac_100','Retirar 100 EC',''],['sac_tudo','Retirar tudo',f"{u['savings']} EC"]]
            loan=u['loan']
            if loan:
                rows.append(['parcela','Pagar a parcela',f"{min(loan['part'],loan['left'])} EC • {max(1,math.ceil(loan['time']/60))} min"])
                rows.append(['quitar','Quitar a dívida',f"{loan['left']} EC"])
            else:
                for v,need in LOANS.items():
                    rows.append([f'emp_{v}',f'Empréstimo de {v} EC',f'{PARTS}x de {round(v*(1+COST)/PARTS)} EC' if u['diploma']>=need else 'Exige Técnico'])
            rows.append(['bolsa','Bolsa de valores','Ações'])
        elif tab=='prefeitura':
            title=f"Prefeitura • saneamento {round(100-self.t['dirt'])}%"
            for k,(label,cost,_,_) in WORKS.items():
                rows.append([f'obra_{k}',label,'Pronta' if self.built(k) else f"{self.t['works'].get(k,0)}/{cost} EC"])
            rows.insert(0,self.w.election.row())
            if not p['gig'] and not p['cop']:rows.append(['mutirao','Mutirão de limpeza','Voluntário'])
        elif tab=='faculdade':
            d=u['diploma']
            title='Faculdade • '+DIPLOMAS[d]
            if d<len(POINTS):rows.append(['aula',f'Aula: {DIPLOMAS[d+1]} ({u["study"]}/{POINTS[d]})',f'{CLASS} EC'])
            rows.append(['info_diploma','Bônus atual no salário',f'+{round(BONUS*d*100)}%'])
        else:
            title='Jornal de Porto Aurora'
            rows=[['info_noticia',text,f'Dia {day}'] for day,text in self.t['news']] or [['info_noticia','Nenhuma novidade por enquanto','']]
        return title,rows

    def act(self,name,what,kind,i):
        """Runs a row from here. Returns None when the id belongs to another module."""
        p,u=self.w.online[name],self.w.data['accounts'][name]
        life=self.w.life
        if kind=='home':return self.party(name,p,u,i) if what=='festa' else None
        if kind!='shop':return None
        if what in TABS and TABS[what][0]==KINDS[i]:
            p['tab']=what
            return ''
        tab=p['tab']
        if tab not in TABS or TABS[tab][0]!=KINDS[i]:return None
        if what=='sair_tab':
            p['tab']=''
            return ''
        # Only rows on screen are accepted.
        if what not in [r[0] for r in self.menu(name,i)['rows']]:return None
        if what.startswith('info_'):return ''
        if tab=='banco':
            if what=='bolsa':
                p['tab']=''
                why=self.w.phone.refuse(name)
                if not why:p['phone']='bolsa'
                return why
            return self.bank(u,what)
        if tab=='prefeitura':
            if what=='eleicao':
                p['tab']=''
                why=self.w.phone.refuse(name)
                if not why:p['phone']='eleicao'
                return why
            if what=='mutirao':
                p['tab']=''
                return self.w.gigs.start(name,'mutirao',i)
            return self.donate(name,u,what[5:])
        if what=='aula':
            if min(u['needs'][0],u['needs'][1],u['needs'][2])<12:return 'Você está sem forças. Coma, beba ou durma antes.'
            if not life.pay(u,CLASS):return 'Saldo insuficiente.'
            p['tab']=''
            life.start(p,'aula',i,4,1+u['diploma'])
            return 'Aula começando. Responda às perguntas.'
        return ''

    # ------------------------------------------------------------------- bank
    def bank(self,u,what):
        if what.startswith('dep_'):
            v=u['cash'] if what=='dep_tudo' else 100
            if v<1 or v>u['cash']:return 'Saldo insuficiente.'
            u['cash']-=v
            u['savings']+=v
            return f'{v} EC guardados na poupança.'
        if what.startswith('sac_'):
            v=u['savings'] if what=='sac_tudo' else min(100,u['savings'])
            u['savings']-=v
            u['cash']+=v
            return f'{v} EC retirados.'
        if what.startswith('emp_'):
            v=int(what[4:])
            if u['loan']:return ''
            if u['diploma']<LOANS[v]:return 'Este crédito exige diploma Técnico. Estude na Faculdade.'
            total=round(v*(1+COST))
            u['loan']=dict(left=total,part=math.ceil(total/PARTS),time=float(DAY),fined=0,limit=round(total*FINE_MAX))
            u['cash']+=v
            return f'Crédito de {v} EC. Pague uma parcela por dia.'
        loan=u['loan']
        v=loan['left'] if what=='quitar' else min(loan['part'],loan['left'])
        if u['cash']<v:return f"Faltam {v-u['cash']} EC."
        u['cash']-=v
        loan['left']-=v
        if loan['left']<=0:
            u['loan']=None
            return 'Dívida quitada. Obrigado!'
        loan['time']=float(DAY)
        return f"Parcela paga. Faltam {loan['left']} EC."

    # ------------------------------------------------------------- city works
    def donate(self,name,u,k):
        label,cost,gain,effect=WORKS[k]
        if self.built(k):return f'{label}: {effect.lower()}.'
        have=self.t['works'].get(k,0)
        v=min(GIVE,cost-have)
        if not self.w.life.pay(u,v):return 'Saldo insuficiente.'
        self.t['works'][k]=have+v
        self.w.life.add(u,{4:3,5:3})
        if not self.built(k):return f'{v} EC para {label}. Faltam {cost-have-v} EC.'
        self.t['dirt']=max(0,self.t['dirt']-gain)
        self.report('Inaugurada: '+label)
        return f'{label} pronta! {effect}.'

    # ---------------------------------------------------------------- college
    def finish(self,name,score):
        u=self.w.data['accounts'][name]
        self.w.life.add(u,{0:-4,1:-4,2:-6,4:-5,5:4})
        gain=2 if score>=6 else 1 if score>=2 else 0
        if not gain:return 'Você se distraiu na aula. Tente outra vez.'
        u['study']+=gain
        need=POINTS[u['diploma']]
        if u['study']<need:return f"Aula concluída: {u['study']} de {need} para {DIPLOMAS[u['diploma']+1]}."
        u['study']=0
        u['diploma']+=1
        title=DIPLOMAS[u['diploma']]
        self.report(f'{name} se formou: {title}')
        return f'Diploma: {title}! Seus trabalhos pagam {round(BONUS*100)}% a mais.'

    # ------------------------------------------------------------------ party
    def party(self,name,p,u,i):
        lot=self.w.data['lots'][i]
        if self.w.estate.resident(i)!=name or p['level']:return ''
        if u['party']==self.day():return 'Uma festa por dia. Os vizinhos agradecem!'
        if not self.w.life.pay(u,PARTY):return 'Saldo insuficiente.'
        u['party']=self.day()
        self.parties[i]=float(PARTY_TIME)
        self.report(f'Festa na casa de {name}')
        r=self.w.mobility.routine
        friends=sorted((k for k in range(27) if u['friends'].get(str(k),0)>=20),key=lambda k:-u['friends'][str(k)])
        guest=next((k for k in friends if not r.invite(k,name)),-1)
        from life import NAMES
        return 'A festa começou!'+(f' {NAMES[guest]} vem aí.' if guest>=0 else ' Chame quem estiver por perto.')

    # ------------------------------------------------------------------- time
    def advance(self,dt):
        t=self.t
        t['dirt']=min(100,t['dirt']+dt*3/DAY*(.5 if self.built('arvores') else 1))
        t['bad']=min(PATIENCE*1.5,t['bad']+dt) if t['dirt']>RISKY else max(0,t['bad']-2*dt)
        for i in list(self.parties):
            self.parties[i]-=dt
            if self.parties[i]<=0:del self.parties[i]
        for name,p in self.w.online.items():
            u=self.w.data['accounts'][name]
            text=''
            if p['car']>=0 and abs(self.w.mobility.fleet[p['car']].speed)>1:
                self.dirty(name,dt*.004*(.5 if self.built('solar') else 1))
            if self.parties and p['car']<0 and not p['level'] and self.w.life.home(p) in self.parties:
                self.w.life.add(u,{4:.6*dt,5:.6*dt})
            if u['savings']:
                u['grow']+=dt
                if u['grow']>=DAY:
                    u['grow']-=DAY
                    v=min(YIELD_MAX,round(u['savings']*YIELD))
                    u['savings']+=v
                    if v:text=f'A poupança rendeu {v} EC.'
            loan=u['loan']
            if loan:
                loan['time']-=dt
                if loan['time']<=0:
                    loan['time']=float(DAY)
                    v=min(math.ceil(loan['part']*FINE),loan['limit']-loan['fined'])
                    loan['fined']+=v
                    loan['left']+=v
                    text='Parcela atrasada'+(f': multa de {v} EC.' if v else '.')+' Pague no banco ou pelo celular.'
            if t['bad']>=PATIENCE and not u['sick'] and self.random.random()<dt/1800*(.5 if self.built('esgoto') else 1):
                u['sick']=True
                text='Você adoeceu com a sujeira da cidade. Vá a uma clínica.'
            if text:p.update(msg=text,seq=p['seq']+1)

    def snapshot(self):return dict(clean=round(100-self.t['dirt']))
