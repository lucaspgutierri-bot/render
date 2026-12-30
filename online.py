"""Public server: one port, limits per visitor and a save kept outside this computer.

Used only when ECO_ONLINE=1 (Render). There are two cities, with the same map and rules but
their own residents: Porto Aurora and, at the address /monte, Monte Sereno. They live in
memory. Every few minutes each is sent, compressed, to its own function on Vercel
(deploy/pagina/api/cidade.js and cidade2.js), because the free disk of Render is erased at
each restart.

ECO_ORIGINS  pages allowed to connect, separated by commas
ECO_STORE    address of the save function; empty keeps the city only in memory
ECO_KEY      password shared with that function; it also hides the e-mails, so do not change it
PORT         given by Render
"""
import asyncio,gzip,importlib.util,json,logging,os,signal,sys,time,traceback,urllib.error,urllib.request
from collections import deque
import account

PLAYERS=int(os.environ.get('ECO_PLAYERS','40'))
ACCOUNTS=3000           # accounts in the city
NEW_PER_HOUR=5          # new accounts from one address
MESSAGES=70             # per second; the game sends about 20
BURST=700               # after a pause of the computer, what was waiting arrives together
IDLE=20*60              # seconds without playing before the seat is freed
SLOW_AFTER=500          # saves of a city in the month before they become rarer
SECOND='/monte'         # where the second city answers; game/main.gd has the same

class Refused(ValueError):pass

class Doors:
    """Who may come in. Addresses stay in memory only and are never written."""
    def __init__(self):
        self.recent={}
        self.desk=account.Desk()
    def address(self,ws):
        h=ws.request.headers if ws.request else {}
        found=h.get('CF-Connecting-IP') or (h.get('X-Forwarded-For') or '').split(',')[0]
        return (found.strip() or 'local')[:60]
    def check(self,world,ws,name,known):
        if name in world.online:return
        if len(world.online)>=PLAYERS:raise Refused('A cidade está cheia agora. Tente daqui a pouco.')
        if known:return
        if len(world.data['accounts'])>=ACCOUNTS:raise Refused('A cidade não aceita novos moradores no momento.')
        now=time.monotonic()
        if len(self.recent)>5000:self.recent.clear()
        seen=self.recent.setdefault(self.address(ws),deque())
        while seen and now-seen[0]>3600:seen.popleft()
        if len(seen)>=NEW_PER_HOUR:raise Refused('Muitas contas novas por aqui. Tente daqui a uma hora.')
        seen.append(now)

class Flood:
    def __init__(self):self.left,self.at=float(BURST),time.monotonic()
    def ok(self):
        now=time.monotonic()
        self.left=min(BURST,self.left+(now-self.at)*MESSAGES)
        self.at=now
        self.left-=1
        return self.left>=0

class Vault:
    """Reads and writes the whole city through the save function."""
    def __init__(self,url,key):
        self.url,self.key=url,key
        self.at=time.monotonic()
        self.empty=None
        self.lock=asyncio.Lock()
        self.saved=-1

    def call(self,method,body=None):
        r=urllib.request.Request(self.url,data=body,method=method,headers={
            'Authorization':'Bearer '+self.key,'Content-Type':'application/octet-stream','User-Agent':'porto-aurora'})
        with urllib.request.urlopen(r,timeout=25) as reply:return reply.status,reply.read()

    async def load(self):
        """The saved city, or None when there has never been one. Any other failure raises,
        so that a connection problem can never replace the city with an empty one."""
        if not self.url:return None
        status,body=await asyncio.to_thread(self.call,'GET')
        if status==204:return None
        if status!=200:raise OSError('save function answered %s'%status)
        return json.loads(gzip.decompress(body))

    async def store(self,world):
        async with self.lock:
            now=time.gmtime()
            month='%d-%02d'%now[:2]
            net=world.data.setdefault('net',dict(month=month,n=0))
            if net['month']!=month:net.update(month=month,n=0)
            net['n']+=1
            seconds=world.data['seconds']
            body=gzip.compress(json.dumps(world.data,ensure_ascii=False,separators=(',',':')).encode(),6)
            self.at=time.monotonic()
            if self.url:await asyncio.to_thread(self.call,'PUT',body)
            self.saved=seconds

    def due(self,world):
        now=time.monotonic()
        if world.data['seconds']==self.saved:
            self.empty=None
            return False
        busy=world.data.get('net',{}).get('n',0)>=SLOW_AFTER
        if world.online:
            self.empty=None
            return now-self.at>(2700 if busy else 300)
        # Everybody left: Render stops after 15 quiet minutes.
        if self.empty is None:self.empty=now
        return now-self.empty>(600 if busy else 45)

