"""Gangs of players: a wall in each block says who rules there. Members paint walls, share a safe and a hideout where
the police search cools down; the police clean walls and raid hideouts. A crew of the city, the Sombras, plays too.
Saved in data['gangs']: turf [gang or '', seconds of the next income], crews {name: boss, members, safe, hideout}."""
import math,random
from extras import Extra,goal
WALLS=[(5,4),(-55,4),(65,4),(5,-46),(-63,-47),(62,-45),(-51,55),(9,55),(57,53),(5,-96),(-55,-96),(65,-96),(-115,-96),(-115,-46),(-115,4),(-115,54)]   # in the order of BLOCKS
AREAS=['Centro','Bairro das Figueiras','Porto Velho','Ladeira','Vila Nova','Mercadão','Orla Oeste','Orla','Orla Leste','Alto da Serra','Mirante','Colina','Morro do Sino','Pedreira','Fazendinha','Poente']
NAMES=['Os Faróis','Maré Negra','Lobos do Cais','Víboras','Corvos','Trovão','Fantasmas','Reis do Asfalto']
RIVAL='Os Sombras'
COLORS=dict(zip(NAMES+[RIVAL],range(9)))
CREATE,HIDEOUT,CROWD=300,600,10
INCOME,EVERY=6,300.0                # EC a wall puts in the safe every so many seconds
RAID=75.0                           # seconds to save a wall from the Sombras
SEE=2.3

