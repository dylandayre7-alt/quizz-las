"""Cas pédagogiques chargés uniquement lorsque leurs preuves sont présentes."""
from dataclasses import replace
import unicodedata
import re
from cas_physiologie import REPRO
from moteur import canon, compact
from variantes import plans

# Un cas : situation, question, preuves (toutes obligatoires), bonnes conclusions,
# puis erreurs plausibles avec leur explication. Les ancres sont indépendantes du type de document.
HISTO = [
("Sur une coupe, les noyaux sont à des hauteurs différentes. Toutes les cellules touchent la membrane basale et des cils sont visibles en surface.",
 "Comment interpréter cette coupe si elle provient des bronches ?",
 [r"pseudostratifi[eé].{0,180}(?:toutes les cellules|cellules repose)",r"pseudostratifi[eé] cylindrique.{0,30}bronches"],
 ["L’épithélium est pseudostratifié : les hauteurs différentes des noyaux ne prouvent pas qu’il existe plusieurs couches réelles.","Les cils et la localisation bronchique concordent avec un épithélium cylindrique pseudostratifié cilié."],
 [("Classer la coupe comme pluristratifiée dès qu’on voit deux rangées de noyaux.","L’appui basal de toutes les cellules permet de distinguer l’aspect pseudostratifié."),("Classer la coupe comme pavimenteuse simple en raison du contact avec la membrane basale.","Le contact basal ne démontre ni une forme pavimenteuse ni une disposition régulière des noyaux.")]),
("Une coupe intestinale montre des extensions apicales courtes et régulières. Une autre, issue du tubule proximal rénal, montre des extensions plus longues et moins régulières.",
 "Associe les deux observations et indique la fonction qu’elles partagent.",
 [r"plateau stri[eé].{0,220}ent[eé]rocytes",r"bordure en brosse.{0,190}(?:rein|tcp)",r"bordure en brosse.{0,220}absorption",r"microvillosites.{0,120}absorption"],
 ["La coupe intestinale correspond au plateau strié et la coupe rénale à la bordure en brosse.","Les deux sont des formes d’organisation de microvillosités associées à l’absorption."],
 [("Inverser le plateau strié et la bordure en brosse.","Le plateau strié est décrit chez les entérocytes, la bordure en brosse au tubule proximal rénal."),("Assimiler les extensions plus longues du rein à des cils qui propulsent des particules.","Le cours décrit une bordure en brosse d’absorption dans ce contexte.")]),
("Dans une préparation, le tapis apical respiratoire entraîne des particules par des battements coordonnés. Dans une autre, les expansions apicales sont longues mais immobiles.",
 "Quelles observations distinguent ces deux spécialisations apicales ?",
 [r"cils vibratiles.{0,200}(?:synchrone|fluides|particules)",r"stereocils.{0,140}immobiles"],
 ["Le déplacement coordonné des particules est compatible avec des cils vibratiles.","L’immobilité des longues expansions oriente vers des stéréocils, pas vers des cils vibratiles."],
 [("Attribuer le transport coordonné à la seule longueur des expansions.","Le critère décisif est le mouvement synchrone et non la longueur."),("Conclure que les stéréocils propulsent aussi les particules.","Le cours les décrit comme immobiles.")]),
("Une anomalie empêche des cellules épithéliales de rester attachées à leur lame basale. Les cellules conservent leurs contacts latéraux entre voisines.",
 "Quel ancrage est en cause et quel autre contact ne faut-il pas lui assimiler ?",
 [r"fixation des cellules a la lame basale par des hemi.?desmosomes",r"jonctions d.ancrage cellule.cellule.{0,130}desmosomes"],
 ["Les hémidesmosomes assurent la fixation de la cellule à la lame basale.","Les desmosomes d’ancrage cellule–cellule ne désignent pas cette fixation à la matrice."],
 [("Choisir les desmosomes cellule–cellule comme ancrage à la lame basale.","La matrice n’est pas une autre cellule."),("Déduire que les jonctions communicantes assurent à elles seules la fixation basale.","Elles relèvent des contacts entre cellules et non de la fixation citée à la lame basale.")]),
("Deux couches sont isolées de la membrane basale. La première contient surtout de la laminine et du collagène IV ; l’autre contient du collagène III.",
 "Quelle interprétation relie leur composition à leur origine ?",
 [r"lame basale.{0,70}origine epitheliale.{0,45}lame reticulaire",r"lame basale.{0,95}collagene.{0,15}type iv",r"lame reticulaire.{0,85}type iii"],
 ["La première est compatible avec la lame basale, d’origine épithéliale.","La seconde est compatible avec la lame réticulaire, d’origine conjonctive."],
 [("Attribuer le collagène IV à la lame réticulaire et le III à la lame basale.","Les deux types sont associés aux lames opposées dans le cours."),("Déduire que la membrane basale ne contient qu’une seule lame.","Le cours distingue une lame basale et une lame réticulaire.")]),
("Un acinus présente une lumière étroite, des noyaux arrondis centraux et des granules protéiques au pôle apical.",
 "Quel profil retient-on et quels indices écartent l’autre profil ?",
 [r"acinus sereux",r"lumiere.{0,20}etroite.{0,20}large",r"arrondi.{0,20}central.{0,20}aplati",r"pole apical.{0,60}zymogene"],
 ["Les indices convergent vers un acinus séreux.","Une lumière large et un noyau aplati basal évoqueraient davantage le profil muqueux."],
 [("Retenir le profil muqueux du seul fait de la présence de granules apicaux.","La nature protéique des grains, le noyau et la lumière orientent ensemble vers le séreux."),("Utiliser la position apicale des granules comme seul critère.","Le tableau mentionne des granules apicaux dans les deux profils.")]),
("Une coupe montre une portion sécrétrice en forme de tube allongé et un seul canal, lui-même contourné.",
 "Comment classer la glande sans confondre les deux critères ?",
 [r"glande tubuleuse.{0,100}tube allonge",r"glandes contournees.{0,75}canal excreteur unique contourne"],
 ["La portion sécrétrice est de type tubuleux.","Le canal unique contourné justifie la catégorie contournée, indépendamment de la forme de la portion sécrétrice."],
 [("Déduire que la glande est composée du fait que le canal se courbe.","Courbure et ramification sont deux observations différentes."),("Classer la portion comme acineuse sur la seule forme du canal.","La forme de la portion sécrétrice est l’information à utiliser.")]),
("Une glande libère son produit par exocytose. Dans une seconde, la cellule entière disparaît avec son produit de sécrétion.",
 "Quelles classifications peut-on retenir d’après le mécanisme de libération ?",
 [r"merocrines.{0,100}exocytose",r"holocrines.{0,125}cellules sont eliminees",r"apocrines.{0,180}cytoplasme"],
 ["La première est mérocrine et la seconde holocrine.","La perte d’une couronne de cytoplasme, plutôt que de toute la cellule, correspond au mécanisme apocrine."],
 [("Classer la perte de toute la cellule comme apocrine.","L’apocrinie détache une portion du cytoplasme et non toute la cellule."),("Appeler holocrine une sécrétion par exocytose.","L’exocytose correspond ici à la mérocrinie.")]),
("Une coupe ne montre aucun canal dans un groupe de cellules glandulaires accolé à des capillaires. Le produit agit sur des cellules distantes.",
 "Quel trajet du produit explique ces trois observations ?",
 [r"pas de canal excreteur",r"capillaires.{0,95}circulation sanguine",r"recepteurs sur des cellules cibles distantes"],
 ["Le profil est compatible avec une glande endocrine, qui libère son produit dans la circulation.","L’action à distance s’exerce par des récepteurs sur les cellules cibles."],
 [("Interpréter les capillaires comme des canaux excréteurs.","Le cours distingue explicitement les deux structures."),("Déduire qu’en l’absence de canal aucune substance ne peut être sécrétée.","La sécrétion endocrine utilise ici le sang.")]),
("Une hormone se lie à un récepteur de la membrane d’une cellule cible. Une autre atteint un récepteur nucléaire après avoir traversé la membrane.",
 "Quel classement relie correctement propriétés et localisation des récepteurs ?",
 [r"hydrosolubles.{0,200}recepteurs sur la membrane",r"hydrophobes.{0,220}recepteurs nucleaires"],
 ["La première observation correspond au profil hydrosoluble présenté dans le cours.","La seconde correspond au profil hydrophobe, avec un récepteur nucléaire."],
 [("Attribuer les récepteurs nucléaires au profil hydrosoluble du cours.","Le cours le relie aux récepteurs de la membrane."),("Supposer que la membrane impose aux deux hormones un récepteur de surface.","La diffusion du profil hydrophobe est justement ce qui distingue les deux cas.")]),
]
ARN = [
("Dans une cellule eucaryote, un premier signal correspond à la production d’ARN à partir d’ADN dans le noyau. Ensuite, l’ARN est détecté dans le cytoplasme et une protéine apparaît.",
 "Quel ordre permet d’expliquer toutes les observations ?",
 [r"transcription a lieu dans le noyau.{0,100}maturation.{0,50}cytoplasme",r"arnm.{0,80}traduction.{0,50}prot"],
 ["La transcription précède la maturation et l’exportation de l’ARNm.","La protéine est liée à la traduction de l’ARNm, pas à l’exportation elle-même."],
 [("Placer la traduction avant la transcription.","Le messager produit par la transcription sert ensuite à la traduction."),("Confondre maturation et exportation.","Le cours place la maturation avant la sortie du noyau.")]),
("Un compte rendu dit que la polymérase lit le brin matrice dans le même sens que celui où elle synthétise l’ARN et qu’elle incorpore des dNTP.",
 "Corrige ces deux erreurs indépendantes.",
 [r"5[’']\s*-\s*>\s*3[’'].{0,80}3[’']\s*5[’'].{0,90}ntps",r"ne pas confondre avec des dntps"],
 ["Le brin matrice est lu de 3′ vers 5′, tandis que l’ARN est synthétisé de 5′ vers 3′.","Les substrats utilisés sont des ribonucléotides triphosphates, pas des dNTP."],
 [("Déduire de la lecture du brin que l’ARN s’allonge vers son extrémité 5′.","Les orientations de lecture et de synthèse ne sont pas identiques."),("Choisir des dNTP puisque la matrice est de l’ADN.","La nature de la matrice ne change pas la nature de l’ARN synthétisé.")]),
("Un étudiant sélectionne la polymérase du futur ARNm en se fondant sur les enzymes qui produisent la plupart des ARNr ou les ARNt.",
 "Comment répartir ces trois tâches d’après les notes ?",
 [r"arnm est synthetise par arn\s*pol ii",r"pol i\s*:.{0,25}plupart des arnr",r"pol iii\s*:.{0,25}arnt"],
 ["L’ARN polymérase II synthétise l’ARNm.","Les notes associent la plupart des ARNr à Pol I et les ARNt à Pol III."],
 [("Choisir Pol I pour l’ARNm puisqu’elle produit des ARN.","L’ARN produit n’est pas du même type."),("Confondre les ARNt et l’ARNm dans l’attribution de Pol III.","Pol III est associée aux ARNt ; les notes attribuent l’ARNm à Pol II.")]),
("Un schéma place le promoteur dans la partie copiée et numérote le premier nucléotide copié 0.",
 "Quelles modifications faut-il faire avant d’utiliser ce schéma ?",
 [r"en amont.{0,140}n.est pas transcrit",r"site \+1 represente le 1er nucleotide.{0,170}pas de 0"],
 ["Placer le promoteur en amont de la partie copiée.","Nommer +1 le premier nucléotide transcrit et conserver des positions négatives en amont, sans position 0."],
 [("Renommer la première base transcrite −1.","Le signe négatif correspond aux positions en amont."),("Conserver le promoteur parmi les séquences copiées parce qu’il indique où démarrer.","Indiquer où commencer n’implique pas que la séquence régulatrice soit copiée.")]),
("Le complexe d’initiation reconnaît encore la boîte TATA, mais les activités d’ouverture de l’ADN et d’activation de la polymérase doivent être expliquées séparément.",
 "Quelle distinction entre TBP et TFIIH rend compte de ces étapes ?",
 [r"tbp.{0,90}boite tata.{0,70}ancrer",r"tfii[h].{0,120}helicase",r"tfii[h] phosphoryle l.arn pol ii"],
 ["La TBP intervient dans l’ancrage sur la boîte TATA.","TFIIH intervient dans l’ouverture de l’ADN et phosphoryle l’ARN polymérase II."],
 [("Attribuer la phosphorylation de l’ARN polymérase II à la TBP.","Les notes attribuent cette étape à TFIIH."),("Conclure que reconnaître la boîte TATA suffit à ouvrir l’ADN et à activer la polymérase.","Les notes séparent ancrage, ouverture et activation.")]),
("Sur un schéma, un brin d’ADN est annoté « lu par l’enzyme » mais aussi « même séquence que l’ARN à T/U près ».",
 "Quelle distinction corrige le schéma ?",
 [r"brin transcrit.{0,170}antisens.{0,115}complementaire",r"brin non transcrit.{0,140}meme sequence.{0,115}t qui devient u"],
 ["Le brin lu est le brin matrice, complémentaire de l’ARN.","La séquence qui ressemble à celle de l’ARN à T/U près est celle du brin codant non transcrit."],
 [("Conserver les deux annotations pour le brin matrice.","Complémentarité et ressemblance de séquence décrivent ici deux brins différents."),("Dire que le brin non transcrit est le modèle lu par la polymérase.","Les notes le distinguent du brin transcrit utilisé comme matrice.")]),
("Un ARNm est produit, mais on s’interroge sur les conséquences possibles d’une absence de coiffe.",
 "Quelles étapes la synthèse initiale de l’ARN ne suffit-elle pas à garantir ?",
 [r"coiffe protege l.extremite 5.{0,100}nuclease",r"sortir du noyau vers le cytoplasme",r"ribosome reconnaisse l.arnm"],
 ["La protection de l’extrémité 5′ et la sortie du noyau sont concernées.","La reconnaissance de l’ARNm par le ribosome est aussi concernée."],
 [("Conclure que la coiffe sert uniquement à l’exportation.","Les notes lui attribuent également protection et rôle dans la traduction."),("Confondre la protection de l’extrémité 5′ avec l’ajout de la queue à l’extrémité 3′.","La coiffe et la queue ne se trouvent pas du même côté du transcrit.")]),
("Sur un dessin de maturation, une queue poly(A) figure du côté de la coiffe avant que l’ARN soit clivé.",
 "Quelle correction du dessin tient compte de l’ordre des événements et de la polarité ?",
 [r"coiffe.{0,100}extremite 5|meth[ée]ylguanosine.{0,100}extremite 5",r"une fois la coupure faite.{0,140}extremite 3",r"queue poly a.{0,90}stabiliser"],
 ["La coiffe et la queue poly(A) se placent à des extrémités différentes : 5′ et 3′.","Dans les notes, la queue poly(A) est ajoutée après le clivage et contribue à la stabilité de l’ARNm."],
 [("Corriger uniquement l’orientation sans déplacer l’ajout après le clivage.","Le dessin doit aussi respecter l’ordre des étapes."),("Placer la coiffe et la queue du même côté puisqu’elles agissent toutes deux sur l’ARNm.","Leur action sur un même transcrit n’implique pas la même extrémité.")]),
("Un schéma présente un pré-ARNm et un ARN mature plus court. Quelqu’un attribue ce raccourcissement à la disparition de tous les exons.",
 "Quelle interprétation relie le raccourcissement au rôle du spliceosome ?",
 [r"arnm mature.{0,65}plus court.{0,80}introns ont disparu",r"spliceosome.{0,185}eliminer les introns et souder les exons"],
 ["Le raccourcissement s’explique par l’élimination des introns.","Les exons sont raccordés entre eux, et non éliminés en bloc."],
 [("Déduire que l’ARN mature contient uniquement les introns.","Le cours décrit l’inverse : les introns sont excisés."),("Confondre le raccordement des exons avec une simple disparition de tout le transcrit.","Un ARN mature est conservé après l’épissage.")]),
("Un diagramme attribue à la coiffe et à la queue poly(A) des rôles entièrement séparés : il indique qu’une seule des deux aide l’ARNm à gagner le cytoplasme.",
 "Comment corriger la comparaison en gardant la différence de localisation ?",
 [r"coiffe protege l.extremite 5",r"sortir du noyau vers le cytoplasme",r"queue poly a.{0,115}exportation au cytoplasme",r"une fois la coupure faite.{0,140}extremite 3"],
 ["Les notes associent les deux modifications à l’exportation.","Elles restent distinctes par leur localisation : coiffe en 5′ et queue poly(A) en 3′."],
 [("Enlever à la queue tout rôle dans l’exportation.","Les notes indiquent qu’elle aide cette étape."),("Les placer toutes les deux en 5′ à cause de cette fonction partagée.","Une fonction partagée n’implique pas la même position.")]),
]

