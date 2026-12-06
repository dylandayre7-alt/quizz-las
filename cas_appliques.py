"""Questions rédigées d'entraînement ; jamais activées sans preuves du cours."""
from dataclasses import replace
import re

from atelier import Extrait, Option, make, propre
from moteur import canon, compact
from variantes import plans

# Identifiant de notion (commun aux modes), niveau, contexte, question,
# règles obligatoires, deux conclusions exactes et trois erreurs expliquées.
CAS = [
("formation-corps-jaune",2,
 "Après une ovulation, le follicule s’est rompu. Aucune fécondation n’a lieu.",
 "Quelle structure se forme à partir de ce qu’il reste du follicule, puis quel est son devenir ?",
 [r"(?:reste du follicule.{0,80}(?:se transforme|devient) en corps jaune|cellules granuleuse.{0,140}former le corps luteal)",r"(?:pas (?:de )?fecondation.{0,80}(?:luteolyse|degener)|en l.absence de fecondation.{0,50}corps jaune degenere)"],
 ["Le follicule rompu donne naissance au corps jaune.","Sans fécondation, le corps jaune régresse."],
 [("Le follicule rompu redevient un follicule primordial.","Le cours décrit la formation d’un corps jaune, pas un retour au stade primordial."),
  ("Le corps jaune se maintient sans fécondation.","Dans ce scénario, le cours indique sa régression."),
  ("La fécondation est indispensable à la formation du corps jaune.","Sa formation suit la rupture du follicule ; la fécondation intervient dans son devenir.")]),
("role-fsh-croissance",2,
 "Un étudiant attribue à la FSH à la fois la croissance des follicules et le déclenchement de l’ovulation.",
 "Comment corriger son schéma hormonal ?",
 [r"fsh stimule la croissance des follicules|fsh.{0,100}stimule la croissance des follicules",
  r"lh.{0,120}declenche(?:ur|ment)? (?:de )?l.ovulation|lh.{0,75}provoque l.ovulation"],
 ["Associer la FSH à la stimulation de la croissance des follicules.","Associer à la LH le déclenchement de l’ovulation."],
 [("Inverser ces rôles entre FSH et LH.","Dans ces passages, la FSH stimule la croissance et la LH déclenche l’ovulation."),
  ("Attribuer le déclenchement de l’ovulation à la FSH seule.","Le cours attribue ce déclenchement à la LH."),
  ("Retirer à la FSH tout rôle dans la croissance folliculaire.","Le passage associe explicitement la FSH à cette croissance.")]),
("lieu-stock-spermatozoides",2,
 "Un schéma place le stockage tubaire des spermatozoïdes et la fécondation dans la même portion de la trompe.",
 "Quelles annotations permettent de séparer correctement ces deux fonctions ?",
 [r"stockage des spermatozoides.{0,50}isthme|isthme.{0,90}stock(?:e|age) (?:le )?(?:spz|des spermatozoides)",
  r"fecondation (?:a lieu )?(?:au niveau de|dans) l.ampoule"],
 ["Dans la trompe, le stockage est associé à l’isthme.","La fécondation est située dans l’ampoule."],
 [("Le stockage tubaire a lieu dans l’ampoule.","Le cours rattache ce stockage à l’isthme."),
  ("La fécondation a lieu dans l’isthme dans le schéma du cours.","Le cours la situe dans l’ampoule."),
  ("Le pavillon assure le stockage tubaire à la place de l’isthme.","C’est l’isthme que le cours associe au stockage.")]),
("phase-fonctionnelle",2,
 "Deux prélèvements sont comparés : dans l’un, la couche fonctionnelle se détache ; dans l’autre, elle se répare.",
 "Quels moments du cycle distinguent ces deux prélèvements ?",
 [r"phase menstruelle.{0,90}couche fonctionnelle se detache",r"phase proliferative.{0,95}reparation de la couche fonctionnelle"],
 ["Le détachement correspond à la phase menstruelle.","La réparation correspond à la phase proliférative."],
 [("La réparation correspond à la phase menstruelle.","Ce passage décrit le détachement des tissus à cette phase."),
  ("Le détachement caractérise la phase proliférative.","La phase proliférative est celle de la réparation."),
  ("Les deux observations représentent la même étape du cycle.","Le cours distingue une phase de perte et une phase de reconstruction.")]),
("role-tubaire-muscle-plis",2,
 "Sur un dessin de la trompe, les flèches indiquent que les plis accélèrent l’ovocyte et que les contractions le freinent.",
 "Quelles flèches faut-il modifier pour respecter le cours ?",
 [r"peristaltisme.{0,210}propulsent?.{0,55}vers l.uterus",r"plis tubaires ralentissent l.ovocyte"],
 ["Le péristaltisme contribue à propulser l’ovocyte vers l’utérus.","Les plis tubaires ralentissent le déplacement de l’ovocyte."],
 [("Attribuer le freinage aux contractions plutôt qu’aux plis.","Les contractions assurent la propulsion dans le passage cité."),
  ("Indiquer que les deux phénomènes accélèrent l’ovocyte.","L’effet décrit pour les plis est un ralentissement."),
  ("Donner aux plis le rôle du péristaltisme vers l’utérus.","Le cours attribue ce mouvement au péristaltisme.")]),
("compartiment-endocol",2,
 "On compare une sécrétion riche en glycogène à de la glaire cervicale. Un étudiant les rattache à la même muqueuse.",
 "Quelles origines distinguent les sécrétions du cours ?",
 [r"glandes endocervicales.{0,110}produisant la glaire cervicale",r"endom[eè]tre.{0,350}glandes tubuleuses.{0,80}glycogene"],
 ["Les glandes endocervicales produisent la glaire cervicale.","Les glandes de l’endomètre décrites sont associées à la sécrétion de glycogène."],
 [("La glaire provient des glandes de l’endomètre dans cet exemple.","La glaire est rattachée aux glandes endocervicales."),
  ("La sécrétion riche en glycogène permet d’identifier une glande endocervicale dans cet exemple.","Le cours rattache cet exemple aux glandes de l’endomètre."),
  ("Les deux sécrétions désignent donc le même produit glandulaire.","La glaire et le glycogène sont distingués dans ces descriptions.")]),
("localisation-cortex-follicules",2,
 "Sur une coupe d’ovaire, des follicules à plusieurs stades se trouvent en périphérie ; un prélèvement profond est riche en vaisseaux.",
 "Quelle lecture du prélèvement permet de rendre compte des deux observations ?",
 [r"cortex.{0,170}follicules ovariens",r"medullaire.{0,180}vaisseaux"],
 ["La région périphérique riche en follicules correspond au cortex.","Le prélèvement profond et vascularisé correspond à la médullaire."],
 [("Les deux prélèvements représentent le cortex.","Le prélèvement profond correspond à la médullaire."),
  ("Les follicules observés en périphérie identifient la médullaire.","Les follicules sont ici situés dans le cortex."),
  ("Les deux prélèvements représentent la médullaire.","La zone folliculaire périphérique correspond au cortex.")]),
("distinction-meiose",2,
 "Un ovocyte est observé en métaphase II. Un étudiant y voit la preuve que la première division n’a jamais repris.",
 "Quels éléments permettent de réfuter cette interprétation ?",
 [r"lh.{0,65}reprise de la meiose 1",r"meiose 2 commence et se bloque en metaphase"],
 ["La LH participe à la reprise de la première division.","L’arrêt décrit intervient au cours de la seconde division."],
 [("La métaphase II est le stade d’arrêt de la première division.","Elle appartient à la deuxième division."),
  ("L’arrêt de la deuxième division précède la reprise de la première.","Le cours présente ces étapes dans l’ordre inverse."),
  ("Le cours attribue à la LH le maintien du premier blocage.","Le rôle décrit pour la LH est la reprise de la première division.")]),
("deux-glandes-vulvaires",2,
 "Un schéma des organes génitaux externes distingue des glandes vestibulaires majeures et mineures.",
 "Comment légender les deux groupes de glandes ?",
 [r"glandes vestibulaire[s]? majeurs?.{0,90}bartholin",r"mineurs?.{0,50}skene"],
 ["Les glandes de Bartholin sont les glandes vestibulaires majeures.","Les glandes de Skene sont les glandes vestibulaires mineures."],
 [("Placer Bartholin parmi les glandes mineures.","Bartholin correspond au groupe majeur."),
  ("Placer Skene parmi les glandes majeures.","Skene correspond au groupe mineur."),
  ("Utiliser Bartholin pour les deux groupes.","Le cours donne un nom distinct pour chaque groupe.")]),
("phase-croissance",2,
 "Une observation s’étale sur plusieurs mois. Une autre porte sur la sélection d’un follicule dominant pendant un cycle.",
 "Quelles différences expliquent que les deux observations ne décrivent pas la même croissance ?",
 [r"croissance folliculaire basale.{0,120}plusieurs mois.{0,150}independante des hormones",
  r"croissance folliculaire finale.{0,130}dependante des hormones fsh et lh"],
 ["La croissance basale correspond au développement de fond sur plusieurs mois.","La croissance finale est associée à la FSH et à la LH."],
 [("La phase de plusieurs mois correspond à la croissance finale.","La durée de plusieurs mois est associée à la croissance basale."),
  ("La croissance finale est indépendante de la FSH et de la LH.","Les notes rattachent la croissance finale à ces hormones."),
  ("Il n’y a aucune différence de dépendance hormonale entre ces deux phases dans les notes.","Le cours distingue le développement basal de la croissance finale dépendante des hormones.")]),
("indicateurs-epi",2,
 "Une équipe veut dresser un état des lieux un jour donné. Une autre recense les nouveaux cas apparus pendant une période de suivi.",
 "Quel indicateur répond à chaque objectif ?",
 [r"prevalence.{0,65}ind(?:i|ia)cateur stat|prevalence.{0,100}instant",
  r"incidence.{0,165}(?:periode d.observation|nouveaux cas|nvx cas)"],
 ["L’état des lieux à une date donnée relève de la prévalence.","Le recensement des nouveaux cas pendant le suivi relève de l’incidence."],
 [("Employer l’incidence pour le nombre de cas présents sans distinguer leur date d’apparition.","Le cours réserve l’incidence aux nouveaux cas sur une période."),
  ("Employer la prévalence pour isoler les nouveaux cas du suivi.","La prévalence décrit les cas présents, sans distinction d’ancienneté."),
  ("Traiter les deux objectifs comme une même mesure ponctuelle.","Le suivi des nouveaux cas exige une période d’observation.")]),
("methodes-epi",2,
 "Un groupe décrit la répartition d’un problème de santé. Un second cherche quels facteurs sont associés à cette répartition.",
 "Quelles démarches correspondent aux deux objectifs ?",
 [r"descriptive.{0,80}decri[st].{0,40}phenomene",r"analytique.{0,80}determinants"],
 ["La description de la répartition relève de l’épidémiologie descriptive.","La recherche de déterminants relève de l’épidémiologie analytique."],
 [("Les deux objectifs relèvent uniquement de l’épidémiologie descriptive.","Le second objectif vise les déterminants."),
  ("L’étude descriptive vise d’abord à établir les déterminants.","Elle décrit d’abord la répartition du problème."),
  ("L’étude analytique se limite à décrire la répartition.","Elle examine les déterminants selon le cours.")]),
("morbidite-mesures",2,
 "Dans une enquête, les participants déclarent ce qu’ils ressentent. Une autre équipe recueille les cas identifiés par des médecins.",
 "Quelles formes de morbidité ces deux démarches mesurent-elles ?",
 [r"ressenti[e]?.{0,22}enquete de population",r"diagnostique[e]?.{0,23}enquete aupres des medecin"],
 ["L’enquête sur l’état ressenti renseigne la morbidité ressentie.","L’enquête auprès de médecins renseigne la morbidité diagnostiquée."],
 [("Les déclarations des participants suffisent à identifier la morbidité diagnostiquée.","Le cours attribue cette catégorie à l’enquête auprès des médecins."),
  ("Les données des médecins sont ici une mesure directe du ressenti.","Le recueil des diagnostics ne mesure pas directement le ressenti."),
  ("Les deux démarches mesurent donc exactement la même forme de morbidité.","Le cours distingue le recueil du ressenti et le recueil des diagnostics.")]),
("solde-demographie",2,
 "Une commune comptabilise séparément les naissances, décès, arrivées et départs. Le tableau mélange les deux soldes.",
 "Quelles opérations faut-il retenir pour les distinguer ?",
 [r"solde naturel.{0,50}nombre de naissance.{0,20}nombre de deces",r"solde migratoire.{0,90}immigre.{0,25}emigre"],
 ["Le solde naturel se calcule en soustrayant les décès des naissances.","Le solde migratoire se calcule en soustrayant les départs des arrivées."],
 [("Additionner les naissances et les décès pour obtenir le solde naturel.","Il faut effectuer une différence."),
  ("Soustraire les arrivées des départs pour obtenir le solde migratoire.","Cette opération donne le signe opposé au solde défini."),
  ("Utiliser les décès pour corriger le solde migratoire.","Le cours le calcule à partir des entrées et sorties, non des décès.")]),
]


