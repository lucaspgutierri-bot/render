"""The first day of a newcomer: Iara, who lives here, waits at each place and tells what it is for.
u['guia'] is the step; -1 was skipped or is an older account, -2 is done. It never gets in the way of anything."""
import math
from extras import Extra,goal
from plan import STORES,KINDS,CENTRES,QUAY
def door(kind):
    # The nearest to the square where everybody begins.
    return min(((s[0],s[1]+7.2) for s,k in zip(STORES,KINDS) if k==kind),key=lambda q:math.hypot(q[0],q[1]-8))
HOTEL=next((s[0],s[1]+7.2) for s in STORES if s[2]=='Pousada')
CAFE=door('cafe')
# text, place, what Iara says, prize
STEPS=[('Fale com a Iara',(10,11.5),'Oi! Eu sou a Iara. Venha, vou te mostrar a cidade!',20),
       ('Coma algo no café',CAFE,'Aqui se come bem. Entre, vá ao balcão e aperte R.',30),
       ('Arrume um quarto',HOTEL,'Durma aqui até ter a sua casa. Fale na recepção.',40),
       ('Faça um trabalho',CAFE,'Todo balcão tem trabalho. Peça um turno ou uma entrega!',50),
       ('Conheça a praia',(-30,73),'Aqui tem futebol, quiosque e pescaria. O dia é seu!',60)]
class Guide(Extra):
    key='guide'
    def setup(self,u):
        new=not u.get('jobs') and not u.get('styled') and u.get('cash')==1500 and not u.get('friends')
        u.setdefault('guia',0 if new else -1)
    def enter(self,p):p.update(fome0=None)
    def near(self,p,q,r=3.4):return not p['level'] and math.hypot(p['x']-q[0],p['z']-q[1])<r

    def advance(self,dt):
        for n,p in self.w.online.items():
            u=self.user(n)
            k=u['guia']
            if k<0 or p['small']:continue
            food=u['needs'][0]
            ate=p['fome0'] is not None and food>p['fome0']+6
            p['fome0']=food
            place=STEPS[k][1]
            done=self.near(p,place) if k in (0,4) else ate if k==1 else bool(u['hotel']) or any(l['owner']==n for l in self.w.data['lots']) if k==2 else bool(u['jobs']) or u['entregas']>0
            if not done:continue
            u['cash']+=STEPS[k][3]
            u['guia']=k+1 if k+1<len(STEPS) else -2
            nxt=f' Próximo: {STEPS[k+1][0].lower()}.' if k+1<len(STEPS) else ' Agora a cidade é sua.'
            self.tell(n,f'Iara: Muito bem! +{STEPS[k][3]} EC.'+nxt)
            self.w.save()

    def snapshot(self,name):
        k=self.user(name)['guia']
        if k<0 or self.w.online[name]['small']:return None
        text,(x,z),said,pay=STEPS[k]
        return goal(text,text,x,z,note='Primeiro dia com a Iara',pay=pay,n=k+1,of=len(STEPS))|dict(says=said)
    def apps(self,name):return [['pular_guia','Encerrar o guia','']] if self.user(name)['guia']>=0 else []
    def owns(self,at):return at=='pular_guia'
    def screen(self,name,at):return 'Primeiro dia','A Iara mostra a cidade e paga por cada passo.',[['pular_sim','Encerrar o guia','']]
    def tap(self,name,at,what):
        if what!='pular_sim':return ''
        self.user(name)['guia']=-1
        self.w.online[name]['phone']='home'
        return 'Iara: Combinado! Qualquer coisa, é só chamar.'
