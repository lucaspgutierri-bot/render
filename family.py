"""Love and family, on the phone (screen 'familia'): dating, engagement, wedding, adoption and a letter from an aunt.

Love with the residents of the city, who are all adults. Between two players it is in couple.py, only for whoever
turned it on. u['love'] = None or dict(k resident, stage 0 to 2, v feelings 0 to 100,
wait seconds until the next treat, day). u['kid'] = None or dict(name, food, fun, study, grade, wait).
The child lives at home and walks in the city with the parent; couple.py takes it home before any danger.
"""
import math,random
from plan import CENTRES

DAY=3600.0
STAGES=['Namoro','Noivado','Casamento']
NEED={1:55,2:80}                # feelings needed for each step
RING,WEDDING,ADOPTION=300,450,200
TREATS={'recado':('Mandar um recado carinhoso',0,5),'flores':('Mandar flores',30,11),'jantar':('Convidar para jantar em casa',45,18)}
KIDS=['Duda','Gael','Bia','Léo','Manu','Theo']
CARE={'comida':('Fazer o lanche',12,'food',45),'brincar':('Brincar junto',0,'fun',40),'licao':('Ajudar na lição',0,'study',10)}
HOME_PAY=45                     # what the wife or husband brings home per day
AUNT=600

class Family:
    def __init__(self,world):
        self.w=world
        self.random=random.Random()

    def setup(self,u):
        for k,v in (('love',None),('kid',None),('aunt',0)):u.setdefault(k,v)
    def enter(self,p):pass
    def user(self,name):return self.w.data['accounts'][name]
    def owns(self,at):return at in ('familia','adotar','tia')
    def back(self,name,at):return 'perfil' if at=='familia' else 'familia'
    def name(self,k):
        from life import NAMES
        return NAMES[k]
    def taken(self,k):return next((n for n,a in self.w.data['accounts'].items() if (a.get('love') or {}).get('k')==k),'')

    def contact(self,name,k):
        """The row in the page of a contact."""
        u=self.user(name)
        if u['love']:return [['familia','Ver o relacionamento',STAGES[u['love']['stage']]]] if u['love']['k']==k else []
        v=u['friends'].get(str(k),0)
        return [['namorar','Pedir em namoro','' if v>=60 else 'A partir de 60 de amizade']]

    def propose(self,name,k):
        u=self.user(name)
        if u['small']:return ''
        if u['love'] or u['par']:return 'Você já está em um relacionamento.'
        if u['friends'].get(str(k),0)<60:return 'Vocês precisam ser mais próximos.'
        if self.taken(k):return f'{self.name(k)}: Fico feliz, mas eu já tenho alguém.'
        if self.random.random()>.45+u['friends'][str(k)]/200:
            u['friends'][str(k)]-=8
            return f'{self.name(k)}: Gosto muito de você, mas agora prefiro a amizade.'
        u['love']=dict(k=k,stage=0,v=30.0,wait=0.0,day=0.0)
        self.w.life.add(u,{4:15,5:25})
        return f'{self.name(k)}: Sim! Estava esperando você perguntar.'

    # ------------------------------------------------------------ screens
    def screen(self,name,at):
        u=self.user(name)
        if u['small']:return self.w.growing.screen(name,'infancia')
        love,kid=u['love'],u['kid']
        if at=='tia':return 'Carta do cartório',f'Sua tia-avó Zulmira mudou para o interior e deixou {AUNT} EC no seu nome, com um bilhete: "Use bem, ou ajude quem precisa."',[['aceitar','Ficar com a herança',f'+{AUNT} EC'],['doar','Doar para as obras da cidade','Boa fama']]
        if at=='adotar':return 'Adoção','A criança mora na sua casa e você cuida dela pelo celular: comida, carinho e escola.',[['k_'+n,n,f'{ADOPTION} EC'] for n in KIDS]
        rows,notes=[],[]
        if love:
            who=self.name(love['k'])
            notes.append(f"{STAGES[love['stage']]} com {who} • carinho {round(love['v'])}/100.")
            if love['wait']>0:notes.append(f"{who} ainda está sorrindo do último agrado.")
            else:rows+=[['t_'+k,t,f'{c} EC' if c else ''] for k,(t,c,_) in TREATS.items()]
            if love['stage']<2:
                n=love['stage']+1
                rows.append(['pedir',['Pedir em casamento','Casar na praça'][love['stage']],f'{[RING,WEDDING][love["stage"]]} EC' if love['v']>=NEED[n] else f'Carinho {NEED[n]}'])
            rows.append(['terminar','Terminar' if love['stage']<2 else 'Pedir o divórcio',''])
        elif not u['par']:notes.append('Você está solteiro. Faça amizade com os moradores e peça alguém em namoro na página do contato.')
        if kid:
            notes.append(f"{kid['name']} • {kid['grade']}º ano • fome {round(kid['food'])} • alegria {round(kid['fun'])}.")
        elif self.w.estate.home(name)>=0:rows.append(['adotar','Adotar uma criança',f'{ADOPTION} EC'])
        rows=self.w.couple.rows(name)+rows
        if u['aunt']==1:rows.insert(0,['tia','Abrir a carta do cartório','Nova'])
        return 'Família','\n'.join(notes),rows[:7]+[self.w.growing.row(name)]

    # ------------------------------------------------------------ actions
    def act(self,name,at,what):
        p,u=self.w.online[name],self.user(name)
        love,kid=u['love'],u['kid']
        life=self.w.life
        if u['small']:return self.w.growing.act(name,'infancia',what)
        if what=='infancia':
            p['phone']=what
            return ''
        if what in ('tia','adotar'):
            p['phone']=what
            return ''
        text=self.w.couple.family(name,what)
        if text is not None:return text
        if at=='tia':
            if u['aunt']!=1:return ''
            u['aunt']=2
            p['phone']='familia'
            if what=='aceitar':
                u['cash']+=AUNT
                return f'Herança recebida • +{AUNT} EC'
            t=self.w.town
            from town import WORKS
            left=AUNT
            for k,(_,cost,*_) in WORKS.items():
                # The last coin of each work is left for whoever wants to open it.
                v=max(0,min(left,cost-1-t.t['works'].get(k,0)))
                if v:t.t['works'][k]=t.t['works'].get(k,0)+v
                left-=v
            life.add(u,{4:30,5:40})
            t.report(f'{name} doou a herança para as obras da cidade')
            return 'A cidade inteira agradece!'
        if at=='adotar':
            if kid or self.w.estate.home(name)<0:return 'É preciso ter uma casa.'
            if not life.pay(u,ADOPTION):return 'Saldo insuficiente.'
            u['kid']=dict(name=what[2:],food=70.0,fun=70.0,study=0,grade=1,wait=0.0)
            p['phone']='familia'
            self.w.town.report(f'A família de {name} cresceu')
            return f'{what[2:]} chegou em casa! Cuide bem.'
        if what[:2]=='f_':
            t,cost,key,gain=CARE[what[2:]]
            if self.w.estate.home(name)<0:return 'É preciso ter uma casa.'
            if not life.pay(u,cost):return 'Saldo insuficiente.'
            kid[key]=min(100,kid[key]+gain*(.5 if key=='study' and kid['fun']<30 else 1))
            kid['wait']=45.0
            life.add(u,{4:5,5:8})
            if kid['study']<100:return {'food':'Que lanche gostoso!','fun':'De novo! De novo!','study':'Agora eu entendi!'}[key]
            kid['study']=0
            kid['grade']+=1
            return f"{kid['name']} passou para o {kid['grade']}º ano!"
        if not love:return ''
        who=self.name(love['k'])
        if what[:2]=='t_':
            t,cost,gain=TREATS[what[2:]]
            if love['wait']>0:return ''
            if what=='t_jantar':
                why=self.w.mobility.routine.invite(love['k'],name)
                if why:return f'{who}: {why}'
            if not life.pay(u,cost):return 'Saldo insuficiente.'
            love['v']=min(100,love['v']+gain)
            love['wait']=90.0
            life.add(u,{4:6,5:10})
            return f'{who}: '+self.random.choice({'t_recado':['Li três vezes. Que lindo!','Você me fez sorrir no trabalho.'],'t_flores':['São as minhas favoritas!','A casa ficou perfumada!'],'t_jantar':['Já estou indo! Levo a sobremesa.','Chego daqui a pouco!']}[what])
        if what=='pedir':
            n=love['stage']+1
            if love['v']<NEED[n]:return f'Ainda é cedo. Chegue a {NEED[n]} de carinho.'
            if n==2 and min(math.hypot(p['x']-x,p['z']-z) for x,z in CENTRES)>26:return 'O casamento é na praça. Vá até lá.'
            if not life.pay(u,[RING,WEDDING][n-1]):return 'Saldo insuficiente.'
            love['stage']=n
            life.add(u,{4:30,5:40})
            if n==1:
                self.w.town.report(f'{name} e {who} estão noivos')
                return f'{who}: Sim! Mil vezes sim!'
            p['phone']=None
            p.update(gesture='dancar',duration=20.0)
            self.w.mobility.emit('bell',p['x'],p['z'],1)
            for n2,q in self.w.online.items():
                if n2!=name:self.w.crime.tell(n2,f'{name} e {who} acabaram de se casar na praça!')
            if not self.w.events.now:self.w.events.open('show')
            self.w.town.report(f'{name} e {who} se casaram na praça')
            return f'Casados! A cidade toda comemora com você e {who}.'
        if what=='terminar':
            if love['stage']==2:
                part=u['cash']//5
                u['cash']-=part
                extra=f' O acordo custou {part} EC.'
            else:extra=''
            u['love']=None
            u['friends'][str(love['k'])]=max(0,u['friends'].get(str(love['k']),0)-35)
            life.add(u,{4:-20,5:-15})
            return f'Você e {who} seguiram caminhos diferentes.'+extra
        return ''

    # ------------------------------------------------------------ time
    def advance(self,dt):
        for name in list(self.w.online):
            u=self.user(name)
            love,kid=u['love'],u['kid']
            tell=lambda text:self.w.crime.tell(name,text)
            if u['aunt']==0 and sum(u['jobs'].values())>=240:
                u['aunt']=1
                tell('Chegou uma carta do cartório. Veja em Perfil, Família.')
            if love:
                love['wait']=max(0,love['wait']-dt)
                love['v']=max(0,love['v']-dt*(14 if love['stage']<2 else 8)/DAY)
                love['day']+=dt
                if love['v']<=0:
                    who=self.name(love['k'])
                    u['love']=None
                    tell(f'{who} terminou com você: "Você sumiu. Melhor cada um seguir seu caminho."')
                elif love['day']>=DAY:
                    love['day']=0.0
                    if love['stage']==2 and love['v']>=25:
                        u['cash']+=HOME_PAY
                        self.w.life.add(u,{4:10,5:20})
                        tell(f"{self.name(love['k'])} ajudou nas contas da casa: +{HOME_PAY} EC.")
            if kid:
                before=min(kid['food'],kid['fun'])
                kid['wait']=max(0,kid['wait']-dt)
                kid['food']=max(0,kid['food']-dt*45/DAY)
                kid['fun']=max(0,kid['fun']-dt*35/DAY)
                now=min(kid['food'],kid['fun'])
                if before>=20>now:tell(f"{kid['name']} está com "+('fome.' if kid['food']<20 else 'saudade de você.')+' Veja em Família.')
                # Nobody is taken away: a child without care stays with a grandmother until the player looks after it.
