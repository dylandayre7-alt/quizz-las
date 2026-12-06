"""Contrastes d'histologie activés uniquement par les preuves du cours importé."""
import re
from dataclasses import replace
from atelier import Extrait, Option, make
from moteur import canon, compact
from variantes import plans
from word_raisonnement import ok

# Chaque assertion du corrigé est couverte par au moins une ancre.
# Tous les groupes d'ancres sont nécessaires. Aucun montage de bouts de phrase.
CAS = [
("enveloppes", 3, 
 "Sur une coupe de muscle squelettique, on suit les enveloppes du muscle entier jusqu’à une fibre isolée.",
 "Comment annoter ces trois niveaux sans confondre un faisceau avec une fibre ?",
 [r"muscle enveloppe par l.epimysium",r"faisceau delimite par le perimysium",r"fibre musculaire.{0,25}entoure.{0,25}endomysium"],
 ["L’épimysium entoure le muscle entier.","Le périmysium délimite le faisceau et l’endomysium entoure la fibre."],
 [("Placer l’endomysium autour du muscle entier.","Le cours place l’épimysium autour du muscle entier."),
  ("Placer le périmysium autour de chaque fibre isolée.","Il délimite les faisceaux ; la fibre est entourée d’endomysium."),
  ("Placer l’épimysium entre les fibres d’un même faisceau.","À cette échelle, le cours décrit l’endomysium.")]),
("muscles-localisation", 3,
 "Un étudiant compare le muscle d’un membre à celui de la paroi d’un organe creux. Il intervertit volontaire et involontaire.",
 "Quelle correction tient compte à la fois de la localisation et du mode de contraction ?",
 [r"m(?:uscles?)? squelettiques.{0,65}squelette osseux.{0,25}membre.{0,50}contractions? volontaire",
  r"m(?:uscles?)? lisses.{0,30}paroi organe creux.{0,85}involontaire"],
 ["Le muscle du membre correspond au profil squelettique à contraction volontaire décrit ici.",
  "La paroi de l’organe creux correspond au profil lisse, dont la contraction est involontaire."],
 [("Attribuer une contraction volontaire au muscle lisse de la paroi.","Les notes classent ce muscle parmi les muscles à contraction involontaire."),
  ("Classer le muscle du membre comme lisse sur ce schéma.","Les localisations osseuse et des membres sont rattachées au profil squelettique."),
  ("Ranger les deux prélèvements dans le profil squelettique.","Le cours donne deux profils distincts pour les deux localisations.")]),
("bandes", 4,
 "En microscopie, une bande claire ne contient que des filaments fins. La bande sombre adjacente s’étend sur toute la longueur des filaments épais.",
 "Quelles annotations conviennent aux deux bandes ?",
 [r"bande a.{0,35}sombre.{0,95}longueur des filaments epais",
  r"bande i.{0,45}claires?.{0,70}contiennent que des filaments fins"],
 ["La bande claire est la bande I et ne contient ici que les filaments fins d’actine.",
  "La longueur des filaments épais correspond à l’étendue de la bande A, sombre."],
 [("Appeler A la bande claire qui ne contient que des filaments fins.","Cette description est celle de la bande I."),
  ("Utiliser la longueur des filaments épais pour délimiter la bande I.","Le cours rattache ce critère à la bande A."),
  ("Identifier les deux bandes comme deux parties de la bande I.","Les deux descriptions correspondent à des bandes différentes.")]),
("sarcomere-reperes", 5,
 "Il faut corriger un schéma : deux repères d’ancrage des filaments fins sont visibles aux extrémités, et un repère relie les filaments épais au milieu de la zone H.",
 "Quelles modifications délimitent correctement l’unité et placent son repère central ?",
 [r"strie z.{0,70}point d.ancrage aux filaments fin",r"sarcomere.{0,50}entre 2 stries z",
  r"ligne m.{0,60}milieu de la zone h.{0,65}relie les filaments epais"],
 ["Les deux stries Z, où s’ancrent les filaments fins, délimitent le sarcomère.",
  "La ligne M, au milieu de la zone H, relie les filaments épais."],
 [("Délimiter le sarcomère par deux lignes M.","Les limites sont deux stries Z."),
  ("Appeler Z le repère qui relie les filaments épais au centre de H.","Ce repère central est la ligne M."),
  ("Déplacer la ligne M à l’extrémité du sarcomère.","La ligne M est au milieu de la zone H, tandis que Z délimite le sarcomère.")]),
("zone-h", 4,
 "Une zone centrale de la bande A ne montre aucun chevauchement avec les filaments fins. Une bande claire ne montre que des filaments fins.",
 "Comment distinguer ces deux régions sur l’image ?",
 [r"zone h.{0,85}centre de la bande a.{0,65}que des filaments epais.{0,80}sans chevauchement",
  r"bande i.{0,45}claires?.{0,70}contiennent que des filaments fins"],
 ["La zone sans chevauchement située dans A est la zone H, qui contient des filaments épais.",
  "La bande claire ne contenant que des filaments fins est la bande I."],
 [("Décrire H comme la région où fins et épais se chevauchent.","Les notes précisent l’absence de chevauchement en H."),
  ("Attribuer des filaments épais seuls à la bande I.","La bande I est décrite avec des filaments fins seuls."),
  ("Étiqueter H et I comme deux zones ne contenant que des filaments fins.","Les zones se distinguent justement par le type de filaments présents.")]),
("proteines-filaments", 4,
 "Un compte rendu confond la protéine qui maintient les filaments épais centrés avec celle qui fixe la longueur d’un filament fin.",
 "Quelle distinction faut-il rétablir ?",
 [r"titine.{0,60}maintient les filaments epais centres",r"nebuline.{0,55}fixe la longueur du filament fin"],
 ["La titine maintient les filaments épais centrés.",
  "La nébuline fixe la longueur du filament fin."],
 [("Attribuer à la nébuline le centrage des filaments épais.","Les notes attribuent ce rôle à la titine."),
  ("Attribuer à la titine la longueur du filament fin.","Les notes attribuent ce rôle à la nébuline."),
  ("Présenter ces deux fonctions comme un rôle unique de la titine.","Il s’agit de deux fonctions distinctes décrites pour deux protéines.")]),
("triade", 3,
 "Un schéma du muscle squelettique présente trois éléments autour d’une même structure : une invagination de la membrane de la fibre et deux citernes terminales.",
 "Quelle légende identifie l’invagination et reconstitue la triade ?",
 [r"tubules t.{0,45}invaginations du sarcolemme",r"triad[e]?.{0,20}2 citernes\s*\+\s*1 tubule t"],
 ["L’invagination du sarcolemme représente le tubule T.",
  "Une triade associe un tubule T à deux citernes terminales."],
 [("Prendre l’invagination pour une citerne terminale.","Le cours appelle tubule T l’invagination du sarcolemme."),
  ("Former la triade avec deux tubules T et une seule citerne.","Le compte du cours est un tubule T et deux citernes."),
  ("Représenter les trois éléments par des tubules T.","Le cours distingue un tubule T et deux citernes.")]),
("cellules-position-noyaux", 5,
 "Deux prélèvements musculaires sont examinés. Dans le premier, les noyaux sont en périphérie des fibres. Dans le second, les cellules sont courtes et ramifiées, avec un ou deux noyaux centraux.",
 "Comment distinguer les profils décrits dans le cours ?",
 [r"rhabdomyocyte.{0,48}muscles? strie squelettique",
  r"noyaux sont localises en peripherie des fibres musculaires",
  r"cardiomyocytes.{0,120}courte.{0,30}ramifie.{0,130}1 ou 2 noyau centraux"],
 ["Le premier correspond au profil strié squelettique, avec des noyaux périphériques.",
  "La combinaison de cellules courtes, ramifiées et de noyaux centraux correspond au profil des cardiomyocytes."],
 [("Attribuer les noyaux périphériques au profil cardiaque décrit.","Les cardiomyocytes du cours ont un ou deux noyaux centraux."),
  ("Classer le second prélèvement comme strié squelettique sur la seule présence de noyaux.","La ramification et la position centrale des noyaux sont déterminantes pour distinguer ces deux profils."),
  ("Échanger les deux profils en ignorant la position des noyaux.","Les notes explicitent la différence entre position périphérique et centrale.")]),
("fibres-contraste", 5,
 "Deux fibres sont décrites : A est petite, riche en mitochondries et en myoglobine, et se contracte lentement. B est de gros diamètre, pauvre en mitochondries et en myoglobine, et se contracte vite.",
 "Quels profils et quelle différence de fatigabilité concordent avec l’ensemble de ces observations ?",
 [r"fibre rouge de type 1.{0,120}petit diametre.{0,130}contraction lente et non fatigable",
  r"fibres blanches type 2b.{0,180}gros diametre.{0,140}contraction rapide et fatigable"],
 ["La fibre A correspond au type 1, lent et résistant à la fatigue dans le cours.",
  "La fibre B correspond au type 2b, rapide et fatigable dans le cours."],
 [("Attribuer la fibre A au type 2b malgré son petit diamètre et sa contraction lente.","Ces critères sont donnés pour le type 1."),
  ("Classer B comme résistante à la fatigue parce qu’elle se contracte rapidement.","La contraction rapide du type 2b est associée à la fatigabilité, pas à l’endurance."),
  ("Étiqueter B comme type 1 sur ce profil.","Le gros diamètre et la faible richesse en mitochondries sont donnés ici pour le type 2b.")]),
("cellules-cardiaques", 4,
 "Dans un schéma du myocarde, un groupe de cellules génère et conduit l’excitation ; un autre assure la contraction. Les deux légendes sont interverties.",
 "Comment corriger ces légendes sans assimiler conduction et contraction ?",
 [r"cellule cardionectrice.{0,70}generation et conduction de l.excitation",r"cardiomyocytes.{0,10}contractions?"],
 ["La génération et la conduction de l’excitation sont attribuées ici aux cellules cardionectrices.",
  "La contraction est attribuée aux cardiomyocytes dans cette distinction du cours."],
 [("Légender la conduction « cardiomyocytes contractiles » dans ce schéma.","Le cours attribue explicitement génération et conduction aux cellules cardionectrices."),
  ("Légender la contraction « cellules cardionectrices » et supprimer la conduction.","Ces cellules restent rattachées à la génération et à la conduction de l’excitation."),
  ("Fusionner les deux légendes parce qu’elles se trouvent dans le myocarde.","Le cours distingue deux rôles au sein du même tissu.")]),
("cellule-lisse", 5,
 "Une coupe montre des cellules fusiformes à noyau unique central, avec des corps denses mais sans sarcomères. On la compare à la description des cardiomyocytes.",
 "Quel classement rend compte de ces indices sans confondre corps dense et sarcomère ?",
 [r"leiomyocyte.{0,55}fusiforme.{0,190}un noyau central.{0,70}pas de sarcomere.{0,100}corps denses",
  r"cardiomyocytes.{0,245}myofibrille organise en sarcomere"],
 ["Le premier profil correspond au léiomyocyte du tissu musculaire lisse.",
  "Dans le cours, les corps denses du léiomyocyte ne signifient pas qu’il possède des sarcomères ; les cardiomyocytes, eux, sont décrits avec des sarcomères."],
 [("Classer le premier profil comme cardiaque sur le seul noyau central.","La forme fusiforme et l’absence de sarcomères distinguent ce profil du profil cardiaque décrit."),
  ("Rétablir des sarcomères dans le premier prélèvement à cause des corps denses.","Le cours cite à la fois les corps denses et l’absence de sarcomères."),
  ("Éliminer les sarcomères de la description des cardiomyocytes.","Le cours décrit leurs myofibrilles comme organisées en sarcomères.")]),
]


def questions_contrastes(passages, rng):
    passages_ok = [(p, canon(compact(p.texte))) for p in passages
                   if len(p.texte) <= 3500 and ok(p.texte)]
    for ident, niveau, contexte, enonce, ancres, bonnes, fausses in CAS:
        preuves = []
        for reg in ancres:
            matches = [(p, t) for p,t in passages_ok if re.search(reg,t)]
            if not matches:
                break
            p,_ = min(matches, key=lambda x:len(x[1]))
            preuves.append(Extrait("Passage à relire", p.texte, p.source))
        else:
            preuves = tuple(dict.fromkeys(preuves))
            exp = " ".join(bonnes)
            def form(q):
                return replace(q, contexte=contexte, explication=exp,
                               cle_dossier="application:contraste:"+ident,
                               competence="Interpréter et distinguer")
            yield form(make(enonce, [], [exp], preuves, niveau))
            bi = [Option(x, preuves, x) for x in bonnes]
            fi = [Option(x, preuves, y) for x,y in fausses]
            yield form(make(enonce, bi+fi, bonnes, preuves, niveau, rng))
            uni = plans(bi, fi, preuves, exp)
            yield form(make(enonce+" Choisis le bilan complet.",uni,[uni[0].texte],preuves,niveau,rng))
