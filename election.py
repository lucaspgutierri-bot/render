"""The mayor of Porto Aurora: campaign, vote and office. Everything happens on the phone (screen 'eleicao').

data['city_hall'] keeps it: phase ('campanha' or 'governo'), left (connected seconds), cands {name: programme},
sup {resident: candidate}, votes {player: candidate}, asked {player: [residents]}, mayor, plan, chest.
The 40 residents vote for whoever convinced them, and each player counts as WEIGHT residents.
Two candidates of the city always run, so an election never depends on how many people are playing.
"""
import math,random
from plan import CENTRES

CAMPAIGN,TERM,DAY=45*60.0,4*3600.0,3600.0
WEIGHT,FEE,POSTER,RALLY=3,100,40,150
SALARY,INCOME=120,400          # per city day: the mayor's and what the town hall collects
# id: name, what it does while the mayor governs with it
PLANS={
    'salario':('Trabalho valorizado','Todo trabalho paga 10% a mais'),
    'saude':('Saúde para todos','Consulta grátis na clínica'),
    'limpeza':('Cidade limpa','A cidade se limpa sozinha todo dia'),
    'festas':('Cidade em festa','Mais eventos com prêmio'),
    'verde':('Cidade verde','Fábrica sem filtro paga multa todo dia e as árvores limpam mais')}
CITY={'Dona Célia':'limpeza','Seu Nélson':'salario'}
SPEND={'limpar':('Equipe de limpeza',200),'show':('Show na praça',300),'obra':('Verba para a próxima obra',250)}

