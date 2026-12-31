"""Working in a shop by really serving people, and complaining about the service.

One player at a time works in each shop. Orders come from residents and from other players, who paid
and wait at the counter. The worker fetches each thing and hands it over. Whoever waits too long can
complain to the boss: each fair complaint costs part of the pay and the third one costs the job.
"""
import math,random
from plan import STORES,KINDS,ROOMS,SUITE
from firms import PLOT

ORDERS=5             # served in one shift
PATIENCE=42.0
FAIR=24.0            # a complaint is fair after waiting this long
AWAY=9.0             # or when the worker has been out of the shop this long
LIMIT=3
DAY=3600
# kind: what is fetched, what is done with it
STEPS={'cafe':('Pegue os ingredientes','Prepare o pedido'),'market':('Pegue na prateleira','Embale a compra'),'clinic':('Busque a ficha','Separe o remédio'),
       'gym':('Busque a toalha','Ajuste a esteira'),'books':('Ache o livro','Embrulhe o livro'),'gallery':('Busque o catálogo','Confira a obra'),
       'lobby':('Busque a chave','Confira a reserva'),'garden':('Escolha as flores','Monte o arranjo'),'build':('Separe as tábuas','Amarre a carga'),'garage':('Busque a peça','Prepare a ferramenta'),
       'fashion':('Ache o tamanho','Passe a peça'),'police':('Busque o formulário','Carimbe o documento'),'office':('Imprima o contrato','Confira os dados')}
REGULARS=['uma senhora de óculos','um rapaz com fone','uma mãe com pressa','um turista','uma estudante','um pescador','um casal','um senhor de chapéu']
ANGRY=['Que demora! Vou falar com o gerente.','Desisto. Cadê o atendente?','Atendimento péssimo!']

