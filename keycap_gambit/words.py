"""Word lists and text generators.

Normal lists avoid diacritics on purpose: accents are a boss blind of their own
("La Academia"). Every list is plain data, so adding a language is just adding
another entry to ``WORDS``.
"""

from __future__ import annotations

import random
import unicodedata

WORDS: dict[str, str] = {
    "es": """
casa perro gato mesa silla agua fuego tierra aire luz noche sol luna mar
monte campo ciudad pueblo calle puerta ventana libro papel tecla juego carta
mano dedo pie cabeza ojo boca nariz pelo verde rojo azul negro blanco gris
amarillo grande chico largo corto alto bajo nuevo viejo bueno malo feliz
triste lento fuerte suave tiempo mundo vida amigo madre padre hermano hijo
nombre trabajo escuela comida cena pan leche queso fruta manzana naranja
tomate cebolla carne pollo pescado arroz sopa vaso plato cuchara tenedor
cuchillo coche tren barco camino viaje mapa norte sur este oeste invierno
verano primavera nube lluvia nieve viento flor hoja rama piedra arena playa
isla bosque selva lago puente torre castillo reina rey caballo perla oro
plata hierro madera vidrio baile fiesta regalo sorpresa juguete pelota equipo
partido gol punto suerte dinero precio tienda mercado banco cuenta letra
palabra frase idioma historia cuento poema verso tinta color forma lado
mitad todo nada algo siempre nunca hoy ayer luego antes cerca lejos dentro
fuera arriba abajo hablar comer beber dormir correr saltar nadar cantar
escribir leer mirar pensar querer poder saber tener hacer decir venir salir
entrar subir bajar abrir cerrar ganar perder jugar buscar encontrar llamar
llevar traer dejar seguir volver pasar mover cambiar empezar terminar ruido
voz sonido nota piano guitarra tambor disco radio clave suelo techo pared
cama sombra espejo reloj llave caja bolsa camisa zapato gorro abrigo
""",
    "en": """
the of and to in is you that it he was for on are as with his they at be
this have from or one had by word but not what all were we when your can
said there use each which she do how their if will up other about out many
then them these so some her would make like him into time has look two more
write go see number no way could people my than first water been call who
oil its now find long down day did get come made may part over new sound take
only little work know place year live me back give most very after thing our
just name good sentence man think say great where help through much before
line right too mean old any same tell boy follow came want show also around
form three small set put end does another well large must big even such
because turn here why ask went men read need land different home us move try
kind hand picture again change off play spell air away animal house point
page letter mother answer found study still learn should world high every
near add food between own below country plant last school father keep tree
never start city earth eye light thought head under story saw left few while
along might close something seem next hard open example begin life always
those both paper together got group often run important until children side
feet car mile night walk white sea began grow took river four carry state
once book hear stop without second later miss idea enough eat face watch far
really almost let above girl sometimes mountain cut young talk soon list song
being leave family music color stand sun question fish area mark dog horse
""",
    "pt": """
casa gato cachorro mesa cadeira fogo terra ar luz noite dia sol lua mar
monte campo cidade rua porta janela livro papel tecla jogo carta dedo
cabelo olho boca nariz verde azul preto branco cinza amarelo grande pequeno
longo curto alto baixo novo velho bom mau feliz triste lento forte suave
tempo mundo vida amigo pai filho nome trabalho escola comida jantar leite
queijo fruta laranja tomate cebola carne frango peixe arroz sopa copo prato
colher garfo faca carro trem barco caminho viagem mapa norte sul leste oeste
inverno nuvem chuva neve vento flor folha pedra areia praia ilha
floresta lago ponte torre castelo rainha rei cavalo ouro prata ferro madeira
vidro festa presente surpresa bola time ponto sorte dinheiro loja banco conta
letra palavra frase idioma conto poema verso tinta cor forma lado metade tudo
nada algo sempre nunca hoje ontem depois antes perto longe dentro fora acima
falar comer beber dormir correr pular nadar cantar escrever ler olhar pensar
querer poder saber ter fazer dizer vir sair entrar subir abrir fechar ganhar
perder jogar buscar chamar levar trazer deixar seguir voltar passar mover
mudar terminar voz som nota piano guitarra tambor disco chave
teto parede cama sombra espelho caixa bolsa camisa sapato
""",
    "fr": """
maison chat chien table chaise eau feu terre air nuit jour soleil lune mer
mont champ ville rue porte livre papier touche jeu carte main doigt pied
bouche nez vert rouge bleu noir blanc gris jaune grand petit long court haut
bas nouveau vieux bon mauvais triste lent fort doux temps monde vie ami
mot travail repas pain lait fromage fruit pomme orange tomate oignon viande
poulet poisson riz soupe verre assiette couteau voiture train
bateau chemin voyage carte nord sud est ouest hiver nuage pluie neige vent
fleur feuille pierre sable plage lac pont tour roi reine cheval argent fer
bois fils nom ballon point chance prix banque compte lettre phrase langue
histoire conte vers encre couleur forme tout rien toujours jamais
avant loin dans dehors parler manger boire dormir courir sauter nager
chanter lire regarder penser vouloir pouvoir savoir avoir faire dire venir
sortir entrer monter ouvrir fermer gagner perdre jouer chercher trouver
appeler porter laisser suivre passer changer finir bruit voix son note piano
guitare tambour disque radio clef sol mur lit ombre miroir horloge sac
chemise chapeau manteau rouge danse cadeau jouet monde ciel arbre jardin
""",
    "de": """
haus katze hund tisch stuhl wasser feuer erde luft licht nacht tag sonne
mond meer berg feld stadt dorf strasse fenster buch papier taste spiel karte
hand finger kopf auge mund nase haar rot blau schwarz weiss gelb gross klein
lang kurz hoch neu alt gut schlecht froh traurig langsam schnell stark sanft
zeit welt leben freund mutter vater bruder kind name arbeit schule essen
brot milch obst apfel tomate zwiebel fleisch huhn fisch reis suppe glas
teller gabel messer auto zug schiff weg reise karte norden westen winter
sommer wolke regen schnee wind blume blatt stein sand strand insel wald see
turm burg turm pferd gold silber eisen holz tanz fest geschenk ball punkt
geld preis laden bank konto brief wort satz sprache geschichte farbe form
seite alles nichts immer nie heute gestern bald nah fern drinnen oben unten
sprechen trinken schlafen laufen springen singen schreiben lesen sehen denken
wollen wissen haben machen sagen kommen gehen nehmen geben finden rufen
bringen lassen folgen spielen suchen bauen halten stellen zeigen stimme
klang ton klavier gitarre trommel radio boden decke wand bett schatten
spiegel uhr kiste tasche hemd schuh hut mantel himmel baum garten
""",
    "it": """
casa gatto cane tavolo sedia acqua fuoco terra aria luce notte giorno sole
luna mare monte campo strada porta finestra libro carta tasto gioco mano
dito piede testa occhio bocca naso verde rosso blu nero bianco grigio giallo
grande piccolo lungo corto alto basso nuovo vecchio buono cattivo felice
triste lento forte dolce tempo mondo vita amico madre padre fratello figlio
nome lavoro scuola cibo cena pane latte formaggio frutta mela arancia
pomodoro cipolla carne pollo pesce riso zuppa bicchiere piatto cucchiaio
forchetta coltello treno barca strada viaggio mappa nord sud est ovest
inverno estate nuvola pioggia neve vento fiore foglia pietra sabbia spiaggia
isola bosco lago ponte torre castello regina cavallo oro argento ferro legno
festa regalo sorpresa palla squadra punto fortuna soldi prezzo negozio banca
conto lettera parola frase lingua storia poesia verso colore forma lato tutto
niente sempre mai oggi ieri dopo prima vicino lontano dentro fuori sopra
sotto parlare mangiare bere dormire correre saltare nuotare cantare scrivere
leggere guardare pensare volere potere sapere avere fare dire venire uscire
entrare aprire chiudere vincere perdere giocare cercare trovare chiamare
portare lasciare seguire tornare passare cambiare finire rumore voce suono
""",
    "gl": """
casa can gato mesa cadeira auga lume terra aire luz noite sol mar monte
campo cidade vila porta fiestra libro papel tecla xogo carta man dedo
cabeza ollo boca nariz pelo verde vermello azul negro branco gris amarelo
grande pequeno longo curto alto baixo novo vello bo malo feliz triste lento
forte suave tempo mundo vida amigo nai pai fillo nome traballo escola comida
cea pan leite queixo froita laranxa tomate cebola carne polo peixe arroz
sopa vaso prato culler garfo coitelo coche tren barco viaxe mapa norte sur
leste oeste inverno primavera nube chuvia neve vento flor folla rama pedra
area praia illa bosque lago ponte torre castelo rei cabalo ouro prata ferro
madeira vidro baile festa agasallo sorpresa xoguete pelota equipo partido
punto sorte prezo tenda mercado banco conta letra palabra frase idioma
historia conto poema verso tinta cor forma lado metade todo nada algo
sempre nunca hoxe onte logo antes preto lonxe dentro fora arriba abaixo
falar comer beber durmir correr saltar nadar cantar escribir ler mirar
pensar querer poder saber ter facer dicir vir entrar subir baixar abrir
pechar perder xogar buscar atopar chamar levar traer deixar seguir volver
pasar mover cambiar empezar rematar voz son nota piano guitarra tambor disco
radio chave chan teito parede cama sombra espello reloxo caixa bolsa camisa
zapato gorro abrigo neno nena xente lingua camisola bolboreta lareira
orballo onda
""",
}

