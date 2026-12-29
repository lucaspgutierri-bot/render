"""Safety between players: word filter, reports, moderation and taking the account to another device.

data['reports'] keeps what was reported, with the conversation as the reporter saw it. Times are
real (time.time()), because the city clock stops while nobody plays.
Moderators: whoever plays in their own city (this computer or the owner of a room) and, on the
public server, the names in ECO_MODERADOR.
"""
import hashlib,os,re,secrets,time,unicodedata

NAMES=[n.strip() for n in os.environ.get('ECO_MODERADOR','').split(',') if n.strip()]
DAY=86400
REPORTS=200             # kept; the oldest closed ones leave first
CROWD=3                 # different people reporting somebody in a day silence them for a day
DEVICES=5
LETTERS='ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
WHY=dict(ofensa='Ofensa ou ameaça',dados='Pediu dados pessoais',improprio='Assunto impróprio',outro='Outro motivo')
NOT_THIS='Não é possível com esta conta.'
SUSPENDED='Esta conta foi suspensa desta cidade.'

# Compared after removing accents and undoing 1, 3, 4, 0, @ and $ in place of letters.
BAD=re.compile(r'\b(?:caralh\w*|porra\w*|merda\w*|bosta\w*|put[ao]s?|putari\w*|putinh\w*|fod[aei]\w*|foder\w*|fudid\w*|fud[ae]\w*|bucet\w*|xerec\w*|xoxot\w*|piroca\w*|cacete\w*|'
    r'pau no cu|cus?|cuza\w*|viad(?:o|inho|agem|ao)s?|bich(?:a|ona)s?|sapat(?:a|ona)s?|traveco\w*|arromba(?:do|da)s?|vagabund\w*|vadia\w*|desgraca(?:do|da)s?|retardad\w*|mongoloides?|'
    r'macac(?:o|a)s? (?:preto|preta|fedid\w*)|punhet\w*|boquete\w*|gozad\w*|nudes?|estupr\w*|fdp|vsf|vtnc|pqp|krl|se mat[ae]\w*|fuck\w*|shit\w*|bitch\w*|nigg\w*|porn\w*)\b')
LINK=re.compile(r'(?:https?://|www\.)\S+|\S+@\S+\.\S+|\b[\w-]+\.(?:com|net|org|br|gg|xyz|link|ly)\b\S*',re.I)
PHONE=re.compile(r'(?:\d[\s().+-]*){8,}')

def plain(text):
    """Same length as the text, so that positions match."""
    out=[]
    for c in text.lower():
        base=unicodedata.normalize('NFD',c)[0]
        out.append(base if len(base)==1 else ' ')
    s=''.join(out)
    # Digits stand for letters only when they are inside a word.
    return re.sub(r'(?=\w*[a-z])[\w@$]+',lambda m:m[0].translate(str.maketrans('01345@$','oieasas')),s)

def rude(text):return bool(BAD.search(plain(text)))

def mask(text):
    """Hides offensive words, links, e-mails and phone numbers."""
    text=''.join(c if len(c.lower())==1 else ' ' for c in text)
    s=plain(text)
    for m in BAD.finditer(s):text=text[:m.start()]+'*'*(m.end()-m.start())+text[m.end():]
    return PHONE.sub('[número oculto]',LINK.sub('[endereço oculto]',text))

def seal(text):return 'h:'+hashlib.sha256(text.encode()).hexdigest()
def tidy(code):return re.sub(r'[^A-Z0-9]','',str(code).upper())[:40]

