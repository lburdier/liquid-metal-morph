# Du métal liquide sans simulation, avec Geometry Nodes

Ce tutoriel explique comment fonctionne l'effet de mon logo en métal liquide, comment s'en servir avec l'add-on Liquid Metal Morph, et comment en reconstruire une version simple à la main pour comprendre le principe et l'adapter à vos projets.

![Les quatre temps de l'animation : les gouttes, la goutte, la coulée, la forme figée](img/stages.jpg)

## L'idée

Une simulation de fluide est lourde, lente à calculer, et elle fait ce qu'elle veut : obtenir qu'un liquide dessine exactement un logo demande des heures d'essais. Ici, on fait l'inverse. On part de la forme finale, et on décide nous-mêmes où se trouve chaque morceau de matière à chaque instant.

Le liquide n'est rien d'autre qu'un nuage de points. Chaque point porte un rayon. Geometry Nodes transforme ces points en une surface continue, comme si chacun était une petite boule de métal qui fusionne avec ses voisines. Déplacez les points, la surface suit. Il n'y a rien à calculer à l'avance : on peut avancer et reculer dans la ligne de temps, et le résultat est toujours le même.

Trois briques suffisent :

1. Des points placés sur la forme à atteindre.
2. Un objet vide qui décide, par sa distance, quels points sont déjà à leur place et lesquels sont encore dans la goutte.
3. Une conversion des points en surface, lissée tant que le métal est liquide.

## Se servir de l'add-on

### Installer

Il faut Blender 4.3 ou plus récent. Je l'ai développé sur Blender 5.3 et testé sur Blender 4.3, 5.0, 5.2 et 5.3.

Téléchargez le fichier `liquid_metal_morph-1.1.0.zip` sur la [page des versions](https://github.com/lburdier/liquid-metal-morph/releases/latest), sans le décompresser. Dans Blender, ouvrez Edit > Preferences > Get Extensions, cliquez sur la flèche en haut à droite, choisissez Install from Disk et sélectionnez le zip. Vous pouvez aussi glisser le zip dans la fenêtre de Blender.

Le panneau se trouve dans la barre latérale de la vue 3D (touche N), onglet Liquid.

![L'installation en trois étapes : télécharger le zip tel quel, le glisser dans la fenêtre de Blender, appuyer sur N et ouvrir l'onglet Liquid](img/install-fr.svg)

![Le panneau de l'add-on dans la barre latérale](img/panel.jpg)

### Créer l'animation

1. Ajoutez la forme à atteindre : une courbe, un texte ou un maillage. Un logo tracé en courbes de Bézier est le cas idéal. Placez la caméra si vous en avez déjà une, l'add-on tourne le devant de l'effet vers elle.
2. Dans l'onglet Liquid, choisissez l'objet dans Target, puis cliquez sur Create Liquid Metal.
3. Cliquez sur Add Studio. Le chrome ne montre que ce qu'il reflète : sans rien autour, il est noir. Le studio ajoute un fond noir pour la caméra, un décor flou réservé aux reflets, des panneaux bleus et violets sur les côtés et une bande de lumière qui balaie le métal.
4. Passez le moteur de rendu sur Cycles, lancez la lecture avec Espace, et rendez.

![Les quatre étapes : choisir la cible, Create Liquid Metal, Add Studio, rendre avec Cycles](img/usage-fr.svg)

### Les réglages du panneau

Trace choisit comment la forme est remplie. Outline pose des tubes le long des courbes et sur le contour des formes plates, ce qui donne l'allure d'un néon en métal. Surface recouvre les faces d'un maillage d'une peau de métal. Auto choisit pour vous.

Thickness est le rayon des tubes, exprimé par rapport à la taille de la forme. Si des lettres voisines se touchent, baissez-le.

Start et Duration fixent le début et la durée, en images. Le déroulé interne est toujours le même et s'étire sur la durée choisie : les gouttes arrivent dans le premier quart, la coulée occupe le milieu, et la forme est figée aux cinq sixièmes.

![Le déroulé entre Start et Start + Duration : les gouttes arrivent, le métal coule, la forme est figée](img/timeline-fr.svg)

Front Angle est le côté par lequel le métal arrive, vu de face.

Droplets, Mist et Sparks règlent le nombre de gouttes qui construisent la goutte centrale, de micro-gouttelettes qui les accompagnent, et d'éclats qui quittent la goutte pour rejoindre la forme. Seed donne un autre tirage.

### Les réglages du modificateur

Une fois l'animation créée, l'objet liquide porte un modificateur Geometry Nodes. Ses réglages agissent en direct.

Voxel Size est la finesse de la surface. C'est le réglage qui pèse le plus sur la vitesse : montez-le pour travailler dans la vue 3D, baissez-le pour le rendu final.

Wave Height et Wave Frequency règlent les vagues qui parcourent le métal tant qu'il est liquide. Smoothing arrondit les jonctions.

Shape Near et Shape Far sont les deux distances clés. Plus près de l'objet de contrôle que Shape Near, la matière est à sa place dans la forme. Plus loin que Shape Far, elle est dans la goutte. Entre les deux, elle est en chemin. Rapprochez les deux valeurs pour un front net, écartez-les pour une coulée longue et étirée.

### L'objet de contrôle

C'est lui qui dirige tout. L'add-on l'anime de l'extérieur vers le centre de la forme, et rien ne vous empêche de remplacer cette animation par la vôtre. Le bouton Select Control le sélectionne.

![L'objet de contrôle : la matière plus proche que Shape Near est en place, celle au-delà de Shape Far reste dans la goutte](img/control-fr.svg)

Déplacez-le : le front de métal le suit. Faites-le tourner : les bandes des vagues tournent avec lui. Agrandissez-le : les vagues s'étirent. Faites-le repartir du centre vers l'extérieur et la forme fond à nouveau en goutte.

Une règle à retenir : la forme n'est exacte et immobile que lorsque l'objet de contrôle est au centre.

![D'autres cibles : une courbe fermée et un maillage](img/examples.jpg)

## Reconstruire le principe à la main

Le groupe de noeuds de l'add-on est long, mais son coeur tient en quelques noeuds. Le refaire une fois est la meilleure façon de comprendre ce que vous réglez.

### 1. Des points sur la forme

Ajoutez une courbe, donnez-lui un modificateur Geometry Nodes et créez un nouvel arbre. Branchez la géométrie dans un noeud Resample Curve réglé sur une longueur de quelques millimètres, puis dans Curve to Points. Vous avez une file de points serrés le long de la courbe.

### 2. Des points à la surface

Ajoutez Points to SDF Grid, puis Grid to Mesh. Le premier construit un champ de distance autour des points : son réglage Radius est le rayon de chaque boule, Voxel Size la finesse de la grille. Le second en tire un maillage. Terminez par Set Shade Smooth.

Vous obtenez un tube lisse le long de la courbe. Jusque-là, rien de plus qu'un biseau de courbe, mais la suite change tout : comme la surface est recalculée à partir des points à chaque image, deux tubes qui se rapprochent fusionnent d'eux-mêmes, et une boule qui s'éloigne se détache.

Gardez le rayon au-dessus d'une fois et demie la taille du voxel, sinon les points passent entre les mailles de la grille et le tube disparaît.

### 3. Un objet vide qui met en forme

Ajoutez un objet vide dans la scène. Dans l'arbre, ajoutez un noeud Object Info réglé sur Relative et choisissez l'objet vide.

Juste avant Curve to Points, ou juste après, insérez un Set Position. Il faut calculer pour chaque point un poids entre 0 et 1 : reliez Position et la sortie Location de l'objet vide à un Vector Math réglé sur Distance, puis passez le résultat dans un Map Range en mode Smooth Step, avec par exemple 1 pour From Min et 2,5 pour From Max. Le poids vaut 0 près de l'objet vide et 1 loin de lui.

Avec un noeud Mix en mode Vector, mélangez deux positions selon ce poids : en A la position d'origine du point, en B cette même position multipliée par 0,2, c'est-à-dire repliée vers le centre. Branchez le résultat dans Set Position.

Loin de l'objet vide, tous les points sont tassés au centre et forment une boule. À mesure que vous l'approchez, les points les plus proches reprennent leur place et la courbe se dessine. Animez l'objet vide, et vous avez votre coulée.

### 4. Le rayon suit le même poids

Multipliez le rayon par un second Map Range piloté par le même poids, pour que les points repliés au centre soient plus fins que ceux du tube. Sans cela, la boule centrale est énorme. Dans l'add-on, une boule à part tient le rôle du coeur de la goutte, et sa taille dépend de la part de points qui n'ont pas encore rejoint la forme : le volume de métal semble ainsi se conserver.

### 5. Lisser tant que c'est liquide

Après Grid to Mesh, ajoutez un Blur Attribute en mode Vector sur la position, avec une dizaine d'itérations, et réécrivez le résultat avec un Set Position. Branchez le poids de proximité, recalculé sur la nouvelle surface, dans l'entrée Weight. Les jonctions s'arrondissent là où le métal coule encore, et la forme reste nette là où il est arrivé.

### 6. Des vagues

Ajoutez un dernier Set Position et utilisez cette fois son entrée Offset. Le décalage est la normale multipliée par une hauteur. Pour la hauteur, prenez le sinus d'une coordonnée de la position, ajoutez-y l'image courante pour que les bandes avancent, et multipliez le tout par le poids de proximité. Les vagues s'éteignent alors d'elles-mêmes à l'arrivée.

### 7. Dire à la matière ce qui est figé

Avec un Store Named Attribute, enregistrez l'inverse du poids sous un nom, par exemple `set`. Dans la matière, un noeud Attribute le relit. Servez-vous-en pour mélanger deux rugosités : presque nulle pour le liquide, un peu plus élevée et irrégulière pour le métal figé. C'est ce passage du miroir au métal poli qui donne l'impression que la matière se solidifie.

## Ce que l'add-on ajoute par-dessus

Le principe est exactement celui-là. L'add-on y ajoute ce qui fait la différence à l'image :

- les gouttes du début, chacune sur un arc de Bézier qui part de hors champ, avec trois points de traîne qui l'étirent quand elle va vite ;
- les micro-gouttelettes, trop fines pour la grille, qui sont de petites sphères instanciées ;
- le liquide en chemin qui serpente au lieu d'aller tout droit, grâce à un bruit dosé par le poids ;
- la mise à l'échelle : tout le système vit dans un espace normalisé, et l'objet qui le porte est posé, orienté et dimensionné sur votre forme. Les réglages gardent donc le même sens quelle que soit la taille de la scène.

## Éclairer du chrome

Un métal parfaitement poli n'a pas de couleur propre. Ce que vous voyez, c'est le décor.

Un fond noir visible par la caméra et un décor flou visible seulement dans les reflets se règlent dans les noeuds du monde, avec la sortie Is Camera Ray du noeud Light Path.

De grands panneaux lumineux valent mieux que de petites lampes puissantes : un panneau donne un long reflet doux le long d'un tube, une lampe ne donne qu'un point blanc. Rendez-les invisibles à la caméra.

Un panneau en dégradé placé derrière la caméra dessine le filet blanc au milieu des tubes. Deux panneaux colorés en contre-jour dessinent les bords.

Enfin, passez la gestion des couleurs sur Standard. Les réglages AgX et Filmic adoucissent les hautes lumières, ce qui est bienvenu pour une scène réaliste mais rend le blanc du chrome gris.

## Dépannage

La forme disparaît ou se troue : le tube est trop fin pour la grille. Augmentez Thickness, ou baissez Voxel Size dans le modificateur.

La vue 3D est lente : montez Voxel Size le temps de travailler.

Des traits voisins fusionnent : baissez Thickness, ou écartez les traits.

Le métal est noir au rendu : il n'a rien à refléter. Cliquez sur Add Studio, ou ajoutez votre propre décor.

Le métal est gris au lieu de blanc : la gestion des couleurs n'est pas sur Standard.

## Crédits

La méthode reprend deux tutoriels : Fluid Morphing effect in Blender (No Simulation), de StreetSmartStudios, pour l'objet vide unique et les poids par proximité, et Fluid on PATH, de Cleverpoly, pour le liquide qui suit des courbes.

Lucas Burdier, [lburdier.fr](https://lburdier.fr)