ACCENTED: dict[str, str] = {
    "es": """
canción árbol también música número línea círculo corazón jardín ratón
lápiz fácil difícil rápido último próximo público teléfono película página
máquina pájaro miércoles sábado médico océano plátano camión avión limón
balcón razón acción nación región montaña niño año mañana español señor
diseño sueño pequeño compañero cumpleaños pingüino cigüeña vergüenza está
así allí aquí después además todavía economía energía alegría policía día
río tío frío país maíz baúl oído café sofá menú bebé mamá papá jamás
""",
    "pt": """
não então coração mãe pão irmão avó avô você também está até café país
música número página família água língua sábado médico último próximo fácil
difícil lâmpada pássaro maçã manhã ação canção informação educação estação
lição avião limão órgão véu céu chapéu herói pé só três português
""",
    "fr": """
été école élève fenêtre forêt tête être même très près après déjà où là
à garçon français leçon façon noël naïf château hôpital hôtel île fête bête
crème père mère frère pâte bébé café télé caméra numéro problème système
""",
    "gl": """
lúa rúa pé irmán mazá camiño raíña diñeiro gañar saír ruído páxaro verán
canción árbore música número liña corazón xardín fácil difícil rápido
último próximo teléfono película páxina máquina mércores sábado médico
océano camión avión limón balcón razón acción nación rexión montaña mañá
soño deseño compañeiro tamén está aquí alí aínda economía enerxía alegría
policía día río tío frío país baúl café sofá menú bebé morriña
""",
    "de": """
über für schön grün müde früh tür bär mädchen äpfel käse öl größe straße
fuß süß weiß hören können müssen wörter zählen gemüse glück küche brücke
schlüssel vögel bäume häuser fühlen träume märchen löwe flöte
""",
    "it": """
città perché più così però già là lì caffè virtù università papà tè giù sì può
felicità novità età libertà verità qualità bontà poiché affinché ventitré lunedì
martedì venerdì metà falò tribù gioventù pietà realtà
""",
}

