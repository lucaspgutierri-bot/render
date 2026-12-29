"""The court: trials with real people, and the detective work of the police.

Whoever is in prison may ask for one trial per arrest. For some seconds the city is called: a lawyer,
a prosecutor and five jurors go to the courthouse on their own feet. Empty chairs are taken by
residents. Both sides can only prove what really happened (u['autos'], written by the arrest): a
claim that the record does not support is refused by the judge and costs credibility.
"""
import math,random
from plan import STORES,KINDS,EDGE,COURT,COURT_AT,COURT_ROOM,COURT_BOXES,COURT_SPOTS

PHASES={'chamada':75.0,'acusacao':50.0,'defesa':50.0,'voto':30.0,'sentenca':9.0}
TITLES={'chamada':'Julgamento marcado','acusacao':'Acusação','defesa':'Defesa','voto':'O júri decide','sentenca':'Sentença'}
JUDGE,DOCK,LAWYER,PROSECUTOR,JURY=0,1,2,3,range(4,9)
PICKS=3                 # claims of each side
REST=240.0              # seconds between trials, for the whole city
PAY=dict(juri=30,advogado=60,promotor=60)
PRIZE=50                # for the side that wins
FRESH=7200              # how old a case may be for the detective
SEAT=100                # p['seat'] of somebody in a chair of the court is SEAT plus the place
ACTS={'assalto':'assalto','furto':'furto','arrombamento':'arrombamento','agressao':'agressão','carteira':'roubo de carteira','carro':'roubo de carro'}
# id: what is said, when it is true, weight
CLAIMS={
    'camera':('Uma câmera filmou o rosto',lambda f:f['seen'],2),
    'gente':('Havia testemunhas no local',lambda f:f['near']>0,1),
    'dinheiro':('O dinheiro do crime foi encontrado',lambda f:f['loot']>0,1),
    'arma':('A pessoa estava armada',lambda f:f['gun'],1),
    'fuga':('A pessoa já fugiu da prisão',lambda f:f['fuga'],1),
    'repete':('Não é a primeira prisão',lambda f:not f['first'],1)}
PLEAS={
    'sem_camera':('Nenhuma câmera mostra o rosto',lambda f:not f['seen'],2),
    'sem_gente':('Ninguém viu o que aconteceu',lambda f:f['near']==0,1),
    'devolveu':('O dinheiro foi devolvido',lambda f:f['loot']>0,1),
    'entregou':('A pessoa se entregou sozinha',lambda f:f['gave'],1),
    'primeira':('É a primeira vez',lambda f:f['first'],1),
    'desarmada':('Não havia arma',lambda f:not f['gun'],1)}
CLUES=['Uma pegada fresca. Procure mais.','Um botão de roupa caído. Falta pouco.']

def dist(a,b):return math.hypot(a[0]-b[0],a[1]-b[1])