# Un cas d'entraînement et un cas d'examen ne font pas deux questions
# s'ils testent les mêmes liens essentiels.
NOTIONS_COMMUNES={
    "localisation-cortex-follicules":"cas-sources:20",
    "lieu-stock-spermatozoides":"cas-sources:21",
    "role-tubaire-muscle-plis":"cas-sources:22",
    "distinction-meiose":"cas-sources:25",
    "formation-corps-jaune":"cas-sources:26",
    "phase-croissance":"cas-sources:27",
    "compartiment-endocol":"cas-sources:33",
}


def questions_appliquees(passages,rng):
    sources=[(p,compact(p.texte)) for p in passages]
    sources=[(p,brut,canon(brut)) for p,brut in sources if 12<=len(brut)<=1700 and propre(brut)]
    for ident, niveau, contexte, enonce, conditions, bonnes, fausses in CAS:
        refs=[]
        for condition in conditions:
            hits=[(p,brut) for p,brut,norm in sources if re.search(condition,norm)]
            if not hits:
                break
            p,brut=min(hits,key=lambda item:(item[0].source.startswith("Word · paragraphes "),len(item[1])))
            refs.append(Extrait("Passage du cours",brut,p.source))
        if len(refs)!=len(conditions):
            continue
        preuves=tuple(dict.fromkeys(refs))
        exp=" ".join(bonnes)
        bon=[Option(o,preuves,o) for o in bonnes]
        faux=[Option(x,preuves,y) for x,y in fausses]
        def forme(q):
            return replace(q,contexte=contexte,explication=exp,cle_dossier=NOTIONS_COMMUNES.get(ident,"application:"+ident),competence="Appliquer le cours")
        yield forme(make(enonce,[],[exp],preuves,niveau))
        yield forme(make(enonce,bon+faux,bonnes,preuves,niveau,rng))
        synth=plans(bon,faux,preuves,exp)
        yield forme(make(enonce,synth,[synth[0].texte],preuves,niveau,rng))


