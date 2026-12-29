"""Character looks: catalogue, wardrobe and purchases.

A look is a list of indexes, one per slot. Saves store these indexes, so new
items always go at the end of their list. tools/plan.py copies the catalogue
to game/plan.gd; run Exportar.cmd after changing it.
"""
import zlib

SKINS=['f0c8a4','e0ab86','c9926d','bc8058','a56a45','8a5a3c','6b4128','4a2c1b']
HAIRS=[['raspado','Raspado'],['curto','Curto'],['topete','Topete'],['cachos','Cacheado'],
       ['medio','Na altura do queixo'],['longo','Longo'],['coque','Coque'],['rabo','Rabo de cavalo']]
TINTS=[['Preto','0d0b0b'],['Castanho escuro','2c1a10'],['Castanho','4a2f1b'],['Castanho claro','7a5230'],['Loiro','b98d4c'],
       ['Ruivo','8c3a17'],['Grisalho','77736e'],['Azul','1f4f9c'],['Rosa','c0508a'],['Verde','2f8f63']]
EYES=[['Castanho escuro','24120a'],['Castanho','3b1d0c'],['Mel','7a4e1c'],['Verde','4d5a35'],['Azul','3c5870'],['Cinza','68727a']]
BEARDS=[['Sem barba',0],['Por fazer',.35],['Curta',.75],['Cheia',1.15]]
# label, price, colour, pattern, second colour
# patterns: 0 plain, 1 stripes, 2 checks, 3 jacket, 4 two blocks, 5 emblem
# A sixth value is the cut. Tops: 1 long sleeves, 2 none. Bottoms: 1 shorts, 2 skirt, 3 none (underwear).
# Shoes have only three values; a fourth means barefoot. Meshes: human.py, option wear.
TOPS=[['Camiseta verde',0,'1c5a55',0,'ffffff'],['Camiseta terracota',0,'8c3f35',0,'ffffff'],['Camiseta areia',0,'d8d2c4',0,'ffffff'],
      ['Listrada marinheiro',45,'e8e6dc',1,'20355a'],['Listrada pôr do sol',45,'e0803c',1,'7a2636'],['Emblema EcoCoin',60,'173f38',5,'caf76d'],
      ['Emblema Aurora',60,'2d2f58',5,'ffb35c'],['Xadrez lenhador',85,'9c2f2a',2,'1a1a1d'],['Xadrez azul',85,'3d6c95',2,'e3ddcc'],
      ['Bicolor esportiva',70,'d8dadb',4,'c4392f'],['Bicolor oceano',70,'2a8a94',4,'16304a'],['Jaqueta jeans',160,'34506f',3,'d9d4c8',1],
      ['Jaqueta preta',220,'1b1b1e',3,'8f8f94',1],['Jaqueta mostarda',190,'b9822a',3,'2b2b30',1],
      ['Camisa azul-marinho',80,'1a2a48',5,'c9a24a'],
      ['Manga longa verde',65,'2f5d4e',0,'ffffff',1],['Manga listrada',75,'e8e6dc',1,'7a2636',1],['Moletom cinza',95,'6d7278',5,'ffb35c',1],
      ['Manga longa preta',65,'1d1d20',0,'ffffff',1],['Nenhuma',0,'23272c',0,'ffffff',2]]
PANTS=[['Jeans escuro',0,'1d2c42',0,'ffffff'],['Calça cáqui',0,'6b5c43',0,'ffffff'],['Jeans claro',60,'5f7f9e',0,'ffffff'],
       ['Calça preta',70,'17181a',0,'ffffff'],['Moletom com faixa',80,'2a2d33',1,'f2efe6'],['Moletom vinho',80,'5c2030',1,'e9c98f'],
       ['Calça branca',95,'cfcac0',0,'ffffff'],['Bermuda jeans',55,'3d5a7d',0,'ffffff',1],['Bermuda cáqui',55,'8a7a58',0,'ffffff',1],
       ['Bermuda preta',60,'1b1c1f',0,'ffffff',1],['Saia azul',65,'27406b',0,'ffffff',2],['Saia vinho',65,'6b2338',0,'ffffff',2],['Saia xadrez',80,'7c2f2c',2,'20242c',2],
       ['Nenhuma (cueca)',0,'1d2024',0,'ffffff',3]]
