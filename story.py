"""A story told in chapters, one for each city day at most: "O Farol Apagado". Seu Anselmo waits by the quay for
whoever never heard it. Every step is somebody to talk to, a place to search or a choice; game/fun.gd draws the
people with the same avatar as Iara."""
import math
from extras import Extra,goal
from plan import MORRO
PEOPLE={ # name, look, place
 'anselmo':('Seu Anselmo',[0,3,1,6,0,3,12,3,1,0],(2.2,70.0)),
 'dora':('Dora',[1,4,4,1,3,0,9,1,2,1],(63.0,-19.4)),
 'zefa':('Dona Zefa',[1,5,6,6,1,0,3,2,1,1],(259.0,34.0)),
 'tito':('Tito, o pintor',[0,2,3,1,2,1,5,4,0,3],(-37.0,-69.4)),
}
# talk: who and the lines. search: label, seconds, x, z, what is found, only at night. choice: options.
T,S,C='falar','mexer','escolha'
CHAPTERS=[
 ('O farol apagado',90,[
  (T,'anselmo',['Boa tarde! Você tem cara de quem não tem medo de escuro.','Ontem o farol do cais apagou. Em quarenta anos, nunca tinha apagado.','Vá até o fim do píer e veja se há algo estranho, por favor.']),
  (S,'Examinar o fim do píer',5,5.6,96,'Pegadas molhadas e tinta azul fresca. Alguém chegou de barco.'),
  (T,'anselmo',['Tinta azul? Só um barco nesta baía era daquela cor: o Estrela do Mar.','Mas ele afundou quando eu era menino...','Volte amanhã. Preciso procurar uns papéis velhos.'])]),
 ('Tinta azul',110,[
  (T,'anselmo',['Achei! O Estrela do Mar trazia um baú na noite em que sumiu.','Quem mexe com tinta por aqui deixa rastro. Procure manchas azuis pela cidade.']),
  (S,'Seguir a mancha azul',4,-20,77.5,'Uma mancha azul na areia, indo para a cidade.'),
  (S,'Seguir a mancha azul',4,2,58,'Mais tinta aqui. Aponta para o norte.'),
  (S,'Seguir a mancha azul',4,-37,-66,'A trilha termina na porta da galeria.'),
  (T,'tito',['Ei! Tá me seguindo por quê?','Tá bom, fui eu no píer. Pintei meu barco com o azul do meu bisavô.','Ele era o capitão do Estrela do Mar. E não, eu não apaguei farol nenhum!','Pergunte à Dora, da livraria. Ela guarda o diário dele.'])]),
 ('A página rasgada',130,[
  (T,'dora',['O diário do capitão? Está aqui, mas falta uma página.','Arrancaram há pouco tempo. Ouvi passos lá fora, à noite, perto da galeria.','Vá lá depois que escurecer e olhe pela janela.']),
  (S,'Espiar pela janela',7,-41,-69.4,'Um vulto lê a página com uma lanterna... é o próprio Seu Anselmo!',True),
  (T,'dora',['O Anselmo? O faroleiro? Mas foi ele quem pediu a sua ajuda!','Fale com ele com jeito. Deve haver um motivo.'])]),
 ('O segredo do faroleiro',180,[
  (T,'anselmo',['Você me viu... Então chega de mentira.','Fui eu que apaguei o farol. Meu pai apagou naquela noite também, e o barco bateu nas pedras.','Passei a vida com essa culpa. A página diz onde o capitão deixou o baú antes de morrer.','Dona Zefa, na feira do Vale, conheceu o capitão. Ela sabe ler o mapa dele.']),
  (T,'zefa',['O capitão? Claro que lembro! Ele não morreu no mar, meu bem.','Morou aqui no Vale até ficar velhinho. Subia o morro todo dia para ver a baía.','Procure um marco de pedra lá em cima, no mirante.']),
  (S,'Procurar o marco de pedra',8,MORRO[0]+2,MORRO[1]+1,'Gravado na pedra: "Perdoei quem apagou a luz. O baú fica onde as crianças brincam."'),
  (T,'zefa',['Onde as crianças brincam... É a praia! Só pode ser a praia.','E leve essa pedra na memória: ele perdoou. O Anselmo precisa saber.'])]),
 ('Quatro pedaços',160,[
  (T,'dora',['O capitão rasgou o mapa da praia em quatro e escondeu tudo na cidade.','O diário dá os lugares. Marquei todos para você.']),
  (S,'Pegar o pedaço do mapa',4,5,-7.4,'Primeiro pedaço: uma fileira de guarda-sóis.'),
  (S,'Pegar o pedaço do mapa',4,-55,-57.4,'Segundo pedaço: uma cruz perto da água.'),
  (S,'Pegar o pedaço do mapa',4,65,42.6,'Terceiro pedaço: um número, setenta passos.'),
  (S,'Pegar o pedaço do mapa',4,-115,-7.4,'Quarto pedaço: "só à noite, para ninguém ver".'),
  (T,'dora',['Junte tudo... Fica no lado oeste da praia!','Volte amanhã à noite com uma pá. Eu empresto a minha.'])]),
 ('O baú do capitão',0,[
  (S,'Cavar',12,-70,79,'A pá bateu em madeira. É o baú! Dentro: moedas antigas e a lente original do farol.',True),
  (C,'O que fazer com o baú?',[('museu','Doar tudo e consertar o farol'),('dividir','Ficar com as moedas')]),
  (T,'anselmo',{'museu':['A lente! Depois de tantos anos...','Ele me perdoou? Você não sabe o peso que tirou das minhas costas.','Esta noite o farol acende de novo. E a cidade vai saber o seu nome.'],
                'dividir':['Ficou com as moedas... Eu entendo, a vida está cara.','Pelo menos a lente voltou. O farol vai acender de novo.','Que o capitão também perdoe você.']})]),
]
ENDS=dict(museu=300,dividir=750)