def sequences_explicites(passages,rng):
    """Met en application une progression seulement si ses trois termes sont explicites."""
    from itertools import permutations
    from moteur import signature, EXCLUSION
    from ancrage import FILTRE
    reg=re.compile(r"^(.{4,76}?)\s+(?:se transforme en|évolue en|passe au stade de|devient)\s+(.{4,68}?)\s*[,]?\s+puis\s+(?:en\s+|au stade de\s+)?(.{4,70})$",re.I)
    vus=set()
    for p in passages[:3000]:
        for ligne in re.split(r"\n+|(?<=[.!?;])\s+(?=[A-ZÀ-Ü])",p.texte):
            l=compact(ligne).strip(" .")
            m=reg.fullmatch(l)
            if not m or not propre(l) or EXCLUSION.search(l) or FILTRE.search(l):
                continue
            if re.search(r"\b(?:plasmide|plasmids?|souche|h[oô]te|réplication|génome|virus|bact[ée]rie|vector|pathogène|milieu|synthèse)\b",l,re.I):
                continue
            etats=[s.strip() for s in m.groups()]
            if any(re.search(r"[:?!(),;/0-9]|\b(?:ou|et|si|sans|ensuite|alors|donc)\b",t,re.I)
                   or t.casefold().split()[0] in {"il","elle","ce","cette","cela","on","puis"}
                   for t in etats):
                continue
            a,b,c=etats
            if len(set(map(canon,etats)))!=3 or any(canon(x) in canon(y) for x in etats for y in etats if x!=y):
                continue
            cle=signature("|".join(etats))
            if cle in vus:
                continue
            vus.add(cle)
            refs=(Extrait("Chronologie",l,p.source),)
            contexte=f"On suit la transformation de « {a} ». Un compte rendu hésite sur l’ordre des stades."
            en="Dans quel ordre faut-il présenter les étapes observées ?"
            exp=f"Le cours place « {b} » après « {a} », puis « {c} »."
            def f(q):
                return replace(q,explication=exp,contexte=contexte,cle_dossier="chronologie:"+cle,competence="Reconstituer une progression")
            ordres=list(permutations(etats))
            o=[Option(" → ".join(t),refs,exp if i==0 else f"Cet ordre ne respecte pas la chronologie. {exp}") for i,t in enumerate(ordres[:5])]
            yield f(make(en,o,[o[0].texte],refs,3,rng))
            m=[
                Option(f"« {b} » est l’étape intermédiaire.",refs,exp),
                Option(f"« {c} » est l’aboutissement de cette progression.",refs,exp),
                Option(f"« {c} » est l’étape intermédiaire.",refs,exp),
                Option(f"La première transition va de « {a} » à « {c} ».",refs,exp),
                Option(f"« {b} » apparaît après « {c} ».",refs,exp),
            ]
            yield f(make("Quelles conclusions respectent la chronologie du cours ?",m,[v.texte for v in m[:2]],refs,3,rng))
            yield f(make(en,[],[exp],refs,3))

