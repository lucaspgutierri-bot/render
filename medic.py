"""Emergencies: paramedics on duty, the ambulance, and the doctor who examines at the clinic.

A call is a person on the ground: a player who fell (who = name) or a resident who felt ill (i = index).
Paramedics are players. With nobody on duty, or everybody busy, the city sends its own ambulance (Van): two
residents get out, look after the patient and take them to the hospital. A player on duty takes the
call while that ambulance is still driving. Posts are the clerk of a shop or the guard of the bank.
"""
import math,random
from plan import STORES,KINDS,EDGE,SUITE,STORIES,FLOOR_AT,WARD,WARD_ITEMS,BANK_GUARD,ROADS_X as STREETS_X,ROADS_Z as STREETS_Z
from mobility import SPECS,AMBULANCE,Box
from crime import Patrol,Officer,drive_path,road

WAIT=60.0        # seconds a fallen player waits while there is a paramedic on duty
ALONE=95.0       # seconds a resident waits
RIDE=150.0       # seconds to reach the hospital with somebody aboard
NEAR=2.1
LONE=45.0        # the longest a fallen player waits for the ambulance of the city
BUSY=20.0        # seconds a call waits for a player before that ambulance goes too
VANS=2
CARE=4.0
CLINICS=[j for j,k in enumerate(KINDS) if k=='clinic']
# illness: what the patient tells, right treatment
ILLS={
    'intoxicação alimentar':(['Estou com muito enjoo','Minha barriga dói','Comi algo estranho ontem'],'soro'),
    'infecção na garganta':(['Dói muito para engolir','Tenho febre alta','Minha voz está falhando'],'antibiotico'),
    'alergia':(['Não paro de espirrar','Minha pele está coçando','Apareceram manchas no braço'],'antialergico'),
    'enxaqueca':(['Minha cabeça lateja','A luz me incomoda','Vejo pontinhos brilhando'],'analgesico')}
CURES={'soro':'Soro e dieta leve','antibiotico':'Antibiótico por sete dias','antialergico':'Antialérgico e pomada','analgesico':'Analgésico e quarto escuro'}

# Residents who are always in the ward: name and what they say to a visitor.
PATIENTS=[('Dona Célia',['Que bom receber visita!','A sopa daqui não tem sal nenhum.','O doutor disse que amanhã eu saio.']),
    ('Seu Raimundo',['Caí da escada trocando a lâmpada.','Já estou bem melhor, viu?','Conta uma novidade da rua!']),
    ('Marcela',['Torci o pé jogando bola.','Assinaram meu gesso inteiro!','Fica mais um pouco.']),
    ('Tio Nestor',['Eu falei que não era pra correr na chuva.','Essa cama sobe e desce, olha só.','Obrigado pela companhia.'])]
STAY=420.0       # seconds a resident stays in bed

def dist(a,b):return math.hypot(a[0]-b[0],a[1]-b[1])

class Van(Patrol):
    """Ambulance of the city. Stages: go, stop (the crew is out), back, leave."""
    def __init__(self,x,z,call):
        super().__init__(x,z,'')
        self.call=call
        self.age=self.t=self.care=self.gone=0.0
        self.crew=[]
        self.field=self.home=None
        self.box=Box(x,z,0,SPECS[AMBULANCE][0],SPECS[AMBULANCE][1])
    def move(self,sim,dt):
        super().move(sim,dt)
        # The road simulation makes boxes of the size of a car.
        self.box=Box(self.box.x,self.box.z,self.a,SPECS[AMBULANCE][0],SPECS[AMBULANCE][1])

