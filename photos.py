"""The photo network of the phone.

A photo is not a picture: it is the description of a moment (place, camera, clock, weather, who was there)
and every page draws it by itself, in game/photo.gd. So nobody can send an image to the city, a photo costs
about half a kilobyte, and the server decides everything in it except where the camera points.
data['photos'] is the album of the city, oldest first. Captions pass through guard.mask, as messages do.
Residents like photos too, a few per minute, more for good places, good light and company.
"""
import math,random,time
import guard
from plan import STORES,CENTRES,QUAY

ALBUM,OWN=240,24            # photos kept in the city and of one person
CAPTION=80
SEEN,CROWD=30.0,8           # how far people appear in a photo, and how many of each kind
TONES=['Normal','Quente','Fria','Preto e branco','Antiga']
PRIZES=[(10,60),(40,150),(120,400),(400,1200)]      # likes added up and what a sponsor pays, once each
EVERY=20.0                  # seconds between rounds of likes of the residents
LISTS={'todas':'Fotos da cidade','seguindo':'Quem você segue','minhas':'Minhas fotos'}

def number(v,low,high):
    v=float(v)
    if not math.isfinite(v):raise ValueError('photo')
    return max(low,min(high,v))

class Photos:
    def __init__(self,world):
        self.w=world
        self.album=world.data.setdefault('photos',[])
        self.random=random.Random()
        self.wait=EVERY

    def setup(self,u):
        for k,v in (('segue',[]),('fas',0),('likes',0),('selo',0)):u.setdefault(k,v)
    def enter(self,p):p.update(still=None,ids=[],shots=[],click=0.0)
    def user(self,name):return self.w.data['accounts'][name]

    # ------------------------------------------------------------ which photos
    def visible(self,name,r):
        u,by=self.user(name),self.w.data['accounts'].get(r['by'])
        return by is not None and (r['by']==name or r['by'] not in u['blocked'] and name not in by['blocked'] and not by.get('ban'))
    def ids(self,name,kind):
        u=self.user(name)
        return [r['id'] for r in reversed(self.album) if self.visible(name,r) and (kind=='todas' or r['by']==name and kind=='minhas' or kind=='seguindo' and r['by'] in u['segue'])]
    def find(self,name,at):
        r=next((r for r in self.album if f"p_{r['id']}"==at),None)
        return r if r and self.visible(name,r) else None
    def likes(self,r):return len(r['likes'])+int(r['fans'])

    # ------------------------------------------------------------ the camera
    def refuse(self,name):
        """Why the camera does not open here, or ''."""
        p=self.w.online[name]
        if p['level'] or p['fly']:return 'A câmera só funciona na rua, na praia e no térreo.'
        return 'Suas publicações estão suspensas.' if self.w.guard.muted(self.user(name)) else ''

    def shoot(self,name,m):
        """The shutter. m: [yaw, pitch, zoom, selfie]."""
        p=self.w.online[name]
        if p['phone']!='camera':return ''
        why=self.w.phone.refuse(name) or self.refuse(name)
        if why:return why
        if not isinstance(m,list) or len(m)!=4:raise ValueError('photo')
        now=time.monotonic()
        if now-p['click']<1.2:return ''
        p['click']=now
        yaw,pitch,zoom=number(m[0],-10,10),number(m[1],-1.2,1.0),number(m[2],1,3)
        me=bool(m[3])
        p['still']=self.scene(name,yaw,pitch,1.0 if me else zoom,me)
        p.update(phone='postar',a=yaw)
        return ''

    def scene(self,name,yaw,pitch,zoom,me):
        p=self.w.online[name]
        fx,fz=-math.sin(yaw),-math.cos(yaw)
        # A selfie looks back from the end of the arm.
        ox,oz,dx,dz=(p['x']+fx*1.05,p['z']+fz*1.05,-fx,-fz) if me else (p['x'],p['z'],fx,fz)
        wide=math.cos(min(1.2,.62/zoom+.12))
        def seen(x,z,r=SEEN):
            d=math.hypot(x-ox,z-oz)
            return .6<d<r and (dx*(x-ox)+dz*(z-oz))/d>wide,d
        def row(q,u,g):return [u['look'],round(q['x'],2),round(q['z'],2),round(q['a'],2),g,int(bool(q['walk'])),int(bool(q['shirt'])),q['dress'] and 1 or 0]
        people=[]
        for n,q in self.w.online.items():
            if n==name or q['level'] or q['car']>=0 or q['fly'] or q['scene']:continue
            ok,d=seen(q['x'],q['z'])
            if ok:people.append((d,n,row(q,self.user(n),q['gesture'])))
        people=sorted(people,key=lambda t:t[0])[:CROWD]
        close=sum(t[0]<9 for t in people)       # only how many: a photo names nobody
        rows=[t[2] for t in people]
        if me:rows.insert(0,row(p|{'a':yaw,'walk':False},self.user(name),'selfie'))
        crowd=[]
        for c in self.w.mobility.crowd:
            line=c.wire()
            if int(line[3])==5:continue
            ok,d=seen(c.x,c.z)
            if ok:crowd.append((d,[c.i]+[round(float(v),2) for v in line[:5]]))
        crowd=[r for _,r in sorted(crowd,key=lambda t:t[0])[:CROWD]]
        pets=[]
        for b in self.w.pets.bodies.values():
            ok,d=seen(b.x,b.z,14)
            if ok:pets.append((d,b.wire()[:7]))
        pets=[r for _,r in sorted(pets,key=lambda t:t[0])[:4]]
        sky=self.w.weather.now()
        return dict(cam=[round(p['x'],2),round(p['z'],2),round(yaw,3),round(pitch,3),round(zoom,2),int(me)],
            t=round(self.w.data['seconds'],1),sky=[round(float(v),2) for v in sky[:3]],people=rows,crowd=crowd,pets=pets,near=close,place=self.place(p),tone=0)

    def place(self,p):
        if self.w.beach.at(p):return 'Praia'
        if abs(p['x']-QUAY[0])<4 and p['z']>QUAY[1]-3:return 'Píer'
        for j,(x,z,title,_) in enumerate(STORES):
            if abs(p['x']-x)<6 and abs(p['z']-z)<5:return self.w.firms.name(j)
        if any(math.hypot(p['x']-x,p['z']-z)<9 for x,z in CENTRES):return 'Praça'
        return 'Porto Aurora'

    # ------------------------------------------------------------ publishing
    def publish(self,name,text=''):
        p,u=self.w.online[name],self.user(name)
        if p['phone']!='postar' or not p['still']:return ''
        why=self.w.guard.muted(u)
        if why:return why
        if guard.rude(text):return 'Escreva outra legenda, sem ofensas.'
        now=time.time()
        p['shots']=[t for t in p['shots'] if now-t<600]
        if len(p['shots'])>=6:return 'Muitas fotos em pouco tempo. Espere alguns minutos.'
        p['shots'].append(now)
        shot=p['still']
        r=shot|dict(id=max((r['id'] for r in self.album),default=0)+1,by=name,at=round(now),text=guard.mask(text)[:CAPTION],likes=[],fans=0,goal=self.goal(name,shot))
        self.album.append(r)
        mine=[r for r in self.album if r['by']==name]
        for old in mine[:-OWN]:self.album.remove(old)
        del self.album[:-ALBUM]
        p.update(still=None,phone=f"p_{r['id']}",ids=self.ids(name,'todas'))
        self.w.life.add(u,{4:10,5:10})
        for n,q in self.w.online.items():
            if name in self.user(n)['segue'] and self.visible(n,r):q.update(msg=f'{name} publicou uma foto.',seq=q['seq']+1)
        text=next((t for t in (m.shot(name,r) for m in self.w.extras if hasattr(m,'shot')) if t),'Foto publicada!')
        self.w.save()
        return text

    def goal(self,name,shot):
        """How many residents will like it."""
        hour=(8+shot['t']/150)%24
        x,z=shot['cam'][:2]
        n=3+{'Praia':5,'Píer':5,'Praça':3}.get(shot['place'],0)
        if 5.5<hour<7.5 or 17<hour<19.2:n+=6
        n+=3*min(3,shot['near'])+min(3,len(shot['crowd']))+min(8,self.user(name)['fas'])
        n+=self.random.randint(0,5)
        # The same corner again is not news.
        if any(math.hypot(r['cam'][0]-x,r['cam'][1]-z)<12 for r in [r for r in self.album if r['by']==name][-4:]):n=n//3
        return min(34,n)

    def reward(self,name,n):
        u=self.user(name)
        u['likes']+=n
        while u['selo']<len(PRIZES) and u['likes']>=PRIZES[u['selo']][0]:
            total,pay=PRIZES[u['selo']]
            u['selo']+=1
            u['cash']+=pay
            if name in self.w.online:
                q=self.w.online[name]
                q.update(msg=f'Suas fotos passaram de {total} curtidas! Patrocínio: +{pay} EC.',seq=q['seq']+1)

    def advance(self,dt):
        self.wait-=dt
        if self.wait>0:return
        self.wait=EVERY
        for r in self.album[-40:]:
            if r['fans']<r['goal'] and self.random.random()<.6:
                n=min(r['goal']-r['fans'],self.random.randint(1,3))
                r['fans']+=n
                if r['by'] in self.w.data['accounts']:self.reward(r['by'],n)

    # ------------------------------------------------------------ screens
    def owns(self,at):return at in ('fotos','camera','postar') or at.startswith('p_')

    def screen(self,name,at):
        """title, note, rows, photo"""
        p,u=self.w.online[name],self.user(name)
        if at=='fotos':
            return 'Fotos',f"{u['fas']} seguidores • {u['likes']} curtidas recebidas",[['camera','Tirar uma foto','']]+[[k,v,''] for k,v in LISTS.items()],None
        if at=='camera':return 'Câmera','',[],None
        if at=='postar':
            return 'Nova foto','',[['publicar','Publicar',''],['tom','Cor: '+TONES[p['still']['tone']],''],['outra','Tirar outra','']],p['still'] and self.wire(name,p['still'])
        r=self.find(name,at)
        if not r:return 'Fotos','Esta foto não está mais aqui.',[],None
        rows=[]
        if r['by']!=name:
            rows+=[['curtir','Descurtir' if name in r['likes'] else 'Curtir',''],['seguir','Deixar de seguir' if r['by'] in u['segue'] else 'Seguir','']]
            rows.append(['remover','Remover','Moderação'] if self.w.guard.moderator(name) else ['denunciar','Denunciar',''])
        else:rows.append(['apagar','Apagar',''])
        ids=p['ids']        # kept when the list was opened: this runs many times per second
        if r['id'] in ids:
            k=ids.index(r['id'])
            if k:rows.append(['antes','Anterior',''])
            if k<len(ids)-1:rows.append(['depois','Próxima',''])
        return r['by'],'',rows,self.wire(name,r)

    def wire(self,name,r):
        out={k:r[k] for k in ('cam','t','sky','people','crowd','place','tone')}|dict(pets=r.get('pets',[]))
        if 'id' in r:out|=dict(id=r['id'],text=r['text'],likes=self.likes(r),mine=name in r['likes'],ago=self.ago(r['at']))
        else:out|=dict(id=0,text='',likes=0,mine=False,ago='')
        return out

    def ago(self,at):
        s=max(0,time.time()-at)
        return 'agora' if s<90 else f'há {int(s//60)} min' if s<3600 else f'há {int(s//3600)} h' if s<86400 else f'há {int(s//86400)} d'

    def back(self,name,at):
        p=self.w.online[name]
        if at=='postar':
            p['still']=None
            return 'camera'
        return 'home' if at=='fotos' else 'fotos'

    def act(self,name,at,what):
        p,u=self.w.online[name],self.user(name)
        if what=='camera':
            why=self.refuse(name)
            if not why:p['phone']='camera'
            return why
        if what in LISTS:
            ids=self.ids(name,what)
            if not ids:return {'todas':'Ninguém publicou ainda. Seja a primeira pessoa!','seguindo':'Siga alguém para ver as fotos aqui.','minhas':'Você ainda não publicou fotos.'}[what]
            p.update(ids=ids,phone=f'p_{ids[0]}')
            return ''
        if at=='postar':
            if what=='tom':p['still']['tone']=(p['still']['tone']+1)%len(TONES)
            elif what=='publicar':return self.publish(name)
            elif what=='outra':p.update(still=None,phone='camera')
            return ''
        r=self.find(name,at)
        if not r:return ''
        by=r['by']
        if what in ('antes','depois'):
            p['phone']=f"p_{p['ids'][p['ids'].index(r['id'])+(1 if what=='depois' else -1)]}"
            return ''
        text=''
        if what=='curtir':
            if name in r['likes']:r['likes'].remove(name)
            else:
                r['likes'].append(name)
                # Only the first like of each person counts for the prizes.
                fan=r.setdefault('once',[])
                if name not in fan:
                    fan.append(name)
                    self.reward(by,1)
        elif what=='seguir':
            on=by in u['segue']
            if on:u['segue'].remove(by)
            elif len(u['segue'])>=100:return 'Você já segue 100 pessoas.'
            else:u['segue'].append(by)
            them=self.user(by)
            them['fas']=max(0,them['fas']+(-1 if on else 1))
            text='' if on else f'Agora você segue {by}.'
        elif what=='denunciar':
            text=self.w.guard.report(name,by,'improprio',[[by,f"[foto {r['id']} • {r['place']}] {r['text']}"]])
            p['phone']='fotos'
        elif what in ('apagar','remover'):
            self.album.remove(r)
            p['phone']='fotos'
            text='Foto apagada.'
        self.w.save()
        return text
