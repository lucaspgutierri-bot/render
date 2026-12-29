"""Phone calls between two players (screen 'chamada'). What is typed reaches the other side at once and is read aloud.

p['call'] is None or the dict shared by both: a (who called), b, state ('tocando' or 'falando'), t, log [[who, text]].
Nothing is saved. The other side is never told that it was blocked: the phone just is not answered.
"""
import time
import guard
RING=22.0

class Calls:
    def __init__(self,world):self.w=world
    def setup(self,u):pass
    def enter(self,p):p['call']=None
    def owns(self,at):return at=='chamada'
    def other(self,name):
        c=self.w.online[name]['call']
        return c['b'] if c['a']==name else c['a']

    def ring(self,name,to):
        p,q=self.w.online[name],self.w.online.get(to)
        if not q or to==name:return 'Essa pessoa saiu da cidade.'
        why=self.w.guard.muted(self.w.data['accounts'][name])
        if why:return why
        now=time.monotonic()
        if now-p.get('rang',-99)<8:return 'Espere um pouco para ligar de novo.'
        p['rang']=now
        c=dict(a=name,b=to,state='tocando',t=0.0,log=[])
        p.update(call=c,phone='chamada')
        blocked=name in self.w.data['accounts'][to].get('blocked',[])
        if not blocked and not q['call'] and not self.w.phone.refuse(to):
            q.update(call=c,phone='chamada')
            self.w.crime.tell(to,f'{name} está ligando.')
        return ''

    def both(self,c):
        return [n for n in (c['a'],c['b']) if n in self.w.online and self.w.online[n]['call'] is c]

    def end(self,c,text,skip=''):
        for n in self.both(c):
            p=self.w.online[n]
            p['call']=None
            if p['phone']=='chamada':p['phone']='m_'+(c['b'] if n==c['a'] else c['a'])
            if n!=skip:self.w.crime.tell(n,text)

    def screen(self,name):
        c=self.w.online[name]['call']
        if not c:return 'Chamada','Chamada encerrada.',[],None,''
        who=self.other(name)
        if c['state']=='tocando':
            if name==c['a']:return who,'Chamando...',[['desligar','Desligar','']],None,''
            return who,'Ligação de '+who,[['atender','Atender',''],['desligar','Recusar','']],None,''
        return who,'',[['desligar','Desligar','']],[[int(n==name),t] for n,t in c['log'][-8:]],'voz'

    def back(self,name,at):
        c=self.w.online[name]['call']
        who=self.other(name) if c else ''
        if c:self.end(c,'Ligação encerrada.',name)
        return 'm_'+who if who else 'mensagens'

    def act(self,name,at,what):
        c=self.w.online[name]['call']
        if not c:return ''
        if what=='atender' and name==c['b'] and c['state']=='tocando':
            c.update(state='falando',t=0.0)
            return ''
        if what=='desligar':
            self.end(c,'Ligação recusada.' if c['state']=='tocando' and name==c['b'] else 'Ligação encerrada.',name)
        return ''

    def say(self,name,text):
        p=self.w.online[name]
        c=p['call']
        if not c or c['state']!='falando' or not text:return ''
        why=self.w.guard.muted(self.w.data['accounts'][name])
        if why:return why
        now=time.monotonic()
        if now-p['sent']<.8:return 'Espere um instante para falar de novo.'
        p['sent']=now
        c['log'].append([name,guard.mask(text)])
        del c['log'][:-30]
        return ''

    def advance(self,dt):
        seen=[]
        for name,p in list(self.w.online.items()):
            c=p['call']
            if not c or any(c is o for o in seen):continue
            seen.append(c)
            c['t']+=dt
            here=self.both(c)
            if c['state']=='falando':
                if len(here)<2 or any(self.w.online[n]['phone']!='chamada' for n in here):self.end(c,'Ligação encerrada.')
            elif self.w.online[name]['phone']!='chamada' and name==c['a'] or c['a'] not in here:self.end(c,'Ligação perdida.')
            elif c['t']>RING or len(here)==2 and self.w.online[c['b']]['phone']!='chamada':self.end(c,'Ninguém atendeu.')

    def snapshot(self,name):return None
