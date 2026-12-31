"""Everyday life: needs, shops, work, friendships, furniture and wishes.

The server owns every rule. Clients receive a ready-made menu for the current
place and send back the id of the chosen row.
"""
import math,random,time
from plan import SUPPLY,LOTS,STORES,KINDS,ITEMS,FULL,HOUSE,SUITE,TOWER,PLANS,CAMS,COURT_AT,BANK,plan,spots
from decor import REFORM
import style
from lessons import LESSONS

NEEDS=['fome','sede','sono','higiene','diversao','social']
DECAY=[.055,.07,.04,.04,.05,.04]        # points per connected second
FOME,SEDE,SONO,HIGIENE,DIVERSAO,SOCIAL=range(6)

# id: label, price, changes by need, wish tag
GOODS={
    'cafe':dict(cafezinho=('Cafezinho',8,{SEDE:15,SONO:14},'beber'),suco=('Suco natural',12,{SEDE:45,FOME:5},'beber'),
                almoco=('Prato do dia',30,{FOME:65,SEDE:10},'comer'),bolo=('Fatia de bolo',18,{FOME:22,DIVERSAO:12},'comer')),
    'market':dict(agua=('Garrafa de água',5,{SEDE:35},'beber'),lanche=('Sanduíche',14,{FOME:32},'comer'),
                  compras=('Ingredientes para 3 receitas',36,{},'compras')),
    'clinic':dict(consulta=('Consulta e soro',50,{FOME:30,SEDE:50,SONO:25},'cuidar')),
    'gym':dict(treino=('Treino completo',20,{DIVERSAO:25,HIGIENE:-22,SEDE:-12},'treino')),
    'books':dict(livro=('Ler um livro',14,{DIVERSAO:30},'lazer')),
    'cinema':dict(filme=('Sessão com pipoca',35,{DIVERSAO:70,FOME:10},'lazer')),
    'gallery':dict(visita=('Visita guiada',15,{DIVERSAO:35,SOCIAL:8},'lazer')),
    'lobby':dict(banho=('Banho quente',15,{HIGIENE:100},'banho'),soneca=('Soneca no quarto',40,{SONO:75},'dormir')),
    'garden':dict(flores=('Montar um arranjo',16,{DIVERSAO:28},'lazer')),
    'garage':dict(conserto=('Consertar e abastecer carro por perto',60,{},'conserto')),
    'build':dict(material=('Material para uma etapa',40,{},''),entrega=('Uma etapa entregue no terreno',55,{},''),
                 obra=('Obra inteira entregue no terreno',190,{},'')),
    'fashion':dict(),
    'police':dict(),
    'office':dict(curso=('Curso rápido',45,{DIVERSAO:-5},'curso')),
}
# Kinds that only the players build (plots.py).
GOODS|={
    'pizza':dict(fatia=('Fatia de pizza',16,{FOME:35,DIVERSAO:6},'comer'),pizza=('Pizza inteira',42,{FOME:85,DIVERSAO:15,SOCIAL:5},'comer'),refri=('Refrigerante',9,{SEDE:28,DIVERSAO:5},'beber')),
    'sorvete':dict(casquinha=('Casquinha',10,{DIVERSAO:18,FOME:8},'comer'),sundae=('Taça de sorvete',22,{DIVERSAO:32,FOME:18},'comer'),milk=('Milk-shake',18,{SEDE:25,DIVERSAO:20,FOME:12},'beber')),
    'barbearia':dict(corte=('Corte de cabelo',24,{HIGIENE:35,SOCIAL:10,DIVERSAO:8},'cuidar'),barba=('Barba e toalha quente',18,{HIGIENE:25,SOCIAL:8},'cuidar'))}
# Shops of the city whose name promises something else than its kind (index of STORES).
_bread=dict(pao=('Pão quentinho',6,{FOME:18},'comer'))
_sweet=dict(torta=('Fatia de torta',20,{FOME:24,DIVERSAO:14},'comer'),brigadeiro=('Brigadeiro',6,{DIVERSAO:12,FOME:5},'comer'),cupcake=('Cupcake',12,{DIVERSAO:16,FOME:10},'comer'))
_plate=dict(massa=('Massa da casa',34,{FOME:70,DIVERSAO:6},'comer'),peixe=('Peixe grelhado',42,{FOME:80,DIVERSAO:10},'comer'))
_fry=dict(pastel=('Pastel',10,{FOME:25,DIVERSAO:6},'comer'),caldo=('Caldo de cana',9,{SEDE:32,DIVERSAO:5},'beber'))
_c=GOODS['cafe']
OWN={i:_bread|{k:_c[k] for k in ('cafezinho','suco','bolo')} for i in (0,51)}
OWN|={i:_sweet|{k:_c[k] for k in ('cafezinho','suco')} for i in (38,50,59)}
OWN|={i:_plate|{k:_c[k] for k in ('almoco','suco')} for i in (6,16,36,41)}
OWN|={40:_fry|{'suco':_c['suco']},32:_fry|{'almoco':_c['almoco'],'suco':_c['suco']},22:dict(GOODS['sorvete']),
      5:dict(remedio=('Remédio e orientação',35,{SONO:10,SEDE:10},'cuidar'),vitamina=('Vitamina',12,{SONO:12,FOME:6},'cuidar'),sabonete=('Sabonete e xampu',10,{HIGIENE:40},'cuidar'),agua=GOODS['market']['agua']),
      24:dict(exame=('Exame de vista',18,{SOCIAL:8,DIVERSAO:6},'cuidar'),lentes=('Limpeza das lentes',8,{HIGIENE:10},'cuidar')),
      18:dict(passeio=('Passeio com o barqueiro',30,{DIVERSAO:48,SOCIAL:12},'lazer'),agua=GOODS['market']['agua'],lanche=GOODS['market']['lanche']),
      12:dict(reforco=('Aula de reforço',18,{DIVERSAO:8,SOCIAL:14},'lazer'),livro=GOODS['books']['livro']),
      30:dict(caderno=('Caderno de desenho',12,{DIVERSAO:26},'lazer'),livro=GOODS['books']['livro']),
      33:dict(bola=('Jogo com bola',15,{DIVERSAO:34,HIGIENE:-10,SEDE:-8},'lazer'),treino=GOODS['gym']['treino'])}
# Services done with the body, where the player stands: text, seconds, gesture.
SLOW=dict(treino=('Treinando',8,'peso'),bola=('Jogando',6,'dancar'),livro=('Lendo',7,'phone'),caderno=('Desenhando',6,'mexer'),visita=('Olhando os quadros',6,'foto'),
          flores=('Montando o arranjo',6,'mexer'),reforco=('Na aula',7,'mexer'),exame=('Fazendo o exame',5,'foto'))
