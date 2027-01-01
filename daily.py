"""Three challenges a city day, the same for everybody, and the board of the city. A challenge counts how much a
number of the account grew since the day began."""
import random
from extras import Extra
def talks(u):return len(u['papo'][1]) if isinstance(u.get('papo'),list) and len(u['papo'])>1 else 0
# key: text, how much, the number, only for grown-ups
ALL={
 'gol':('Marque 2 gols na praia',2,lambda u:u['gols'],0),
 'foto':('Publique 2 fotos',2,lambda u:u['cliques'],0),
 'cantar':('Cante uma música no karaokê',1,lambda u:u['cantou'],0),
 'pato':('Acerte 6 patos no parque',6,lambda u:u['patos'],0),
 'roda':('Dê uma volta na roda-gigante',1,lambda u:u['voltas'],0),
 'achado':('Ache 2 coisas com o detector de metais',2,lambda u:u['achados'],0),
 'velha':('Ganhe uma partida de jogo da velha',1,lambda u:u['velha'],0),
 'arvore':('Plante uma árvore',1,lambda u:u['arvores'],1),
 'recicla':('Separe 4 recicláveis na lixeira certa',4,lambda u:u['reciclou'],1),
 'papo':('Converse com 3 moradores',3,talks,0),
 'trabalho':('Trabalhe até ganhar 30 de experiência',30,lambda u:sum(u['jobs'].values()),1),
 'entrega':('Faça 2 entregas',2,lambda u:u['entregas'],1),
 'caso':('Resolva um caso de detetive',1,lambda u:u['casos'],1),
 'furo':('Publique uma foto no jornal',1,lambda u:u['furos'],1),
}
PAY,ALLPAY,STREAK=50,100,20
BOARDS={'arvores':('Árvores plantadas',lambda u:u.get('arvores',0)),'feitos':('Conquistas',lambda u:len(u['feitos'])),'gols':('Gols na praia',lambda u:u['gols']),'palmas':('Aplausos no palco',lambda u:u['palmas']),'casos':('Casos resolvidos',lambda u:u['casos']),
        'furos':('Fotos no jornal',lambda u:u['furos']),'fogos':('Incêndios apagados',lambda u:u['fogos']),'velha':('Jogo da velha',lambda u:u['velha']),'seguidos':('Dias seguidos de desafios',lambda u:u['desafio'].get('row',0))}

class Daily(Extra):
    def __init__(self,world):
        super().__init__(world)
        self.wait=0.0
    def setup(self,u):
        for k in ('cliques','cantou','patos','voltas','achados','velha','arvores','reciclou'):u.setdefault(k,0)
        u.setdefault('desafio',{'day':-1,'row':0,'last':-9})
    def shot(self,name,photo):self.user(name)['cliques']+=1;return ''

    def picks(self,small=False):
        r=random.Random(self.day()*7+self.w.place)
        some=[k for k in ALL if not (small and ALL[k][3])]
        return r.sample(some,3)
    def state(self,name):
        u=self.user(name);d=u['desafio']
        if d['day']!=self.day():
            d.update(day=self.day(),done=[],base={k:ALL[k][2](u) for k in ALL})
            d['base']['papo']=0
            if d['last']<self.day()-1:d['row']=0
        return d
    def got(self,name,k):return max(0,min(ALL[k][1],ALL[k][2](self.user(name))-self.state(name)['base'].get(k,0)))

    def advance(self,dt):
        self.wait-=dt
        if self.wait>0:return
        self.wait=1.5
        for n,p in self.w.online.items():
            d,u=self.state(n),self.user(n)
            picks=self.picks(p['small'])
            for k in picks:
                if k in d['done'] or self.got(n,k)<ALL[k][1]:continue
                d['done'].append(k)
                u['cash']+=PAY
                text=f'Desafio do dia: {ALL[k][0]} • +{PAY} EC'
                if all(q in d['done'] for q in picks):
                    d.update(row=d['row']+1,last=self.day())
                    more=ALLPAY+STREAK*min(7,d['row']-1)
                    u['cash']+=more
                    text+=f" • Os três de hoje! +{more} EC. {d['row']} dia(s) seguido(s)."
                self.tell(n,text)

    def apps(self,name):
        d=self.state(name)
        return [['desafios','Desafios do dia',f"{min(3,len(d['done']))}/3"],['placar','Placar da cidade','']]
    def owns(self,at):return at in ('desafios','placar') or at[:3]=='pl_'
    def back(self,name,at):return 'placar' if at[:3]=='pl_' else 'mais'
    def screen(self,name,at):
        if at=='desafios':
            d=self.state(name)
            return 'Desafios do dia',f"{PAY} EC cada um e um prêmio pelos três. Dias seguidos: {d['row']}.",[['info_'+k,ALL[k][0],'✓' if k in d['done'] else f'{self.got(name,k)}/{ALL[k][1]}'] for k in self.picks(self.w.online[name]['small'])]
        if at=='placar':return 'Placar da cidade','Quem são os melhores de cada coisa?',[['pl_'+k,t,''] for k,(t,_) in BOARDS.items()]
        title,f=BOARDS[at[3:]]
        best=sorted(((f(u),n) for n,u in self.w.data['accounts'].items() if 'desafio' in u and 'gols' in u and 'fogos' in u),key=lambda r:(-r[0],r[1]))
        rows=[[f'info_{i}',f'{i+1}º {n}',str(v)] for i,(v,n) in enumerate(best[:7]) if v]
        return title,'' if rows else 'Ninguém ainda. Seja a primeira pessoa!',rows
    def tap(self,name,at,what):
        if at=='placar' and what[:3]=='pl_' and what[3:] in BOARDS:self.w.online[name]['phone']=what
        return ''
