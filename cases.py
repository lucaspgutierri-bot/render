"""Police reports about things that really happened, the 190 call and the cameras of the city.

Every crime leaves a case in data['casos'], with who was near and whether a camera saw a bare face.
A player tells the officer at the counter what happened and who did it. The police compare it with
the real case: a patrol visits the place and the suspect becomes wanted, even when offline.
"""
import math,random
from plan import STORES,KINDS,CAMS

FRESH=3600           # a case can be reported for one city day
WHAT={'assalto':'Um assalto em uma loja','furto':'Um furto em uma loja','arrombamento':'Entraram em uma casa','agressao':'Alguém foi ferido','carteira':'Bateram uma carteira','carro':'Levaram um carro'}
WORK=24.0            # seconds of investigation

def dist(a,b):return math.hypot(a[0]-b[0],a[1]-b[1])

class Cases:
    def __init__(self,world):
        self.w=world
        self.random=random.Random()
        self.list=world.data.setdefault('casos',[])
        self.next=420.0

    def setup(self,u):
        u.setdefault('trote',0)
    def enter(self,p):p.update(report=None,cam=-1,met={},called=0.0)
    def now(self):return self.w.data['seconds']

    def near(self,x,z,reach=24):return [n for n,p in self.w.online.items() if dist((p['x'],p['z']),(x,z))<reach]

    def add(self,kind,where,i,x,z,victim,by,seen):
        """seen: a camera caught the face. by is a player, or #n for a resident."""
        for c in self.list:
            if c['by']==by and c['kind']==kind and self.now()-c['at']<20:return c
        seen=seen and not self.w.weather.out       # no power, no cameras
        c=dict(id=self.list[-1]['id']+1 if self.list else 101,kind=kind,place=self.w.firms.title(i) if where=='loja' else 'Casa' if where=='casa' else 'Rua',
            x=round(x,1),z=round(z,1),at=self.now(),victim=victim,by=by,seen=seen,near=[n for n in self.near(x,z) if n!=by],state='aberto',told='',left=0.0)
        self.list.append(c)
        del self.list[:-60]
        return c

    # ------------------------------------------------------------- the report
    def name(self,by):
        from life import NAMES
        return NAMES[int(by[1:])]+' (morador)' if by.startswith('#') else by

    def rows(self,name):
        """Rows of the counter of the police station."""
        return [['ocorrencia','Registrar ocorrência','Conte o que houve'],['cameras','Ver as câmeras da cidade','Ao vivo']]

    def menu(self,name,i):
        p=self.w.online[name]
        r=p['report']
        if p['tab']!='ocorrencia' or not r:return None
        back=[['desistir','Desistir','']]
        if r['step']==0:return dict(id=f's{i}',title='Agente: o que aconteceu?',hint='Ocorrência',rows=[['o_'+k,t,''] for k,t in WHAT.items()]+back)
        if r['step']==1:
            who=[n for n,t in sorted(p['met'].items(),key=lambda q:-q[1]) if self.now()-t<900][:5]
            found=self.match(name,r['kind'])
            if found and found['by'].startswith('#'):
                # Among some residents, the one who ran away.
                k=int(found['by'][1:])
                who=['#%d'%((k+d*5)%27) for d in range(4)]
                who.sort(key=lambda n:int(n[1:]))
            r['who']=who
            return dict(id=f's{i}',title='Agente: você sabe quem foi?',hint='Ocorrência',rows=[[f'q_{k}',self.name(n),''] for k,n in enumerate(who)]+[['q_x','Não sei. Vejam as câmeras','']]+back)
        text=self.name(r['by']) if r['by'] else 'autor desconhecido'
        return dict(id=f's{i}',title=f"{WHAT[r['kind']]} • {text}",hint='Ocorrência',rows=[['assinar','Está certo. Assinar o boletim','']]+back)

    def match(self,name,kind):
        """The latest real case of this kind that involved the player."""
        return next((c for c in reversed(self.list) if c['kind']==kind and c['state']=='aberto' and self.now()-c['at']<FRESH and name!=c['by'] and (c['victim']==name or name in c['near'])),None)

    def act(self,name,what,i):
        p=self.w.online[name]
        if KINDS[i]!='police':return None
        if what=='cameras':
            if self.w.weather.out:return 'Sem energia: as câmeras estão desligadas.'
            p.update(cam=0,tab='',phone=None)
            return ''
        if what=='ocorrencia':
            p.update(tab='ocorrencia',report=dict(step=0,kind='',by='',who=[]))
            return ''
        r=p['report']
        if p['tab']!='ocorrencia' or not r:return None
        if what=='desistir':
            p.update(tab='',report=None)
            return 'Ocorrência cancelada.'
        if r['step']==0 and what[:2]=='o_' and what[2:] in WHAT:
            r.update(step=1,kind=what[2:])
            self.menu(name,i)       # writes the list of people
        elif r['step']==1 and what[:2]=='q_':
            if what=='q_x':r.update(step=2,by='')
            elif what[2:].isdigit() and int(what[2:])<len(r['who']):r.update(step=2,by=r['who'][int(what[2:])])
        elif r['step']==2 and what=='assinar':
            p.update(tab='',report=None,gesture='wave',duration=1.2)
            return self.file(name,r)
        return ''

    def file(self,name,r):
        u=self.w.data['accounts'][name]
        c=self.match(name,r['kind'])
        if not c:
            u['trote']+=1
            if u['trote']>2:
                fine=min(40,u['cash'])
                u['cash']-=fine
                return f'Não há nada parecido registrado. Falsa comunicação: multa de {fine} EC.'
            return 'O agente procurou e não achou nada parecido. Só registre o que aconteceu.'
        c.update(state='investigando',told=name,accused=r['by'],left=WORK)
        self.w.crime.visit(c['x'],c['z'])
        return f"Boletim nº {c['id']} registrado. Uma viatura foi ao local."

    def close(self,c):
        """The investigation ends."""
        named=c.get('accused')==c['by']
        known=named or c['seen'] and not c.get('accused')
        users=self.w.data['accounts']
        npc=c['by'].startswith('#')
        text=f"Boletim nº {c['id']}: "
        if known:
            c['state']='resolvido'
            who=self.name(c['by'])
            text+=f'{who} foi identificado'+(' e detido.' if npc else ' e está sendo procurado.')
            if not npc and c['by'] in users:
                bad=users[c['by']]
                self.w.crime.setup(bad)
                if c['by'] in self.w.online:
                    self.w.crime.raise_heat(c['by'],2)
                    self.w.crime.tell(c['by'],'Registraram uma ocorrência contra você. A polícia te identificou!')
                elif bad['jail']<=0:bad['heat']=max(bad['heat'],2.0)
        else:
            c['state']='arquivado'
            text+='a pessoa apontada não foi quem fez.' if c.get('accused') else 'as câmeras não mostram o rosto. Arquivado.'
        pay=60 if c['victim']==c['told'] else 40 if known else 0
        if pay and c['told'] in users:
            users[c['told']]['cash']+=pay
            text+=f" Você recebeu {pay} EC de {'indenização' if c['victim']==c['told'] else 'recompensa'}."
        self.w.crime.tell(c['told'],text)
        self.w.save()

    # -------------------------------------------------------------- the phone
    def page(self,name):
        rows=[['ligar_190','Ligar 190: crime aqui agora','']]+self.w.justice.rows(name)
        mine=[c for c in reversed(self.list) if c['told']==name][:4]
        rows+=[[f"info_{c['id']}",f"Boletim nº {c['id']} • {c['place']}",{'investigando':'Em investigação','resolvido':'Resolvido','arquivado':'Arquivado'}.get(c['state'],'Aberto')] for c in mine]
        return 'Polícia • 190',rows,'' if mine else 'Para registrar uma ocorrência, vá à Delegacia.'

    def call(self,name):
        p,u=self.w.online[name],self.w.data['accounts'][name]
        if p['called']>0:return 'A central já atendeu você. Aguarde.'
        p['called']=20.0
        c=next((c for c in reversed(self.list) if c['by']!=name and self.now()-c['at']<90 and dist((c['x'],c['z']),(p['x'],p['z']))<45),None)
        # A gun in the hand of somebody close is enough.
        armed=next((n for n,q in self.w.online.items() if n!=name and q['armed'] and dist((q['x'],q['z']),(p['x'],p['z']))<30),'')
        who=armed or (c['by'] if c and not c['by'].startswith('#') else '')
        if who in self.w.online:
            self.w.crime.raise_heat(who,2)
            return 'Viatura a caminho! Fique longe e em segurança.'
        if c:
            self.w.crime.visit(c['x'],c['z'])
            return 'Viatura a caminho do local.'
        u['trote']+=1
        return 'A central não encontrou nenhuma emergência. Trote é crime.'

    # ------------------------------------------------------------ the cameras
    def watch(self,name,what):
        p=self.w.online[name]
        if what=='cam_sair':p['cam']=-1
        elif what in ('cam_mais','cam_menos'):p['cam']=(p['cam']+(1 if what=='cam_mais' else -1))%len(CAMS)
        return ''

    # ----------------------------------------------------------------- time
    def advance(self,dt):
        for name,p in self.w.online.items():
            p['called']=max(0,p['called']-dt)
            if self.w.tick%20==0:
                for n in self.near(p['x'],p['z'],16):
                    if n!=name:p['met'][n]=self.now()
            if p['cam']>=0 and (p['walk'] or self.w.data['accounts'][name]['jail']>0):p['cam']=-1
        for c in self.list:
            if c['state']!='investigando':continue
            c['left']-=dt
            if c['left']<=0:self.close(c)
        # Now and then a resident steals from a shop next to somebody.
        self.next-=dt
        if self.next<=0:
            self.next=self.random.uniform(420,800)
            self.thief()

    def thief(self):
        """A resident runs out of a shop. Whoever saw it can report it and point the right person."""
        sim=self.w.mobility
        out=[w for w in sim.crowd[:27] if w.state==0 and not w.room and w.hold<=0 and any(p['level']==0 and p['car']<0 and dist((p['x'],p['z']),(w.x,w.z))<20 for p in self.w.online.values())]
        if not out:return
        w=self.random.choice(out)
        j=min((j for j,k in enumerate(KINDS) if k!='police'),key=lambda j:dist(STORES[j],(w.x,w.z)))
        self.add('furto','loja',j,w.x,w.z,'',f'#{w.i}',False)
        w.state,w.clock=4,7.0
        sim.emit('shout',w.x,w.z,1,0,w.i)
        from life import NAMES
        for n in self.near(w.x,w.z):self.w.crime.tell(n,f'Pega ladrão! {NAMES[w.i]} saiu correndo de {self.w.firms.title(j)}.')