class Service:
    def __init__(self,world):
        self.w=world
        self.random=random.Random()
        self.shifts={}       # shop: the shift running there
        self.stops={}

    def setup(self,u):u.setdefault('fired',{})
    def enter(self,p):p.update(work=-1,served=None)
    def user(self,name):return self.w.data['accounts'][name]
    def day(self):return int(self.w.data['seconds']//DAY)

    def stations(self,j):
        """Free places beside the furniture, far from the counter."""
        if j>=PLOT:return self.w.plots.stations(j)
        if j in self.stops:return self.stops[j]
        sx,sz=self.w.firms.place(j)
        out=[]
        for _,fx,fz,w,d in ROOMS[j]:
            for x,z in ((fx-w/2-.5,fz),(fx+w/2+.5,fz),(fx,fz+d/2+.5),(fx,fz-d/2-.5)):
                if z<-1 and abs(x)<2 or math.hypot(x,z+1.25)<2.2 or abs(x)>5.2 or not -4<z<3.9:continue
                if not self.w.blocked(sx+x,sz+z) and all(math.hypot(x-a,z-b)>1.4 for a,b in out):out.append((x,z))
        self.stops[j]=out or [(-1.8,1.8),(1.8,1.8)]
        return self.stops[j]

    def worker(self,j):
        s=self.shifts.get(j)
        return s['name'] if s else ''

    def banned(self,u,kind):return u['fired'].get(kind,-9)>=self.day()

    # ------------------------------------------------------------- the shift
    def start(self,name,j):
        p,u=self.w.online[name],self.user(name)
        kind=self.w.firms.kind(j)
        if self.banned(u,kind):return 'O gerente dispensou você hoje. Volte amanhã.'
        why=self.w.firms.refuse_work(name,j)
        if why:return why
        if self.w.firms.short(j):return 'A loja está sem estoque.'
        if j in self.shifts:return f'{self.worker(j)} já está atendendo aqui.'
        if p['gig'] or p['work']>=0 or p['duty'] or p['cop'] or p['job2']:return 'Termine o outro trabalho antes.'
        self.shifts[j]=dict(name=name,queue=[],served=0,angry=0,gone=0.0,wait=1.0,tips=0,quick=0,done=0,part=0)
        p['work']=j
        return 'Você está atendendo. Siga a marca e entregue no balcão.'

    def order(self,j,who,what,label,paid=0):
        a,b=self.random.sample(self.stations(j),2) if len(self.stations(j))>1 else self.stations(j)*2
        texts=STEPS.get(self.w.firms.kind(j),STEPS['market'])
        self.shifts[j]['queue'].append(dict(who=who,what=what,label=label,paid=paid,t=0.0,step=0,stops=[(a,texts[0]),(b,texts[1]),(self.w.plots.desk(j) if j>=PLOT else (0,-.75),'Entregue no balcão')]))

    def buy(self,name,j,what,label,paid):
        """A player ordered something in a shop with a player at work."""
        self.order(j,name,what,label,paid)
        q=self.shifts[j]['queue']
        q.insert(1 if len(q)>1 and q[0]['step'] else 0,q.pop())
        self.w.crime.tell(self.worker(j),f'{name} pediu: {label.lower()}. Capriche!')
        return f'Pedido feito. {self.worker(j)} vai atender você.'

    def waiting(self,name,j):
        s=self.shifts.get(j)
        return next((o for o in s['queue'] if o['who']==name),None) if s else None

    def stop(self,s,j):
        if not s['queue']:return None
        o=s['queue'][0]
        (x,z),text=o['stops'][o['step']]
        sx,sz=self.w.firms.place(j)
        return sx+x,sz+z,text,o

    def here(self,p):
        j=p['work']
        s=self.shifts.get(j)
        at=self.stop(s,j) if s else None
        return bool(at) and not p['level'] and p['car']<0 and math.hypot(p['x']-at[0],p['z']-at[1])<1.35

    def use(self,name):
        p=self.w.online[name]
        j=p['work']
        s=self.shifts[j]
        x,z,text,o=self.stop(s,j)
        if o['step']<2:
            def done(n):
                if self.shifts.get(j) is s and s['queue'] and s['queue'][0] is o:o['step']+=1
                return ''
            return self.w.scenes.work(name,'atender',text,1.6 if o['step'] else 1.1,done,gesture='mexer')
        if self.w.medic.exam(j,o,name):return 'Ouça o paciente e escolha o tratamento.'
        s['queue'].pop(0)
        s['done']+=1
        s['served']+=max(1,4-int(o['t']/9))
        p.update(gesture='wave',duration=.9)
        buyer=self.w.online.get(o['who'])
        why=self.w.firms.kind(j)=='build' and buyer and self.w.life.no_need(o['who'],buyer,o['what'])
        if why:
            # Bought elsewhere meanwhile: what was paid goes back and nothing leaves the shop.
            self.user(o['who'])['cash']+=o['paid']
            self.w.crime.tell(o['who'],why+' O dinheiro voltou.')
            s['wait']=.8
            return 'O cliente não precisa mais.'
        s['part']+=self.w.firms.sale(j,o['paid'],name)
        if o['who'] in self.w.online:
            q,v=self.w.online[o['who']],self.user(o['who'])
            q['served']=dict(j=j,by=name,left=60.0,told=False)
            text=self.w.life.shop(o['who'],q,v,j,o['what'],True)
            self.w.crime.tell(o['who'],f'{name} entregou. '+text)
            s['tips']+=8
        elif self.w.mobility.routine.buyers(j):s['tips']+=3      # somebody really in the shop
        if s['done']>=ORDERS:return self.finish(name)
        s['wait']=.8
        return f"Atendido! {s['done']} de {ORDERS}."

    def finish(self,name,why=''):
        p,u=self.w.online[name],self.user(name)
        j=p['work']
        s=self.shifts.pop(j)
        p['work']=-1
        kind=self.w.firms.kind(j)
        life=self.w.life
        for o in s['queue']:self.give_back(o,j)
        old=life.level(u,kind)
        share=s['done']/ORDERS*(1-.25*s['angry'])
        pay=max(0,round(((30+9*old)+3*s['served'])*share*(.85+.3*life.mood(u)/100)*(1.2 if life.night() else 1)*self.w.town.bonus(u)))+s['tips']
        u['cash']+=pay
        u['jobs'][kind]=u['jobs'].get(kind,0)+round(20*share)
        life.add(u,{0:-7,1:-7,2:-6,3:-5,4:-3,5:8})
        text=(why or f"Turno concluído: {s['done']} atendidos")+f', +{pay} EC.'
        if s['part']:text+=f" Sua parte nas vendas: {s['part']} EC."
        if s['angry']:text+=f" {s['angry']} reclamação(ões) no caminho."
        new=life.level(u,kind)
        if new>old:
            from life import TITLES
            text+=f' Promoção: {TITLES[new-1]}!'
        if s['done']>=ORDERS:text+=life.wish(name,'trabalho')
        self.w.save()
        return text

    def give_back(self,o,j):
        if o['who'] in self.w.data['accounts']:
            self.user(o['who'])['cash']+=o['paid']
            self.w.crime.tell(o['who'],'O pedido foi cancelado e o dinheiro voltou.')

    # ------------------------------------------------------------ complaints
    def rows(self,name,j):
        """Rows of a customer about who serves here."""
        s=self.shifts.get(j)
        p=self.w.online[name]
        if s and s['name']==name:return [['encerrar','Encerrar o turno',f"{s['done']} de {ORDERS}"]]
        rows=[]
        if self.waiting(name,j):rows.append(['cancelar','Cancelar o pedido','Devolve o dinheiro'])
        got=p['served'] if p['served'] and p['served']['j']==j else None
        if s and (self.waiting(name,j) or s['gone']>2):rows.append(['reclamar','Reclamar com o gerente',s['name']])
        elif got and not got['told']:rows.append(['elogiar','Elogiar o atendimento',got['by']])
        return rows

    def act(self,name,what,j):
        s=self.shifts.get(j)
        p=self.w.online[name]
        if what=='encerrar' and s and s['name']==name:return self.finish(name,'Turno encerrado')
        if what=='cancelar' and self.waiting(name,j):
            o=self.waiting(name,j)
            s['queue'].remove(o)
            self.give_back(o,j)
            return 'Pedido cancelado.'
        if what=='elogiar' and p['served'] and p['served']['j']==j and not p['served']['told']:
            p['served']['told']=True
            by=p['served']['by']
            if s and s['name']==by:s['tips']+=6
            self.w.firms.praise(j,3)
            self.w.crime.tell(by,f'{name} elogiou o seu atendimento!')
            return 'O gerente anotou o elogio.'
        if what=='reclamar' and s and s['name']!=name:
            o=self.waiting(name,j)
            if o and o.get('told') or name in s.setdefault('heard',[]) and not o:return 'O gerente já ouviu você.'
            if not (o and o['t']>FAIR or s['gone']>AWAY):return 'O gerente pediu um pouco de paciência.'
            if o:o['told']=True
            else:s['heard'].append(name)
            boss=s['name']
            self.complain(j,f'{name} reclamou de você ao gerente')
            return f'O gerente chamou a atenção de {boss}.'
        return None

    def complain(self,j,text):
        s=self.shifts[j]
        s['angry']+=1
        self.w.firms.praise(j,-5)
        if s['angry']<LIMIT:
            self.w.crime.tell(s['name'],f"{text}. {s['angry']} de {LIMIT}: na próxima você pode perder o emprego.")
            return
        name=s['name']
        self.user(name)['fired'][self.w.firms.kind(j)]=self.day()
        self.w.crime.tell(name,self.finish(name,f'{text}. O gerente dispensou você'))

    # ----------------------------------------------------------------- time
    def advance(self,dt):
        for j,s in list(self.shifts.items()):
            p=self.w.online.get(s['name'])
            if not p or self.user(s['name'])['jail']>0:
                for o in s['queue']:self.give_back(o,j)
                del self.shifts[j]
                if p:p['work']=-1
                continue
            sx,sz=self.w.firms.place(j)
            inside=self.w.plots.inside(p)==j-PLOT if j>=PLOT else abs(p['x']-sx)<6 and -4.7<p['z']-sz<4.8 and not p['level'] or p['level']>=SUITE and self.w.floors.centre(p['level'])==self.w.firms.place(j)
            s['gone']=0 if inside else s['gone']+dt
            if s['gone']>30:
                self.user(s['name'])['fired'][self.w.firms.kind(j)]=self.day()
                self.w.crime.tell(s['name'],self.finish(s['name'],'Você abandonou o posto e foi dispensado'))
                continue
            for o in list(s['queue']):
                o['t']+=dt
                if o['who'] in self.w.data['accounts']:
                    q=self.w.online.get(o['who'])
                    if not q or math.hypot(q['x']-sx,q['z']-sz)>14:
                        s['queue'].remove(o)
                        self.give_back(o,j)
                elif o['t']>PATIENCE:
                    s['queue'].remove(o)
                    self.complain(j,self.random.choice(ANGRY))
                    break
            if j in self.shifts and not s['queue']:
                s['wait']-=dt
                if s['wait']<=0:
                    from life import NAMES,GOODS
                    here=self.w.mobility.routine.buyers(j)
                    who=NAMES[self.random.choice(here)] if here else self.random.choice(REGULARS)
                    if self.w.firms.short(j):
                        self.w.crime.tell(s['name'],self.finish(s['name'],'O estoque acabou. Turno encerrado'))
                        continue
                    goods=[g[:2] for g in self.w.firms.goods(j).values() if g[1]<56] or [('Atendimento',0)]
                    label,value=self.random.choice(goods)
                    self.order(j,'~'+who,'',label,self.w.firms.price(j,value))
        for p in self.w.online.values():
            if p['served']:
                p['served']['left']-=dt
                if p['served']['left']<=0:p['served']=None

    def snapshot(self,name):
        """The same shape as a street job, so the page draws the mark and the goal."""
        p=self.w.online[name]
        s=self.shifts.get(p['work'])
        at=self.stop(s,p['work']) if s else None
        if not at:return None
        x,z,text,o=at
        return dict(title='Atendimento',text=text,prop='',x=round(x,2),z=round(z,2),left=max(0,math.ceil(PATIENCE-o['t'])),n=s['done']+1,of=ORDERS,pay=s['tips'],who=o['who'].lstrip('~')+': '+o['label'].lower(),angry=s['angry'])
