"""Guns and hold-ups. Nobody dies: whoever falls goes to the hospital.

A clerk reacts to a gun pointed at them: hands up, fills the bag when ordered, reaches for the phone
when the aim goes away (aiming again stops the call), or draws a gun of their own.
Players without a gun and without a search cannot be hurt by other players.
"""
import math,random
from plan import STORES,KINDS,LOTS,HOUSE,BANK,BANK_GUARD

GUN,AMMO,MASK=450,60,40        # prices
ROUNDS=12
REACH=30.0
CLERK=(-.91,-2.94)
CALL=3.6          # seconds to complete a call
FILL=6.0
SAY={'maos':['Calma! Não atira!','Por favor, eu tenho família!','Leva tudo, só abaixa isso!'],'sacola':['Tá, tá, estou colocando!','É tudo o que tem no caixa!'],
     'telefone':['Alô, polícia? Rápido!','190, é um assalto!'],'arma':['Aqui não, vagabundo!','Você escolheu a loja errada!'],'fim':['Ele foi por ali!','Fui assaltado!']}

def dist(a,b):return math.hypot(a[0]-b[0],a[1]-b[1])

class Clerk:
    def __init__(self):
        self.state='calmo'     # calmo, maos, sacola, telefone, arma, caido
        self.t=0.0
        self.loose=0.0         # seconds without the gun on them
        self.fill=0.0
        self.cash=0            # money in the bag on the counter
        self.empty=0.0         # the register was emptied; seconds until there is money again
        self.called=False
        self.who=''
        self.masked=False
        self.say=''
        self.say_for=0.0
    def go(self,state):self.state,self.t=state,0.0