class Story(Extra):
    key='cast'
    first=True
    def setup(self,u):u.setdefault('hist',[0,0,0,-1,''])      # chapter, step, line, day of the last chapter, choice
    def enter(self,p):p.update(telling=False)
    def now(self,name):
        """(chapter, step) of the player, or None when there is nothing to do now."""
        u=self.user(name);h=u['hist']
        if h[0]>=len(CHAPTERS) or self.w.online[name]['small'] or u.get('guia',-1)>=0:return None
        if h[1]==0 and h[2]==0 and h[3]==self.day():return None
        return CHAPTERS[h[0]][2][h[1]]
    def dark(self):
        hour=(8+self.w.data['seconds']/150)%24
        return hour>=18.8 or hour<5.2
    def place(self,s):return PEOPLE[s[1]][2] if s[0]==T else (s[3],s[4]) if s[0]==S else None
    def begun(self,h):return h[0]>0 or h[1]>0 or h[2]>0

    def here(self,name,far=2.6):
        s,p=self.now(name),self.w.online[name]
        if not s or p['car']>=0 or p['level'] or p['down']>0 or p['task'] or p['cuffs']:return None
        q=self.place(s)
        return s if q and math.hypot(p['x']-q[0],p['z']-q[1])<far else None
    def lines(self,s,u):return s[2][u['hist'][4]] if isinstance(s[2],dict) else s[2]

    def prompt(self,name):
        s=self.here(name)
        if not s:return ''
        if s[0]==T:return ('Continuar a conversa' if self.user(name)['hist'][2] else 'Falar com '+PEOPLE[s[1]][0])
        return s[1] if len(s)<7 or self.dark() else ''
    def use(self,name):
        s,u,p=self.here(name),self.user(name),self.w.online[name]
        if not s:return ''
        h=u['hist']
        if s[0]==T:
            h[2]+=1
            if h[2]<=len(self.lines(s,u)):return ''
            return self.next(name)
        if len(s)>6 and not self.dark():return ''
        def done(n):
            self.tell(n,s[5])
            return s[5]+self.next(n)
        return self.w.scenes.work(name,'historia',s[1],s[2],done,gesture='mexer')

    def next(self,name):
        u=self.user(name);h=u['hist'];title,pay,steps=CHAPTERS[h[0]]
        h[1]+=1;h[2]=0
        if h[1]<len(steps):return ''
        h[0]+=1;h[1]=0;h[3]=self.day()
        if h[0]==len(CHAPTERS):
            pay=ENDS[h[4]]
            self.w.town.report(f'O farol do cais acendeu de novo graças a {name}' if h[4]=='museu' else 'O farol do cais acendeu de novo')
        u['cash']+=pay
        self.w.life.add(u,{4:15,5:10})
        self.w.save()
        return f" Fim do capítulo “{title}” • +{pay} EC."+('' if h[0]==len(CHAPTERS) else ' A história continua amanhã.')

    # A choice is a menu that is open wherever the player is.
    def at(self,p):
        s=self.now(p['name'])
        return 0 if s and s[0]==C and p['car']<0 and not p['level'] else None
    def menu(self,name,k):
        s=self.now(name)
        return dict(id='historia',title=s[1],hint='Decidir',rows=[[a,b,''] for a,b in s[2]])
    def act(self,name,what,k):
        s=self.now(name)
        if not s or s[0]!=C or what not in ENDS:return ''
        self.user(name)['hist'][4]=what
        self.next(name)
        return 'A lente do farol vai para o Seu Anselmo. Leve até o cais.'

    def task(self,name):
        s,u=self.now(name),self.user(name);h=u['hist']
        if not s or not self.begun(h):return None
        p=self.w.online[name]
        if p['gig']:return None
        q=self.place(s) or (p['x'],p['z'])
        text='Fale com '+PEOPLE[s[1]][0] if s[0]==T else s[1]
        return goal(CHAPTERS[h[0]][0],text,*q,note='Espere anoitecer' if s[0]==S and len(s)>6 and not self.dark() else 'História • capítulo '+str(h[0]+1),n=h[1]+1,of=len(CHAPTERS[h[0]][2]))

    def snapshot(self,name):
        """Who of the story stands near the player, and what they say."""
        s,p,u=self.now(name),self.w.online[name],self.user(name)
        if not s or s[0]!=T:return None
        who,look,(x,z)=PEOPLE[s[1]]
        if math.hypot(p['x']-x,p['z']-z)>75:return None
        n=u['hist'][2];lines=self.lines(s,u)
        return dict(name=who,look=look,x=x,z=z,says=lines[n-1] if 0<n<=len(lines) else '...' if self.begun(u['hist']) else 'Ei, você! Pode me ajudar?')
    # ------------------------------------------------------------ the phone
    def apps(self,name):return [['historia','História',f"{min(self.user(name)['hist'][0],len(CHAPTERS))}/{len(CHAPTERS)}"]]
    def owns(self,at):return at=='historia'
    def screen(self,name,at):
        h=self.user(name)['hist']
        if h[0]>=len(CHAPTERS):note='Fim. O farol do cais acende todas as noites.'
        elif not self.begun(h):note='Seu Anselmo espera alguém corajoso ao lado do píer.'
        elif self.now(name) is None:note='O próximo capítulo começa amanhã.'
        else:note='O objetivo está marcado na rua.'
        return 'O Farol Apagado',note,[[f'info_{i}',f'{i+1}. {c[0]}' if i<=h[0] else f'{i+1}. ???','✓' if i<h[0] else 'agora' if i==h[0] else ''] for i,c in enumerate(CHAPTERS)]

class Lighthouse(Extra):
    """The lighthouse of the bay is dark for whoever has not ended the story (game/light.gd)."""
    key='farol'
    def snapshot(self,name):return 1 if self.user(name)['hist'][0]>=len(CHAPTERS) else None
