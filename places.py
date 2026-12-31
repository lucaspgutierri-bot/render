"""What is different in each of the two public cities (tools/online.py). The map and the rules are the same."""
CITIES=['Porto Aurora','Monte Sereno']
# Names of the shops of Monte Sereno, by number of the shop in plan.STORES. The others keep theirs.
SHOPS={0:'Padaria da Névoa',1:'Mercado da Serra',2:'Café Colonial',3:'Oficina do Vale',6:'Cantina do Alto',7:'Livraria Pinheiro',8:'Ateliê da Lã',
    9:'Hotel Neblina',13:'Pousada Araucária',14:'Galeria Pedra Alta',16:'Casa do Fondue',17:'Flores da Serra',18:'Cais do Lago',20:'Teatro Estação',
    22:'Chocolateria',23:'Academia Cume',26:'Clube de Campo',28:'Café da Estação',30:'Papelaria Pinhão',31:'Hotel Lareira',32:'Pinhão & Cia',
    33:'Trilha Esportes',34:'Lã & Neve',35:'Serraria',36:'Cantina Nona',37:'Armazém Verde',38:'Doces da Vovó',39:'Jardim das Hortênsias',
    40:'Pastel da Feira',41:'Truta Dourada',42:'Café do Trem',43:'Mercado do Alto',44:'Oficina Montanha',45:'Galeria Névoa',46:'Café Geada',
    47:'Academia Pico',48:'Sebo do Trem',49:'Viveiro Hortênsia',50:'Doceria Cristal',51:'Padaria Colonial',52:'Mercado do Lago',53:'Oficina do Lago',
    54:'Galeria do Lago',55:'Café Lareira',56:'Academia do Lago',57:'Livraria do Lago',58:'Jardim do Lago',59:'Casa do Chocolate',60:'Ateliê do Vidro',
    61:'Café Belvedere',62:'Empório Colonial'}
# Share of the usual price, by trade: food is cheaper in the hills, clothes and shows cost more.
PRICES={'cafe':.8,'market':.85,'garden':.75,'lobby':.9,'fashion':1.2,'cinema':1.15,'gym':1.1,'garage':1.1}
# Chances of none, one or two showers in a day.
RAIN=[(35,45,20),(20,45,35)]