ERREURS_SUPPLEMENTAIRES = [
    ("Déduire que certaines cellules ne touchent pas la membrane basale.", "Dans ce cas, toutes les cellules sont décrites en contact avec la membrane basale."),
    ("Réserver le rôle d’absorption au plateau strié et l’exclure pour la bordure en brosse.", "Les deux organisations de microvillosités sont associées à l’absorption."),
    ("Appeler cils vibratiles les expansions immobiles sans tenir compte de leur mouvement.", "Le cours distingue des cils à battements coordonnés des stéréocils immobiles."),
    ("Conclure que la persistance des contacts latéraux suffit à maintenir la fixation basale.", "Le cours distingue les ancrages cellule–cellule de la fixation à la lame basale."),
    ("Associer la lame réticulaire à une origine épithéliale.", "Le cours associe cette origine à la lame basale, et la lame réticulaire au tissu conjonctif."),
    ("Retenir le profil muqueux parce que le noyau est arrondi et central.", "Le tableau donne ce noyau pour le profil séreux, contrairement au noyau aplati du profil muqueux."),
    ("Réserver le nom de glande tubuleuse aux canaux non contournés.", "Tubuleuse décrit ici la portion sécrétrice, pas la trajectoire du canal."),
    ("Classer la perte d’une couronne de cytoplasme comme mérocrine.", "La mérocrinie désigne ici une libération par exocytose ; la perte de cytoplasme est apocrine."),
    ("Attendre un canal qui conduirait la sécrétion jusqu’aux cellules distantes.", "Dans cet exemple le produit gagne le sang, puis agit sur des cellules cibles."),
    ("Classer comme hydrophobe l’hormone décrite par sa liaison au récepteur de surface.", "Le cours associe le profil membranaire décrit au groupe hydrosoluble."),
    ("Faire de l’exportation la réaction qui produit directement la protéine.", "La protéine est produite lors de la traduction, pas au passage du noyau au cytoplasme."),
    ("Indiquer une lecture de la matrice de 5′ vers 3′ tout en conservant la synthèse de l’ARN de 5′ vers 3′.", "Le brin matrice est lu dans le sens opposé à celui de la synthèse."),
    ("Échanger les rôles donnés pour les ARNt et la plupart des ARNr.", "Ces rôles sont associés respectivement à Pol III et à Pol I."),
    ("Numéroter la base immédiatement en amont de +1 comme 0.", "Le cours indique des positions négatives en amont et aucune position 0."),
    ("Attribuer l’ouverture de l’ADN à la TBP plutôt qu’à TFIIH.", "Le cours rattache l’ouverture à l’activité hélicase de TFIIH."),
    ("Décrire le brin codant comme complémentaire de l’ARN produit.", "La complémentarité décrit le brin matrice ; le brin codant ressemble à l’ARN à T/U près."),
    ("Conclure qu’une coiffe est sans lien avec la protection contre les nucléases.", "La protection de l’extrémité 5′ est l’un des rôles cités."),
    ("Attribuer la stabilisation à l’ajout de la queue avant la coupure.", "Dans le cours, la queue se met en place après la coupure."),
    ("Décrire l’épissage comme l’élimination des exons suivie de la soudure des introns.", "Le cours décrit l’inverse : les introns sont éliminés et les exons raccordés."),
    ("Placer la coiffe à l’extrémité 3′ et la queue poly(A) à l’extrémité 5′.", "Le cours attribue ces deux positions dans l’ordre inverse."),
    ("Attribuer les deux prélèvements à la médullaire.", "Le prélèvement périphérique riche en follicules correspond au cortex."),
    ("Situer le stockage des spermatozoïdes dans le pavillon.", "Dans le cours, ce stockage est associé à l’isthme."),
    ("Attribuer le ralentissement aux contractions et non aux plis.", "Le cours attribue le ralentissement aux plis et la propulsion aux contractions."),
    ("Distinguer les couches basale et fonctionnelle en les situant toutes deux dans le myomètre.", "Ce sont les deux couches de l’endomètre décrites ici."),
    ("Associer la glaire peu visqueuse de l’ovulation à un passage défavorable.", "Dans l’exemple, les conditions défavorables sont associées à la glaire plus visqueuse après l’ovulation."),
    ("Supprimer la reprise de la première division du schéma.", "La LH permet cette reprise avant que la seconde division ne soit arrêtée."),
    ("Décrire la lutéolyse comme le maintien du corps jaune.", "La lutéolyse correspond à sa régression dans le scénario sans fécondation."),
    ("Réserver l’indépendance vis-à-vis de FSH et LH à la seule croissance finale.", "Les notes distinguent la croissance basale et une phase finale dépendante de ces hormones."),
    ("Attribuer les artères spiralées développées à la phase de réparation proliférative décrite.", "Ces artères figurent parmi les caractéristiques de la phase sécrétoire."),
    ("Faire précéder la chute de progestérone par le détachement de la couche fonctionnelle dans cet enchaînement.", "La chute est indiquée avant la désagrégation de la muqueuse."),
    ("Traiter « isthme » comme un repère unique sans préciser l’organe.", "Les notes distinguent deux emplacements et deux rôles."),
    ("Exclure les androgènes des sécrétions données pour les cellules thécales lutéiniques.", "Le cours mentionne les androgènes pour cette catégorie."),
    ("Faire expulser uniquement le cumulus et laisser l’ovocyte dans le follicule.", "L’expulsion décrite concerne le complexe cumulo-ovocytaire."),
    ("Faire de la production de glycogène le critère du prélèvement endocervical décrit.", "Le glycogène est associé aux glandes endométriales dans cet exemple."),
]