class Holdup:
    def __init__(self,world):
        self.w=world
        self.random=random.Random()
        self.clerks={}

    def setup(self,u):
        for k,v in (('gun',False),('ammo',0),('mask',False)):u.setdefault(k,v)
    def enter(self,p):p.update(armed=False,mask=False,hands=False,hp=100.0,hurt=0.0,safe=0.0,shot=0.0,aim=None,warned=0.0,dress=False,cuffs=False)
    def user(self,name):return self.w.data['accounts'][name]
    def clerk(self,j):return self.clerks.setdefault(j,Clerk())
    def spot(self,j):return STORES[j][0]+CLERK[0],STORES[j][1]+CLERK[1]
    def brave(self,j):return j*7%10<3

    def room(self,x,z,level=0):
        """Shop index, ('casa', lot) or None in the street."""
        if level:return ('andar',level)
        for j,(sx,sz,*_) in enumerate(STORES):
            if abs(x-sx)<6 and -4.7<z-sz<4.8:return j
        for i,((lx,lz),l) in enumerate(zip(LOTS,self.w.data['lots'])):
            if l['step']>=2 and HOUSE[0]<x-lx<HOUSE[2] and HOUSE[1]<z-lz<HOUSE[3]:return ('casa',i)
        return None

    def clear(self,a,b):
        """No building between two places of the street."""
        n=int(dist(a,b))
        return all(self.room(a[0]+(b[0]-a[0])*k/n,a[1]+(b[1]-a[1])*k/n) is None for k in range(1,n))

    # --------------------------------------------------------------- actions
    def draw(self,name):
        p,u=self.w.online[name],self.user(name)
        if p['armed']:
            p['armed']=False
            return 'Arma guardada.'
        if not u['gun'] and not p['cop']:return 'Você não tem uma arma.'
        if self.w.cinema.at(p):
            self.w.crime.raise_heat(name,1)
            return 'O policial da porta viu a arma e mandou guardar.'
        if p['car']>=0 or p['level'] or p['carry'] or p['shift'] or p['task'] or u['jail']>0:return 'Agora não.'
        p.update(armed=True,hands=False,phone=None,tab='',talk=-1)
        return 'Arma na mão. Aponte com a câmera.'

    def cover(self,name):
        p,u=self.w.online[name],self.user(name)
        if not u['mask'] or u['jail']>0:return 'Você não tem uma máscara. O Ateliê vende.'
        p['mask']=not p['mask']
        return 'Rosto coberto: as câmeras não reconhecem você.' if p['mask'] else 'Máscara guardada.'

    def yield_(self,name):
        p=self.w.online[name]
        if p['car']>=0 or p['level'] or self.user(name)['jail']>0:return ''
        p.update(hands=not p['hands'],armed=False,task=None)
        return 'Mãos para cima.' if p['hands'] else 'Você abaixou as mãos.'

    def targets(self,name):
        """Everybody the gun points at, nearest first: (distance, kind, id)."""
        p=self.w.online[name]
        here=(p['x'],p['z'])
        room=self.room(*here,p['level'])
        fx,fz=-math.sin(p['a']),-math.cos(p['a'])
        out=[]
        def test(kind,i,x,z):
            dx,dz=x-here[0],z-here[1]
            ahead=dx*fx+dz*fz
            if not .3<ahead<REACH or abs(dx*fz-dz*fx)>.42+ahead*.035:return
            other=room if kind in ('caixa','guarda') else self.room(x,z)
            if other!=room or room is None and not self.clear(here,(x,z)):return
            out.append((ahead,kind,i))
        if isinstance(room,int) and self.clerk(room).state!='caido':test('caixa',room,*self.spot(room))
        if room==BANK and not self.w.heist.guarded() and self.w.heist.guard.state!='caido':test('guarda',0,STORES[BANK][0]+BANK_GUARD[0],STORES[BANK][1]+BANK_GUARD[1])
        for w in self.w.mobility.crowd:
            if w.state not in (1,2,5):test('npc',w.i,w.x,w.z)
        for o in self.w.mobility.officers:
            if o.down<=0:test('policial',o.serial,o.x,o.z)
        for n,q in self.w.online.items():
            if n!=name and q['car']<0 and q['down']<=0 and q['level']==p['level']:test('jogador',n,q['x'],q['z'])
        return sorted(out,key=lambda t:t[0])

    def shoot(self,name):
        p,u=self.w.online[name],self.user(name)
        if not p['armed'] or p['shot']>0 or p['down']>0 or p['scene']:return ''
        kind=u['kind']
        if not kind and not p['cop']:
            if u['ammo']<1:return 'Sem munição. A oficina vende por baixo do pano.'
            u['ammo']-=1
        p.update(shot=.42,gesture='tiro',duration=.3)
        sim=self.w.mobility
        x,z=p['x'],p['z']
        sim.emit('shot',x-math.sin(p['a'])*.7,z-math.cos(p['a'])*.7,1)
        if kind>1:return self.toy(name,p,kind)
        room=self.room(x,z)
        seen=any(w.state not in (1,5) and dist((w.x,w.z),(x,z))<26 for w in sim.crowd) or isinstance(room,int)
        sim.panic(x,z,24)
        hit=self.targets(name)
        if not hit:
            # A warning shot scares the clerk away from the phone.
            if isinstance(room,int) and not p['cop']:
                c=self.clerk(room)
                if c.state in ('telefone','arma'):c.go('maos')
                c.who,c.loose=name,0
            if seen and not p['cop']:self.w.crime.raise_heat(name,1 if self.w.crime.stars(name)<2 else .3)
            return ''
        _,kind,i=hit[0]
        return getattr(self,'hit_'+kind)(name,p,i) or ''

    def toy(self,name,p,kind):
        """The freezing ray (2) and the wind cannon (3) hurt nobody and call no police."""
        hit=self.targets(name)
        if not hit:return ''
        _,what,i=hit[0]
        sim=self.w.mobility
        push=11 if kind==3 else 0
        vx,vz=-math.sin(p['a'])*push,-math.cos(p['a'])*push
        if what=='jogador':
            q=self.w.online[i]
            if q['god'] or q['small'] or q['scene'] or q['evict'] or q['task']:return ''
            if kind==2:
                q['ice']=5.0
                self.w.crime.tell(i,'Você foi congelado por 5 segundos!')
            else:self.w.knock(q,vx,vz)
        elif what=='npc':
            w=sim.crowd[i]
            w.strike(sim,vx or .1,vz or .1)
            w.clock=5
        elif what=='policial':next(o for o in sim.officers if o.serial==i).down=5
        return ''

    def blood(self,x,z,power=1):self.w.mobility.emit('blood',x,z,power)

    def hit_caixa(self,name,p,j):
        c=self.clerk(j)
        c.go('caido')
        c.who=name
        c.say=''
        x,z=self.spot(j)
        self.blood(x,z)
        self.w.mobility.emit('scream',x,z,1,0,j)
        self.w.medic.post('caixa',j)
        self.w.crime.raise_heat(name,3)
        self.w.cases.add('assalto','loja',j,x,z,'',name,not p['mask'])
        return 'O atendente caiu. A ambulância e a polícia estão a caminho!'

    def hit_guarda(self,name,p,_):
        g=self.w.heist.guard
        g.go('caido')
        g.say=''
        x,z=self.w.heist.spot(BANK_GUARD)
        self.blood(x,z)
        self.w.mobility.emit('scream',x,z,1,0,3)
        if not self.w.heist.stage:self.w.medic.post('vigia',BANK)
        self.w.crime.raise_heat(name,2.5)
        self.w.cases.add('assalto','loja',BANK,x,z,'',name,not p['mask'])
        return 'O vigia caiu!'

    def hit_npc(self,name,p,i):
        w=self.w.mobility.crowd[i]
        w.strike(self.w.mobility,-math.sin(p['a'])*1.6,-math.cos(p['a'])*1.6)
        w.clock=11
        self.w.medic.injured(w)
        self.blood(w.x,w.z)
        self.w.crime.raise_heat(name,2)
        if i<27:
            u=self.user(name)
            u['friends'][str(i)]=0
        self.w.cases.add('agressao','rua',-1,w.x,w.z,'',name,not p['mask'])
        return 'Você feriu alguém. A polícia vem aí!'

    def hit_policial(self,name,p,serial):
        o=next(o for o in self.w.mobility.officers if o.serial==serial)
        o.down=9
        self.blood(o.x,o.z)
        self.w.crime.raise_heat(name,1.5)
        return 'Você atirou em um policial!'

    def hit_jogador(self,name,p,other):
        q=self.w.online[other]
        if not (q['armed'] or q['cop'] or self.w.crime.stars(other)):
            self.w.crime.raise_heat(name,1)
            return 'Só dá para ferir quem está armado ou é procurado.'
        # An officer may shoot at a criminal, never at a colleague.
        right=p['cop'] and not q['cop']
        self.wound(other,68 if self.user(name)['kind']==1 else 34,'' if right else name)
        if not right:self.w.crime.raise_heat(name,1.5 if q['cop'] else 1)
        return ''

    def wound(self,name,amount,by=''):
        p=self.w.online[name]
        if p['hp']<=0 or p['scene'] or p['god'] or p['small']:return
        p.update(hp=max(0,p['hp']-amount),safe=9.0)
        self.blood(p['x'],p['z'],amount/40)
        self.w.crime.tell(name,'Você foi atingido!')
        if p['hp']>0:return
        p.update(hurt=6.0,down=7.5,v=[0.0,0.0],fall=p['a']+math.pi,armed=False,hands=False,task=None,shift=None,gesture='',duration=0,by=by,msg='Você caiu. A ambulância está vindo.',seq=p['seq']+1)
        self.w.mobility.emit('scream',p['x'],p['z'],1,0,sum(map(ord,name)))
        self.w.medic.fall(name)
        if by:self.w.cases.add('agressao','rua',-1,p['x'],p['z'],name,by,not self.w.online[by]['mask'])

    def hospital(self,name):
        p,u=self.w.online[name],self.user(name)
        p.update(hp=70.0,down=0,safe=0)
        if u['heat']>=1:
            self.w.crime.arrest(name)
            return
        j=min((j for j,k in enumerate(KINDS) if k=='clinic'),key=lambda j:dist(STORES[j],(p['x'],p['z'])))
        fee=min(u['cash'],60)
        u['cash']-=fee
        x,z=STORES[j][0]+1.2,STORES[j][1]+1.6
        u.update(x=x,z=z)
        p.update(x=x,z=z,level=0,a=0)
        room=self.w.medic.admit(name,j)
        p.update(msg=f"Você acordou em {self.w.firms.title(j)}{', '+room if room else ''} • curativo {fee} EC",seq=p['seq']+1)
        self.w.save()

    # ------------------------------------------------------------- the menu
    def at(self,p):
        """The shop being held up by this player, or -1."""
        if not p['armed'] or p['level'] or p['cop']:return -1
        j=self.room(p['x'],p['z'])
        return j if isinstance(j,int) and KINDS[j]!='police' else -1

    def loot(self,p):
        """The shop whose bag of money is within reach."""
        j=self.at(p)
        c=self.clerks.get(j) if isinstance(j,int) and j>=0 else None
        return j if c and c.cash and c.state!='arma' and dist((p['x'],p['z']),(STORES[j][0],STORES[j][1]-1.25))<=2.6 else -1

    def menu(self,name,j):
        c=self.clerk(j)
        rows=[]
        if c.state in ('maos','telefone') and not c.cash and c.empty<=0:rows.append(['sacola','Põe o dinheiro na sacola!','Ordem'])
        if c.cash and c.state!='arma':rows.append(['pegar','Pegar a sacola',f'{c.cash} EC'])
        title={'calmo':'Aponte para o atendente','maos':'Ele se rendeu. Não tire a mira','sacola':f'Enchendo a sacola • {min(99,round(c.fill/FILL*100))}%',
               'telefone':'Ele está ligando para a polícia!','arma':'Ele puxou uma arma!','caido':'Atendente ferido'}[c.state]
        if c.empty>0 and not c.cash and c.state=='maos':title='O caixa está vazio'
        extra=''
        if j==BANK:
            title,more=self.w.heist.menu(name)
            rows=more+rows
            extra=self.w.heist.stage+str(len(more))
        return dict(id=f'r{j}{c.state}{bool(c.cash)}{extra}',title=title,hint='Assalto',rows=rows)

    def act(self,name,what,j):
        p,u=self.w.online[name],self.user(name)
        c=self.clerk(j)
        if what=='anunciar' and j==BANK:return self.w.heist.announce(name)
        if what=='sacola' and c.state in ('maos','telefone') and not c.cash and c.empty<=0:
            if not (p['aim'] and p['aim'][0]=='caixa'):return 'Aponte para ele primeiro.'
            c.go('sacola')
            c.fill,c.who=0.0,name
            self.speak(c,'sacola')
            return ''
        if what=='pegar' and c.cash and c.state!='arma':
            if dist((p['x'],p['z']),(STORES[j][0],STORES[j][1]-1.25))>2.6:return 'Chegue até o balcão.'
            cash,c.cash=c.cash,0
            c.empty=900.0
            u['cash']+=cash
            u['loot']+=cash
            p.update(gesture='wave',duration=.6)
            self.w.cases.add('assalto','loja',j,p['x'],p['z'],'',name,not p['mask'])
            self.w.crime.blame(u,('shop',j),30)
            self.w.town.report('Assalto: '+self.w.firms.name(j))
            self.w.firms.robbed(j)
            self.w.save()
            return f'Você levou {cash} EC. Saia antes que a polícia chegue!'
        return ''

    def speak(self,c,kind):c.say,c.say_for=self.random.choice(SAY[kind]),3.6

    # ----------------------------------------------------------------- time
    def advance(self,dt):
        gunmen={}
        for name,p in self.w.online.items():
            p['shot']=max(0,p['shot']-dt)
            p['safe']=max(0,p['safe']-dt)
            if p['hurt']>0:
                p['hurt']-=dt
                if p['hurt']<=0:
                    p['hurt']=0
                    self.hospital(name)
                continue
            if p['safe']<=0:p['hp']=min(100,p['hp']+2*dt)
            if p['armed'] and (p['car']>=0 or p['level'] or p['down']>0):p['armed']=False
            if p['hands'] and p['walk']:p['hands']=False
            p['aim']=None
            if not p['armed']:continue
            found=self.targets(name)
            if found:p['aim']=found[0][1:]
            j=self.at(p)
            if j>=0:gunmen.setdefault(j,[]).append(name)
        for j in set(self.clerks)|set(gunmen):self.react(j,self.clerk(j),gunmen.get(j,[]),dt)

    def react(self,j,c,here,dt):
        c.t+=dt
        c.empty=max(0,c.empty-dt)
        c.say_for=max(0,c.say_for-dt)
        if c.say_for==0:c.say=''
        aimed=[n for n in here if self.w.online[n]['aim']==('caixa',j)]
        c.loose=0.0 if aimed else c.loose+dt
        if aimed:c.who,c.masked=aimed[0],self.w.online[aimed[0]]['mask']
        x,z=self.spot(j)
        sim=self.w.mobility
        if c.state=='calmo':
            if aimed and c.t>.5:
                c.go('maos')
                c.called=False
                self.speak(c,'maos')
                sim.panic(STORES[j][0],STORES[j][1],6.4)
        elif c.state=='maos':
            if c.loose>1.5 and not (c.called and not here):
                if here and self.brave(j) and c.t>1.5:
                    c.go('arma')
                    self.speak(c,'arma')
                elif not c.called:
                    c.go('telefone')
                    self.speak(c,'telefone')
            if not here and c.called and c.loose>12:c.go('calmo')
        elif c.state=='sacola':
            if c.loose>.9:c.go('maos')
            else:
                c.fill+=dt
                if c.fill>=FILL:
                    c.cash=self.random.randint(110,210)
                    c.go('maos')
                    self.w.crime.tell(c.who,'A sacola está no balcão. Pegue!')
        elif c.state=='telefone':
            if aimed and c.t>.3:
                c.go('maos')
                self.speak(c,'maos')
                self.w.crime.tell(c.who,'Você impediu a ligação.')
            elif c.t>CALL:
                c.called=True
                c.go('maos')
                c.loose=0
                self.speak(c,'fim')
                sim.emit('alarm',x,z,1)
                if c.who in self.w.online:
                    self.w.crime.raise_heat(c.who,2)
                    self.w.crime.tell(c.who,'O atendente chamou a polícia!')
        elif c.state=='arma':
            if aimed and c.t<1.0 and c.loose==0 and self.random.random()<dt*1.2:
                c.go('maos')
                self.speak(c,'maos')
            elif not here:c.go('maos')
            elif c.t>1.3:
                c.t=0.0
                name=here[0]
                q=self.w.online[name]
                sim.emit('shot',x,z,.9)
                if self.random.random()<max(.25,.8-.07*dist((q['x'],q['z']),(x,z))):self.wound(name,30)
                if not c.called:
                    c.called=True
                    self.w.crime.raise_heat(name,2)
        elif c.t>45:
            c.go('calmo')
            c.called=False

    def back(self,j):
        """The clerk tidies the shelf behind for some seconds, with the back to the shop."""
        return (self.w.data['seconds']+j*3.7)%12<5

    def snapshot(self,name):
        """The clerk of the shop where the player is, and the player's own gun."""
        p,u=self.w.online[name],self.user(name)
        j=self.room(p['x'],p['z']) if not p['level'] else None
        me=dict(has=u['gun'] or bool(p['cop']),armed=p['armed'],ammo=-1 if u['kind'] or p['cop'] else u['ammo'],kind=u['kind'],hp=round(p['hp']),mask=u['mask'],hands=p['hands'],aim=p['aim'][0] if p['aim'] else '')
        if not isinstance(j,int):return dict(gun=me,clerk=None)
        c=self.clerks.get(j)
        return dict(gun=me,clerk=dict(state=c.state if c else 'calmo',back=self.back(j) and (not c or c.state=='calmo'),say=c.say if c else '',bag=bool(c and c.cash)))
