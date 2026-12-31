"""Achievements: each one pays once and gives a title that the player may wear under the name."""
from extras import Extra
def level(u):return max((v//60+1 for v in u['jobs'].values()),default=0)
# id: name, what to do, prize, title
ALL={
 'casa':('Primeira casa','Termine a sua casa',300,'Morador'),
 'loja':('De portas abertas','Tenha uma loja em um terreno',300,'Comerciante'),
 'sitio':('Vida no campo','Compre um sítio no Vale',200,'Sitiante'),
 'entregas':('100 entregas','Faça 100 entregas',500,'Entregador lendário'),
 'mestre':('Mestre do ofício','Chegue ao nível 5 em um trabalho',400,'Mestre'),
 'diploma':('Formatura','Conclua a faculdade',300,'Doutor'),
 'piloto':('Asas','Tire a licença de voo',200,'Piloto'),
 'cnh':('Na direção certa','Tire a carteira de motorista',80,'Motorista'),
 'fogo':('Herói da cidade','Apague 10 incêndios',400,'Herói do fogo'),
 'resgate':('Mãos que salvam','Faça 10 resgates',400,'Anjo da guarda'),
 'gols':('Artilheiro','Faça 10 gols na praia',200,'Artilheiro'),
 'amigos':('Todo mundo te conhece','Tenha 5 amigos de verdade',250,'Popular'),
 'amor':('Coração ocupado','Comece um namoro',100,'Apaixonado'),
 'bicho':('Melhor amigo','Adote um animal',80,'Tutor'),
 'fama':('Famoso','Tenha 50 curtidas nas fotos',200,'Celebridade'),
 'rico':('Primeiros 20 mil','Junte 20.000 EC',500,'Magnata'),
 'fuga':('Rota de fuga','Fuja da prisão',150,'Fugitivo'),
 'viajante':('Duas cidades','Viaje para a outra cidade',150,'Viajante'),
 'urso':('Rei do parque','Ganhe o urso gigante',150,'Rei do parque'),
 'voz':('Voz de ouro','Cante e junte 20 aplausos',150,'Estrela'),
 'casos':('Caso encerrado','Resolva 5 casos de detetive',300,'Detetive'),
 'furos':('Primeira página','Publique 10 fotos no jornal',300,'Repórter'),
 'ouro':('Dou-lhe três','Ganhe o carro dourado no leilão',200,'Colecionador'),
 'gangue':('Dono do pedaço','Mande em 5 bairros com a sua gangue',300,'Chefe'),
 'farol':('O farol acendeu','Termine a história do farol',300,'Guardião do farol'),
 'guia':('Bem-vindo','Termine o primeiro dia guiado',100,'Recém-chegado'),
}
class Badges(Extra):
    key='titles'
    def __init__(self,world):
        super().__init__(world)
        self.extra={}               # id: test(name,u), added by other modules
        self.wait=0.0
        self.old={}
    def setup(self,u):
        u.setdefault('feitos',[])
        u.setdefault('titulo','')
        u.setdefault('entregas',0)

    def has(self,name,u,k):
        w=self.w
        if k in self.extra:return self.extra[k](name,u)
        if k=='casa':return any(l['owner']==name and l['step']>=5 for l in w.data['lots'])
        if k=='loja':return any(l['owner']==name and l['step']>=5 for l in w.plots.all)
        if k=='sitio':return any(f['owner']==name for f in w.farm.farms)
        if k=='entregas':return u['entregas']>=100
        if k=='mestre':return level(u)>=5
        if k=='diploma':return u['diploma']>=3
        if k=='piloto':return bool(u.get('brevet'))
        if k=='cnh':return bool(u['cnh'])
        if k=='fogo':return u['fogos']>=10
        if k=='resgate':return u['rescues']>=10
        if k=='gols':return u['gols']>=10
        if k=='amigos':return sum(v>=60 for v in u['friends'].values())>=5
        if k=='amor':return bool(u['love'] or u['par'])
        if k=='bicho':return bool(u['pet'])
        if k=='fama':return u['likes']>=50
        if k=='rico':return u['cash']+u['savings']>=20000
        if k=='gangue':
            g=next(m for m in w.extras if m.key=='gangs')
            return bool(g.of(name)) and len(g.turf(g.of(name)))>=5
        if k=='farol':return u['hist'][0]>=6
        if k=='urso':return u['ursos']>0
        if k=='voz':return u['palmas']>=20
        if k=='casos':return u['casos']>=5
        if k=='furos':return u['furos']>=10
        if k=='ouro':return u['ouro']
        if k=='fuga':return bool(u['fuga'])
        if k=='guia':return u.get('guia')==-2
        return False

    def advance(self,dt):
        # A delivery is over when the order goes away and the wallet grows.
        for n in self.w.online:
            u=self.user(n)
            was=self.old.get(n)
            now=(u['order'],u['cash'])
            if was and was[0]>=0 and now[0]<0 and now[1]>was[1]:u['entregas']+=1
            self.old[n]=now
        self.wait-=dt
        if self.wait>0:return
        self.wait=2.0
        for n in self.w.online:
            u=self.user(n)
            for k,(title,_,prize,_) in ALL.items():
                if k in u['feitos'] or not self.has(n,u,k):continue
                self.earn(n,k)
                break
    def earn(self,name,k):
        u=self.user(name)
        if k in u['feitos']:return
        u['feitos'].append(k)
        u['cash']+=ALL[k][2]
        if not u['titulo']:u['titulo']=k
        self.tell(name,f'Conquista: {ALL[k][0]}! +{ALL[k][2]} EC')
        if k!='fuga':self.w.town.report(f'{name} conquistou "{ALL[k][0]}"')
        self.w.save()
    def leave(self,name):self.old.pop(name,None)

    def apps(self,name):return [['conquistas','Conquistas',f"{len(self.user(name)['feitos'])}/{len(ALL)}"]]
    def owns(self,at):return at=='conquistas' or at[:3]=='cq_'
    def back(self,name,at):return 'mais' if at=='conquistas' else 'conquistas'
    def screen(self,name,at):
        u=self.user(name)
        page=int(at[3:]) if at[:3]=='cq_' else 0
        ids=sorted(ALL,key=lambda k:k not in u['feitos'])
        rows=[['ti_'+k if k in u['feitos'] else 'info_'+k,ALL[k][0] if k in u['feitos'] else ALL[k][1],'Usando' if u['titulo']==k else 'Usar título' if k in u['feitos'] else f'{ALL[k][2]} EC'] for k in ids[page*7:page*7+7]]
        if (page+1)*7<len(ids):rows.append([f'cq_{page+1}','Ver mais',''])
        return 'Conquistas',f"Título: {ALL[u['titulo']][3]}" if u['titulo'] in ALL else 'Toque em uma conquista para usar o título.',rows
    def tap(self,name,at,what):
        u=self.user(name)
        if what[:3]=='cq_':self.w.online[name]['phone']=what
        elif what[:3]=='ti_' and what[3:] in u['feitos']:
            u['titulo']='' if u['titulo']==what[3:] else what[3:]
            return 'Título: '+ALL[u['titulo']][3] if u['titulo'] else 'Título guardado.'
        return ''
    def wire(self):return {n:ALL[self.user(n)['titulo']][3] for n in self.w.online if self.user(n)['titulo'] in ALL}