class Guard:
    def __init__(self,world):
        self.w=world
        self.reports=world.data.setdefault('reports',[])
        self.leaving=[]         # (name, reason) of who the server must disconnect

    def setup(self,u):
        for k,v in (('keys',[]),('code',''),('mute',0),('ban',False)):u.setdefault(k,v)

    def moderator(self,name):return bool(self.w.online[name].get('mod'))

    # ------------------------------------------------------------- the account
    def code(self,u):
        """A new recovery code. Only its summary is saved, and the last one stops working."""
        text=''.join(secrets.choice(LETTERS) for _ in range(16))
        u['code']=seal(text)
        return '-'.join(text[i:i+4] for i in range(0,16,4))

    def claim(self,u,code,key):
        """Accepts another device with the recovery code, which works only once."""
        if not u.get('code') or not secrets.compare_digest(u['code'],seal(tidy(code))):return False
        u['code']=''
        self.add(u,key)
        return True

    def add(self,u,key):
        self.setup(u)
        u['keys']=(u['keys']+[seal(key)])[-DEVICES:]

    # ----------------------------------------------------------------- reports
    def open(self):return [r for r in self.reports if not r['done']]

    def report(self,by,who,why,log=None):
        u=self.w.data['accounts'][by]
        if log is None:log=[[by if mine else who,text] for mine,text in u['chats'].get(who,dict(log=[]))['log'][-10:]]
        if who not in u['blocked']:u['blocked'].append(who)
        now=time.time()
        old=next((r for r in self.open() if r['by']==by and r['who']==who),None)
        if old:old.update(why=why,log=log,at=now)
        else:self.reports.append(dict(id=max([r['id'] for r in self.reports],default=0)+1,by=by,who=who,why=why,log=log,at=now,done=False))
        while len(self.reports)>REPORTS:
            del self.reports[next((k for k,r in enumerate(self.reports) if r['done']),0)]
        them=self.w.data['accounts'][who]
        self.setup(them)
        if len({r['by'] for r in self.reports if r['who']==who and now-r['at']<DAY})>=CROWD:them['mute']=max(them['mute'],now+DAY)
        return 'Denúncia enviada. '+who+' foi bloqueado para você.'

    def muted(self,u):
        left=u.get('mute',0)-time.time()
        return f'Suas mensagens estão suspensas por {int(left//3600)+1} h.' if left>0 else ''

    # -------------------------------------------------------------- moderation
    def people(self,me):
        users=self.w.data['accounts']
        out=[n for n in self.w.online if n!=me]
        out+=sorted(n for n,u in users.items() if n not in self.w.online and n!=me and (u.get('ban') or u.get('mute',0)>time.time()))
        return out

    def status(self,name):
        u=self.w.data['accounts'][name]
        return 'Suspenso' if u.get('ban') else 'Silenciado' if u.get('mute',0)>time.time() else 'Online' if name in self.w.online else ''

    def powers(self,name,me=''):
        u=self.w.data['accounts'][name]
        rows=[['calar','Tirar o silêncio' if u.get('mute',0)>time.time() else 'Silenciar por 1 dia','']]
        if name in self.w.online:rows.append(['expulsar','Tirar da cidade agora','Pode voltar'])
        if self.w.admin.mode!='online' or self.w.admin.may(me,'suspender'):rows.append(['suspender','Permitir que volte' if u.get('ban') else 'Suspender a conta',''])
        return rows

    def punish(self,me,name,what):
        if name not in self.w.data['accounts'] or name==me or name in NAMES or self.w.online.get(name,{}).get('mod'):return NOT_THIS
        # On the public server each power is checked, and only the owner acts on the team.
        a=self.w.admin
        if a.mode=='online' and (not a.may(me,'suspender' if what=='suspender' else 'moderar') or a.staff(name) and not a.owner(me)):return NOT_THIS
        u=self.w.data['accounts'][name]
        self.setup(u)
        if what=='calar':
            u['mute']=0 if u['mute']>time.time() else time.time()+DAY
            return name+(' não pode enviar mensagens por 1 dia.' if u['mute'] else ' pode enviar mensagens.')
        if what=='expulsar':
            self.leaving.append((name,'A moderação tirou você da cidade.'))
            return name+' saiu da cidade.'
        u['ban']=not u['ban']
        if u['ban']:self.leaving.append((name,SUSPENDED))
        return name+(' foi suspenso.' if u['ban'] else ' pode voltar.')