LEFT_HAND = set("qwertasdfgzxcvb")
_LEFT_CANDIDATES = """
after were great water fast best test street west trade case card dress start
data effect area career gate rate state wave tree free bread craft draft east
seat ever cave saber verde taza casa cada tras vez red sed ves vas cerca fresa
grasa gas carta secreta cerveza decades regard beware exaggerate afterwards
cast desert reward secret stage target extra better letter sweater feast
crest grade braces debate safe saga raft graze crate trace serve verb text
starve caged faded waste addressed bags cafe facade face fear dear gear tax
weaver vast treat sweet tweet zebra reserve severe barber garage avast
""".split()

CODE_TOKENS = """
def return if(x) x+=1; [] {} => != && || i++ fn() let const null self.x
arr[0] <div> #include import async await x==y 0xFF print() len(s) for while
true false :: -> %d $var @app a_b ~/dir *ptr x^2 git push sudo rm -rf main()
""".split()

NONSENSE = "asdf jkl qwerty miau zzz hjkl ghgh prrr asdfgh xkcd".split()

LANGS_TYPING = ["es", "en", "pt", "fr", "de", "it", "gl"]


def _split(block: str) -> list[str]:
    seen: list[str] = []
    for w in block.split():
        if w not in seen:
            seen.append(w)
    return seen