class Justice:
    def __init__(self,world):
        self.w=world
        self.random=random.Random()
        self.t=None
        self.rest=0.0

    def setup(self,u):
        for k,v in (('autos',None),('julgado',False),('lido',0)):u.setdefault(k,v)
    def enter(self,p):pass
    def user(self,name):return self.w.data['accounts'][name]
    def tell(self,name,text):self.w.crime.tell(name,text)

    # ------------------------------------------------------------- the room
    def at(self,p):return p['level']==COURT
    def rel(self,p):return p['x']-STORES[COURT_AT][0],p['z']-STORES[COURT_AT][1]
    def solid(self,x,z):
        dx,dz=x-STORES[COURT_AT][0],z-STORES[COURT_AT][1]
        a,b,c,d=COURT_ROOM
        if not (a+.3<dx<c-.3 and b+.3<dz<d-.3):return True
        return any(abs(dx-bx)<hw+.18 and abs(dz-bz)<hd+.18 for bx,bz,hw,hd in COURT_BOXES)

    def visit(self,name):
        p=self.w.online[name]
        sx,sz=STORES[COURT_AT][:2]
        p.update(level=COURT,x=sx,z=sz+4.7,a=0.0,move=(0,0,False),talk=-1,tab='',seat=-1,armed=False,phone=None)
        return 'Fórum de Porto Aurora. Silêncio, por favor.'

    def leave(self,name):
        p,u=self.w.online[name],self.user(name)
        sx,sz=STORES[COURT_AT][:2]
        p.update(level=0,x=sx,z=sz+2.56,seat=-1,move=(0,0,False),gesture='',duration=0)
        u.update(x=p['x'],z=p['z'])
        return 'De volta à Prefeitura.'

    def sit(self,name,k):
        x,z,a=COURT_SPOTS[k]
        p=self.w.online[name]
        p.update(level=COURT,x=STORES[COURT_AT][0]+x,z=STORES[COURT_AT][1]+z,a=a,seat=SEAT+k,move=(0,0,False),walk=False,running=False,
            carry=False,talk=-1,tab='',armed=False,mask=False,phone=None,task=None,cam=-1,cuffs=k==DOCK)

    def role(self,name):
        """Place of the player in the trial, or -1."""
        return next((k for k,n in self.t['cast'].items() if n==name),-1) if self.t else -1

    # ------------------------------------------------------- asking and roles
    def write(self,name,back,armed,gave,fuga):
        """The record, written by the arrest."""
        u=self.user(name)
        mine=[c for c in self.w.cases.list if c['by']==name and c['id']>u['lido']]
        u['autos']=dict(kinds=sorted({c['kind'] for c in mine}),place=mine[-1]['place'] if mine else 'Rua',seen=any(c['seen'] for c in mine),
            near=len({n for c in mine for n in c['near']}),loot=back,gun=armed,gave=gave,fuga=fuga,first=u['ficha']<=1)
        u['julgado']=False
        if self.w.cases.list:u['lido']=self.w.cases.list[-1]['id']

    def what(self,f):return ' e '.join(ACTS[k] for k in f['kinds'][:2]) or 'direção perigosa e desobediência'

    def refuse(self,name):
        """Why this prisoner cannot be judged now, or ''."""
        u=self.user(name)
        if not u['autos'] or u['julgado']:return 'Você já foi julgado por isso.'
        if self.t:return 'O juiz está em outro julgamento.'
        if self.rest>0:return f'O Fórum abre de novo em {math.ceil(self.rest)} s.'
        return 'Sua pena já está no fim.' if u['jail']<25 else ''

    def ask(self,name):
        why=self.refuse(name)
        if why:return why
        u=self.user(name)
        u['julgado']=True
        self.t=dict(who=name,phase='chamada',left=PHASES['chamada'],facts=u['autos'],cast={DOCK:name},used=[],good=0,bad=0,n=[0,0],votes={},say=None,say_for=0.0,wait=5.0,plead=False,
            jury={k:self.random.randrange(27) for k in JURY},end='')
        for n in self.w.online:
            if n!=name:self.tell(n,f'Julgamento de {name} em {round(PHASES["chamada"])} s. Participe pelo celular, em Polícia.')
        self.w.town.report('Julgamento marcado: '+name)
        return 'Pedido aceito. O júri está sendo chamado.'

    def rows(self,name):
        """Rows of the police app while people are being called."""
        t=self.t
        if not t or t['who']==name:return []
        k=self.role(name)
        if k>=0:
            rows=[['info_trial','Você participa: '+self.title(k),TITLES[t['phase']]]]
            if k in (LAWYER,PROSECUTOR):rows.append(['autos','Ler os autos do processo','O que está provado'])
            if t['phase']=='chamada':rows.append(['j_sair','Desistir do julgamento',''])
            return rows
        if t['phase']!='chamada':return [['info_trial','Julgamento de '+t['who'],'Assista no Fórum, na Prefeitura']]
        return [['j_juri','Ser jurado no julgamento',f"{sum(k in t['cast'] for k in JURY)} de 5 • {PAY['juri']} EC"],
            ['j_advogado','Defender '+t['who'],t['cast'].get(LAWYER) or 'Exige Superior'],
            ['j_promotor','Fazer a acusação',t['cast'].get(PROSECUTOR) or 'Exige Técnico']]

    def title(self,k):return {JUDGE:'juiz',DOCK:'réu',LAWYER:'defesa',PROSECUTOR:'acusação'}.get(k,'jurado')

    def join(self,name,what):
        t,u=self.t,self.user(name)
        if what=='j_sair':
            k=self.role(name)
            if t and t['phase']=='chamada' and k>DOCK:del t['cast'][k]
            return 'Você desistiu do julgamento.'
        if not t or t['phase']!='chamada' or self.role(name)>=0 or u['jail']>0:return ''
        if u['heat']>=1:return 'Você está sendo procurado. Resolva isso antes.'
        if what=='j_juri':
            free=[k for k in JURY if k not in t['cast']]
            if not free:return 'O júri está completo.'
            t['cast'][free[0]]=name
        else:
            k,need=(LAWYER,2) if what=='j_advogado' else (PROSECUTOR,1)
            if k in t['cast']:return 'Já tem alguém nesse lugar.'
            if u['diploma']<need:return 'Exige diploma '+('Superior' if need==2 else 'Técnico')+'. Estude na Faculdade, em uma livraria.'
            if u['ficha']:return 'Só com a ficha limpa.'
            t['cast'][k]=name
        self.w.online[name]['phone']=None
        return 'Você está no julgamento. Vá ao Fórum, no balcão da Prefeitura.'

    def record(self,name):
        """The record as text, for the two sides."""
        k=self.role(name)
        if k not in (LAWYER,PROSECUTOR):return 'Autos','Só a defesa e a acusação leem os autos.',[]
        f=self.t['facts']
        yes=lambda v:'sim' if v else 'não'
        return 'Autos do processo',(f"Réu: {self.t['who']}\nMotivo: {self.what(f)}\nLocal: {f['place']}\nCâmera mostra o rosto: {yes(f['seen'])}\nPessoas por perto: {f['near']}\n"
            f"Dinheiro encontrado: {f['loot']} EC\nEstava com arma: {yes(f['gun'])}\nEntregou-se: {yes(f['gave'])}\nPrimeira prisão: {yes(f['first'])}\nJá fugiu: {yes(f['fuga'])}"),[]

    # ------------------------------------------------------------ the trial
    def menu(self,name):
        p,t=self.w.online[name],self.t
        k=self.role(name)
        rows,title=[],'Fórum'
        if t:
            title=f"{TITLES[t['phase']]} • {t['who']}"
            side={'acusacao':(PROSECUTOR,CLAIMS,0),'defesa':(LAWYER,PLEAS,1)}.get(t['phase'])
            if side and side[0]==k and t['n'][side[2]]<PICKS:rows+=[['f_'+i,c[0],''] for i,c in side[1].items() if i not in t['used']]
            if t['phase']=='defesa' and k==DOCK and not t['plead']:rows+=[['r_sim','Assumir o erro e pedir desculpas',''],['r_nao','Dizer que é inocente','']]
            if t['phase']=='voto' and k in JURY and k not in t['votes']:rows+=[['v_inocente','Votar: inocente','Secreto'],['v_culpado','Votar: culpado','Secreto']]
        hint={'v':'Votar','f':'Falar','r':'Falar'}.get(rows[0][0][0],'Fórum') if rows else 'Fórum'
        if p['seat']<SEAT:rows.append(['sair_forum','Sair do Fórum',''])
        return dict(id=f"w{t['phase'] if t else ''}{k}",title=title,hint=hint,rows=rows) if rows else None

    def first(self,name):
        p=self.w.online[name]
        x,z=self.rel(p)
        return ['sair_forum','Sair do Fórum'] if p['seat']<SEAT and z>4 and abs(x)<1.6 else None

    def act(self,name,what):
        menu=self.menu(name)
        if not menu or what not in [r[0] for r in menu['rows']]:return ''
        t=self.t
        if what=='sair_forum':return self.leave(name)
        k=self.role(name)
        if what[:2]=='f_':
            self.claim(what[2:],t['phase']=='defesa')
            return ''
        if what[:2]=='r_':
            t['plead']=True
            strong=t['bad']>=2
            if what=='r_sim':
                t['good']+=1
                self.speak(DOCK,'Eu errei. Peço desculpas a todos.')
            else:
                t['good']+=-1 if strong else 1
                self.speak(DOCK,'Eu não fiz isso, senhor juiz!')
            return ''
        t['votes'][k]=what=='v_culpado'
        return 'Voto registrado.'

    def speak(self,k,text,seconds=4.6):self.t.update(say=[k,text],say_for=seconds)

    def claim(self,id_,defence):
        t=self.t
        text,true,weight=(PLEAS if defence else CLAIMS)[id_]
        side='good' if defence else 'bad'
        ok=bool(true(t['facts']))
        t['used'].append(id_)
        t['n'][defence]+=1
        t[side]+=weight if ok else -1
        t['next']=(JUDGE,'Consta nos autos. Aceito.' if ok else 'Isso não está nos autos. Negado!')
        t['wait']=7.5
        self.speak(LAWYER if defence else PROSECUTOR,text+'.',3.4)

    def begin(self):
        """Everybody who is in the room takes a chair. The others lose the place."""
        t=self.t
        for k,n in list(t['cast'].items()):
            if k==DOCK:continue
            p=self.w.online.get(n)
            if p and self.at(p) and not p['scene']:self.sit(n,k)
            else:
                del t['cast'][k]
                if p:self.tell(n,'O julgamento começou sem você.')
        self.sit(t['who'],DOCK)
        self.speak(JUDGE,f"Está aberta a sessão. {t['who']} responde por {self.what(t['facts'])}.",6)
        t['wait']=7.0

    def go(self,phase):
        t=self.t
        t.update(phase=phase,left=PHASES[phase],wait=2.0)
        if phase=='acusacao':self.begin()
        elif phase=='defesa':self.speak(JUDGE,'A palavra é da defesa.')
        elif phase=='voto':
            self.speak(JUDGE,'Jurados, votem com o que foi provado aqui.')
            for k in JURY:
                if k in t['cast']:self.tell(t['cast'][k],'Vote agora: inocente ou culpado.')
        elif phase=='sentenca':self.judge()

    def judge(self):
        t=self.t
        chance=max(.06,min(.94,.5+.17*(t['bad']-t['good'])))
        votes=[t['votes'].get(k,self.random.random()<chance) if k in t['cast'] else self.random.random()<chance for k in JURY]
        guilty=sum(votes)>2
        t['end']='culpado' if guilty else 'inocente'
        t['count']=[5-sum(votes),sum(votes)]
        u=self.user(t['who'])
        if guilty:
            u['jail']=float(max(20,round(u['jail']*max(.45,min(1.25,1+.12*(t['bad']-t['good']))))))
            text=f"Culpado, por {sum(votes)} votos a {5-sum(votes)}. Pena: {round(u['jail'])} segundos."
        else:text=f'Inocente, por {5-sum(votes)} votos a {sum(votes)}. Pode ir para casa!'
        self.speak(JUDGE,text,9)
        self.w.town.report(f"{t['who']}: {t['end']} no Fórum")
        for k,n in t['cast'].items():
            if k==DOCK:continue
            who='juri' if k in JURY else 'advogado' if k==LAWYER else 'promotor'
            if k in JURY and k not in t['votes'] or k==LAWYER and not t['n'][1] or k==PROSECUTOR and not t['n'][0]:
                self.tell(n,'Você não participou, então não recebeu.')
                continue
            pay=PAY[who]+(PRIZE if k==LAWYER and (not guilty or t['good']>t['bad']) or k==PROSECUTOR and guilty else 0)
            pay=round(pay*self.w.town.bonus(self.user(n)))
            self.user(n)['cash']+=pay
            jobs=self.user(n)['jobs']
            if who!='juri':jobs[who]=jobs.get(who,0)+16
            self.tell(n,f'Obrigado por servir à cidade: +{pay} EC.')
        self.w.save()

    def finish(self):
        """Out of the chairs: to the street or back to the cell."""
        t,self.t,self.rest=self.t,None,REST
        for k,n in t['cast'].items():
            p=self.w.online.get(n)
            if not p or not self.at(p):continue
            if k!=DOCK:
                x,z,_=COURT_SPOTS[k]
                p.update(seat=-1,x=STORES[COURT_AT][0],z=STORES[COURT_AT][1]+1.6,gesture='',duration=0)
                continue
            p.update(seat=-1,level=0,cuffs=False)
            if self.user(n)['jail']<=0:continue      # free_now already put the player in the street
            if t['end']=='inocente':
                u=self.user(n)
                u['ficha']=max(0,u['ficha']-1)
                u['cash']+=60
                self.w.prison.free_now(n,'Inocente! O registro foi apagado e você recebeu 60 EC.')
            else:self.tell(n,self.w.prison.admit(n))
        self.w.save()

    def cancel(self,why):
        t=self.t
        t['end']='culpado'
        self.finish()
        self.rest=30.0
        u=self.w.data['accounts'].get(t['who'])
        if u:u['julgado']=False
        if u and u['jail']>0 and t['who'] not in self.w.online:
            x,z=self.w.prison.world(*self.w.prison.cell(6))
            u.update(x=x,z=z)
        for n in t['cast'].values():
            if n!=t['who']:self.tell(n,why)

    def holds(self,name):
        """The sentence stops from the request to the verdict. Under one second somebody paid or freed them."""
        return bool(self.t) and self.t['who']==name and self.user(name)['jail']>=1

    def task(self,name):
        """Way to the courthouse, in the place of a street job."""
        t=self.t
        if not t or t['phase']!='chamada' or self.role(name)<LAWYER or self.at(self.w.online[name]):return None
        sx,sz=STORES[COURT_AT][:2]
        return dict(title='Julgamento',text='Entre no Fórum, pela Prefeitura',prop='',x=sx,z=round(sz+6.4,2),left=math.ceil(t['left']),n=1,of=1,pay=0)

    def advance(self,dt):
        self.rest=max(0,self.rest-dt)
        t=self.t
        if not t:return
        p=self.w.online.get(t['who'])
        if not p or self.user(t['who'])['jail']<=0:return self.cancel('O julgamento foi cancelado.')
        for k,n in list(t['cast'].items()):
            q=self.w.online.get(n)
            if k!=DOCK and (not q or t['phase']!='chamada' and not self.at(q)):del t['cast'][k]
            elif t['phase']!='chamada':q.update(a=COURT_SPOTS[k][2],walk=False)
        t['say_for']=max(0,t['say_for']-dt)
        if t['say_for']==0:
            t['say']=None
            if t.get('next'):
                self.speak(*t.pop('next'),3.2)
        t['left']-=dt
        t['wait']-=dt
        phase=t['phase']
        if phase in ('acusacao','defesa') and t['wait']<=0:
            side=phase=='defesa'
            if (LAWYER if side else PROSECUTOR) not in t['cast'] and t['n'][side]<2-side*(t['n'][0]<2):
                # A resident in the chair proves two things, or one when the accusation was weak.
                table=PLEAS if side else CLAIMS
                true=[i for i,c in table.items() if i not in t['used'] and c[1](t['facts'])]
                if true:self.claim(self.random.choice(true),side)
                else:t['n'][side]=PICKS
            elif t['n'][side]>=PICKS or (LAWYER if side else PROSECUTOR) not in t['cast']:
                if not side or t['plead'] or t['left']<30:t['left']=min(t['left'],0)
        if phase=='voto' and all(k in t['votes'] for k in JURY if k in t['cast']) and t['left']<PHASES['voto']-6:t['left']=0
        if t['left']>0 or phase=='chamada' and (p['scene'] or p['task']):return
        if phase=='sentenca':self.finish()
        else:self.go(list(PHASES)[list(PHASES).index(phase)+1])

    def snapshot(self,name):
        p=self.w.online[name]
        if not self.at(p):return None
        t=self.t
        seat=p['seat']-SEAT if p['seat']>=SEAT else -1
        if not t or t['phase']=='chamada':return dict(phase=t['phase'] if t else '',left=math.ceil(t['left']) if t else 0,who=t['who'] if t else '',cast=[],say=None,seat=seat,end='',votes=0)
        # A name for a player, a number for the look of a resident.
        cast=[t['cast'].get(k,'') or t['jury'].get(k,{LAWYER:11,PROSECUTOR:4}.get(k,0)) for k in range(9)]
        return dict(phase=t['phase'],left=math.ceil(max(0,t['left'])),who=t['who'],cast=cast,say=t['say'],seat=seat,end=t['end'],votes=len(t['votes']))

    # ------------------------------------------------------------ detectives
    def cold(self,name):
        """The latest case without an answer that a detective can still look into."""
        now=self.w.data['seconds']
        return next((c for c in reversed(self.w.cases.list) if c['state']!='resolvido' and c['by']!=name and now-c['at']<FRESH and c['x']<EDGE and not c['seen']),None)

    def desk(self,name):
        """Row at the counter of the police station."""
        u=self.user(name)
        if u['ficha'] or u['heat']>=1 or self.w.online[name]['gig']:return []
        c=self.cold(name)
        return [['pericia','Investigar um caso',f"Nº {c['id']} • {c['place']}" if c else 'Nenhum em aberto']]

    def investigate(self,name):
        c=self.cold(name)
        p=self.w.online[name]
        if not c:return 'Nenhum caso em aberto agora.'
        if p['work']>=0:return 'Termine o atendimento antes.'
        turn=self.random.random()*6.28
        points=[self.w.gigs.spot(c['x']+math.cos(turn+k*2.1)*4.5,c['z']+math.sin(turn+k*2.1)*4.5) for k in range(3)]
        p['gig']=dict(kind='pericia',points=points,i=0,left=100+dist((p['x'],p['z']),points[0])/2.3,pay=0,hits=0,aboard=False,case=c['id'])
        return f"Caso nº {c['id']}: procure pistas perto de {c['place']}."

    def clue(self,name):
        """E at a place with a clue."""
        p=self.w.online[name]
        g=p['gig']
        def done(n):
            if p['gig'] is not g:return ''
            i=g['i']
            text=self.w.gigs.done(n,22)
            c=next((c for c in self.w.cases.list if c['id']==g['case']),None)
            if i<2:return CLUES[i]
            if c and c['state']!='resolvido':
                c['seen'],c['accused']=True,''
                c['told']=c['told'] or n
                self.w.cases.close(c)
                return f"As pistas apontam para {self.w.cases.name(c['by'])}! "+text
            return text
        return self.w.scenes.work(name,'pericia','Procurando pistas',4.0,done,gesture='build')