class Election:
    def __init__(self,world):
        self.w=world
        self.random=random.Random()
        self.e=world.data.setdefault('city_hall',dict(phase='campanha',left=CAMPAIGN,cands={},sup={},votes={},asked={},rally=[],posters={},mayor='',plan='',chest=0,opinion={},turn=0))
        if not self.e['cands'] and self.e['phase']=='campanha':self.call()
        self.tick=60.0
        self.party=DAY/2
        self.pay_in=DAY

    def setup(self,u):pass
    def enter(self,p):pass
    def user(self,name):return self.w.data['accounts'][name]

    def call(self):
        """A new campaign opens."""
        self.e.update(phase='campanha',left=CAMPAIGN,cands=dict(CITY),sup={},votes={},asked={},rally=[],posters={})

    # ------------------------------------------------------------ effects read by the other modules
    def rules(self,plan):return bool(self.e['mayor']) and self.e['plan']==plan      # also during the next campaign
    def wage(self):return 1.1 if self.rules('salario') else 1.0

    # ------------------------------------------------------------ counting
    def polls(self):
        count={c:0 for c in self.e['cands']}
        for c in self.e['sup'].values():
            if c in count:count[c]+=1
        return count
    def undecided(self):return [k for k in range(40) if str(k) not in self.e['sup']]
    def tell(self,text):
        for n in self.w.online:self.w.crime.tell(n,text)

    def charm(self,name,k):
        """Chance of convincing resident k."""
        u=self.user(name)
        chance=.42+u['friends'].get(str(k),0)/220+min(.15,u.get('fas',0)/200)-min(.3,.08*u['ficha'])
        if list(PLANS)[k%len(PLANS)]==self.e['cands'][name]:chance+=.22
        return max(.05,min(.95,chance-(.30 if str(k) in self.e['sup'] else 0)))

    def ask(self,name):
        """Asks everybody around for their vote. Each resident listens once to each candidate."""
        p=self.w.online[name]
        heard=self.e['asked'].setdefault(name,[])
        near=[c for c in self.w.mobility.crowd if int(c.wire()[3])!=5 and math.hypot(c.x-p['x'],c.z-p['z'])<7 and self.e['sup'].get(str(c.i))!=name]
        if not near:return 'Chegue perto dos moradores na rua para pedir votos.'
        new=[c for c in near if c.i not in heard]
        if not new:return 'Estes moradores já ouviram você. Procure outros.'
        won=0
        for c in new[:4]:
            heard.append(c.i)
            if self.random.random()<self.charm(name,c.i):
                self.e['sup'][str(c.i)]=name
                won+=1
        self.w.life.add(self.user(name),{5:3})
        return f'{won} de {len(new[:4])} moradores vão votar em você!' if won else 'Desta vez ninguém se convenceu.'

    # ------------------------------------------------------------ the end of each phase
    def count(self):
        e=self.e
        total=self.polls()
        # Who had not decided goes with the wave, more or less.
        for _ in self.undecided():
            total[self.random.choices(list(total),[v+3 for v in total.values()])[0]]+=1
        for c in e['votes'].values():
            if c in total:total[c]+=WEIGHT
        win=max(total,key=lambda c:(total[c],self.random.random()))
        share=round(100*total[win]/max(1,sum(total.values())))
        e.update(phase='governo',left=TERM,mayor=win,plan=e['cands'][win],chest=300,opinion={},turn=e['turn']+1)
        text=f'{win} venceu a eleição com {share}% dos votos'
        self.w.town.report(text)
        self.tell(text+f". Programa: {PLANS[e['plan']][0]}.")
        self.w.save()

    def advance(self,dt):
        e=self.e
        if not self.w.online:return
        e['left']-=dt
        if e['mayor'] and e['mayor'] not in CITY and e['mayor'] not in self.w.data['accounts']:e.update(mayor='',plan='')
        if self.rules('limpeza'):self.w.town.t['dirt']=max(0,self.w.town.t['dirt']-dt*9/DAY)
        if self.rules('festas'):
            self.party-=dt
            if self.party<=0:
                self.party=DAY/2
                self.w.events.open(self.random.choice(['tesouro','show','chuva','corrida']))
        if e['phase']=='campanha':
            self.tick-=dt
            if self.tick<=0:
                # The candidates of the city also walk the streets.
                self.tick=self.random.uniform(70,130)
                free=self.undecided()
                if free:e['sup'][str(self.random.choice(free))]=self.random.choice(list(CITY))
            if e['left']<=0:self.count()
            return
        self.pay_in-=dt
        if self.pay_in<=0:
            self.pay_in=DAY
            e['chest']=min(3000,e['chest']+INCOME)
            if e['mayor'] in self.w.data['accounts']:
                self.user(e['mayor'])['cash']+=SALARY
                if e['mayor'] in self.w.online:self.w.crime.tell(e['mayor'],f'Salário de prefeito: +{SALARY} EC.')
            elif e['mayor'] in CITY and e['chest']>=600:self.spend('obra' if self.random.random()<.6 else 'limpar')
        against=sum(not v for v in e['opinion'].values())
        if len(e['opinion'])>=3 and against>=.7*len(e['opinion']) or e['left']<=0:
            early=e['left']>0
            self.call()
            self.w.town.report('A cidade pediu uma nova eleição' if early else 'Começou a campanha para a prefeitura')
            self.tell('Eleição para a prefeitura! Candidate-se ou escolha pelo celular, em Cidade.')

    def spend(self,k):
        from town import WORKS
        e,t=self.e,self.w.town
        label,cost=SPEND[k]
        if e['chest']<cost:return f"O cofre da prefeitura tem {e['chest']} EC. Esta ação custa {cost} EC."
        if k=='show' and not self.w.events.open('show'):return 'Já existe um evento na cidade.'
        if k=='obra':
            work=next((w for w in WORKS if not t.built(w)),None)
            if not work:return 'Todas as obras da cidade estão prontas.'
            v=min(cost,WORKS[work][1]-t.t['works'].get(work,0))
            t.t['works'][work]=t.t['works'].get(work,0)+v
            cost,label=v,'Verba para '+WORKS[work][0]
            if t.built(work):
                t.t['dirt']=max(0,t.t['dirt']-WORKS[work][2])
                label='Inaugurada: '+WORKS[work][0]
        if k=='limpar':t.t['dirt']=max(0,t.t['dirt']-15)
        e['chest']-=cost
        t.report('Prefeitura: '+label)
        return f"{label}. O cofre ficou com {e['chest']} EC."

    # ------------------------------------------------------------ the screen
    def row(self):
        """The line of the town hall that opens it."""
        return ['eleicao','Eleição para prefeito' if self.e['phase']=='campanha' else 'Prefeito: '+self.e['mayor'],self.clock()]
    def clock(self):
        m=max(1,math.ceil(self.e['left']/60))
        return f'{m} min' if m<90 else f'{round(m/60)} h'

    def screen(self,name):
        """title, note, rows"""
        e=self.e
        if e['phase']=='campanha':
            polls=self.polls()
            note=f'A votação fecha em {self.clock()}. '+(f"Seu voto: {e['votes'][name]}." if name in e['votes'] else 'Toque em um nome para votar.')
            rows=[['v:'+c,c,f"{PLANS[plan][0]} • {polls[c]} apoios"] for c,plan in sorted(e['cands'].items(),key=lambda t:-polls[t[0]])[:4]]
            if name in e['cands']:
                if 'v:'+name not in [r[0] for r in rows]:rows[-1]=['v:'+name,name,f'{polls[name]} apoios']
                rows+=[['pedir','Pedir votos a quem está perto','Grátis'],['cartaz','Espalhar cartazes',f"{POSTER} EC • {3-e['posters'].get(name,0)} restam"],['comicio','Fazer um comício na praça','Já feito' if name in e['rally'] else f'{RALLY} EC']]
            else:rows+=[['c:'+k,'Candidatar-se: '+v[0],f'{FEE} EC'] for k,v in PLANS.items()]
            return 'Eleição para prefeito',note,rows
        mine=e['mayor']==name
        yes=sum(e['opinion'].values())
        note=f"{PLANS[e['plan']][1]}. Aprovação: {round(100*yes/len(e['opinion'])) if e['opinion'] else 50}%. Nova eleição em {self.clock()}."
        if mine:
            rows=[['g:'+k,v[0],f'{v[1]} EC'] for k,v in SPEND.items()]+[['m:'+k,'Mudar para: '+v[0],''] for k,v in PLANS.items() if k!=e['plan']]
            return f"Gabinete • cofre {e['chest']} EC",note,rows
        return 'Prefeito: '+e['mayor'],note,[['aprovo','Aprovo o governo','Sua opinião' if e['opinion'].get(name)==1 else ''],['reprovo','Não aprovo','Sua opinião' if e['opinion'].get(name)==0 else '']]

    def act(self,name,what):
        e,u,p=self.e,self.user(name),self.w.online[name]
        if what not in [r[0] for r in self.screen(name)[2]]:return ''
        kind,_,arg=what.partition(':')
        if kind=='v':
            e['votes'][name]=arg
            return f'Seu voto vai para {arg}. Você pode mudar até o fim.'
        if kind=='c':
            if self.w.guard.muted(u):return 'Sua conta está com restrições e não pode se candidatar.'
            if self.w.crime.stars(name):return 'Resolva sua situação com a polícia antes.'
            if u['ficha']>3:return 'Sua ficha na polícia impede a candidatura.'
            if len(e['cands'])>=8:return 'Já há candidatos demais nesta eleição.'
            if not self.w.life.pay(u,FEE):return 'Saldo insuficiente.'
            e['cands'][name]=arg
            e['votes'][name]=name
            self.w.town.report(f'{name} é candidatura à prefeitura')
            return 'Candidatura registrada! Converse com os moradores e peça votos.'
        if kind=='pedir':return self.ask(name)
        if kind in ('cartaz','comicio'):
            cost=POSTER if kind=='cartaz' else RALLY
            if kind=='cartaz' and e['posters'].get(name,0)>=3:return 'Você já usou os três lotes de cartazes.'
            if kind=='comicio':
                if name in e['rally']:return 'Você já fez o seu comício.'
                if p['level'] or not any(math.hypot(p['x']-x,p['z']-z+14)<11 for x,z in CENTRES):return 'Vá até a fonte de uma praça para o comício.'
            if not self.w.life.pay(u,cost):return 'Saldo insuficiente.'
            free=self.undecided()
            self.random.shuffle(free)
            n=self.random.randint(1,3) if kind=='cartaz' else 4+min(4,sum(math.hypot(q['x']-p['x'],q['z']-p['z'])<14 for q in self.w.online.values()))
            for k in free[:n]:e['sup'][str(k)]=name
            if kind=='cartaz':e['posters'][name]=e['posters'].get(name,0)+1
            else:
                e['rally'].append(name)
                self.w.town.report(f'Comício de {name} reuniu a praça')
            return f'{len(free[:n])} moradores decidiram votar em você.'
        if kind in ('aprovo','reprovo'):
            e['opinion'][name]=int(kind=='aprovo')
            return 'Sua opinião foi registrada.'
        if e['mayor']!=name:return ''
        if kind=='g':return self.spend(arg)
        if kind=='m':
            if e['chest']<100:return 'Mudar o programa custa 100 EC do cofre.'
            e['chest']-=100
            e['plan']=arg
            self.w.town.report('Prefeitura muda: '+PLANS[arg][0])
            return PLANS[arg][1]+'.'
        return ''