def cas_sourcables(passages,rng):
    from atelier import Extrait, Option, make, propre
    indexes=[(p,canon(compact(p.texte))) for p in passages]
    cas=HISTO+ARN+REPRO
    for i, ((contexte,enonce,ancres,bonnes,fausses),supplement) in enumerate(zip(cas,ERREURS_SUPPLEMENTAIRES,strict=True)):
        retenues=[]
        for ancre in ancres:
            reg=re.compile(ancre)
            for p,norm in indexes:
                m=reg.search(norm)
                if m:
                    original=compact(p.texte)
                    bornes=(m.start(),m.end())
                    if len(norm)!=len(original):
                        carto=[i for i,c in enumerate(original) for x in unicodedata.normalize("NFKD",c.casefold()) if not unicodedata.combining(x)]
                        if len(carto)!=len(norm):
                            continue
                        bornes=carto[m.start()],carto[m.end()-1]+1
                    if not propre(original[bornes[0]:bornes[1]]):
                        continue
                    a=max(0,bornes[0]-45)
                    b=min(len(original),bornes[1]+45)
                    extrait=original[a:b]
                    if not propre(extrait):
                        continue
                    retenues.append(Extrait("Passage à relire",extrait,p.source))
                    break
            else:
                break
        if len(retenues)!=len(ancres):
            continue
        preuves=tuple(retenues)
        corrigé=" ".join(bonnes)
        def form(q):
            return replace(q,contexte=contexte,explication=corrigé,cle_dossier=f"cas-sources:{i}",competence="Analyser et justifier")
        yield form(make(enonce,[],[corrigé],preuves,5))
        positifs=[Option(x,preuves,x) for x in bonnes]
        negatifs=[Option(x,preuves,y) for x,y in [*fausses, supplement]]
        yield form(make(enonce,positifs+negatifs,bonnes,preuves,5,rng))
        interpretations=plans(positifs,negatifs,preuves,corrigé)
        yield form(make(enonce+" Choisis l’interprétation complète.",interpretations,[interpretations[0].texte],preuves,5,rng))

