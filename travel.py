"""The boat and the plane between the two cities of the public server. The person is the same on both sides:
looks, studies, licences, needs and the money in the wallet go along; houses, bank and friends stay in each city.
online.py gives World.sister, the module of the other city. Without it (this computer, solo) nothing is offered."""
import asyncio,copy,math
from extras import Extra
from places import CITIES
from plan import QUAY

BOOTH=(11,70.6)                     # the ticket booth, beside the quay
WAYS=dict(barca=('Barca',60),aviao=('Avião',150))
# What belongs to the person and not to the city
SELF=('shirt','needs','food','fit','look','closet','styled','fixed','diploma','study','cnh','points','brevet','sick','ill','effect','gun','ammo','mask',
      'key','keys','code','mail','pass','google','mute','ban','kind','cresceu','guia','fogos','tintas')
MOST=('jobs','gols','rescues')

def move(name,here,there):
    """Copies the person to the account of the other city and takes the wallet along. Answers why not, or ''."""
    a,users=here.data['accounts'][name],there.data['accounts']
    b=users.get(name)
    if b is None:
        from guard import plain
        same=plain(name).replace(' ','')
        if any(plain(n).replace(' ','')==same for n in users):return 'Outra pessoa já usa o seu apelido lá.'
        if a.get('mail') and any(o.get('mail')==a['mail'] for o in users.values()):return 'O seu e-mail já tem outro apelido lá.'
        if a.get('google') and any(o.get('google')==a['google'] for o in users.values()):return 'O seu Google já tem outro apelido lá.'
        if len(users)>=3000:return 'A outra cidade não aceita novos moradores agora.'
        b=users[name]=dict(cash=0,carry=False)
    else:
        mine={a['key'],*a.get('keys',[])}
        if not mine&{b['key'],*b.get('keys',[])} and not any(a.get(k) and a.get(k)==b.get(k) for k in ('mail','google')):return 'Outra pessoa já usa o seu apelido lá.'
        if b.get('ban'):return 'Você não pode entrar naquela cidade.'
        if b.get('jail',0)>0:return 'Você tem uma pena para cumprir lá.'
    for k in SELF:
        if k in a:b[k]=copy.deepcopy(a[k])
    b['jobs']={k:max(a['jobs'].get(k,0),b.get('jobs',{}).get(k,0)) for k in {*a['jobs'],*b.get('jobs',{})}}
    for k in MOST[1:]:b[k]=max(a.get(k,0),b.get(k,0))
    b['feitos']=sorted({*a.get('feitos',[]),*b.get('feitos',[]),'viajante'})
    if a.get('titulo'):b['titulo']=a['titulo']
    b['cash']+=a['cash']
    a['cash']=0
    a.setdefault('feitos',[])
    if 'viajante' not in a['feitos']:a['feitos'].append('viajante')
    b.update(x=8.5,z=70.5)
    here.save()
    there.save()
    return ''

class Travel(Extra):
    key='travel'
    def enter(self,p):p.update(voo=None)
    def other(self):return CITIES[1-self.w.place]
    def sister(self):
        find=getattr(self.w,'sister',None)
        return find() if find else None

    def at(self,p):return 0 if self.sister() and p['car']<0 and not p['level'] and math.hypot(p['x']-BOOTH[0],p['z']-BOOTH[1]+1)<2.1 else None
    def solid(self,x,z):return abs(x-BOOTH[0])<1.05 and abs(z-BOOTH[1]-.9)<.8
    def menu(self,name,k):
        rows=[['barca','Barca para '+self.other(),f"{WAYS['barca'][1]} EC"],['info','A carteira vai junto; casa e banco ficam','']]
        return dict(id='v0',title='Barca • '+self.other(),hint='Viajar',rows=rows)
    def act(self,name,what,k):return self.leave_by(name,what) if what=='barca' else ''

    def leave_by(self,name,way):
        p,u=self.w.online[name],self.user(name)
        if not self.sister():return 'As viagens só existem na cidade pública.'
        if p['voo']:return ''
        if p['small']:return 'Criança só viaja com a família.'
        if u['heat']>=1:return 'O embarque está cheio de policiais procurando você.'
        if p['gig'] or p['work']>=0 or p['duty'] or p['cop'] or p['job2'] or p['carry'] or u['order']>=0:return 'Termine o trabalho antes de viajar.'
        label,price=WAYS[way]
        if u['cash']<price:return 'Saldo insuficiente.'
        def aboard(n):
            self.w.online[n]['voo']=dict(price=price,left=25.0,asked=False,done=False)
            return f'Embarcando para {self.other()}...'
        return self.w.scenes.work(name,'viagem','A '+label.lower()+' vai sair' if way=='barca' else 'O avião vai sair',5,aboard,gesture='wave')

    def advance(self,dt):
        for name,p in list(self.w.online.items()):
            v=p['voo']
            if not v:continue
            v['left']-=dt
            other=self.sister()
            if v['done']:
                if v['left']<-20:p['voo']=None
                continue
            if v['left']<=0 or not other:
                p['voo']=None
                self.tell(name,'A viagem foi cancelada. Nada foi cobrado.')
                continue
            if other.world is None:
                if not v['asked']:
                    v['asked']=True
                    import online
                    async def wake():
                        try:await online.ready(other)
                        except Exception:pass
                    asyncio.get_running_loop().create_task(wake())
                continue
            u=self.user(name)
            why='A outra cidade está cheia agora.' if len(other.world.online)>=40 else '' if u['cash']>=v['price'] else 'Saldo insuficiente.'
            if not why:
                u['cash']-=v['price']
                why=move(name,self.w,other.world)
                if why:u['cash']+=v['price']
            if why:
                p['voo']=None
                self.tell(name,why)
                continue
            v.update(done=True,left=0)

    def wire(self):return 1 if self.sister() else 0
    def snapshot(self,name):
        v=self.w.online[name]['voo']
        return 1-self.w.place if v and v['done'] else None