TIRED='Você está sem forças. Coma, beba ou durma antes.'
PROJECTS,TALKS=3,3              # projects at the computer, and talks that count with each resident, per day
WORK={'pizza':'Assar pizzas','sorvete':'Montar sorvetes','barbearia':'Atender na cadeira','cafe':'Preparar pedidos','market':'Repor prateleiras','clinic':'Organizar atendimentos','gym':'Orientar treinos',
      'books':'Catalogar livros','cinema':'Projetar o filme','gallery':'Montar exposição','lobby':'Receber hóspedes',
      'garden':'Podar mudas','garage':'Ajustar motores','build':'Separar materiais','office':'Processar documentos','fashion':'Atender clientes','police':'Registrar ocorrências'}
TITLES=['Aprendiz','Auxiliar','Profissional','Especialista','Gerente']
# id: label, price, room. Positions are in ITEMS of tools/plan.py.
FURNITURE={
    'cama':('Cama de casal',200,'quarto'),'cozinha':('Cozinha completa',250,'cozinha'),
    'chuveiro':('Banheiro completo',180,'banheiro'),'tv':('Televisão e rack',220,'sala'),
    'estante':('Estante de livros',120,'sala'),'planta':('Planta grande',40,'sala'),
    'sofa':('Sofá e mesa de centro',180,'sala'),'mesa':('Mesa de jantar',160,'cozinha'),
    'guarda_roupa':('Guarda-roupa',190,'quarto'),'escrivaninha':('Escrivaninha com computador',240,'quarto2'),
    'cama2':('Cama de solteiro',140,'quarto2'),'lavadora':('Máquina de lavar',160,'corredor'),
    'tapete':('Tapete',70,'sala'),'quadro':('Quadros',60,'sala'),'luminaria':('Luminária de piso',45,'sala'),
}
assert set(FURNITURE)==set(ITEMS)
ROOMS_IN={'sala':'a sala','cozinha':'a cozinha','corredor':'o corredor','quarto':'o quarto','banheiro':'o banheiro','quarto2':'o quarto 2'}
# What each piece offers: label, detail
from estate import POWER
from growing import MAY
USES={'cama':('Dormir','Recupera o sono'),'cama2':('Dormir','Recupera o sono'),'cozinha':('Cozinhar',''),'chuveiro':('Tomar banho','Higiene'),
      'tv':('Ver televisão','Diversão'),'estante':('Ler um livro','Diversão'),'sofa':('Descansar no sofá','Fôlego e sono'),
      'escrivaninha':('Trabalhar no computador','Renda em casa'),'lavadora':('Lavar as roupas','Higiene'),'guarda_roupa':('Trocar de roupa','')}
FLOOR_PRICE,RENT,FLOORS=900,70,4
BACK,TRUCK=30,15       # refund of a load and seconds until the truck comes
NAMES=['Caio','Rosa','Davi','Lia','Tomás','Nina','Raul','Clara','Hugo','Iara','Bento','Alice','Otávio','Marta','Joel','Vera',
       'Igor','Luna','Paulo','Dora','Saulo','Elisa','Breno','Joana','Mauro','Tainá','Enzo','Flora','Nilo','Aurora','Rui','Gilda',
       'Ciro','Helena','Téo','Sílvia','Ivo','Mel','Zeca','Olga',
       'Lauro','Pilar','Dirceu','Naira','Vitor','Celeste','Jonas','Bruna','Ramiro','Yara','Fábio','Dalva','Nestor','Sônia']
MOODS=['brincalhão','tranquilo','vaidoso','prático']
TALK={'piada':'Contar uma piada','conversa':'Conversar sobre o dia','elogio':'Fazer um elogio','presente':'Dar um presente • 20 EC'}
LIKES=['piada','conversa','elogio','presente']
SAID={
    'piada':(['Hahaha! Essa eu vou contar para todo mundo!','Parei! Minha barriga dói de rir!'],['Heh. Essa é antiga, hein?','Demorei para entender, mas gostei.']),
    'conversa':(['Que bom parar um pouco e conversar.','Adoro ouvir sobre o seu dia.'],['Pois é, a cidade anda agitada.','É, o tempo está bom hoje.']),
    'elogio':(['Você notou? Obrigado, caprichei hoje!','Ganhei meu dia com isso!'],['Ah, imagina. Obrigado.','Gentileza sua.']),
    'presente':(['Era exatamente do que eu precisava!','Vou usar hoje mesmo, valeu!'],['Para mim? Não precisava!','Que surpresa boa.']),
}
BONDS=[(80,'Melhor amizade'),(50,'Amizade'),(20,'Conhecido'),(0,'Desconhecido')]
WISHES=[('comer','Comer alguma coisa'),('trabalho','Trabalhar um turno em uma loja'),('papo','Conversar com um morador'),
        ('beber','Beber algo gostoso'),('lazer','Ir ao cinema, à galeria ou ler um livro'),('banho','Tomar um banho'),
        ('conhecido','Conhecer melhor um morador'),('compras','Comprar ingredientes no mercado'),('movel','Comprar um móvel para a casa'),
        ('cozinhar','Cozinhar em casa'),('treino','Treinar na academia'),('dormir','Descansar em uma cama'),('amigo','Fazer uma amizade'),('roupa','Comprar uma roupa nova no Ateliê'),('visita','Receber um amigo em casa'),('rua','Fazer um trabalho na rua')]

def bond(v):return next(t for n,t in BONDS if v>=n)