async def keep(server):
    """Saves now and then and frees the seat of whoever left the game open."""
    while True:
        await asyncio.sleep(5)
        world=server.world
        if not world:continue
        now=time.monotonic()
        for name,p in list(world.online.items()):
            if now-p.get('active',now)>IDLE and name in server.peers:
                await server.dismiss(name,'Você ficou parado por 20 minutos. Entre de novo quando quiser.')
        if server.vault.due(world):
            try:await server.vault.store(world)
            except Exception as e:print('save failed:',type(e).__name__,getattr(e,'code',''),flush=True)

async def close(server):
    """Render stops the process with a warning. The city is saved before leaving."""
    server.closing=True
    for name in list(server.peers):
        try:await server.peers[name].close(1012,'restart')
        except Exception:pass
    await asyncio.sleep(.3)
    if server.world and server.world.data['seconds']!=server.vault.saved:
        for wait in (0,2,5):
            await asyncio.sleep(wait)
            try:
                await server.vault.store(server.world)
                print('city saved',flush=True)
                return
            except Exception as e:print('save failed:',type(e).__name__,getattr(e,'code',''),flush=True)

def health(connection,request):
    """Plain answer for the platform and for the page, which wakes the server up early."""
    if (request.headers.get('Upgrade') or '').lower()=='websocket':return None
    reply=connection.respond(200,'Porto Aurora\n')
    # The page only offers the online city when it can read this answer.
    reply.headers['Access-Control-Allow-Origin']='*'
    return reply

def twin(server):
    """A second copy of the server module: its own city, players and messages."""
    spec=importlib.util.spec_from_file_location('server_monte',server.__file__)
    other=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=other
    spec.loader.exec_module(other)
    other.TITLE='Monte Sereno'
    other.neighbour,server.neighbour=server,other
    return other

async def main(server):
    from websockets.asyncio.server import serve
    key=os.environ.get('ECO_KEY','')
    store=os.environ.get('ECO_STORE','')
    if store and len(key)<24:raise SystemExit('ECO_KEY is missing')
    server.vault=Vault(store,key)
    server.doors=Doors()
    server.world=None
    server.RATE=2
    origins=[o.strip() for o in os.environ.get('ECO_ORIGINS','').split(',') if o.strip()]
    if not origins:raise SystemExit('ECO_ORIGINS is missing')
    stop=asyncio.Event()
    for s in (signal.SIGTERM,signal.SIGINT):
        try:asyncio.get_running_loop().add_signal_handler(s,stop.set)
        except NotImplementedError:pass     # Windows, only in tests
    server.stop=stop
    other=twin(server)
    # The second save has an address of its own, so it can never be written over the first.
    other.vault=Vault(store+'2' if store else '',key)
    other.doors,other.world,other.RATE,other.stop=server.doors,None,2,stop
    cities=(server,other)
    async def route(ws):
        path=ws.request.path if ws.request else ''
        await (other if path.startswith(SECOND) else server).handle(ws)
    # Broken connections are routine on the internet and their details are not kept.
    logging.getLogger('websockets').setLevel(logging.CRITICAL)
    async with serve(route,'0.0.0.0' if os.environ.get('RENDER') else '127.0.0.1',int(os.environ.get('PORT','10000')),
            origins=origins,max_size=4096,       # the token of Google has about 1200 characters
            max_queue=16,process_request=health):
        print('Porto Aurora online',flush=True)
        jobs=[asyncio.create_task(job) for city in cities for job in (city.loop(),keep(city))]
        waiting=asyncio.create_task(stop.wait())
        await asyncio.wait(jobs+[waiting],return_when=asyncio.FIRST_COMPLETED)
        await asyncio.gather(*(close(city) for city in cities))
        for j in jobs:j.cancel()

opening=None
async def ready(server):
    """Loads the city with the first visitor, after an older process had time to save it."""
    global opening
    if server.world:return
    if opening is None:opening=asyncio.Lock()
    async with opening:
        if server.world:return
        try:data=await server.vault.load()
        except Exception as e:
            print('load failed:',type(e).__name__,getattr(e,'code',''),flush=True)
            raise Refused('A cidade ainda está acordando. Tente de novo em um minuto.')
        server.world=server.World(None,data)
        server.world.admin.mode='online'
        server.world.strict=False
        server.vault.saved=server.world.data['seconds']

def report():traceback.print_exc()
