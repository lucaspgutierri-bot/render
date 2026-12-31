"""Two jobs taken on the phone. The private detective follows three clues, works out which of four residents did it
and catches them. The reporter gets a subject, takes the photo with the phone camera and sees it in the newspaper."""
import math,random
from extras import Extra,goal
from plan import BENCHES,PARK,BLOCKS
FEET=['tênis','botas','sandálias']
HANDS=['canhota','destra','ambidestra']
HABIT=['masca chiclete','toma café forte','lê gibi']
THINGS=[('o colar da avó','Joalheria'),('a receita secreta do bolo','Padaria'),('o troféu do clube','Clube'),('a bicicleta da vizinha','Vizinhança'),('o gato de porcelana','Antiquário'),('a partitura do maestro','Teatro')]
CASES,NEWS=4,5                      # paid a city day
FOUND=[('Uma pegada na terra: marca de {}.',0),('Um bilhete torto: a pessoa é {}.',1),('Um resto na calçada: quem fez isso {}.',2)]

class Sleuth(Extra):
    key='sleuth'
    def __init__(self,world):
        super().__init__(world)
        self.random=random.Random()
    def setup(self,u):
        for k,v in (('casos',0),('casos_dia',[-1,0]),('pauta',''),('pautas_dia',[-1,0]),('furos',0)):u.setdefault(k,v)
    def enter(self,p):p.update(caso=None)
    def today(self,u,k):
        if u[k][0]!=self.day():u[k]=[self.day(),0]
        return u[k][1]

    # ------------------------------------------------------------ the detective
    def begin(self,name):
        why=self.busy(name)
        if why:return why
        u,r=self.user(name),self.random
        if self.today(u,'casos_dia')>=CASES:return 'Nenhum cliente novo hoje. Volte amanhã.'
        crowd=r.sample(range(len(self.w.mobility.crowd)),4)
        guilty=[r.randrange(3) for _ in range(3)]
        traits=[guilty]
        for k in range(3):
            # Each of the others is wrong in one thing, so all three clues are needed.
            t=list(guilty);t[k]=(t[k]+r.randint(1,2))%3
            traits.append(t)
        order=list(range(4));r.shuffle(order)
        thing,client=r.choice(THINGS)
        x,z=r.choice(BLOCKS[:9])
        spots=r.sample([b for b in BENCHES if math.hypot(b[0]-x,b[1]-z)<75],3)
        self.w.online[name]['caso']=dict(thing=thing,client=client,people=[crowd[i] for i in order],traits=[traits[i] for i in order],guilty=order.index(0),spots=spots,i=0,known=[],who=-1,ran=False,left=0.0)
        return f'Sumiu {thing}! Procure as três pistas marcadas.'

    def near(self,name):
        """What E does for the detective here: a clue, or the person to talk to."""
        p=self.w.online[name];c=p['caso']
        if not c or p['car']>=0 or p['level'] or p['down']>0 or p['task']:return ''
        if c['i']<3:return 'Examinar a pista' if math.hypot(p['x']-c['spots'][c['i']][0],p['z']-c['spots'][c['i']][1])<2.6 else ''
        if c['who']<0:return ''
        w=self.w.mobility.crowd[c['people'][c['who']]]
        return 'Pegar' if c['ran'] and math.hypot(p['x']-w.x,p['z']-w.z)<2.4 else 'Confrontar' if not c['ran'] and math.hypot(p['x']-w.x,p['z']-w.z)<3 else ''
    def prompt(self,name):return self.near(name)

    def use(self,name):
        p,u=self.w.online[name],self.user(name)
        c,what=p['caso'],self.near(name)
        if what=='Examinar a pista':
            def done(n):
                c=self.w.online[n]['caso']
                if not c:return ''
                text,k=FOUND[c['i']]
                c['known'].append(text.format((FEET,HANDS,HABIT)[k][c['traits'][c['guilty']][k]]))
                c['i']+=1
                return c['known'][-1]+(' Abra Detetive no celular e aponte quem foi!' if c['i']==3 else '')
            return self.w.scenes.work(name,'pista','Examinando',4,done)
        if not what:return ''
        from life import NAMES
        w=self.w.mobility.crowd[c['people'][c['who']]]
        who=NAMES[c['people'][c['who']]]
        if c['who']!=c['guilty']:
            p['caso']=None
            key=str(c['people'][c['who']])
            u['friends'][key]=max(0,u['friends'].get(key,0)-8)
            p.update(talk=c['people'][c['who']],said='Eu? Que absurdo! Eu nem estava lá!',said_for=5)
            return f'{who} é inocente. O cliente desistiu do caso.'
        if not c['ran']:
            c.update(ran=True,left=70.0)
            p.update(talk=c['people'][c['who']],said='Você nunca vai me pegar!',said_for=4)
            w.scare(self.w.mobility)
            return f'{who} fugiu! Corra atrás!'
        p['caso']=None
        self.today(u,'casos_dia');u['casos_dia'][1]+=1
        pay=110+20*self.w.life.level(u,'detetive')
        u['jobs']['detetive']=u['jobs'].get('detetive',0)+15
        u['casos']+=1
        u['cash']+=pay
        w.hold=6
        self.w.life.add(u,{4:12,5:6})
        self.w.town.report(f"{name} desvendou o sumiço: {who} estava com {c['thing']}")
        self.w.save()
        return f"{who} confessou e devolveu {c['thing']} • +{pay} EC"

    def advance(self,dt):
        for n,p in self.w.online.items():
            c=p['caso']
            if not c:continue
            if p['cuffs'] or self.user(n)['jail']>0:p['caso']=None
            elif c['ran']:
                c['left']-=dt
                w=self.w.mobility.crowd[c['people'][c['who']]]
                if w.state==0 and c['left']<66 and math.hypot(p['x']-w.x,p['z']-w.z)<9 and self.random.random()<dt*.15:w.scare(self.w.mobility)
                if c['left']<=0:
                    p['caso']=None
                    self.tell(n,'Escapou! O caso ficou sem solução.')

    def task(self,name):
        c=self.w.online[name]['caso']
        if not c:return None
        if c['i']<3:return goal('Detetive','Procure a pista',*c['spots'][c['i']],note=f"Sumiu {c['thing']}",prop='cone',n=c['i']+1,of=3)
        if c['who']<0:return goal('Detetive','Quem foi? Aponte no celular',self.w.online[name]['x'],self.w.online[name]['z'],note='Mais • Detetive')
        from life import NAMES
        w=self.w.mobility.crowd[c['people'][c['who']]]
        return goal('Detetive',('Pegue ' if c['ran'] else 'Confronte ')+NAMES[c['people'][c['who']]],w.x,w.z,left=math.ceil(c['left']) if c['ran'] else -1)

    # ------------------------------------------------------------ the reporter
    def subjects(self,name):
        """key: subject, pay and the test of the photo. Only what can be photographed now."""
        w=self.w
        hour=(8+w.data['seconds']/150)%24
        out={'praia':('A praia hoje',55,lambda s:s['place']=='Praia'),
             'povo':('Rua movimentada: 4 pessoas na foto',70,lambda s:len(s['crowd'])+s['near']>=4),
             'cais':('O Parque do Cais',60,lambda s:PARK[0]-25<s['cam'][0]<PARK[2]+20 and s['cam'][1]>PARK[1]-20),
             'vale':('A vida no Vale',110,lambda s:s['cam'][0]>205)}
        if hour>=18.5 or hour<5:out['noite']=('A cidade à noite',65,lambda s:len(s['crowd'])>=1)
        if len(w.online)>1:out['jogador']=('Retrato de outro jogador',80,lambda s:s['near']>=1)
        if w.weather.now()[0]>.2:out['chuva']=('Gente na chuva',75,lambda s:len(s['crowd'])>=1)
        park=next(m for m in w.extras if m.key=='park')
        if park.show:out['show']=('O show do karaokê',95,lambda s:s['cam'][1]>66 and abs(s['cam'][0]-67)<18)
        fires=[(f['x'],f['z']) for f in w.extras[0].all]
        if fires:out['fogo']=('Incêndio agora!',140,lambda s:any(self.ahead(s,x,z,32) for x,z in fires))
        return out
    @staticmethod
    def ahead(s,x,z,far):
        dx,dz=x-s['cam'][0],z-s['cam'][1]
        d=math.hypot(dx,dz) or .1
        return d<far and (-math.sin(s['cam'][2])*dx-math.cos(s['cam'][2])*dz)/d>.75

    def shot(self,name,photo):
        """Called by photos.py for every published photo."""
        u=self.user(name)
        k=u['pauta']
        if not k:return ''
        s=self.subjects(name).get(k)
        if not s:
            u['pauta']=''
            return 'Foto publicada! A pauta do jornal já passou.'
        if photo['cam'][5]:return 'Foto publicada! Para o jornal, tire sem ser selfie.'
        if not s[2](photo):return 'Foto publicada! Mas ainda não é a foto da pauta: '+s[0]+'.'
        u['pauta']=''
        self.today(u,'pautas_dia');u['pautas_dia'][1]+=1
        pay=s[1]+8*self.w.life.level(u,'reporter')
        u['jobs']['reporter']=u['jobs'].get('reporter',0)+12
        u['furos']+=1
        u['cash']+=pay
        self.w.town.report(f'Foto de {name}: {s[0].lower()}')
        return f'Saiu no jornal! +{pay} EC'

    # ------------------------------------------------------------ the phone
    def apps(self,name):return [['detetive','Detetive','!' if self.w.online[name]['caso'] else ''],['reporter','Repórter','!' if self.user(name)['pauta'] else '']]
    def owns(self,at):return at in ('detetive','reporter')
    def screen(self,name,at):
        p,u=self.w.online[name],self.user(name)
        if at=='detetive':
            c=p['caso']
            if not c:return 'Detetive',f"Casos resolvidos: {u['casos']}. Siga três pistas, descubra quem foi e pegue a pessoa.",[['caso','Aceitar um caso',f"{CASES-self.today(u,'casos_dia')} hoje"]]
            from life import NAMES
            note=' '.join(c['known']) or f"Sumiu {c['thing']}. As pistas estão marcadas na rua."
            rows=[[f'foi_{i}' if c['i']==3 and not c['ran'] else f'info_{i}',NAMES[w],f'{FEET[t[0]]} • {HANDS[t[1]]} • {HABIT[t[2]]}'+(' ✓' if c['who']==i else '')] for i,(w,t) in enumerate(zip(c['people'],c['traits']))]
            return 'Suspeitos',note,rows+[['largar','Desistir do caso','']]
        subjects=self.subjects(name)
        if u['pauta']:
            s=subjects.get(u['pauta'])
            return 'Repórter',f"Pauta: {s[0]}. Tire a foto com a câmera do celular e publique." if s else 'A pauta já passou. Escolha outra.',[['sem_pauta','Trocar de pauta','']]
        left=NEWS-self.today(u,'pautas_dia')
        if left<=0:return 'Repórter','O jornal de hoje está fechado. Volte amanhã.',[]
        return 'Repórter',f"Furos publicados: {u['furos']}. Escolha uma pauta e fotografe. Faltam {left} hoje.",[['pauta_'+k,t,f'{pay} EC'] for k,(t,pay,_) in subjects.items()][:8]

    def tap(self,name,at,what):
        p,u=self.w.online[name],self.user(name)
        if at=='detetive':
            c=p['caso']
            if what=='caso' and not c:
                text=self.begin(name)
                if p['caso']:p['phone']=None
                return text
            if what=='largar':p['caso']=None;return 'Você largou o caso.'
            if c and c['i']==3 and not c['ran'] and what[:4]=='foi_' and what[4:] in '0123':
                c['who']=int(what[4:]);p['phone']=None
                return 'Encontre a pessoa e confronte!'
            return ''
        if what=='sem_pauta':u['pauta']='';return ''
        if what[:6]=='pauta_' and what[6:] in self.subjects(name) and self.today(u,'pautas_dia')<NEWS:
            if p['small']:return 'O jornal só contrata adultos.'
            u['pauta']=what[6:]
            return 'Pauta aceita. Boa foto!'
        return ''
    def wire(self):return None