_CACHE: dict[str, list[str]] = {}


def word_list(lang: str) -> list[str]:
    key = "w:" + lang
    if key not in _CACHE:
        _CACHE[key] = _split(WORDS.get(lang, WORDS["en"]))
    return _CACHE[key]


def accented_list(lang: str) -> list[str]:
    key = "a:" + lang
    if key not in _CACHE:
        _CACHE[key] = _split(ACCENTED.get(lang, ACCENTED["es"]))
    return _CACHE[key]


def left_hand_words() -> list[str]:
    if "left" not in _CACHE:
        _CACHE["left"] = [w for w in dict.fromkeys(_LEFT_CANDIDATES)
                          if set(w) <= LEFT_HAND]
    return _CACHE["left"]


def strip_accents(ch: str) -> str:
    """'á' -> 'a', 'ü' -> 'u' but keep 'ñ' as its own key."""
    if ch in ("ñ", "Ñ"):
        return "ñ"
    decomposed = unicodedata.normalize("NFD", ch)
    base = "".join(c for c in decomposed if not unicodedata.combining(c))
    return base.lower() if base else ch.lower()


def _pick(pool: list[str], n: int, rng: random.Random, max_len: int | None = None) -> list[str]:
    if max_len is not None:
        filtered = [w for w in pool if len(w) <= max_len]
        if len(filtered) >= 25:
            pool = filtered
    out: list[str] = []
    for _ in range(n):
        w = rng.choice(pool)
        tries = 0
        while out and w == out[-1] and tries < 5:
            w = rng.choice(pool)
            tries += 1
        out.append(w)
    return out


def difficulty_max_len(ante: int) -> int:
    return min(14, 4 + ante)


def other_language(lang: str) -> str:
    return "en" if lang != "en" else "es"


def generate(kind: str, lang: str, n: int, ante: int, rng: random.Random) -> list[str]:
    """Generate ``n`` words of a given kind.

    kind: normal | tourist | polyglot | academy | lefty | coder | accountant | grammar
    """
    max_len = difficulty_max_len(ante)
    if kind == "tourist":
        return _pick(word_list(other_language(lang)), n, rng, max_len)
    if kind == "polyglot":
        langs = [lg for lg in LANGS_TYPING]
        return [_pick(word_list(rng.choice(langs)), 1, rng, max_len)[0] for _ in range(n)]
    if kind == "academy":
        acc_lang = lang if lang in ACCENTED else "es"
        base = word_list(acc_lang)
        out = []
        for _ in range(n):
            if rng.random() < 0.6:
                out.append(rng.choice(accented_list(acc_lang)))
            else:
                out.append(rng.choice(base))
        return out
    if kind == "lefty":
        return _pick(left_hand_words(), n, rng)
    if kind == "coder":
        return _pick(CODE_TOKENS, n, rng)
    if kind == "accountant":
        words = _pick(word_list(lang), n, rng, max_len)
        for i in range(n):
            if rng.random() < 0.35:
                words[i] = str(rng.choice([rng.randint(0, 99), rng.randint(100, 9999),
                                           rng.randint(1900, 2099)]))
        return words
    if kind == "grammar":
        words = _pick(word_list(lang), n, rng, max_len)
        start = True
        for i, w in enumerate(words):
            if start:
                w = w[:1].upper() + w[1:]
                start = False
            r = rng.random()
            if i == n - 1:
                w += rng.choice([".", "!", "?"])
            elif r < 0.12:
                w += "."
                start = True
            elif r < 0.25:
                w += ","
            elif r < 0.28:
                w += rng.choice(["?", "!"])
                start = True
            words[i] = w
        return words
    return _pick(word_list(lang), n, rng, max_len)