class Life:
    def __init__(self,world):
        self.w=world
        self.random=random.Random()

    # ---------------------------------------------------------------- state
    def setup(self,u):
        u.setdefault('needs',[80.0]*6)
        for k,v in (('jobs',{}),('friends',{}),('food',0),('fit',0),('wish',0),('done',0)):u.setdefault(k,v)

    def enter(self,p):p.update(talk=-1,said='',said_for=0,shift=None,fit=None,draft=None,busy=0,back=None,spoke=0,cheer=0,tab='',page=[-1,0],gig=None,held=0,calm=0)

    def weak(self,name):
        n=self.w.data['accounts'][name]['needs']
        return self.w.data['accounts'][name]['sick'] or min(n[FOME],n[SEDE],n[SONO])<8

    def empty(self,u):return min(u['needs'][FOME],u['needs'][SEDE],u['needs'][SONO])<12
    def mood(self,u):return sum(u['needs'])/6
    def level(self,u,kind):return min(5,1+u['jobs'].get(kind,0)//60)
    def night(self):
        hour=(8+self.w.data['seconds']/150)%24
        return hour>=20 or hour<6

    def add(self,u,changes):
        for k,v in changes.items():u['needs'][k]=max(0,min(100,u['needs'][k]+v))

    def home(self,p):
        for i,((x,z),l) in enumerate(zip(LOTS,self.w.data['lots'])):
            if l['step']>=5 and HOUSE[0]<p['x']-x<HOUSE[2] and HOUSE[1]<p['z']-z<HOUSE[3]:return i
        return -1

    def zone(self,p,i):
        return self.room(self.w.data['lots'][i],p['x']-LOTS[i][0],p['z']-LOTS[i][1])

    def room(self,l,dx,dz):return next((k for k,x0,z0,x1,z1 in plan(l)['zones'] if x0<=dx<=x1 and z0<=dz<=z1),'sala')
    def room_of(self,l,k):
        """The room where a piece of furniture stands now."""
        return self.room(l,*spots(l,k)[0][1:3])

    def solid(self,l,level,dx,dz):
        """Furniture collision, relative to the lot. Apartments for rent are fully furnished."""
        for k in (l.get('furn',[]) if level==0 else FULL):
            for _,fx,fz,_,_,w,d in spots(l,k):
                if w and abs(dx-fx)<w/2+.17 and abs(dz-fz)<d/2+.17:return True
        return False

    def place(self,p):
        if p['car']>=0 or p['down']>0 or p['busy']>0 or p['evict'] or p['scene'] or p['task'] or p['hands'] or p['fly']:return None
        if p['cam']>=0:return 'cam',p['cam']
        if self.w.cinema.at(p):return 'sala',0
        spot=self.w.farm.at(p)
        if spot is not None:return 'sitio',spot
        spot=self.w.mount.at(p)
        if spot is not None:return 'monte',spot
        spot=self.w.airfield.at(p)
        if spot is not None:return 'pista',spot
        if self.w.justice.at(p):return 'tribunal',0
        if self.w.heist.at(p):return None
        if p['level']>=SUITE:return ('quarto',0) if self.w.floors.spot(p) else None
        if self.w.prison.inside(p):return ('prisao',0) if self.w.data['accounts'][p['name']]['jail']>0 else None
        if p['armed']:
            j=self.w.holdup.at(p)
            return ('assalto',j) if j>=0 else None
        if p['talk']>=0:
            # A conversation indoors comes before the counter or the house.
            c=self.w.mobility.crowd[p['talk']]
            if c.room and c.state==0 and c.hold>0 and math.hypot(c.x-p['x'],c.z-p['z'])<3.8:return 'npc',p['talk']
        own=self.w.plots.place(p)
        if own:return own
        for n,m in enumerate(self.w.extras):
            k=m.at(p)
            if k is not None:return 'extra',(n,k)
        k=self.w.beach.kiosk(p)
        if k>=0:return 'quiosque',k
        for j,(x,z,_,_) in enumerate(STORES):
            if math.hypot(p['x']-x,p['z']-z+1.25)<=2.15 and p['z']>=z-1.3:return 'shop',j
        i=self.home(p)
        if i>=0:return 'home',i
        for i,((x,z),l) in enumerate(zip(LOTS,self.w.data['lots'])):
            # In front of somebody else's locked door.
            if l['step']>=5 and l['locked'] and l['owner']!=p['name'] and abs(p['x']-x)<1 and 2.3<=p['z']-z<3.6:return 'porta',i
        crowd=self.w.mobility.crowd
        if p['talk']>=0:
            c=crowd[p['talk']]
            if c.state==0 and c.hold>0 and math.hypot(c.x-p['x'],c.z-p['z'])<3.6:return 'npc',p['talk']
            p['talk']=-1
        near=[k for k in range(27) if crowd[k].state==0 and not (crowd[k].room and crowd[k].room[0] not in ('door','buy','talk'))]
        if not near:return None
        best=min(near,key=lambda k:math.hypot(crowd[k].x-p['x'],crowd[k].z-p['z']))
        c=crowd[best]
        if math.hypot(c.x-p['x'],c.z-p['z'])<2.4:return 'npc',best
        return None

    def menu(self,name):
        m=self.options(name)
        return self.w.growing.menu(m) if self.w.online[name]['small'] else m

    def options(self,name):
        p,u=self.w.online[name],self.w.data['accounts'][name]
        at=self.place(p)
        if not at or p['shift']:return None
        what,i=at
        rows=[]
        crime=self.w.crime
        if what=='extra':return self.w.extras[i[0]].menu(name,i[1])
        if what=='prisao':return self.w.prison.menu(name)
        if what=='sala':return self.w.cinema.menu(name)
        if what=='quiosque':return self.w.beach.menu(name,i)
        if what=='sitio':return self.w.farm.menu(name,i)
        if what=='monte':return self.w.mount.menu(name,i)
        if what=='pista':return self.w.airfield.menu(name,i)
        if what=='tribunal':return self.w.justice.menu(name)
        if what=='assalto':return self.w.holdup.menu(name,i)
        if what=='cam':return dict(id=f'c{i}',title=f'Câmera {i+1} • {CAMS[i][5]}',hint='Câmeras',rows=[['cam_mais','Próxima câmera',''],['cam_menos','Câmera anterior',''],['cam_sair','Sair das câmeras','']])
        if what=='quarto':return self.w.floors.menu(name)
        if what in ('loja','obra'):return self.w.plots.menu(name,what,i)
        if what=='porta':return dict(id=f'p{i}',title='Casa de '+self.w.data['lots'][i]['owner'],hint='Porta trancada',rows=crime.rows(name,what,i))
        if what=='shop':
            kind=KINDS[i]
            sub=self.w.pets.menu(name,i) or self.w.firms.menu(name,i) or self.w.town.menu(name,i) or self.w.cases.menu(name,i) or self.w.medic.menu(name,i) or self.w.hotel.visits(name,i)
            if sub:return sub
            lv=self.level(u,kind)
            rows+=self.w.service.rows(name,i)
            busy=self.w.service.worker(i) or kind=='cinema' and self.w.cinema.halls[self.w.cinema_of(i)].op
            if p['work']<0:rows.append(['turno',WORK[kind],f'{busy} está aqui' if busy else TITLES[lv-1]+' • trabalho'])
            firm=self.w.firms.rows(name,i)
            if firm and firm[0][0]=='gerir':rows+=firm
            stay=self.w.hotel.rows(name,i)
            rows+=self.w.heist.rows(name,i)+self.w.medic.rows(name,i)+stay+[[k,g[0],f'{self.price(k,g[1],i)} EC'] for k,g in self.w.firms.goods(i).items() if len(stay)<2 and (kind!='build' or not self.no_need(name,p,k))]+self.w.town.links(kind)
            rows+=self.w.pets.rows(i)
            if kind=='build' and p['carry']:rows.insert(0,['devolver','Devolver o material',f'+{BACK} EC'])
            if kind=='fashion':rows.append(['provador','Provar e comprar roupas','Ver peças'])
            if firm and firm[0][0]!='gerir':rows+=firm       # what is for sale keeps its number
            if i==COURT_AT:rows.append(['forum','Entrar no Fórum',self.w.justice.t and 'Julgamento hoje' or 'Visita'])
            rows+=self.w.gigs.rows(name,i)+[r for m in self.w.extras for r in m.rows(name,i)]+self.company(u,('shop',i))+crime.rows(name,what,i)
            return dict(id=f's{i}',title=self.w.firms.name(i),hint='Serviços',rows=self.page(p,i,rows))
        if what=='home':
            lot=self.w.data['lots'][i]
            have=lot.get('furn',[])
            key=self.w.estate.resident(i)==name          # lives here, as owner or tenant
            mine=key and lot['owner']==name
            zone=self.zone(p,i)
            if p['level']:
                title=f"{p['level']+1}º andar • apartamento de {self.tenant(i,p['level'])}"
                rows=crime.rows(name,'home',i) if not mine else [['aluguel','Conferir o aluguel',f'{RENT} EC por dia']]
                return dict(id=f"a{i}.{p['level']}",title=title,hint='Apartamento',rows=rows)
            waiting=self.w.mobility.routine.guest(i,'door') if key else -1
            if p['fit']:return dict(id=f'm{i}',title='Mudar de lugar',hint='Mudar de lugar',rows=[['por','Colocar aqui',''],['girar','Girar',''],['largar_movel','Cancelar','']])
            if p['tab']=='arrumar' and mine:
                rows=self.w.decor.rows(p,i,zone)
                if lot['style']!=TOWER:rows.append(['reforma','Mudar a planta da casa',f'{REFORM} EC'])
                return dict(id=f'h{i}',title='O que você quer mudar?',hint='Arrumar a casa',rows=rows+[['fechar_moveis','Voltar','']])
            if p['tab']=='reforma' and mine and lot['style']!=TOWER:
                rows=[['desenhar','Desenhar a minha planta',f'{REFORM} EC']]+[[f'planta_{k}','Planta '+q['name'],'Atual' if k==lot.get('plan',0) and not lot['draw'] else f'{REFORM} EC'] for k,q in enumerate(PLANS)]
                return dict(id=f'h{i}',title='Trocar a planta da casa',hint='Reforma',rows=rows+[['fechar_moveis','Voltar','']])
            if p['tab']=='moveis' and mine and len(have)<len(FURNITURE):
                missing=sorted((k for k in FURNITURE if k not in have),key=lambda k:self.room_of(lot,k)!=zone)
                rows=[['comprar_'+k,FURNITURE[k][0],f'{FURNITURE[k][1]} EC'] for k in missing[:8]]+[['fechar_moveis','Voltar','']]
                return dict(id=f'h{i}',title='Móveis • '+str(len(have))+' de '+str(len(FURNITURE)),hint='Móveis',rows=rows)
            if waiting>=0:rows.append(['receber','Receber '+NAMES[waiting],'Está na porta'])
            rows+=self.company(u,('home',i))
            for k,(label,detail) in USES.items():
                if k in have and self.room_of(lot,k)==zone:
                    if k=='guarda_roupa':rows.append(['provador',label,'Suas peças'])
                    else:rows.append(['usar_'+k,label,f"{u['food']} ingredientes" if k=='cozinha' else detail])
            if key:
                if zone=='cozinha':rows.append(['festa','Dar uma festa','120 EC'])
                if not mine:rows.append(['tranca','Destrancar a porta' if lot['locked'] else 'Trancar a porta',''])
            if mine:
                if len(have)<len(FURNITURE):rows.append(['moveis','Comprar móveis',f'{len(FURNITURE)-len(have)} opções'])
                rows.append(['arrumar','Arrumar a casa','Móveis e planta'])
                rows.append(['tranca','Destrancar a porta' if lot['locked'] else 'Trancar a porta',''])
                if lot['style']==3 and lot['floors']<FLOORS:rows.append(['andar','Construir mais um andar',f'{FLOOR_PRICE} EC'])
            elif not key and lot['owner']!=name:rows+=crime.rows(name,'home',i)
            title={'sala':'Sala','cozinha':'Cozinha','corredor':'Corredor','quarto':'Quarto','banheiro':'Banheiro','quarto2':'Quarto 2'}[zone]
            return dict(id=f'h{i}',title=title+' • casa de '+self.w.estate.resident(i).lstrip('~'),hint='Receber '+NAMES[waiting] if waiting>=0 else title,rows=rows[:9])
        v=u['friends'].get(str(i),0)
        title=NAMES[i]+' • '+bond(v)
        c=self.w.mobility.crowd[i]
        rows=[[k,t,''] for k,t in TALK.items()]
        if c.visit and c.visit['stage']=='door' and c.visit['name']==name:rows.insert(0,['receber','Convidar para entrar',''])
        elif v>=20 and not c.visit and self.w.mobility.routine.lot_of(name)>=0:rows.append(['convite','Convidar para a sua casa',''])
        if c.room and c.room[0]!='door':rows.append(['voltar','Encerrar a conversa',''])
        rows+=crime.rows(name,'npc',i)
        if v>=20:title+=' • jeito '+MOODS[i%4]
        return dict(id=f'n{i}',title=title,hint='Falar com '+NAMES[i],rows=rows,bond=v,note=self.w.mobility.routine.note(i))

    def page(self,p,i,rows):
        """At most nine rows on the screen. The last one turns the page."""
        if p['page'][0]!=i:p['page']=[i,0]
        if len(rows)<=9:return rows
        n=(len(rows)+7)//8
        k=p['page'][1]%n
        return rows[k*8:k*8+8]+[['pagina','Mais opções' if k<n-1 else 'Voltar ao começo',f'{k+1} de {n}']]

    def tenant(self,lot,level):return NAMES[27+(lot*3+level)%13]

    def company(self,u,room):
        """Rows to talk with residents standing in a room."""
        c=self.standing(room)
        return [['falar','Falar com '+NAMES[c.i],bond(u['friends'].get(str(c.i),0))]] if c else []

    def standing(self,room):
        """Who can be spoken to in a room. In a shop, whoever works there comes before the customers."""
        crowd=self.w.mobility.crowd[:27]
        for r in (room,('buy',room[1])) if room[0]=='shop' else (room,):
            for c in crowd:
                if c.room==r and c.state==0:return c
        return None

    # -------------------------------------------------------------- actions
    def wish(self,name,*tags):
        """Returns the text to append when the current wish is fulfilled."""
        u=self.w.data['accounts'][name]
        if WISHES[u['wish']%len(WISHES)][0] not in tags:return ''
        u['wish']=(u['wish']+1)%len(WISHES)
        u['done']+=1
        prize=40+5*min(12,u['done'])
        u['cash']+=prize
        self.add(u,{DIVERSAO:10})
        return f' Desejo realizado: +{prize} EC!'

    def act(self,name,what,at=None):
        p,u=self.w.online[name],self.w.data['accounts'][name]
        if p['shift']:
            if what[:2]=='op' and what[2:].isdigit():return self.choose(name,int(what[2:]))
            if what=='parar':
                p['shift']=None
                return 'Atividade interrompida.'
            return ''
        if p['small'] and what not in MAY:return ''
        place=self.place(p)
        if not place:return ''
        kind,i=place
        if kind in ('prisao','sala','tribunal','assalto','cam'):
            if what=='abrir':return ''
            return self.w.prison.act(name,what) if kind=='prisao' else self.w.cinema.act(name,what) if kind=='sala' else self.w.justice.act(name,what) if kind=='tribunal' else self.w.holdup.act(name,what,i) if kind=='assalto' else self.w.cases.watch(name,what)
        if kind=='monte':
            text='' if what=='abrir' else self.w.mount.act(name,what,i)
            if text:self.w.save()
            return text
        if kind=='pista':
            text='' if what=='abrir' else self.w.airfield.act(name,what,i)
            if text:self.w.save()
            return text
        if kind=='sitio':
            text='' if what=='abrir' else self.w.farm.act(name,what,i)
            if text:self.w.save()
            return text
        if kind=='quiosque':
            text='' if what=='abrir' else self.w.beach.act(name,what,i)
            if text:self.w.save()
            return text
        if kind=='extra':
            text='' if what=='abrir' else self.w.extras[i[0]].act(name,what,i[1])
            if text:self.w.save()
            return text
        if what=='pagina':
            p['page'][1]+=1
            return ''
        if what=='abrir':
            p['tab']=''
            p['page']=[-1,0]
            if kind=='npc':
                if p['talk']!=i:p.update(said='',said_for=0)
                p['talk']=i
                self.w.mobility.crowd[i].hold=14
            return ''
        if what=='falar' and kind!='npc':
            c=self.standing((kind,i))
            if c:
                if p['talk']!=c.i:p.update(said='',said_for=0)
                p['talk'],c.hold=c.i,14
                if math.hypot(c.x-p['x'],c.z-p['z'])>=3.8:return 'Chegue mais perto para conversar.'
            return ''
        if what=='voltar' and kind=='npc':
            self.w.mobility.crowd[i].hold=0
            p['talk']=-1
            return ''
        if kind in ('loja','obra'):
            text=self.w.plots.act(name,what,kind,i)
            self.w.save()
            return text
        if kind=='shop':
            served=self.w.service.act(name,what,i)
            if served is not None:return served
            if what in ('vigiar','vigia_fim'):return self.w.heist.shop(name,what) if i==BANK else ''
            if what=='forum' and i==COURT_AT and not p['carry']:return self.w.justice.visit(name)
            if what[:5]=='cura_':return self.w.medic.treat(name,what,i)
            if what[:7]=='plantao' or what=='internacao':return self.w.medic.act(name,what,i) or ''
            for m in self.w.extras:
                text=m.shop(name,what,i)
                if text is not None:
                    self.w.save()
                    return text
            pet=self.w.pets.act(name,what,i)
            if pet is not None:
                self.w.save()
                return pet
            firm=self.w.firms.act(name,what,i)
            if firm is not None:
                self.w.save()
                return firm
        if kind=='quarto':
            text=self.w.floors.act(name,what)
            self.w.save()
            return text
        hotel=self.w.hotel.act(name,what,kind,i)
        if hotel is not None:
            self.w.save()
            return hotel
        if what=='receber':return self.receive(name,p,u,kind,i)
        town=self.w.town.act(name,what,kind,i)
        if town is not None:
            self.w.save()
            return town
        crime=self.w.crime.act(name,what,kind,i)
        if crime is not None:
            self.w.save()
            return crime
        if kind=='shop' and what=='largar' and p['cop']=='policia':return self.w.cops.stop(name)
        if kind=='shop' and what=='largar' and p['gig']:
            p['gig']=None
            return 'Trabalho encerrado sem pagamento.'
        if kind=='shop' and what in [r[0] for r in self.w.gigs.rows(name,i)]:return self.w.gigs.start(name,what[4:],i)
        result={'shop':self.shop,'home':self.house,'npc':self.talk}[kind](name,p,u,i,what)
        self.w.save()
        return result

    def price(self,k,value,j=-1):
        """What an item costs in shop j, which may belong to a player."""
        if k=='consulta' and self.w.election.rules('saude'):return 0
        return value//2 if k=='consulta' and self.w.town.built('posto') else self.w.firms.price(j,value)

    def pay(self,u,price):
        if u['cash']<price:return False
        u['cash']-=price
        return True

    def site(self,name):
        """The unfinished lot of a player."""
        return next((l for l in self.w.data['lots'] if l['owner']==name and l['step']<5),None)
    def missing(self,lot):
        """Stages without material yet. The crew being paid brings its own."""
        return 5-lot['step']-lot['stock']-sum(n for _,n in lot['due'])-(lot['job']=='npc')
    def no_need(self,name,p,what):
        """Why building material cannot be sold to this player now, or ''."""
        if what=='material':return 'Você já está levando material.' if p['carry'] else ''
        lot=self.site(name)
        if not lot:return 'Entregamos em terrenos com obra.'
        n=self.missing(lot)
        return '' if n>=(3 if what=='obra' else 1) else 'O terreno já tem o material que falta.'

    def shop(self,name,p,u,j,what,paid=False,ready=False):
        """paid: the order was charged before and somebody served it now."""
        kind=self.w.firms.kind(j)
        if what=='turno':
            if p['carry']:return 'Devolva os materiais antes de trabalhar.'
            if min(u['needs'][FOME],u['needs'][SEDE],u['needs'][SONO])<12:return 'Você está sem forças. Coma, beba ou durma antes.'
            return self.w.cinema.operate(name,j) if kind=='cinema' else self.w.service.start(name,j)
        if what=='devolver' and kind=='build' and p['carry']:
            f=self.w.firms.of(j)
            if f:
                # The shop of a player gives the money back itself and keeps the goods.
                if f['till']<BACK:return 'O caixa da loja não tem como devolver agora.'
                f['till']-=BACK
                f['stock']+=1
            u.update(carry=False,cash=u['cash']+BACK)
            p['carry']=False
            return f'Material devolvido • +{BACK} EC.'
        goods=self.w.firms.goods(j)
        if what not in goods:return ''
        label,price,changes,tag=goods[what]
        price=self.price(what,price,j)
        car=None
        if kind=='build':
            why=self.no_need(name,p,what)
            if why:
                # The order waited in the queue and is not needed any more.
                if paid:u['cash']+=price
                return why+(' O dinheiro voltou.' if paid else '')
        if what=='conserto':
            near=[c for c in self.w.mobility.fleet if (c.damage or c.fuel<90 and c.kind in (0,1,5,6)) and not c.fire and not c.wreck and not c.seat
                  and math.hypot(c.box.x-p['x'],c.box.z-p['z'])<34]
            if not near:return 'Nenhum carro para consertar ou abastecer por perto.'
            car=min(near,key=lambda c:math.hypot(c.box.x-p['x'],c.box.z-p['z']))
        worker=self.w.service.worker(j)
        if not paid:
            if worker and self.w.service.waiting(name,j):return 'Seu pedido já está na fila.'
            if self.w.firms.short(j):return 'Acabou o estoque desta loja.'
            if not self.pay(u,price):return 'Saldo insuficiente.'
            if worker and worker!=name and not car:return self.w.service.buy(name,j,what,label,price)
            self.w.firms.sale(j,price)
        if what=='filme':
            self.w.cinema.climb(name,self.w.cinema_of(j))
            self.add(u,{FOME:10})
            return f'{label} • -{price} EC. Escolha um lugar.'+self.wish(name,tag)
        if what in SLOW and not ready:
            text,seconds,gesture=SLOW[what]
            return self.w.scenes.work(name,what,text,seconds,lambda n:self.shop(n,p,u,j,what,True,True),gesture=gesture)
        self.add(u,changes)
        extra=''
        if what=='material':
            u['carry']=p['carry']=True
            extra=' Leve até a placa do terreno.'
        if what in ('entrega','obra'):
            lot=self.site(name)
            lot['due'].append([self.w.data['seconds']+TRUCK,self.missing(lot) if what=='obra' else 1])
            extra=f' O caminhão chega em {TRUCK} segundos.'
        if car:car.heal()
        if what=='compras':
            u['food']+=3
            extra=f" Você tem {u['food']}."
        if what in ('consulta','remedio') and u['sick']:
            u['sick']=False
            extra=' Você está curado.'
        if what=='treino':
            u['fit']=min(10,u['fit']+1)
            extra=f" Preparo físico {u['fit']}/10."
        if what=='curso':
            best=max(u['jobs'],key=u['jobs'].get,default='')
            if best:
                u['jobs'][best]+=20
                extra=' Sua principal carreira avançou.'
            else:
                u['jobs']['office']=20
                extra=' Você começou uma carreira de escritório.'
        if what=='banho':self.w.scenes.play(name,'banho')
        else:p.update(gesture='stretch' if what in ('treino','soneca') else 'wave',duration=1.4)
        return (label if paid else f'{label} • -{price} EC')+'.'+extra+self.wish(name,tag)

    def house(self,name,p,u,i,what):
        lot=self.w.data['lots'][i]
        have=lot.setdefault('furn',[])
        key=self.w.estate.resident(i)==name
        mine=key and lot['owner']==name
        if p['level']:return f"{self.tenant(i,p['level'])} paga {RENT} EC por dia da cidade." if what=='aluguel' and mine else ''
        moved=self.w.decor.act(name,p,u,i,what)
        if moved is not None:return moved
        if what in ('moveis','fechar_moveis') and mine:
            p['tab']='moveis' if what=='moveis' else ''
            return ''
        if what=='tranca' and key:
            lot['locked']=not lot['locked']
            if lot['locked'] and not self.w.shut(i,0,0):
                lot['locked']=False
                return 'Alguém está no caminho da porta.'
            return 'Porta trancada. Só você abre.' if lot['locked'] else 'Porta destrancada.'
        if what=='andar' and mine and lot['style']==3 and lot['floors']<FLOORS:
            if not self.pay(u,FLOOR_PRICE):return f"Faltam {FLOOR_PRICE-u['cash']} EC para o novo andar."
            lot['floors']+=1
            lot['open'].append(0)
            self.w.town.report(f"O prédio de {name} chegou ao {lot['floors']}º andar")
            return f"{lot['floors']}º andar pronto! {self.tenant(i,lot['floors']-1)} alugou por {RENT} EC ao dia."+self.wish(name,'movel')
        if what.startswith('comprar_'):
            k=what[8:]
            if not mine or k not in FURNITURE or k in have:return ''
            label,price,_=FURNITURE[k]
            for q in self.w.online.values():
                for _,fx,fz,_,_,w,d in spots(lot,k,False):
                    if w and not q['level'] and abs(q['x']-LOTS[i][0]-fx)<w/2+.25 and abs(q['z']-LOTS[i][1]-fz)<d/2+.25:return 'Libere o espaço do móvel primeiro.'
            for q in lot.get('put',{}).copy():
                if q.split('.')[0]==k:del lot['put'][q]
            if any(self.w.decor.refuse(i,'',q[1],q[2],q[5],q[6]) for q in spots(lot,k)):return 'O lugar deste móvel está ocupado. Afaste o que está lá.'
            have.append(k)
            if not self.w.decor.open(lot):
                have.remove(k)
                return 'Este móvel fecharia um caminho. Afaste os outros primeiro.'
            if not self.pay(u,price):
                have.remove(k)
                return 'Saldo insuficiente.'
            return f'{label} no lugar!'+self.wish(name,'movel')
        if not what.startswith('usar_') or what[5:] not in have:return ''
        k=what[5:]
        if k not in USES or k=='guarda_roupa':return ''
        if k in POWER and key and self.w.estate.dark(name):return 'Sem luz e sem água. Pague a conta em Perfil, no celular.'
        if self.zone(p,i)!=self.room_of(lot,k):return 'Vá até '+ROOMS_IN[self.room_of(lot,k)]+'.'
        if k in ('cama','cama2'):
            if u['needs'][SONO]>92:return 'Você não está com sono.'
            _,fx,fz,turn,*_=spots(lot,k)[0]
            p.update(busy=7,back=(p['x'],p['z']),gesture='sleep',duration=7,x=LOTS[i][0]+fx,z=LOTS[i][1]+fz,a=math.pi+turn*math.pi/2)
            return 'Bons sonhos...'+self.wish(name,'dormir')
        if k=='cozinha':
            if u['food']<1:return 'Faltam ingredientes. Compre no mercado.'
            u['food']-=1
            self.start(p,'receita',i,3,1)
            return 'Mãos à obra!'
        if k=='chuveiro':
            self.add(u,{HIGIENE:100})
            self.w.scenes.play(name,'banho')
            return 'Banho tomado!'+self.wish(name,'banho')
        if k=='escrivaninha':
            if min(u['needs'][FOME],u['needs'][SEDE],u['needs'][SONO])<12:return 'Você está sem forças. Coma, beba ou durma antes.'
            day=int(self.w.data['seconds']//3600)
            if u.get('freela',[-1,0])[0]!=day:u['freela']=[day,0]
            if u['freela'][1]>=PROJECTS:return 'Os projetos de hoje acabaram. Amanhã chegam outros.'
            return self.w.scenes.work(name,'codigo','Escrevendo o código',25,self.project,gesture='mexer')
        if k=='lavadora':
            if p['spoke']>0:return 'A máquina ainda está batendo.'
            p['spoke']=8
            self.add(u,{HIGIENE:25})
            return 'Roupas limpas e cheirosas!'
        if p['spoke']>0:return 'Aproveite mais um pouco.'
        if k=='sofa':
            p.update(spoke=6,energy=100)
            self.add(u,{SONO:8,DIVERSAO:4})
            return 'Que sofá confortável!'
        p['spoke']=6
        self.add(u,{DIVERSAO:22 if k=='tv' else 16})
        news=self.w.town.t['news']
        return ('Que programa bom!'+(' No jornal: '+news[0][1]+'.' if news else '') if k=='tv' else 'Um capítulo e tanto!')+self.wish(name,'lazer')

    def receive(self,name,p,u,kind,i):
        r=self.w.mobility.routine
        who=i if kind=='npc' else r.guest(i,'door')
        v=self.w.mobility.crowd[who].visit if who>=0 else None
        if not v or v['stage']!='door' or v['name']!=name:return ''
        self.w.mobility.crowd[who].hold=0
        p['talk']=-1
        r.welcome(who)
        self.add(u,{SOCIAL:20,DIVERSAO:8})
        key=str(who)
        text=f'{NAMES[who]} entrou.'
        # The gift and the friendship bonus come once per city day.
        if u.setdefault('visits',{}).get(key)!=r.day():
            u['visits'][key]=r.day()
            u['friends'][key]=min(100,u['friends'].get(key,0)+5)
            u['food']+=1
            text=f'{NAMES[who]} trouxe ingredientes para uma receita!'
        text+=self.wish(name,'visita')
        self.w.save()
        return text

    def talk(self,name,p,u,i,what):
        if what=='convite':
            r=self.w.mobility.routine
            if p['spoke']>0 or u['friends'].get(str(i),0)<20:return ''
            c=self.w.mobility.crowd[i]
            p['spoke']=1.2
            refusal=r.invite(i,name)
            p.update(said=refusal or 'Adorei a ideia! Já estou indo.',said_for=4)
            c.hold=5 if refusal else 2.5
            return '' if refusal else NAMES[i]+' está a caminho da sua casa.'
        if what not in TALK or p['spoke']>0:return ''
        c=self.w.mobility.crowd[i]
        p['talk'],c.hold,p['spoke']=i,14,1.2
        if what=='presente' and not self.pay(u,20):return 'Saldo insuficiente.'
        key=str(i)
        old=u['friends'].get(key,0)
        # Repeating the same subject with the same person gets boring.
        day=int(self.w.data['seconds']//3600)
        if u.get('papo',[-1])[0]!=day:u['papo']=[day,{}]
        n=u['papo'][1].get(key,0)
        if n>=TALKS and what!='presente':
            gain,line=0,'Adorei conversar hoje! Amanhã a gente continua.'
        elif p.get('subject')==(i,what):
            gain,line=-3,'Você acabou de falar disso...'
        else:
            loved=LIKES[i%4]==what
            gain=13 if loved else 5
            line=self.random.choice(SAID[what][0 if loved else 1])
            if what=='presente':gain+=5
            self.add(u,{SOCIAL:12,DIVERSAO:4})
            u['papo'][1][key]=n+1
            if n>=TALKS:gain=2                 # presents alone do not buy a friendship
        p['subject']=(i,what)
        v=u['friends'][key]=max(0,min(100,old+gain))
        p.update(said=line,said_for=4)
        msg=f'{NAMES[i]} {"+" if gain>0 else ""}{gain}'
        tags=['papo']
        if bond(v)!=bond(old) and v>old:
            msg+=' • agora: '+bond(v)+'!'
        if v>=20:tags.append('conhecido')
        if v>=50:
            tags.append('amigo')
            if old<50 and key not in u.setdefault('gifts',[]):
                u['gifts'].append(key)
                u['cash']+=60
                msg+=' Ganhou 60 EC de presente.'
        return msg+self.wish(name,*tags)

    def greet(self,name):
        """Waving at a nearby player helps both. Limited to avoid farming."""
        p=self.w.online[name]
        if p['cheer']>0:return
        for other,q in self.w.online.items():
            if other!=name and math.hypot(p['x']-q['x'],p['z']-q['z'])<5:
                p['cheer']=20
                for n in (name,other):self.add(self.w.data['accounts'][n],{SOCIAL:15})
                return

    # --------------------------------------------------------- timing game
    # The three hands-on activities: cooking, a class and mending a post. s['rows'] are the choices on screen,
    # s['right'] the one that moves on (never sent), s['pan'] what the pan shows: 0 raw, 1 ready, 2 burnt.
    STEPS=['Desligar a chave','Trocar a peça','Religar a chave']

    def start(self,p,kind,i,rounds,level):
        p['shift']=dict(kind=kind,i=i,rounds=rounds,round=0,score=0,last='',x=p['x'],z=p['z'],level=level,asked=[])
        self.next_round(p['shift'])

    def next_round(self,s):
        s.update(t=0.0,pan=-1,right=0,ready=0.0)
        r=s['round']
        if s['kind']=='receita':
            ask,row=[('Os ingredientes estão na bancada.','Cortar os ingredientes'),('Tudo cortado.','Pôr a panela no fogo'),
                ('Olhe a panela e tire na hora certa.','Tirar do fogo')][min(2,r)]
            s.update(ask=ask,rows=[row])
            if r>=2:s.update(pan=0,ready=self.random.uniform(3.0,6.0))
        elif s['kind']=='poste':
            rows=self.random.sample(self.STEPS,3)
            s.update(ask=['O poste está com defeito. O que fazer primeiro?','Chave desligada. E agora?','Peça nova no lugar. Falta o quê?'][min(2,r)],
                rows=rows,right=rows.index(self.STEPS[min(2,r)]))
        else:
            bank=LESSONS[min(len(LESSONS)-1,max(0,s['level']-1))]
            k=self.random.choice([k for k in range(len(bank)) if k not in s['asked']])
            s['asked'].append(k)
            rows=self.random.sample(bank[k][1:],3)
            s.update(ask=bank[k][0],rows=rows,right=rows.index(bank[k][1]))

    def choose(self,name,k):
        p=self.w.online[name]
        s=p['shift']
        # A key pressed for the step before does not answer the next one.
        if s['t']<.6 or k>=len(s['rows']):return ''
        if s['kind']=='receita':
            p.update(gesture='mexer',duration=1.6)
            if s['round']<2:return self.score(name,0,'')
            return self.score(name,6 if s['pan']==1 else 0,['Cru','No ponto!','Queimou'][s['pan']])
        if s['kind']=='poste':
            if k!=s['right']:
                if s['round']==0 and s['rows'][k]==self.STEPS[1]:
                    # Touching a live wire: a fall, nothing worse. The post is still there to be mended.
                    p.update(shift=None,down=2.5,v=[0.0,0.0],fall=p['a']+math.pi,gesture='',duration=0)
                    return 'Choque! Desligue a chave antes de mexer nos fios.'
                return 'Isso ainda não adianta. Pense na ordem.'
            p.update(gesture='mexer',duration=1.6)
            return self.score(name,2 if s['round']<2 else 0,'Certo!')
        return self.score(name,2,'Certo!') if k==s['right'] else self.score(name,0,'Errou')

    def cooking(self,name,p,s):
        """The pan changes while it is watched, and waiting too long burns the food."""
        if s['pan']>=0:
            s['pan']=0 if s['t']<s['ready'] else 1 if s['t']<s['ready']+3 else 2
        return s['t']>(s['ready']+9 if s['pan']>=0 else 60)

    def project(self,name):
        """A project written at the computer at home."""
        u=self.w.data['accounts'][name]
        old=self.level(u,'programador')
        pay=round((45+12*old)*(.85+.3*self.mood(u)/100)*self.w.town.bonus(u))
        u['cash']+=pay
        u['freela'][1]+=1
        u['jobs']['programador']=u['jobs'].get('programador',0)+16
        self.add(u,{FOME:-5,SEDE:-5,SONO:-8,DIVERSAO:-8,SOCIAL:-4})
        left=PROJECTS-u['freela'][1]
        return f"Projeto entregue: +{pay} EC."+(f" Promoção: {TITLES[self.level(u,'programador')-1]}!" if self.level(u,'programador')>old else '')+(f' Restam {left} hoje.' if left else ' Era o último de hoje.')+self.wish(name,'trabalho')

    def score(self,name,points,note=None):
        p,u=self.w.online[name],self.w.data['accounts'][name]
        s=p['shift']
        s['score']+=points
        s['last']=note if note is not None else 'Certo!' if points else 'Errou'
        s['round']+=1
        if s['round']<s['rounds']:
            self.next_round(s)
            return ''
        p['shift']=None
        if s['kind']=='aula':text=self.w.town.finish(name,s['score'])
        elif s['kind']=='poste':
            text=self.w.gigs.done(name,14+5*s['score'])
        else:
            self.add(u,{FOME:30+s['score']*12,DIVERSAO:3*s['score']})
            text=['Ficou meio cru, mas dá para comer.' if s['pan']==0 else 'Queimou um pouco, mas dá para comer.','Ficou saboroso!','Receita de chef!'][min(2,s['score']//2)]
            who=self.w.mobility.routine.guest(s['i'])
            if who>=0:
                u['friends'][str(who)]=min(100,u['friends'].get(str(who),0)+8)
                self.add(u,{SOCIAL:15})
                text+=f' {NAMES[who]} adorou comer com você!'
            text+=self.wish(name,'cozinhar','comer')
        self.w.save()
        return text

    # ----------------------------------------------------------------- time
    def rent(self):
        """Tenants pay once per city day while the owner is connected."""
        day=int((8+self.w.data['seconds']/150)//24)
        for i,l in enumerate(self.w.data['lots']):
            if l['floors']<2 or l['owner'] not in self.w.online:
                continue
            if l['paid']<0:l['paid']=day
            if day>l['paid']:
                l['paid']=day
                total=RENT*(l['floors']-1)
                self.w.data['accounts'][l['owner']]['cash']+=total
                p=self.w.online[l['owner']]
                p.update(msg=f'Aluguéis recebidos: +{total} EC.',seq=p['seq']+1)

    def advance(self,dt):
        self.rent()
        self.w.decor.advance()
        for name,p in self.w.online.items():
            u=self.w.data['accounts'][name]
            cosy=.6 if p['car']<0 and (self.home(p)>=0 or p['level']>=SUITE) else 1
            for k in range(6):u['needs'][k]=max(0,u['needs'][k]-DECAY[k]*dt*cosy*(1.5 if u['sick'] and k<3 else 1))
            for k in ('said_for','spoke','cheer'):p[k]=max(0,p[k]-dt)
            if p['said_for']==0:p['said']=''
            if p['busy']>0:
                self.add(u,{SONO:15*dt})
                p['busy']=max(0,p['busy']-dt)
                if p['busy']==0:
                    p['x'],p['z']=p['back']
                    p.update(back=None,msg='Você acordou descansado.' if not self.w.medic.bed(name) else 'Curativo feito. Aperte R para receber alta.',seq=p['seq']+1)
            s=p['shift']
            if s:
                s['t']+=dt
                if p['down']>0 or p['car']>=0 or math.hypot(p['x']-s['x'],p['z']-s['z'])>1.6:
                    p['shift']=None
                    p.update(msg='Você saiu do posto e perdeu a atividade.',seq=p['seq']+1)
                elif s['kind']=='aula':
                    if s['t']>25:
                        text=self.score(name,0,'Tempo!')
                        if text:p.update(msg=text,seq=p['seq']+1)
                elif s['kind']=='receita':
                    if self.cooking(name,p,s):
                        text=self.score(name,0,'Queimou') if s['pan']>=0 else ''
                        if s['pan']<0:p['shift']=None
                        if text:p.update(msg=text,seq=p['seq']+1)
                elif s['t']>45:
                    p['shift']=None
                    p.update(msg='Você deixou o conserto para depois.',seq=p['seq']+1)

    def snapshot(self,name):
        p,u=self.w.online[name],self.w.data['accounts'][name]
        s=p['shift']
        return dict(fit=self.w.decor.snapshot(name),needs=[round(n) for n in u['needs']],mood=round(self.mood(u)),menu=self.menu(name),
            shift={k:s[k] for k in ('kind','rounds','round','score','last','ask','rows','pan')} if s else None,
            sick=u['sick'],wish=WISHES[u['wish']%len(WISHES)][1],done=u['done'],level=1+sum(u['jobs'].values())//60,food=u['food'],
            asleep=p['busy']>0,fresh=not u['styled'],fixed=u['fixed'],closet=u['closet'],talk=p['talk'],said=p['said'])