class Gang(Extra):
    key='gangs'
    def __init__(self,world):
        super().__init__(world)
        self.random=random.Random()
        self.attack=None            # [wall, seconds left]
        self.wait=500.0
    @property
    def d(self):
        d=self.w.data.setdefault('gangs',dict(turf=[['',EVERY] for _ in WALLS],crews={}))
        if not d.get('begun'):
            d['begun']=True
            for i in (9,12,13):d['turf'][i][0]=RIVAL
        return d
    def setup(self,u):u.setdefault('pichou',0)
    def enter(self,p):p.update(asked={},hidden=0.0)
    def of(self,name):return next((g for g,c in self.d['crews'].items() if name in c['members']),'')
    def turf(self,g):return [i for i,t in enumerate(self.d['turf']) if t[0]==g]
    def members(self,g):return [n for n in self.d['crews'].get(g,{'members':[]})['members'] if n in self.w.online]
    def warn(self,g,text):
        for n in self.members(g):self.tell(n,text)

    # ------------------------------------------------------------ the walls
    def solid(self,x,z):return any(abs(x-a)<1.65 and abs(z-b)<.3 for a,b in WALLS)
    def at(self,p):
        if p['level'] or p['car']>=0 or p['x']>104 or p['small']:return None
        return next((i for i,(a,b) in enumerate(WALLS) if abs(p['x']-a)<2.2 and abs(p['z']-b)<SEE),None)
    def menu(self,name,k):
        p,g,own=self.w.online[name],self.of(name),self.d['turf'][k][0]
        rows=[]
        if p['cop']=='policia':
            if own:rows.append(['limpar','Limpar a pichação','25 EC'])
            if any(c['hideout']==k for c in self.d['crews'].values()):rows.append(['batida','Dar uma batida no esconderijo','60 EC'])
        elif g:
            c=self.d['crews'][g]
            if self.attack and self.attack[0]==k and own==g:rows.append(['expulsar','Expulsar Os Sombras daqui',f'{math.ceil(self.attack[1])} s'])
            if own!=g:rows.append(['pichar','Pichar por cima' if own else 'Pichar o muro',own])
            elif c['hideout']==k:rows+=[['esconder','Esconder-se da polícia','procurado' if self.user(name)['heat']>=1 else ''],['guardar','Guardar 50 EC no cofre',f"{c['safe']} EC"]]
            elif c['hideout']<0 and c['boss']==name:rows.append(['base','Montar o esconderijo aqui',f'{HIDEOUT} EC'])
        elif own:rows.append(['ler','Pichação: '+own,''])
        if not rows:return None
        return dict(id=f'g{k}',title=AREAS[k]+' • '+(own or 'sem dono'),hint='Muro',rows=rows)

    def act(self,name,what,k):
        p,u,g=self.w.online[name],self.user(name),self.of(name)
        d=self.d;t=d['turf'][k];crew=d['crews'].get(g)
        if p['task'] or p['small']:return ''
        work=self.w.scenes.work
        if p['cop']=='policia':
            if what=='limpar' and t[0]:
                def clean(n):
                    old=t[0];t[0]=''
                    self.user(n)['cash']+=25
                    self.warn(old,f'A polícia limpou o seu muro: {AREAS[k]}.')
                    return 'Muro limpo • +25 EC'
                return work(name,'limpar','Limpando o muro',7,clean)
            if what=='batida':
                hit=next((c for c in d['crews'].values() if c['hideout']==k),None)
                if not hit:return ''
                def raid(n):
                    if hit['hideout']!=k:return 'Não havia mais nada ali.'
                    lost=hit['safe']//2
                    hit.update(hideout=-1,safe=hit['safe']-lost)
                    self.user(n)['cash']+=60
                    self.w.town.report('A polícia fechou um esconderijo: '+AREAS[k])
                    for m in hit['members']:
                        if m in self.w.online:self.tell(m,f'Batida! O esconderijo caiu e a polícia levou {lost} EC do cofre.')
                    return 'Esconderijo fechado • +60 EC'
                return work(name,'batida','Dando uma batida',10,raid)
            return ''
        if not g:return 'Só quem é de uma gangue picha os muros. Veja em Gangue, no celular.' if what=='ler' else ''
        if what=='pichar' and t[0]!=g:
            old=t[0]
            if old:self.warn(old,f'{g} está pichando o seu muro: {AREAS[k]}!')
            def watch(n,dt):
                if self.w.crime.watched(n,7) and self.random.random()<dt*.05:
                    self.w.crime.raise_heat(n,1)
                    return 'Viram você pichando e chamaram a polícia!'
                return ''
            def paint(n):
                t[:]=[g,EVERY]
                v=self.user(n);v['pichou']+=1
                if self.attack and self.attack[0]==k:self.attack=None
                self.w.life.add(v,{4:8})
                if len(self.turf(g)) in (5,10):self.w.town.report(f'{g} já manda em {len(self.turf(g))} bairros')
                return f'{AREAS[k]} agora é de {g}! {len(self.turf(g))} de {len(WALLS)} bairros.'
            return work(name,'pichar','Pichando o muro',13 if old else 8,paint,watch)
        if what=='expulsar' and self.attack and self.attack[0]==k:
            self.attack=None
            for n in self.members(g):self.user(n)['cash']+=20
            self.warn(g,f'{name} botou Os Sombras para correr! +20 EC para cada um.')
            return 'Os Sombras fugiram • +20 EC'
        if what=='base' and crew['boss']==name and t[0]==g and crew['hideout']<0:
            if not self.w.life.pay(u,HIDEOUT):return 'Saldo insuficiente.'
            crew['hideout']=k
            self.warn(g,'Esconderijo pronto: '+AREAS[k]+'.')
            return 'Esconderijo pronto! A busca da polícia esfria aqui.'
        if crew['hideout']!=k:return ''
        if what=='guardar':
            if not self.w.life.pay(u,50):return 'Saldo insuficiente.'
            crew['safe']+=50
            return f"Cofre: {crew['safe']} EC"
        if what=='esconder':
            if u['heat']<1:return 'Ninguém está procurando você.'
            if self.w.crime.watched(name,5) and self.random.random()<.5:return 'Tem gente olhando. Espere a rua esvaziar.'
            def hide(n):
                v=self.user(n);v['heat']=max(0,v['heat']-1)
                return 'A polícia perdeu a sua pista.' if v['heat']<1 else 'A busca esfriou um pouco.'
            return work(name,'esconder','Escondido',12,hide,gesture='agachar')
        return ''

    def advance(self,dt):
        d=self.d
        for i,t in enumerate(d['turf']):
            if not self.members(t[0]):continue
            t[1]-=dt
            if t[1]<=0:
                t[1]=EVERY
                d['crews'][t[0]]['safe']+=INCOME
        if self.attack:
            k=self.attack[0]
            g=d['turf'][k][0]
            self.attack[1]-=dt
            if not self.members(g):self.attack=None
            elif self.attack[1]<=0:
                self.attack=None
                d['turf'][k][0]=RIVAL
                self.warn(g,f'Os Sombras tomaram {AREAS[k]}. Piche por cima para recuperar!')
            return
        self.wait-=dt
        if self.wait>0:return
        self.wait=self.random.uniform(420,800)
        some=[i for i,t in enumerate(d['turf']) if self.members(t[0]) and d['crews'][t[0]]['hideout']!=i]
        if some:
            k=self.random.choice(some)
            self.attack=[k,RAID]
            self.warn(d['turf'][k][0],f'Os Sombras estão no seu muro: {AREAS[k]}! Corra até lá.')

    def task(self,name):
        if not self.attack or self.w.online[name]['gig']:return None
        k=self.attack[0]
        if self.d['turf'][k][0]!=self.of(name) or not self.of(name):return None
        return goal('Gangue','Defenda '+AREAS[k],*WALLS[k],left=math.ceil(self.attack[1]))

    # ------------------------------------------------------------ the phone
    def apps(self,name):return [] if self.w.online[name]['small'] else [['gangue','Gangue','!' if self.w.online[name]['asked'] else '']]
    def owns(self,at):return at in ('gangue','gangue_nova','gangue_muros')
    def back(self,name,at):return 'mais' if at=='gangue' else 'gangue'
    def screen(self,name,at):
        p,g,d=self.w.online[name],self.of(name),self.d
        if at=='gangue_nova':return 'Nova gangue',f'Escolha o nome. Custa {CREATE} EC.',[['criar_'+str(i),n,''] for i,n in enumerate(NAMES) if n not in d['crews']]
        if at=='gangue_muros':
            rank={}
            for t in d['turf']:
                if t[0]:rank[t[0]]=rank.get(t[0],0)+1
            return 'Bairros',f'{len(WALLS)-sum(rank.values())} bairros sem dono. O muro de cada bairro diz quem manda.',[[f'info_{i}',n,f'{k} bairros' if k>1 else '1 bairro'] for i,(n,k) in enumerate(sorted(rank.items(),key=lambda r:-r[1]))]
        if not g:
            rows=[['entrar_'+str(NAMES.index(k)),'Entrar em '+k,'convite de '+v] for k,v in p['asked'].items() if k in d['crews']]
            return 'Gangue','Junte amigos, piche os muros e mande nos bairros. A polícia não vai gostar.',rows+[['gangue_nova','Criar uma gangue',f'{CREATE} EC'],['gangue_muros','Quem manda em cada bairro','']]
        c=d['crews'][g]
        near=[n for n,q in self.w.online.items() if n!=name and not q['small'] and not self.of(n) and math.hypot(q['x']-p['x'],q['z']-p['z'])<8][:3]
        rows=[['convidar_'+n,'Convidar '+n,''] for n in near]+[['gangue_muros','Quem manda em cada bairro','']]
        if c['boss']==name and c['safe']:rows.append(['dividir','Dividir o cofre entre quem está na cidade',f"{c['safe']} EC"])
        rows.append(['sair','Acabar com a gangue' if c['boss']==name and len(c['members'])<2 else 'Sair da gangue',''])
        base='Esconderijo: '+AREAS[c['hideout']] if c['hideout']>=0 else 'Sem esconderijo'
        return g,f"Líder: {c['boss']}. {len(c['members'])} pessoas, {len(self.turf(g))} bairros, cofre {c['safe']} EC. {base}.",rows

    def tap(self,name,at,what):
        p,u,g,d=self.w.online[name],self.user(name),self.of(name),self.d
        if p['small']:return ''
        if what in ('gangue_nova','gangue_muros'):p['phone']=what;return ''
        if what[:6]=='criar_' and not g and what[6:].isdigit() and int(what[6:])<len(NAMES):
            n=NAMES[int(what[6:])]
            if n in d['crews']:return 'Este nome já tem dono.'
            if p['cop']:return 'Policial não pode ter gangue.'
            if not self.w.life.pay(u,CREATE):return 'Saldo insuficiente.'
            d['crews'][n]=dict(boss=name,members=[name],safe=0,hideout=-1)
            p['phone']='gangue'
            self.w.town.report('Uma nova gangue apareceu nos muros: '+n)
            return f'{n} nasceu! Ache o muro de um bairro e piche.'
        if what[:7]=='entrar_' and not g and what[7:].isdigit() and int(what[7:])<len(NAMES):
            n=NAMES[int(what[7:])]
            if n not in p['asked'] or n not in d['crews']:return ''
            if p['cop']:return 'Policial não entra em gangue.'
            if len(d['crews'][n]['members'])>=CROWD:return 'A gangue está cheia.'
            d['crews'][n]['members'].append(name)
            p['asked'].clear()
            self.warn(n,f'{name} entrou para {n}!')
            return ''
        if not g:return ''
        c=d['crews'][g]
        if what[:9]=='convidar_' and what[9:] in self.w.online:
            self.w.online[what[9:]]['asked'][g]=name
            self.tell(what[9:],f'{name} convidou você para {g}. Veja em Gangue, no celular.')
            return 'Convite enviado.'
        if what=='dividir' and c['boss']==name and c['safe']:
            who=self.members(g);part=c['safe']//len(who)
            c['safe']-=part*len(who)
            for n in who:self.user(n)['cash']+=part
            self.warn(g,f'Cofre dividido • +{part} EC')
            return ''
        if what=='sair':
            c['members'].remove(name)
            if not c['members']:
                u['cash']+=c['safe']
                for i in self.turf(g):d['turf'][i][0]=''
                del d['crews'][g]
                return 'A gangue acabou.'
            if c['boss']==name:c['boss']=c['members'][0]
            self.warn(g,f"{name} saiu. Líder: {c['boss']}.")
            return 'Você saiu da gangue.'
        return ''
    def wire(self):return [[COLORS.get(t[0],-1),t[0]] for t in self.d['turf']]