SHOES=[['Tênis preto',0,'20201f'],['Bota de couro',0,'56402c'],['Tênis branco',70,'c9c7c0'],['Tênis vermelho',75,'a32b22'],
       ['Tênis azul',75,'2b56a0'],['Tênis limão',90,'9dbf3a'],['Nenhum',0,'000000',1]]
EXTRAS=[['Nada',0,'000000',0],['Óculos',50,'18181a',1],['Óculos escuros',90,'0c0c0d',2],['Boné verde',60,'1f5a45',3],
        ['Boné vermelho',60,'a02c26',3],['Gorro cinza',55,'5b6066',4],['Gorro mostarda',55,'b9822a',4],['Boné azul-marinho',60,'16233c',3]]
BODIES=['Masculino','Feminino']
SLOTS=[BODIES,SKINS,HAIRS,TINTS,EYES,BEARDS,TOPS,PANTS,SHOES,EXTRAS]
CLOSET=6      # slots from here on are bought once and kept in the wardrobe
SHOP=8        # the clothing store, an index of STORES

def default(name):
    n=zlib.crc32(name.encode())
    return [0,2+n%4,n//7%3,n//31%4,n//5%4,n//11%3,n//13%3,n//17%2,n//19%2,0]

def setup(user,name):
    user.setdefault('look',default(name))
    # Every free item belongs to everyone, also when more are added later.
    closet=user.setdefault('closet',[[] for _ in SLOTS[CLOSET:]])
    for have,items in zip(closet,SLOTS[CLOSET:]):
        have+=[i for i,item in enumerate(items) if item[1]==0 and i not in have]
    user.setdefault('styled',False)
    # The body is chosen once. Who already had a character keeps it.
    user.setdefault('fixed',user['styled'])

def bare(user):return TOPS[user["look"][6]][5:]==[2]

def wear(world,name,look):
    """Validates, charges and applies. None only closes the welcome screen."""
    p,u=world.online[name],world.data['accounts'][name]
    if not u['styled']:world.growing.first(name)
    u['styled']=True
    if look is None:return ''
    if p['shift'] or p['busy']>0 or p['car']>=0 or p['down']>0 or p['scene'] or p['task'] or u['jail']>0:return 'Termine o que está fazendo antes de trocar de visual.'
    if not isinstance(look,list) or len(look)!=len(SLOTS):return ''
    for v,items in zip(look,SLOTS):
        if type(v) is not int or not 0<=v<len(items):return ''
    if p['small'] and world.growing.clothes(look):return world.growing.clothes(look)
    if u['fixed'] and look[:CLOSET]!=u['look'][:CLOSET]:return 'Corpo e rosto são escolhidos só ao criar o personagem.'
    new=[(k,v) for k,v in enumerate(look[CLOSET:]) if v not in u['closet'][k]]
    price=sum(SLOTS[CLOSET+k][v][1] for k,v in new)
    if new:
        place=world.life.place(p)
        if place!=('shop',SHOP):return 'Peças novas são vendidas no Ateliê.'
        if u['cash']<price:return f'Faltam {price-u["cash"]} EC para essas peças.'
        u['cash']-=price
        for k,v in new:u['closet'][k].append(v)
        world.life.add(u,{4:8})
    same=look==u['look']
    # A blouse just chosen is worn, also by who had taken the old one off.
    if look[6]!=u['look'][6]:p['shirt']=u['shirt']=True
    u['look']=look
    u['fixed']=True
    world.prison.disguise(name)
    if look[0]==1:p['shirt']=u['shirt']=True
    at=world.life.place(p)
    if not same and at and at[0] in ('shop','home','quarto'):world.scenes.play(name,'roupa')
    else:p.update(gesture='stretch',duration=1.2)
    text=f'Visual novo • -{price} EC.'+world.life.wish(name,'roupa') if new else 'Visual salvo.'
    world.save()
    return text
