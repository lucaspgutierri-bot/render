"""Accounts of the public city: nickname, e-mail and password, or Google.

Only the public server asks for an account; the city in the browser, the rooms and this computer
keep the device key alone. The device key ('key' in the hello) is the session: whoever proved to
own the account once enters with it from then on.

What is kept: the password through scrypt, and the e-mail and the Google number through HMAC with
ECO_KEY. The addresses themselves are never written, shown or sent.

hello['auth'], by 'how':
  criar   nick, mail, pass
  entrar  who (nickname or e-mail), pass
  google  token; and for the first time nick (new account) or who and pass (joins an existing one)
  codigo  who, code, pass (forgotten password: the recovery code and a new password)

ECO_GOOGLE        public number of the page at Google (client ID); empty turns the button off
ECO_ADMIN_SENHA   password of the names in ECO_MODERADOR. Nobody creates those accounts without it.
"""
import asyncio,base64,hashlib,hmac,json,os,re,secrets,time,urllib.request
from collections import deque
import guard
from guard import plain,seal,tidy

MAIL=re.compile(r'[^\s@<>"]{1,64}@[^\s@<>"]{1,180}\.[^\s@<>".]{2,24}')
SHORT,LONG=8,72
WINDOW=600
PER_HERE,PER_PLACE,PER_ACCOUNT=6,40,60      # wrong tries in 10 minutes: this account from here, from here, this account
WEAK={'12345678','123456789','1234567890','password','senha123','senha1234','12341234','11111111','00000000','qwertyui','qwerty123','abc12345','87654321','ecocoinlife','portoaurora','minhasenha'}
CERTS='https://www.googleapis.com/oauth2/v3/certs'
ISSUERS=('accounts.google.com','https://accounts.google.com')
AGAIN='Entre com a sua conta.'
WRONG='Usuário ou senha errados.'

def fine(password,nick=''):
    if not isinstance(password,str) or not SHORT<=len(password)<=LONG:raise ValueError(f'A senha precisa ter de {SHORT} a {LONG} caracteres.')
    if password.lower() in WEAK or password.lower()==nick.lower() or len(set(password))<4:raise ValueError('Essa senha é fácil de adivinhar. Escolha outra.')

def mix(password,salt):return hashlib.scrypt(password.encode(),salt=salt,n=2**14,r=8,p=1,maxmem=2**26).hex()
def lock(password):
    salt=secrets.token_bytes(16)
    return salt.hex()+':'+mix(password,salt)
NOBODY='00'*16+':'+'0'*128
def opens(password,kept):
    salt,want=(kept or NOBODY).split(':')
    return hmac.compare_digest(mix(password,bytes.fromhex(salt)),want) and bool(kept)

def hidden(kind,text):return hmac.new((os.environ.get('ECO_KEY') or 'porto-aurora').encode(),(kind+':'+text).encode(),'sha256').hexdigest()
def mail(text):
    text=str(text).strip().lower()
    if len(text)>200 or not MAIL.fullmatch(text):raise ValueError('Confira o e-mail.')
    return hidden('mail',text)

busy=None
async def slowly(work,*args):
    """scrypt takes about 50 ms and 16 MB: outside the city's clock, two at a time."""
    global busy
    if busy is None:busy=asyncio.Semaphore(2)
    async with busy:return await asyncio.to_thread(work,*args)

class Tries:
    """Slows down whoever guesses passwords. Kept in memory only."""
    def __init__(self):self.seen={}
    def check(self,where,who):
        now=time.monotonic()
        if len(self.seen)>5000:self.seen={k:q for k,q in self.seen.items() if q and now-q[-1]<WINDOW}
        for key,limit in (((where,who),PER_HERE),((where,),PER_PLACE),(('*',who),PER_ACCOUNT)):
            q=self.seen.get(key,())
            while q and now-q[0]>WINDOW:q.popleft()
            if len(q)>=limit:raise ValueError('Muitas tentativas. Espere 10 minutos.')
    def note(self,where,who):
        for key in ((where,who),(where,),('*',who)):self.seen.setdefault(key,deque()).append(time.monotonic())
    def forget(self,where,who):self.seen.pop((where,who),None)

def raw(text):return base64.urlsafe_b64decode(text+'='*(-len(text)%4))
def number(text):return int.from_bytes(raw(text),'big')

class Google:
    """Checks the token that the Google button gives to the page (RS256)."""
    def __init__(self,client='',certs=CERTS):self.client,self.certs,self.keys,self.at=client,certs,{},-1e9
    def fetch(self):
        with urllib.request.urlopen(urllib.request.Request(self.certs,headers={'User-Agent':'porto-aurora'}),timeout=8) as r:
            return {k['kid']:(number(k['n']),number(k['e'])) for k in json.loads(r.read(65536))['keys'] if k.get('kty')=='RSA'}
    async def check(self,token):
        """(number of the person, e-mail or '')."""
        bad=ValueError('O Google não confirmou a entrada. Tente de novo.')
        if not self.client:raise ValueError('A entrada com o Google ainda não está ligada.')
        try:
            if not isinstance(token,str) or len(token)>3000:raise bad
            head,body,sign=token.split('.')
            top,said,mark=json.loads(raw(head)),json.loads(raw(body)),raw(sign)
            if top.get('alg')!='RS256':raise bad
            age=time.monotonic()-self.at
            if age>3600*6 or top.get('kid') not in self.keys and age>60:
                self.at=time.monotonic()
                self.keys=await asyncio.to_thread(self.fetch)
            n,e=self.keys[top['kid']]
            size=(n.bit_length()+7)//8
            if len(mark)!=size:raise bad
            digest=bytes.fromhex('3031300d060960864801650304020105000420')+hashlib.sha256((head+'.'+body).encode()).digest()
            want=b'\0\1'+b'\xff'*(size-len(digest)-3)+b'\0'+digest
            if not hmac.compare_digest(pow(int.from_bytes(mark,'big'),e,n).to_bytes(size,'big'),want):raise bad
            now=time.time()
            if said.get('aud')!=self.client or said.get('iss') not in ISSUERS or not now-60<float(said['exp'])<now+90000 or float(said.get('iat',0))>now+300:raise bad
            return str(said['sub']),str(said.get('email','')) if said.get('email_verified') is True else ''
        except ValueError as x:raise bad if x is not bad else x from None
        except (KeyError,TypeError,AttributeError,OSError):raise bad from None

