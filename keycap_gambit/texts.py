"""Meaningful texts for the typing school (original paragraphs, free to use).

Only characters that can be typed on a normal keyboard: no typographic quotes
or dashes. Each language has its own texts; unknown languages fall back to English.
"""

from __future__ import annotations

TEXTS: dict[str, list[str]] = {
    "es": [
        "El agua del río baja fría desde la montaña. En primavera, cuando se derrite la nieve, el cauce crece y el ruido del agua se oye desde el pueblo. Los niños bajan a la orilla para lanzar piedras planas y contar cuántas veces rebotan.",
        "Aprender a escribir sin mirar el teclado es como aprender a montar en bicicleta. Al principio parece imposible y cada error molesta, pero un día te das cuenta de que tus dedos encuentran las teclas solos y ya no piensas en ellas.",
        "La biblioteca abría a las nueve, pero Marta llegaba siempre un poco antes. Le gustaba esperar en la escalera con un café, mirar a la gente que pasaba y adivinar qué libro iba a pedir cada uno.",
        "Los pulpos tienen tres corazones y la sangre azul. Pueden cambiar de color en menos de un segundo y escapar por cualquier agujero que sea más grande que su pico. Muchos científicos creen que están entre los animales más listos del mar.",
        "Cuando llueve en la ciudad, las calles cambian de sonido. Los coches suenan como olas, los paraguas chocan en las esquinas y los bares se llenan de gente que no tenía prisa hasta que empezó a llover.",
        "Para hacer una buena tortilla hacen falta paciencia y fuego lento. Las patatas se cortan finas, se fríen sin prisa y se mezclan con el huevo batido. Luego llega el momento más difícil: darle la vuelta sin que se rompa.",
        "Se dice que el orden QWERTY nació para que las palancas de las máquinas de escribir no se atascaran. Sea cierto o no, ese orden sigue con nosotros más de un siglo después, aunque ya no quede ninguna palanca.",
        "En el faro de la isla vivía un hombre que anotaba el tiempo cada mañana. Escribía la dirección del viento, el color del mar y los barcos que veía pasar. Después de treinta años, sus cuadernos ocupaban una pared entera.",
        "Dormir bien es una de las mejores formas de aprender. Mientras duermes, el cerebro ordena lo que has practicado durante el día. Por eso, a veces, una canción que no salía el lunes sale sola el martes.",
        "El mercado se despierta antes que nadie. A las seis ya hay cajas de fruta en el suelo, voces que discuten precios y un olor a pan recién hecho que llega desde el fondo. A las diez, la mitad de las cosas buenas ya se ha vendido.",
        "¿Sabías que la palabra robot viene del checo? Un escritor la usó por primera vez en una obra de teatro en 1920. Venía de una palabra que significa trabajo forzado, y hoy la usamos para hablar de máquinas de todo tipo.",
        "¡Qué difícil es elegir un teclado! Unos suenan graves y suaves, otros agudos y secos, y algunos hacen tanto ruido que despiertan a toda la casa. Al final, el mejor teclado es el que te da ganas de escribir.",
        "Las abejas se cuentan dónde hay flores bailando. El ángulo del baile señala la dirección de la comida y su duración indica lo lejos que está. Una colmena entera puede aprender un camino nuevo en una sola tarde.",
        "Mi abuela guardaba los botones en una lata de galletas. Cuando llovía, la vaciábamos sobre la mesa y los separábamos por colores. Nunca cosimos ninguno, pero aquellas tardes son de lo mejor que recuerdo de mi infancia.",
    ],
    "en": [
        "The old lighthouse keeper wrote down the weather every morning. He noted the wind, the colour of the sea and every ship that passed. After thirty years, his notebooks filled an entire wall of the tower.",
        "Learning to type without looking is a lot like learning to ride a bike. At first it feels impossible and every mistake is annoying, but one day you notice that your fingers find the keys on their own.",
        "Octopuses have three hearts and blue blood. They can change colour in less than a second and squeeze through any gap larger than their beak. Many scientists think they are among the smartest animals in the sea.",
        "When it rains in the city, the streets change their sound. Cars hiss like waves, umbrellas bump into each other at the corners, and cafes fill up with people who were not in a hurry until the rain began.",
        "Some say the QWERTY layout was designed to stop the arms of early typewriters from jamming. Whether or not that is true, the layout has stayed with us for well over a century, long after the last metal arm was gone.",
        "The market wakes up before anyone else. By six there are crates of fruit on the ground, voices arguing about prices and the smell of fresh bread drifting from the back. By ten, half of the best things are already gone.",
        "Sleep is one of the best ways to learn. While you rest, your brain sorts through what you practised during the day. That is why a song that felt impossible on Monday can suddenly click on Tuesday.",
        "Did you know that the word robot comes from Czech? A writer first used it in a play in 1920. It came from a word meaning forced labour, and today we use it for machines of every kind.",
        "Choosing a keyboard is harder than it looks. Some sound deep and soft, others bright and sharp, and a few are so loud they wake up the whole house. In the end, the best keyboard is the one that makes you want to write.",
        "A good cup of tea needs only three things: fresh water, the right temperature and a little patience. Pour it too soon and it tastes weak; leave it too long and it turns bitter. The trick is to wait just enough.",
        "Honeybees tell each other where to find flowers by dancing. The angle of the dance points toward the food, and the length of the dance says how far away it is. A whole hive can learn a new route in a single afternoon.",
        "The library opened at nine, but Martha always arrived a little early. She liked to sit on the steps with a coffee, watch people walk by and guess which book each of them was going to borrow.",
        "My grandmother kept her buttons in an old biscuit tin. When it rained, we poured them onto the table and sorted them by colour. We never sewed a single one, but those afternoons are some of my favourite memories.",
    ],
    "pt": [
        "Aprender a digitar sem olhar para o teclado é como aprender a andar de bicicleta. No começo parece impossível e cada erro incomoda, mas um dia você percebe que os seus dedos encontram as teclas sozinhos.",
        "Os polvos têm três corações e sangue azul. Conseguem mudar de cor em menos de um segundo e passar por qualquer buraco maior do que o seu bico. Muitos cientistas acham que estão entre os animais mais inteligentes do mar.",
        "Quando chove na cidade, as ruas mudam de som. Os carros parecem ondas, os guarda-chuvas se esbarram nas esquinas e os cafés se enchem de gente que não tinha pressa até a chuva começar.",
        "O mercado acorda antes de todo mundo. Às seis já há caixas de fruta no chão, vozes discutindo preços e um cheiro de pão quente que vem lá do fundo. Às dez, metade das coisas boas já foi vendida.",
        "Dormir bem é uma das melhores formas de aprender. Enquanto você descansa, o cérebro organiza o que praticou durante o dia. Por isso, às vezes, uma música que não saía na segunda sai sozinha na terça.",
        "No farol da ilha morava um homem que anotava o tempo todas as manhãs. Escrevia a direção do vento, a cor do mar e os navios que via passar. Depois de trinta anos, os seus cadernos ocupavam uma parede inteira.",
        "Você sabia que a palavra robô vem do tcheco? Um escritor a usou pela primeira vez numa peça de teatro em 1920. Vinha de uma palavra que significa trabalho forçado.",
    ],
    "fr": [
        "Apprendre à taper sans regarder le clavier, c'est un peu comme apprendre à faire du vélo. Au début, cela semble impossible et chaque erreur agace, mais un jour on remarque que les doigts trouvent les touches tout seuls.",
        "Les pieuvres ont trois coeurs et le sang bleu. Elles changent de couleur en moins d'une seconde et peuvent se glisser dans n'importe quel trou plus grand que leur bec.",
        "Quand il pleut en ville, les rues changent de bruit. Les voitures sonnent comme des vagues, les parapluies se cognent aux coins des rues et les cafés se remplissent de gens qui n'étaient pas pressés.",
        "Le marché se réveille avant tout le monde. À six heures, il y a déjà des caisses de fruits par terre, des voix qui discutent des prix et une odeur de pain chaud qui arrive du fond.",
        "Bien dormir est une des meilleures façons d'apprendre. Pendant le sommeil, le cerveau range ce que l'on a pratiqué dans la journée. C'est pour cela qu'un morceau difficile le lundi devient parfois facile le mardi.",
        "Dans le phare de l'île vivait un homme qui notait le temps chaque matin. Il écrivait la direction du vent, la couleur de la mer et les bateaux qui passaient. Après trente ans, ses carnets couvraient tout un mur.",
    ],
    "de": [
        "Blind schreiben zu lernen ist ein bisschen wie Fahrradfahren lernen. Am Anfang scheint es unmöglich und jeder Fehler nervt, aber eines Tages merkst du, dass deine Finger die Tasten von allein finden.",
        "Kraken haben drei Herzen und blaues Blut. Sie können in weniger als einer Sekunde ihre Farbe wechseln und durch jede Öffnung schlüpfen, die größer ist als ihr Schnabel.",
        "Wenn es in der Stadt regnet, klingen die Straßen anders. Die Autos rauschen wie Wellen, Regenschirme stoßen an den Ecken zusammen und die Cafés füllen sich mit Menschen, die es plötzlich nicht mehr eilig haben.",
        "Der Markt wacht vor allen anderen auf. Um sechs Uhr stehen schon Kisten mit Obst auf dem Boden, Stimmen streiten über Preise und von hinten kommt der Duft von frischem Brot.",
        "Guter Schlaf ist eine der besten Arten zu lernen. Während du schläfst, sortiert dein Gehirn, was du am Tag geübt hast. Deshalb klappt manches am Dienstag, was am Montag noch unmöglich schien.",
        "Im Leuchtturm der Insel lebte ein Mann, der jeden Morgen das Wetter aufschrieb. Er notierte den Wind, die Farbe des Meeres und jedes Schiff, das vorbeifuhr. Nach dreißig Jahren füllten seine Hefte eine ganze Wand.",
    ],
    "it": [
        "Imparare a scrivere senza guardare la tastiera è un po' come imparare ad andare in bicicletta. All'inizio sembra impossibile e ogni errore dà fastidio, ma un giorno ti accorgi che le dita trovano i tasti da sole.",
        "I polpi hanno tre cuori e il sangue blu. Possono cambiare colore in meno di un secondo e passare attraverso qualsiasi buco più grande del loro becco.",
        "Quando piove in città, le strade cambiano suono. Le auto sembrano onde, gli ombrelli si urtano agli angoli e i bar si riempiono di persone che non avevano fretta finché non ha cominciato a piovere.",
        "Il mercato si sveglia prima di tutti. Alle sei ci sono già casse di frutta per terra, voci che discutono sui prezzi e un profumo di pane caldo che arriva dal fondo.",
        "Dormire bene è uno dei modi migliori per imparare. Mentre dormi, il cervello mette in ordine quello che hai praticato durante il giorno. Per questo, a volte, ciò che lunedì sembrava impossibile martedì riesce da solo.",
        "Nel faro dell'isola viveva un uomo che ogni mattina annotava il tempo. Scriveva la direzione del vento, il colore del mare e le navi che passavano. Dopo trent'anni, i suoi quaderni coprivano un'intera parete.",
    ],
    "gl": [
        "Aprender a escribir sen mirar o teclado é como aprender a andar en bicicleta. Ao principio parece imposible e cada erro molesta, pero un día dáste conta de que os dedos atopan as teclas sós.",
        "Os polbos teñen tres corazóns e o sangue azul. Poden cambiar de cor en menos dun segundo e escapar por calquera burato que sexa máis grande ca o seu peteiro.",
        "Cando chove na cidade, as rúas cambian de son. Os coches soan coma ondas, os paraugas bátense nas esquinas e os bares énchense de xente que non tiña présa ata que comezou a chover.",
        "O mercado esperta antes ca ninguén. Ás seis xa hai caixas de froita no chan, voces que discuten prezos e un cheiro a pan quente que chega desde o fondo.",
        "Durmir ben é unha das mellores maneiras de aprender. Mentres descansas, o cerebro ordena o que practicaches durante o día. Por iso, ás veces, o que o luns non saía, o martes sae só.",
        "No faro da illa vivía un home que anotaba o tempo cada mañá. Escribía a dirección do vento, a cor do mar e os barcos que vía pasar. Despois de trinta anos, os seus cadernos ocupaban unha parede enteira.",
        "Na aldea, o orballo cobre os prados cada mañá. As vacas saen cedo, o fume sobe das cheminés e o cheiro a terra mollada éncheo todo. Ás veces, a néboa non marcha ata o mediodía.",
        "Fai falta paciencia para facer unha boa empanada. A masa ten que levedar, o recheo cocíñase a lume lento e o forno debe estar ben quente. Despois, só queda esperar a que arrefríe un pouco.",
    ],
}


def paragraphs(lang: str) -> list[str]:
    return TEXTS.get(lang) or TEXTS["en"]