def cas_comparaison_tableau(passages,rng):
    """Deux critères simultanés sur un tableau clairement numérique, sans modèle externe."""
    from atelier import Extrait, Option, make, propre
    from decimal import Decimal
    for p in passages:
        if not p.source.startswith("Word · tableau") or not propre(p.texte):
            continue
        if re.search(r"\b(dose|médicament|toxine|concentration|traitement|mg|ml|antibiotique)\b",p.texte,re.I):
            continue
        grille=[tuple(x.strip() for x in l.split(" | ")) for l in p.texte.splitlines()]
        if not 4<=len(grille)<=10 or any(len(l)!=3 or not all(l) for l in grille):
            continue
        ent=grille[0]
        if len(set(map(canon,ent)))!=3:
            continue
        if any(not re.fullmatch(r"[+-]?\d{1,8}(?:[.,]\d{1,5})?",v) for l in grille[1:] for v in l[1:]):
            continue
        lignes=[(r[0],*(Decimal(v.replace(",",".")) for v in r[1:])) for r in grille[1:]]
        if len(set(canon(r[0]) for r in lignes))!=len(lignes):
            continue
        for seuil1 in sorted({r[1] for r in lignes})[1:]:
            for seuil2 in sorted({r[2] for r in lignes})[1:]:
                ok=[r for r in lignes if r[1]>=seuil1 and r[2]>=seuil2]
                # Deux distracteurs qui satisfont chacun un des critères mais pas l'autre.
                erreurs=[r for r in lignes if (r[1]>=seuil1)!=(r[2]>=seuil2)]
                if not ok or len(erreurs)<2 or len(ok)>3:
                    continue
                def fr(x):return format(x.normalize(),"f").replace(".",",")
                crit=f"au moins {fr(seuil1)} pour « {ent[1]} » et au moins {fr(seuil2)} pour « {ent[2]} »"
                en=f"Quelles lignes respectent simultanément les deux critères : {crit} ?"
                preuve=Extrait("Comparaison de deux critères",p.texte,p.source)
                opts=[]
                for name,x,y in ok+erreurs:
                    motif=f"Valeurs lues : {fr(x)} et {fr(y)}."
                    if x<seuil1:motif+=" Le premier critère n’est pas satisfait."
                    if y<seuil2:motif+=" Le second critère n’est pas satisfait."
                    if x>=seuil1 and y>=seuil2:motif+=" Les deux seuils sont respectés."
                    opts.append(Option(name,(preuve,),motif))
                bonnes=[o.texte for o in opts[:len(ok)]]
                exp="Il fallait vérifier les deux seuils sur chaque ligne et ne retenir que celles qui satisfont les deux. "+" ".join(f"{o.texte} : {o.motif}" for o in opts)
                def form(q):
                    return replace(q,contexte=p.texte,explication=exp,cle_dossier=p.source,competence="Analyser un tableau")
                yield form(make(en,opts,bonnes,[preuve],5,rng))
                yield form(make(en+" Justifie à partir des valeurs du tableau.",[],[exp],[preuve],5))
                if len(ok)>1:
                    from itertools import combinations
                    choix=[Option(" et ".join(bonnes),(preuve,),exp)]
                    for paire in combinations(opts,2):
                        noms=[o.texte for o in paire]
                        if set(noms)==set(bonnes):
                            continue
                        raison=" ".join(o.motif for o in paire if o.texte not in bonnes)
                        choix.append(Option(" et ".join(noms),(preuve,),raison))
                    yield form(make("Quel ensemble contient exactement les lignes qui satisfont les deux critères : "+crit+" ?",choix,[choix[0].texte],[preuve],5,rng))
                break
            else:
                continue
            break