class Desk:
    """Decides which account a visitor may open."""
    def __init__(self):
        self.tries=Tries()
        self.google=Google(os.environ.get('ECO_GOOGLE','').strip(),os.environ.get('ECO_GOOGLE_CERTS') or CERTS)
        self.master=os.environ.get('ECO_ADMIN_SENHA','')

    def find(self,world,who):
        users=world.data['accounts']
        who=' '.join(str(who).split())[:200]
        if '@' in who:
            mark=hidden('mail',who.lower())
            return next((n for n,u in users.items() if u.get('mail')==mark),'')
        return who if who in users else next((n for n in users if n.lower()==who.lower()),'')

    async def password(self,world,name,password,where,who=''):
        """The same answer and the same time whether the account exists or not."""
        password=password if isinstance(password,str) and len(password)<=LONG else ''
        who=(name or str(who)).lower()[:60]
        self.tries.check(where,who)
        self.tries.note(where,who)
        if name in guard.NAMES:good=len(self.master)>=SHORT and hmac.compare_digest(password.encode(),self.master.encode())
        else:good=await slowly(opens,password,world.data['accounts'].get(name,{}).get('pass',''))
        if good:self.tries.forget(where,who)
        return good

    def free(self,world,nick,password,owner_ok):
        """A new nickname may not be taken nor look like somebody else's."""
        if len(nick)<2:raise ValueError('Escolha um apelido de 2 a 22 caracteres.')
        same=plain(nick).replace(' ','')
        if any(plain(n).replace(' ','')==same for n in guard.NAMES) and not owner_ok:raise ValueError('Este apelido é reservado.')
        if any(plain(n).replace(' ','')==same for n in world.data['accounts']):raise ValueError('Este apelido já existe. Escolha outro ou entre na sua conta.')

    async def enter(self,world,hello,where,clean,owns):
        """(nickname, what to write in the account after the login). Raises with a message for the player."""
        auth=hello.get('auth')
        users=world.data['accounts']
        key=hello['key']
        if not isinstance(key,str) or len(key)!=48:raise ValueError('Conexão recusada.')
        if auth is None:
            nick=clean(hello['name'])
            if nick not in users or not owns(users[nick],key):raise ValueError(AGAIN)
            return nick,lambda u:None
        how=auth.get('how')
        nick=clean(auth.get('nick',''))
        def known(name,**more):
            def write(u):
                if not owns(u,key):world.guard.add(u,key)
                u.update(more)
            return name,write
        def new(**more):
            self.free(world,nick,auth.get('pass'),boss)
            if more.get('mail') and any(u.get('mail')==more['mail'] for u in users.values()):raise ValueError('Este e-mail já tem uma conta. Use “Entrar”.')
            return nick,lambda u:u.update(more)
        boss=nick in guard.NAMES and how in ('criar','google') and bool(auth.get('pass')) and await self.password(world,nick,auth['pass'],where)
        if how=='criar':
            mark=mail(auth.get('mail',''))
            if not boss:fine(auth.get('pass'),nick)
            self.free(world,nick,auth.get('pass'),boss)
            kept='' if boss else await slowly(lock,auth['pass'])
            return new(**{'mail':mark,'pass':kept})
        if how=='entrar':
            name=self.find(world,auth.get('who',''))
            if not await self.password(world,name,auth.get('pass'),where,auth.get('who','')):raise ValueError(WRONG)
            return known(name)
        if how=='codigo':
            name=self.find(world,auth.get('who',''))
            who=(name or str(auth.get('who',''))).lower()[:60]
            self.tries.check(where,who)
            self.tries.note(where,who)
            fine(auth.get('pass'),name)
            user=users.get(name,{})
            if not user.get('code') or name in guard.NAMES or not hmac.compare_digest(user['code'],seal(tidy(auth.get('code','')))):raise ValueError('Usuário ou código errado.')
            user['code']=''         # works once, also when two arrive together
            kept=await slowly(lock,auth['pass'])
            # Whoever had the old password or an old device stays out.
            def write(u):u.update({'pass':kept,'key':'h:'+hashlib.sha256(key.encode()).hexdigest(),'keys':[]})
            write(user)
            return name,lambda u:None
        if how=='google':
            number_,address=await self.google.check(auth.get('token'))
            mark=hidden('google',number_)
            name=next((n for n,u in users.items() if u.get('google')==mark),'')
            if name:return known(name)
            if auth.get('who'):
                name=self.find(world,auth['who'])
                if not await self.password(world,name,auth.get('pass'),where,auth['who']):raise ValueError(WRONG)
                return known(name,google=mark)
            if not nick:raise ValueError('NOVO')
            kept=''
            if auth.get('pass') and not boss:
                fine(auth['pass'],nick)
                kept=await slowly(lock,auth['pass'])
            box=mail(address) if address else ''
            # An address that somebody typed without proof does not block nor join the Google account.
            if any(u.get('mail')==box for u in users.values()):box=''
            return new(**{'google':mark,'mail':box,'pass':kept})
        raise ValueError(AGAIN)