class Medic:
    def __init__(self,world):
        self.w=world
        self.random=random.Random()
        self.calls=[]
        self.count=0
        self.pause=6.0        # seconds until the next resident feels ill
        self.arrive=0.0       # seconds until the next resident takes a bed

    def setup(self,u):
        for k,v in (('ill',''),('rescues',0)):u.setdefault(k,v)
    def enter(self,p):p.update(duty=False)
    def user(self,name):return self.w.data['accounts'][name]
    def tell(self,name,text):self.w.crime.tell(name,text)
    def team(self):return [n for n,p in self.w.online.items() if p['duty']]
    def call(self,name):return next((c for c in self.calls if c['by']==name),None)
    def place(self,c):
        """Where the patient is now: a fallen body may still slide."""
        if c['who']:
            q=self.w.online.get(c['who'])
            return (q['x'],q['z']) if q else (c['x'],c['z'])
        if c['post']:return c['x'],c['z']
        w=self.w.mobility.crowd[c['i']]
        return w.x,w.z
    def door(self,j):
        """The clinics turn their backs to the street: ambulances arrive there."""
        return STORES[j][0],STORES[j][1]-9.0

    # ------------------------------------------------------------- the duty
    def rows(self,name,j):
        """Rows at the counter of a clinic."""
        if KINDS[j]!='clinic':return []
        p,u=self.w.online[name],self.user(name)
        first=FLOOR_AT.index(j)*STORIES*4
        n=sum(1 for r in self.w.floors.beds if first<=r<first+STORIES*4)
        up=[['internacao','Subir à internação',f"{n} paciente{'s' if n!=1 else ''}"]]
        if p['duty']:return up+[['plantao_fim','Encerrar o plantão',f"{u['rescues']} resgates"]]
        if p['gig'] or p['work']>=0 or p['cop'] or p['job2']:return up
        return up+[['plantao','Plantão de resgate','Socorrista' if u['diploma'] else 'Exige Técnico']]

    def act(self,name,what,j):
        p,u=self.w.online[name],self.user(name)
        if what=='internacao':
            if p['carry'] or p['armed']:return 'Não dá para subir assim.'
            self.w.floors.go(name,SUITE+STORIES*FLOOR_AT.index(j))
            return 'A recepção no fim do corredor dá a chave de visita.'
        if what=='plantao_fim' and p['duty']:
            self.leave(name)
            return 'Plantão encerrado. Obrigado pelo cuidado!'
        if what=='plantao' and KINDS[j]=='clinic':
            if not u['diploma']:return 'Exige diploma Técnico. Estude na Faculdade, em uma livraria.'
            if p['gig'] or p['work']>=0 or p['cop'] or p['job2']:return 'Termine o outro trabalho antes.'
            if u['heat']>=1:return 'O hospital não aceita alguém procurado pela polícia.'
            p['duty']=True
            self.pause=min(self.pause,5.0)
            return 'Você está de plantão. A ambulância fica na rua, atrás da clínica. Aguarde um chamado.'
        return None

    def leave(self,name):
        p=self.w.online.get(name)
        if p:p['duty']=False
        c=self.call(name)
        if c:
            if c['aboard']:self.drop(c)
            else:c['by']=''

    # ------------------------------------------------------------ the calls
    def add(self,x,z,who='',i=-1,left=WAIT):
        self.count+=1
        c=dict(id=self.count,who=who,i=i,x=x,z=z,left=left,by='',aboard=False,hard=False,to=-1,post=None,van=None,age=0.0)
        self.calls.append(c)
        return c

    def fall(self,name):
        """A player was knocked out. Returns True when a paramedic may come."""
        p=self.w.online[name]
        self.leave(name)
        if p['x']>EDGE or p['level']:return False
        team=self.team()
        # Whoever is wanted is picked up by the police instead.
        if not team and self.user(name)['heat']>=1:return False
        wait=WAIT if team else LONE
        p.update(hurt=wait,down=wait+1.5,msg=('Você caiu. Um socorrista foi avisado.' if team else 'Você caiu. A ambulância está a caminho.')+' Aperte E para ir direto ao hospital.')
        self.add(p['x'],p['z'],name,left=wait)
        return True

    def injured(self,w):
        """A resident was shot in the street."""
        if any(c['i']==w.i for c in self.calls):return
        w.clock=LONE+5
        self.add(w.x,w.z,'',w.i,LONE)

    def post(self,kind,j):
        """The clerk of a shop ('caixa') or the guard of the bank ('vigia') is on the ground."""
        if any(c['post']==(kind,j) for c in self.calls):return
        # The counter closes the way in some shops: the crew helps from the front of it.
        x,z=(STORES[j][0]-.9,STORES[j][1]-.8) if kind=='caixa' else self.w.heist.spot(BANK_GUARD)
        self.add(x,z,'',-1,LONE)['post']=(kind,j)

    def healed(self,c):
        """The patient of a call is well again."""
        if c in self.calls:self.calls.remove(c)
        if c['post']:
            k=self.w.holdup.clerk(c['post'][1]) if c['post'][0]=='caixa' else self.w.heist.guard
            if k.state=='caido':
                k.go('calmo')
                k.called=False
        elif c['i']>=0:self.w.mobility.crowd[c['i']].clock=.2

    def give_up(self,name):
        """The patient prefers the hospital now."""
        p=self.w.online[name]
        if p['hurt']<=1 or not any(c['who']==name for c in self.calls):return ''
        p.update(hurt=.6,down=2.0)
        return ''

    def faint(self,name):
        """A resident near this paramedic feels ill in the street."""
        p=self.w.online[name]
        here=(p['x'],p['z'])
        crowd=[w for w in self.w.mobility.crowd[:27] if w.state==0 and w.script and w.script[0][0]=='walk' and not w.room and not w.visit and w.hold<=0
               and 14<dist((w.x,w.z),here)<120 and not any(c['i']==w.i for c in self.calls)]
        if not crowd:return None
        w=self.random.choice(sorted(crowd,key=lambda w:dist((w.x,w.z),here))[:6])
        w.strike(self.w.mobility,.1,.1)
        w.clock=ALONE+20
        c=self.add(w.x,w.z,'',w.i,ALONE)
        c['hard']=self.random.random()<.6
        return c

    def name(self,c):
        from life import NAMES
        return {'caixa':'o atendente','vigia':'o vigia'}[c['post'][0]] if c['post'] else c['who'] or NAMES[c['i']]

    # ------------------------------------------------------------ the rescue
    def here(self,p,name):
        c=self.call(name) if p['duty'] else None
        return bool(c) and not c['aboard'] and p['car']<0 and not p['level'] and dist(self.place(c),(p['x'],p['z']))<NEAR

    def parked(self,p):
        return any(c.spec is SPECS[AMBULANCE] and not c.wreck and dist((c.box.x,c.box.z),(p['x'],p['z']))<20 for c in self.w.mobility.fleet)

    def use(self,name):
        c=self.call(name)
        def done(n):
            if c not in self.calls or c['by']!=n:return 'O paciente já foi atendido.'
            if c['who']:
                q=self.w.online.get(c['who'])
                if not q:
                    self.calls.remove(c)
                    return 'O paciente foi embora.'
                q.update(hurt=0.0,down=1.6,hp=70.0,safe=6.0)
                self.tell(c['who'],f'{n} salvou você! Descanse um pouco.')
                self.calls.remove(c)
                return self.paid(n,60)
            if c['post']:
                self.healed(c)
                return self.paid(n,45)
            w=self.w.mobility.crowd[c['i']]
            if c['hard'] and self.parked(self.w.online[n]):
                w.state=0
                w.script.insert(0,['wait',RIDE,(w.x,w.z)])
                c.update(aboard=True,left=RIDE,to=min(CLINICS,key=lambda j:dist(self.door(j),(w.x,w.z))))
                return f'{self.name(c)} está na ambulância. Leve ao hospital com cuidado.'
            w.clock=.2
            self.calls.remove(c)
            return self.paid(n,38)
        return self.w.scenes.work(name,'socorrer','Prestando socorro',5,done)

    def paid(self,name,value):
        u=self.user(name)
        level=self.w.life.level(u,'resgate')
        pay=round(value*(.9+.1*level)*self.w.town.bonus(u))
        u['cash']+=pay
        u['rescues']+=1
        u['jobs']['resgate']=u['jobs'].get('resgate',0)+8
        self.w.life.add(u,{0:-2,1:-3,2:-3,4:3,5:6})
        self.pause=self.random.uniform(9,18)
        self.w.save()
        return f'Resgate concluído: +{pay} EC.'

    def drop(self,c):
        """The resident in the ambulance is looked after by somebody else."""
        w=self.w.mobility.crowd[c['i']]
        if w.script and w.script[0][0]=='wait':w.script[0][1]=min(w.script[0][1],8.0)
        if c in self.calls:self.calls.remove(c)

    # ------------------------------------------------------------- the doctor
    def exam(self,j,o,name):
        """Called when the doctor reaches the counter. True while a treatment has to be chosen."""
        if self.w.firms.kind(j)!='clinic' or self.user(name)['diploma']<2 or 'ok' in o:return False
        if 'ill' not in o:
            u=self.w.data['accounts'].get(o['who'])
            ill=u['ill'] if u and u['ill'] else self.random.choice(list(ILLS))
            if u and u['sick']:u['ill']=ill
            if u and not u['sick']:return False      # only wanted some serum
            o['ill']=ill
            o['tells']=self.random.sample(ILLS[ill][0],2)
        return True

    def menu(self,name,j):
        s=self.w.service.shifts.get(j)
        if not s or s['name']!=name or not s['queue'] or 'ill' not in s['queue'][0] or 'ok' in s['queue'][0]:return None
        o=s['queue'][0]
        return dict(id=f"x{j}{o['ill'][:3]}{s['done']}",title=f"{o['who'].lstrip('~')}: “{o['tells'][0]}. {o['tells'][1]}.”",hint='Tratar',rows=[['cura_'+k,t,''] for k,t in CURES.items()])

    def treat(self,name,what,j):
        o=self.w.service.shifts[j]['queue'][0]
        o['ok']=what[5:]==ILLS[o['ill']][1]
        s=self.w.service.shifts[j]
        q=self.w.online.get(o['who'])
        if o['ok']:
            s['tips']+=9
            if q:self.user(o['who'])['ill']=''
            return self.w.service.use(name)
        if q:
            s['queue'].pop(0)
            self.w.service.give_back(o,j)
            self.tell(o['who'],'O remédio não fez efeito e o dinheiro voltou. Você pode reclamar ou tentar de novo.')
            q['served']=dict(j=j,by=name,left=60.0,told=False)
            s['wait']=.8
            return f"Não era isso: o caso era de {o['ill']}."
        text=f"Não era isso: o caso era de {o['ill']}."
        s['queue'].pop(0)
        s['wait']=.8
        self.w.service.complain(j,'O paciente não melhorou')
        return text

    # --------------------------------------------------------------- the ward
    def bed(self,name):
        """rid of the bed of a player, as text of truth: 0 is a room too."""
        return next((True for b in self.w.floors.beds.values() if b['name']==name),False)

    def free(self,b,wanted=range(4*STORIES)):
        first=b*STORIES*4
        return next((first+r for r in wanted if first+r not in self.w.floors.beds),-1)

    def admit(self,name,j):
        """A player wakes up in a bed of the hospital, with the key of the room."""
        f=self.w.floors
        rid=self.free(FLOOR_AT.index(j))
        if rid<0:return ''
        p=self.w.online[name]
        _,x,z,turn,*_=WARD_ITEMS[0]
        back=f.place(rid,-.4,1.7)[:2]
        x,z,a=f.place(rid,x,z,math.pi+turn*math.pi/2)
        f.beds[rid]=dict(name=name,look=-1,left=0.0,seen=False)
        p['keys'].add(rid)
        p.update(level=f.level(rid),x=x,z=z,a=a,busy=6,back=back,gesture='sleep',duration=6,move=(0,0,False),walk=False,running=False,tab='')
        return f.label(rid).lower()

    def lie(self,b,name,look,left=STAY):
        """A resident takes a bed."""
        rid=self.free(b,(1,3,0,2,5,7))
        if rid>=0:self.w.floors.beds[rid]=dict(name='~'+name,look=look,left=left,seen=False)
        return rid

    def examinable(self,name,rid):
        b=self.w.floors.beds.get(rid)
        return bool(b) and not b['seen'] and b['name']!=name and self.w.floors.staff(name,rid)

    def examine(self,name,rid):
        f=self.w.floors
        b=f.beds[rid]
        def done(n):
            if f.beds.get(rid) is not b or b['seen']:return 'O paciente já recebeu alta.'
            b['seen']=True
            if b['name'] in self.w.online:
                q=self.w.online[b['name']]
                q['hp']=100.0
                self.user(b['name'])['sick']=False
                self.tell(b['name'],f'{n} examinou você. Tudo certo: pode receber alta!')
            else:
                b['left']=min(b['left'],40.0)
                f.says[f.level(rid)]=[rid%4,'Obrigado! Já me sinto outra pessoa.',4.0]
            return self.paid(n,42).replace('Resgate concluído','Paciente examinado')
        return self.w.scenes.work(name,'socorrer','Examinando o paciente',4,done)

    def room_menu(self,name,rid):
        f=self.w.floors
        n=f.owner(rid)
        if n==name:rows=[['repousar','Repousar','Recupera a saúde'],['descer','Receber alta','Descer ao térreo']]
        else:rows=([['conversar','Conversar com '+n[1:],'Visita']] if n[:1]=='~' else [])+[['descer','Descer ao térreo','']]
        return dict(id=f'w{rid}{n}',title=f.label(rid)+(' • '+('sua internação' if n==name else n.lstrip('~')) if n else ' • vago'),hint=f.label(rid),rows=rows)

    def room_act(self,name,what,rid):
        f,p=self.w.floors,self.w.online[name]
        if what=='repousar':
            _,x,z,turn,*_=WARD_ITEMS[0]
            x,z,a=f.place(rid,x,z,math.pi+turn*math.pi/2)
            p.update(busy=7,back=(p['x'],p['z']),gesture='sleep',duration=7,x=x,z=z,a=a,hp=100.0)
            return 'Descanse um pouco.'
        if what=='conversar':
            if p['spoke']>0:return ''
            p['spoke']=4
            n=f.owner(rid)[1:]
            lines=next((t for q,t in PATIENTS if q==n),['Obrigado pela visita!','Já estou melhor.'])
            f.says[p['level']]=[rid%4,self.random.choice(lines),4.0]
            self.w.life.add(self.user(name),{4:6,5:12})
            return 'A visita fez bem aos dois.'
        return ''

    def ward(self,dt):
        f=self.w.floors
        for rid,b in list(f.beds.items()):
            p=self.w.online.get(b['name'])
            if b['name'][0]=='~':
                b['left']-=dt
                if b['left']<=0:del f.beds[rid]
            elif not p or p['level']!=f.level(rid):del f.beds[rid]
            elif p['hp']<100:p['hp']=min(100.0,p['hp']+3*dt)
        self.arrive-=dt
        if self.arrive<=0:
            self.arrive=60.0
            for b in range(WARD,len(FLOOR_AT)):
                here=[q['name'][1:] for q in f.beds.values() if q['name'][0]=='~']
                if sum(1 for r,q in f.beds.items() if q['name'][0]=='~' and r//4//STORIES==b)<2:
                    k=self.random.choice([k for k,(n,_) in enumerate(PATIENTS) if n not in here] or [-1])
                    if k>=0:self.lie(b,PATIENTS[k][0],100+k,STAY*self.random.uniform(.6,1.2))

    # ----------------------------------------------------------------- time
    def advance(self,dt):
        self.ward(dt)
        team=self.team()
        for n in team:
            p,u=self.w.online[n],self.user(n)
            if u['jail']>0 or u['heat']>=1:
                self.leave(n)
                self.tell(n,'O hospital encerrou o seu plantão.')
        team=self.team()
        for c in list(self.calls):
            c['left']-=dt
            c['age']+=dt
            if c['by'] and c['by'] not in team:
                if c['aboard']:
                    self.drop(c)
                    continue
                c['by']=''
                c['age']=BUSY
            if c['who']:
                q=self.w.online.get(c['who'])
                if not q or q['hurt']<=0:          # went to the hospital, was arrested or left
                    self.calls.remove(c)
                    if c['by']:self.tell(c['by'],'O paciente já foi para o hospital.')
                    continue
            elif c['post']:
                if c['left']<=0 or (self.w.holdup.clerk(c['post'][1]) if c['post'][0]=='caixa' else self.w.heist.guard).state!='caido':
                    self.healed(c)
                    if c['by']:self.tell(c['by'],'Demorou: outra ambulância atendeu esse chamado.')
                    continue
            elif not c['aboard'] and self.w.mobility.crowd[c['i']].state not in (1,2) or c['left']<=0:
                w=self.w.mobility.crowd[c['i']]
                if c['aboard']:self.drop(c)
                else:
                    self.calls.remove(c)
                    if w.state==1:w.clock=min(w.clock,.5)
                if c['by']:self.tell(c['by'],'Demorou: outra ambulância atendeu esse chamado.')
                continue
            if c['aboard']:
                p=self.w.online[c['by']]
                car=self.w.mobility.fleet[p['car']] if p['car']>=0 else None
                if car and car.spec is SPECS[AMBULANCE] and abs(car.speed)<.9 and dist((car.box.x,car.box.z),self.door(c['to']))<9:
                    self.drop(c)
                    self.lie(FLOOR_AT.index(c['to']),self.name(c),c['i'],120.0)
                    self.tell(c['by'],self.paid(c['by'],64)+f' {self.name(c)} vai ficar bem.')
        free=[n for n in team if not self.call(n) and self.w.online[n]['hurt']<=0]
        for c in sorted((c for c in self.calls if not c['by']),key=lambda c:not c['who']):
            if not free:break
            if c['van']:
                # The player takes the place of an ambulance that has not arrived yet.
                if c['van'].stage!='go' or not any(dist(self.place(c),(self.w.online[n]['x'],self.w.online[n]['z']))<70 for n in free):continue
                c['van'].stage,c['van']='back',None
            n=min(free,key=lambda n:dist(self.place(c),(self.w.online[n]['x'],self.w.online[n]['z'])))
            free.remove(n)
            c['by']=n
            self.tell(n,f'Chamado: {self.name(c)} precisa de ajuda. Siga a marca.')
            if c['who']:self.tell(c['who'],f'{n} está a caminho. Aperte E para ir direto ao hospital.')
        for c in self.calls:
            if not c['by'] and not c['van'] and not c['aboard'] and (not team or c['age']>BUSY):self.send(c)
        for v in list(self.w.mobility.vans):self.rescue(v,dt)
        self.pause-=dt if free else 0
        if free and self.pause<=0:
            self.pause=12.0
            self.faint(self.random.choice(free))

    # ----------------------------------------------- the ambulance of the city
    def send(self,c):
        sim=self.w.mobility
        if len(sim.vans)>=VANS:return
        at=self.place(c)
        spots=[road(*self.door(j))[:2] for j in CLINICS]+[(x,z) for x in STREETS_X for z in STREETS_Z]
        for x,z in sorted((q for q in spots if dist(q,at)>42),key=lambda q:dist(q,at))[:6]:
            if sim.touching(Box(x,z,0,SPECS[AMBULANCE][0],SPECS[AMBULANCE][1])):continue
            c['van']=Van(x,z,c)
            sim.vans.append(c['van'])
            return

    def rescue(self,v,dt):
        sim,c=self.w.mobility,v.call
        here=(v.box.x,v.box.z)
        v.age+=dt
        v.plan-=dt
        if v.stage in ('go','stop') and c not in self.calls:v.stage,v.t='back',0.0
        if v.stage=='go':
            at=self.place(c)
            if v.plan<=0:
                v.plan=1.0
                v.path=drive_path(here,at)
            v.move(sim,dt)
            end=v.path[-1] if v.path else here
            if v.speed<4 and (dist(here,end)<4 or dist(here,at)<9):
                v.stage,v.speed,v.t='stop',0,0.0
                side=(math.cos(v.a),-math.sin(v.a))
                for s in (1,-1):v.crew.append(Officer(here[0]+side[0]*1.7*s,here[1]+side[1]*1.7*s,v,''))
                sim.helpers+=v.crew
            return
        if v.stage=='stop':
            v.t+=dt
            at=self.place(c)
            if v.field is None or dist(v.field[0],at)>1:v.field=(at,self.w.crime.field(*at,62))
            close=False
            for k,o in enumerate(v.crew):
                d=dist((o.x,o.z),at)
                o.say=''
                if d>(1.15,1.5)[k]:self.w.crime.chase(o,*at,v.field[1],dt)
                else:
                    o.moving=False
                    o.a=math.atan2(o.x-at[0],o.z-at[1])
                close=close or d<1.7
            if close:
                v.care+=dt
                v.crew[0].say='Fica calmo, estou aqui.' if v.care<2.6 else ''
            if v.care>=CARE or v.t>20:
                v.stage,v.t='back',0.0
                if c['who']:
                    q=self.w.online.get(c['who'])
                    if q:q.update(hurt=min(q['hurt'],.2),down=max(q['down'],1.0))
                else:self.healed(c)
            return
        if v.stage=='back':
            v.t+=dt
            v.speed=0
            if v.home is None:v.home=self.w.crime.field(*here,62)
            for o in list(v.crew):
                o.say=''
                self.w.crime.chase(o,*here,v.home,dt)
                if dist((o.x,o.z),here)<2.8 or v.t>14:
                    v.crew.remove(o)
                    sim.helpers.remove(o)
            if v.crew:return
            v.stage='leave'
            v.path=drive_path(here,max(((x,z) for x in STREETS_X for z in STREETS_Z),key=lambda q:dist(q,here)))
        v.gone+=dt
        v.move(sim,dt)
        if v.gone>25 or not any(dist(here,(q['x'],q['z']))<70 for q in self.w.online.values()):sim.vans.remove(v)

    def wire(self):return [[v.wire() for v in self.w.mobility.vans],[o.wire() for o in self.w.mobility.helpers]]

    def task(self,name):
        """The mark of the rescue, in the place of a street job."""
        p=self.w.online[name]
        c=self.call(name) if p['duty'] else None
        if not c:return None
        x,z=self.door(c['to']) if c['aboard'] else self.place(c)
        text=f'Leve {self.name(c)} ao hospital' if c['aboard'] else f'Socorra {self.name(c)}'
        return dict(title='Resgate',text=text,prop='cone',x=round(x,1),z=round(z,1),left=math.ceil(max(0,c['left'])),n=2 if c['aboard'] else 1,of=2 if c['hard'] else 1,pay=64 if c['aboard'] else 38)