def cas_conditions(passages,rng):
    """Combine deux règles conditionnelles explicites et distinctes du même passage."""
    from atelier import Extrait, Option, make, propre
    from moteur import lignes_glossaire
    forme=re.compile(r"^(?:si|lorsque|quand)\s+([^,:;!?]{12,145}),\s*(?:alors\s+)?([^,:;!?]{12,180})\.?$",re.I)
    lex=lambda s:set(re.findall(r"\b[a-z]{5,}\b",canon(s)))-{"lorsque","qu’elle","qu’elles","quelle","quelles","pendant","partie","alors"}
    for p in passages:
        regles=[]
        for s in lignes_glossaire(p.texte):
            v=compact(s).strip().rstrip(".")
            m=forme.fullmatch(v)
            if not m or not propre(v) or re.search(r"\b(?:protocole|dose|toxine|souche)\b",v,re.I):
                continue
            if re.match(r"(?:il|elle|ils|elles|ce|cela|ça|ceux-ci)\b",m[2],re.I):
                continue # Pas de sujet implicite qui pourrait changer après reformulation.
            regles.append((m[1],m[2],Extrait("Condition et conséquence",v,p.source)))
            if len(regles)>=8:
                break
        for i,(a,x,px) in enumerate(regles):
            for b,y,py in regles[i+1:]:
                # Même thème, deux effets différents, aucune règle pratiquement identique.
                if canon(a)==canon(b) or canon(x)==canon(y) or not (lex(a+x)&lex(b+y)):
                    continue
                if len(lex(a)^lex(b))<1 or len(lex(x)^lex(y))<2:
                    continue
                preuve=(px,py)
                contexte=f"Deux observations indépendantes doivent être interprétées à partir des règles du cours.\nA : {a}.\nB : {b}."
                cas_a=f"Dans le cas A, {x[:1].lower()+x[1:]}."
                cas_b=f"Dans le cas B, {y[:1].lower()+y[1:]}."
                exp=f"{cas_a} {cas_b} Les deux conclusions s’appuient chacune sur une condition différente."
                o1=Option(cas_a,(px,),f"Le cours associe la condition A à cette conséquence : {x}.")
                o2=Option(cas_b,(py,),f"Le cours associe la condition B à cette conséquence : {y}.")
                o3=Option("On peut permuter les deux conséquences sans changer la lecture du cours.",preuve,"Les conditions ne renvoient pas à la même conséquence. Le cours ne justifie pas leur permutation.")
                o4=Option("Connaître l’observation A suffit pour conclure sur l’observation B.",preuve,"Les observations sont indépendantes : chacune doit être reliée à sa propre condition.")
                def form(q):
                    return replace(q,contexte=contexte,explication=exp,cle_dossier="conditions:"+p.source)
                q="Quelles conclusions les règles du cours permettent-elles de tirer dans les deux cas ?"
                yield form(make(q,[],[exp],preuve,5))
                o5=Option("L’observation A et l’observation B ont la même conséquence.",preuve,"Les deux conséquences rapportées sont distinctes : "+x+" / "+y+".")
                yield form(make(q,[o1,o2,o3,o4,o5],[o1.texte,o2.texte],preuve,5,rng))
                plan=plans([o1,o2],[o3,o4,o5],preuve,exp)
                yield form(make(q+" Choisis le bilan complet.",plan,[plan[0].texte],preuve,5,rng))
                break
            else:
                continue
            break