CAS.extend([
("densite-personnes-temps",2,
 "Dans une cohorte, certains participants sont suivis deux mois et d’autres six. L’analyse doit tenir compte de cette différence.",
 "Comment construire le dénominateur de la densité d’incidence ?",
 [r"densite d.incidence",r"(?:denominateur.{0,90}personnes temps|accumulation de leur temps de presence)"],
 ["Le dénominateur additionne les durées individuelles de suivi.","Deux personnes suivies pendant des durées différentes ne contribuent pas de la même façon au dénominateur."],
 [("Compter chaque personne une seule fois quel que soit son suivi.","Le dénominateur demandé tient compte du temps de présence."),
  ("Retenir uniquement le temps de présence le plus long.","Il faut cumuler les durées, pas garder la plus longue."),
  ("Utiliser le seul nombre de nouveaux cas comme dénominateur.","Les nouveaux cas ne remplacent pas la somme des personnes-temps.")]),
("standardisation-age",2,
 "Deux régions ont des structures d’âge différentes. Un graphique compare leurs taux de mortalité bruts sans correction.",
 "Quelles modifications faut-il apporter pour comparer les populations à structure d’âge comparable ?",
 [r"standardiser sur l.age",r"standardiser.{0,60}corrections? du desequilibre entre 2 ou plusieurs population"],
 ["Tenir compte des différences de structure d’âge entre les populations.","Utiliser une standardisation sur l’âge pour la comparaison demandée."],
 [("Assimiler les deux structures d’âge parce que les effectifs totaux sont proches.","Des effectifs proches n’établissent pas que les classes d’âge sont distribuées de la même manière."),
  ("Ignorer l’âge si les deux taux sont exprimés dans la même unité.","Une unité identique ne corrige pas un écart de structure."),
  ("Qualifier les taux bruts de standardisés sans changer le calcul.","Le cours décrit une correction, pas un changement d’étiquette.")]),
("donnees-registre",2,
 "Une équipe veut suivre dans le temps tous les événements répondant à une définition dans une zone délimitée, plutôt que mener une enquête ponctuelle.",
 "Quelles caractéristiques rendent un registre adapté à cet objectif ?",
 [r"registre.{0,80}recueil de continu et exhaustif",r"registre.{0,220}populace geographiquement|registre.{0,220}population geographiquement"],
 ["Un registre vise un recueil continu dans le temps.","Il vise un recueil exhaustif des événements définis dans la population délimitée."],
 [("Un registre s’arrête après un seul jour d’observation.","Le recueil est décrit comme continu."),
  ("Une enquête sur un seul petit échantillon constitue automatiquement ce registre.","Le registre décrit vise l’exhaustivité, pas seulement un échantillon."),
  ("La délimitation de la population n’a aucune importance.","La définition du cours rattache le registre à une population délimitée.")]),
("phase-evaluation-publique",2,
 "Un programme de santé fonctionne déjà. Le comité veut savoir s’il doit le maintenir tel quel ou modifier ses actions.",
 "À quelle étape se situe ce travail et comment les résultats seront-ils utilisés ?",
 [r"evaluer les actions entreprises.{0,70}bilan regulier",r"bilan regulier.{0,120}ajustement ou reorientation"],
 ["Cette tâche relève de l’évaluation des actions entreprises.","Le bilan peut conduire à ajuster ou réorienter les actions."],
 [("Remplacer le bilan d’un programme en cours par la seule analyse initiale des besoins.","Le travail décrit porte sur des actions déjà lancées."),
  ("Conclure que l’évaluation interdit toute réorientation.","Le cours prévoit précisément cet usage du bilan."),
  ("Attendre un nouveau lancement pour commencer à évaluer.","Les notes prévoient un bilan régulier pendant le programme.")]),
("comparaison-report-solde",2,
 "Dans une commune fictive, 50 personnes naissent, 62 décèdent, 40 arrivent et 25 partent pendant l’année.",
 "Quel bilan distingue les deux soldes, avec le signe correct ?",
 [r"solde naturel.{0,50}nombre de naissance.{0,20}nombre de deces",r"solde migratoire.{0,90}immigre.{0,25}emigre"],
 ["Le solde naturel est de −12.","Le solde migratoire est de +15."],
 [("Le solde naturel est de +12.","50 − 62 donne −12."),
  ("Le solde migratoire est de −15.","40 − 25 donne +15."),
  ("Le solde naturel est de +15.","+15 est le résultat de la différence entre les arrivées et les départs.")]),
("distinction-natalite-fecondite",2,
 "Deux tableaux partent du même nombre de naissances. Le premier rapporte ces naissances à toute la population ; le second aux femmes en âge de procréer.",
 "Quels taux le chargé d’étude doit-il indiquer dans les deux tableaux ?",
 [r"taux de natalite",r"taux de fecondite general",r"enfant nee? vivant.{0,90}/\s*population totale",r"enfant nee? vivant.{0,90}/\s*nbr de femme en age de procreation"],
 ["Le premier tableau donne le taux de natalité.","Le second donne le taux de fécondité général."],
 [("Le premier tableau donne le taux de fécondité général.","Son dénominateur est toute la population, pas les femmes en âge de procréer."),
  ("Le second tableau donne le taux de natalité.","Son dénominateur est la population des femmes en âge de procréer."),
  ("Les deux tableaux donnent le même taux parce que le numérateur est identique.","Changer de dénominateur change l’indicateur.")]),
("esperance-naissance-age",2,
 "Une personne est déjà âgée de 65 ans et veut savoir ce que mesure l’indicateur d’espérance de vie à son âge.",
 "Quelles distinctions faut-il faire avec l’espérance de vie à la naissance ?",
 [r"esperance de vie a la naissance",r"esperance de vie a un age donne.{0,90}annees restant"],
 ["À 65 ans, l’indicateur porte sur les années restant à vivre à cet âge.","Il ne s’agit pas de l’indicateur calculé au départ de la vie."],
 [("Le résultat compte seulement les années déjà vécues.","Le cours parle des années restant à vivre."),
  ("Utiliser l’espérance de vie à la naissance sans modification comme nombre d’années restantes.","Les deux indicateurs ne commencent pas au même âge."),
  ("Lire le résultat comme une durée certaine pour cette personne.","Le cours présente une moyenne, pas une prédiction individuelle certaine.")]),
])
