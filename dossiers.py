"""Transformations vérifiables de données explicitement présentes dans le cours."""
from dataclasses import dataclass, replace
from decimal import Decimal
import re

from moteur import compact

NIVEAUX_DOSSIER = {
    1: "Repérer un fait utile",
    2: "Appliquer une notion",
    3: "Calculer ou interpréter",
    4: "Comparer ou repérer une erreur",
    5: "Croiser les données et défendre une conclusion",
}

N = r"\d+(?:[.,]\d+)?"
VACHE = re.compile(
    rf"the interval between two calvings of a cow is ({N}) days shorter than average and the "
    rf"heritability is ({N})\s*\(({N})%\),? only ({N}) days? would be explained by genetic factors", re.I
)
TAILLE = re.compile(
    rf"an individual is ({N}) cm taller than average and the heritability is ({N})\s*\(({N})%\),? "
    rf"approximately ({N}) cm will be explained by genetic factors,? and ({N}) cm by other unknown factors", re.I
)

@dataclass(frozen=True)
class Donnee:
    ecart: Decimal
    taux: Decimal
    part: Decimal
    brut: str
    source: str
    sujet: str
    unite: str

def pars(s):
    return Decimal(s.replace(",", "."))

def fr(n):
    return format(n.normalize(),"f").replace(".",",")

def lire_cas_numeriques(passages):
    tailles=[];velages=[]
    for p in passages:
        txt=compact(p.texte)
        for reg, pool, sujet, unite in (
            (VACHE,velages,"intervalle entre deux vêlages","jour"),
            (TAILLE,tailles,"taille","cm"),
        ):
            for m in reg.finditer(txt):
                ecart,taux,pct,part=map(pars,m.groups()[:4])
                if not (0<taux<1 and taux*100==pct and ecart*taux==part and ecart>0):
                    continue
                if reg==TAILLE and pars(m[5])+part!=ecart:
                    continue
                pool.append(Donnee(ecart,taux,part,m[0],p.source,sujet,unite))
    return tailles,velages

def questions_dossiers(passages,rng):
    # Imports internes : le moteur décide du format et assure la provenance.
    from atelier import Extrait, Option, make, propre
    tailles,velages=lire_cas_numeriques(passages)
    for d in velages:
        if not propre(d.brut):
            continue
        p=Extrait(d.sujet,d.brut,d.source)
        a,b,v=fr(d.ecart),fr(d.taux),fr(d.part)
        c=f"Chez une vache, l’intervalle entre deux vêlages est inférieur de {a} jours à la moyenne du troupeau. Dans l’exemple du cours, l’héritabilité au sens étroit de ce caractère est de {b}."
        def formuler(q, explication, competence, racine):
            return replace(q,explication=explication,contexte=c,competence=competence,cle_dossier=racine)
        racine=d.source+":heritabilite"
        repere="Le coefficient d’héritabilité caractérise le caractère dans l’exemple. Il ne faut pas le confondre avec l’écart mesuré chez la vache."
        question="Quelle donnée est le coefficient d’héritabilité à utiliser dans cet exemple ?"
        labels=[
            Option(f"{b} (sans unité)",(p,),repere),
            Option(f"{a} jours",(p,),"C’est l’écart observé, pas un coefficient d’héritabilité."),
            Option(f"–{a} jours",(p,),"C’est l’écart observé exprimé avec un signe, pas un coefficient."),
            Option(f"{v} jour(s) d’écart expliqué",(p,),"Cette valeur est le résultat du calcul, pas le coefficient."),
            Option(f"{b} jours",(p,),"L’héritabilité n’est pas exprimée en jours."),
        ]
        yield formuler(make(question,labels,[labels[0].texte],[p],1,rng),repere,"Lecture des données",racine)
        yield formuler(make(question,[],[b],[p],1),repere,"Lecture des données",racine)
        valeurs=list(dict.fromkeys([d.part,d.ecart,d.part*10,d.ecart-d.part]))
        bonnes=f"{v} jour" if d.part<=1 else f"{v} jours"
        def quantite(x):
            return f"{fr(x)} jour" if x<=1 else f"{fr(x)} jours"
        just=f"On applique l’héritabilité à l’écart observé dans l’exemple : {a} × {b} = {bonnes}. Ce n’est ni l’écart total, ni sa part restante."
        q="Dans cet exemple, quelle part de l’écart est attribuée aux facteurs génétiques additifs ?"
        yield formuler(make(q,[],[bonnes],[p],3),just,"Application numérique",racine)
        opts=[Option(quantite(x),(p,),just if x==d.part else (
            "C’est l’écart observé total, avant de calculer sa part additive." if x==d.ecart else
            "C’est la part qui reste après avoir retranché la contribution additive estimée." if x==d.ecart-d.part else
            "Ce résultat décale la virgule : reprends le produit de l’écart par l’héritabilité.")) for x in valeurs]
        if -d.part not in valeurs:
            opts.append(Option(quantite(-d.part),(p,),"L’énoncé demande la grandeur de la part de l’écart, pas un écart signé."))
        if len(opts)>=5:
            yield formuler(make(q,opts,[bonnes],[p],3,rng),just,"Application numérique",racine)

        # Expliquer une erreur est un autre travail que recalculer la réponse.
        for t in tailles:
            if not propre(t.brut):
                continue
            pt=Extrait(t.sujet,t.brut,t.source)
            if t.source!=d.source:
                continue
            taille=f" Dans un autre exemple du même cours, un individu dépasse la taille moyenne de {fr(t.ecart)} cm et l’héritabilité est de {fr(t.taux)}."
            p2=(p,pt)
            haut=f"Dans le modèle de ces exemples, la part additive est estimée à {bonnes} pour le vêlage et à {fr(t.part)} cm pour la taille. L’héritabilité n’est pas une quantité en jours ou en centimètres, et l’exemple de taille ne donne pas les causes précises de l’écart restant."
            q4="Un étudiant attribue à l’alimentation toute la part non expliquée de l’écart chez la vache. Pourquoi les données ne permettent-elles pas cette conclusion ?"
            r4="Le calcul donne la part additive estimée. Il ne permet pas d’identifier la cause du reste de l’écart."
            yield formuler(make(q4,[],[r4],p2,4),haut,"Interprétation d’une limite",racine)
            opts4=[
                Option(r4,p2,haut),
                Option("Toute la part qui reste correspond à l’alimentation.",p2,"Le calcul fournit une estimation de la part additive, pas la cause du reste."),
                Option("La part restante correspond nécessairement à de la dominance.",p2,"Le document ne répartit pas les causes possibles de la part restante."),
                Option("La part restante indique à elle seule quel facteur non génétique a agi.",p2,"Le calcul ne permet pas d’identifier la cause du résidu."),
                Option("L’écart total et sa composante additive désignent la même quantité dans cet exemple.",p2,"Le cours distingue l’écart mesuré et la part additive estimée."),
            ]
            yield formuler(make("Quelle critique est la mieux justifiée lorsqu’un étudiant attribue à l’alimentation toute la part non expliquée ?",opts4,[r4],p2,4,rng),haut,"Interprétation d’une limite",racine)
            r5=f"Vêlage : {bonnes}. Taille : {fr(t.part)} cm. La part résiduelle ne peut pas être attribuée à une cause précise à partir de ces données."
            en="Calcule la part additive de chaque écart. Puis indique si ces données permettent d’attribuer tous les écarts restants à l’alimentation. Justifie."
            yield replace(formuler(make(en,[],[r5],p2,5),haut,"Calcul et justification",racine),contexte=c+taille)
            val=f"Les parts additives estimées sont de {bonnes} et {fr(t.part)} cm."
            variantes=[
              Option(val,p2,f"Les valeurs s’obtiennent en multipliant chaque écart par son héritabilité : {a} × {b} et {fr(t.ecart)} × {fr(t.taux)}."),
              Option("Le reste des écarts ne peut pas être attribué à l’alimentation avec les seules données fournies.",p2,"Le modèle quantifie la part additive mais ne nomme pas les causes des écarts résiduels."),
              Option(f"La part additive est de {a} jours pour le vêlage et de {fr(t.ecart)} cm pour la taille.",p2,"Ce sont les écarts observés entiers, pas leurs parts additives."),
              Option("Le coefficient d’héritabilité peut être comparé directement à un écart exprimé en jours ou en centimètres.",p2,"L’héritabilité est un coefficient sans unité, contrairement à un écart mesuré."),
              Option("Le reste des écarts peut être attribué à l’alimentation seule.",p2,"L’exemple n’identifie aucune cause particulière pour la part restante."),
            ]
            yield replace(formuler(make("Quelles conclusions une équipe peut-elle défendre à partir de ces deux exemples ?",variantes,[o.texte for o in variantes[:2]],p2,5,rng),haut,"Calcul et jugement",racine),contexte=c+taille)
            uniques=[
                Option("Multiplier séparément chaque écart par son héritabilité, puis s’abstenir d’attribuer le reste à une cause unique.",p2,haut),
                Option("Prendre les écarts observés comme les parts additives, puis attribuer la différence à l’environnement.",p2,"L’écart observé n’est pas la part additive."),
                Option("Utiliser le taux d’héritabilité du premier exemple pour les deux écarts.",p2,"Les exemples indiquent des coefficients différents, propres à chaque caractère dans son cas."),
                Option("Convertir chaque héritabilité en pourcentage, puis l’interpréter directement comme un écart.",p2,"Un pourcentage peut multiplier une mesure mais n’est pas une mesure en jours ni en centimètres."),
                Option("Multiplier chaque écart par son héritabilité, puis exprimer la part du vêlage en centimètres et celle de la taille en jours.",p2,"Chaque part additive conserve l’unité de son propre écart initial."),
            ]
            yield replace(formuler(make("Quelle démarche permet de comparer correctement les deux exemples sans surinterpréter les résultats ?",uniques,[uniques[0].texte],p2,5,rng),haut,"Choix d’une démarche",racine),contexte=c+taille)
            break

def questions_strategie(passages,rng):
    from atelier import Extrait, Option, make, propre
    def ancre(titre, groupes):
        for p in passages:
            txt=compact(p.texte)
            hits=[]
            for pat in groupes:
                m=re.search(pat,txt,re.I)
                if not m:
                    break
                hits.append(m[0])
            else:
                if all(propre(x) for x in hits):
                    return Extrait(titre,"\n".join(hits),p.source)
        return None

    base=ancre("Sélection sur descendance",(
        r"Selection based on offspring \(progeny test concept\)",
        r"High levels of precision are possible",
        r"It is possible to have indexes for phenotypes not observed in the breeding animal \(dairy bulls\)",
        r"Late and expensive",
    ))
    adn=ancre("Sélection génomique",(
        r"Advantages of genomic selection",r"Based on a DNA sample",
        r"Available from birth",r"Do not wait until the animal is productive",
    ))
    precision=ancre("Précision des valeurs génétiques",(
        r"Factors influencing the accuracy of breeding values",
        r"Accuracy of phenotypes",r"Volume of data",
        r"Direct measurements or measurements on related animals",
    ))
    if not base:
        return
    contexte="Un élevage veut comparer des taureaux sur un caractère laitier non mesurable chez eux. Il peut attendre et accepte une évaluation coûteuse si elle peut améliorer la précision."
    def habille(q,contexte,cle,exp):
        return replace(q,contexte=contexte,cle_dossier=cle,explication=exp)
    why="La sélection sur descendance utilise les performances des descendants pour évaluer un caractère non observable chez le taureau. Le cours souligne le potentiel de précision, mais aussi le délai et le coût."
    q="Quelle stratégie du cours répond le mieux à ces contraintes ?"
    opts=[
        Option("Sélection sur descendance",(base,),why),
        Option("Sélection sur les performances propres du taureau",(base,),"Ces performances ne fournissent pas cette mesure laitière chez le taureau."),
        Option("Renoncer à évaluer le caractère puisqu’il n’est pas observé chez le taureau",(base,),"Le cours explique qu’un indice est justement possible pour un caractère non observé chez le reproducteur."),
    ]
    yield habille(make(q,opts,[opts[0].texte],[base],2,rng),contexte,"evaluation-taureaux",why)
    yield habille(make(q,[],[opts[0].texte],[base],2),contexte,"evaluation-taureaux",why)
    if not adn:
        return
    proofs=(base,adn)
    contexte="Un élevage veut sélectionner ses taureaux pour des caractères laitiers le plus tôt possible, sans attendre les performances des descendants. Un échantillon d’ADN est disponible peu après la naissance."
    exp="Le cours indique que l’information génomique est disponible dès la naissance à partir d’un échantillon d’ADN. Le test sur descendance demande d’attendre et revient plus cher."
    opts=[
        Option("Privilégier la sélection génomique pour la décision précoce.",proofs,exp),
        Option("Attendre le test sur descendance pour respecter la contrainte de décision précoce.",proofs,"Le test sur descendance peut être précis mais il est tardif, ce qui contredit la contrainte."),
        Option("Attendre une mesure de la production laitière propre du taureau.",proofs,"Le caractère n’est pas observé chez le reproducteur dans l’exemple du cours."),
    ]
    yield habille(make("Quelle décision répond aux contraintes de cet élevage ?",opts,[opts[0].texte],proofs,4,rng),contexte,"selection-precoce",exp)
    yield habille(make("Choisis une stratégie et explique pourquoi l’autre est moins adaptée au calendrier.",[],["Utiliser la sélection génomique. L’ADN est disponible dès la naissance, alors que le test sur descendance est tardif."],proofs,4),contexte,"selection-precoce",exp)
    if not precision:
        return
    p3=(base,adn,precision)
    contexte="Un centre veut présélectionner ses taureaux dès la naissance pour un caractère laitier, puis améliorer la précision des évaluations. Il dispose d’échantillons d’ADN et peut recueillir des mesures chez les descendants. Un collègue affirme que le seul fait de disposer d’ADN rend la précision indépendante de la qualité des mesures."
    exp="L’ADN permet la présélection dès la naissance. Les mesures sur des apparentés sont pertinentes pour un caractère non observé chez le mâle et le cours cite la qualité des phénotypes et le volume de données parmi les facteurs de précision : disposer d’ADN ne suffit pas pour garantir une valeur précise."
    opts=[
        Option("Utiliser l’ADN pour la présélection sans attendre les résultats de descendance.",(adn,), "L’information génomique est disponible dès la naissance."),
        Option("Recueillir des phénotypes fiables chez les descendants pour l’évaluation ultérieure.",(base,precision),"Le caractère non observable chez le mâle peut être étudié via ses descendants et la précision dépend notamment des phénotypes."),
        Option("Supprimer le recueil de phénotypes, puisque la présence d’ADN garantit la précision.",(adn,precision),"Le cours ne dit pas cela : il cite la qualité des phénotypes et le volume de données."),
        Option("Attendre les performances des descendants avant toute présélection pour respecter l’objectif de décision à la naissance.",(base,adn),"Le calendrier d’un test de descendance ne correspond pas à une présélection dès la naissance."),
        Option("Déclarer que la qualité des mesures prises chez les descendants ne peut pas influencer l’évaluation.",(precision,),"La qualité des phénotypes fait partie des éléments dont dépend la précision."),
    ]
    yield habille(make("Quelles décisions répondent aux deux objectifs sans accepter l’affirmation du collègue ?",opts,[o.texte for o in opts[:2]],p3,5,rng),contexte,"plan-deux-etapes",exp)
    yield habille(make("Propose un plan en deux étapes. Explique pourquoi tu ne peux pas garantir la précision à partir de l’ADN seul.",[],[exp],p3,5),contexte,"plan-deux-etapes",exp)
    plans=(
        ("Présélectionner par l’ADN, puis améliorer les évaluations avec des phénotypes fiables chez les descendants.",exp),
        ("Attendre le test sur descendance puis prendre la première décision à la naissance.","Le test sur descendance est tardif."),
        ("Présélectionner par l’ADN et abandonner le recueil des phénotypes.","La qualité des phénotypes et le volume de données influencent la précision."),
        ("Présélectionner par une mesure de lactation chez le taureau puis confirmer par l’ADN.","Le cours présente justement un caractère non observable chez le taureau."),
        ("Présélectionner par l’ADN, puis écarter les mesures des descendants au motif qu’elles ne jouent aucun rôle dans la précision.","Le cours rattache la précision à la qualité des phénotypes."),
    )
    opts=[Option(texte,p3,motif) for texte,motif in plans]
    yield habille(make("Quel plan répond le mieux aux deux objectifs du centre ?",opts,[opts[0].texte],p3,5,rng),contexte,"plan-deux-etapes",exp)

def noter_dossier(answers,q):
    """Note uniquement un calcul court non ambigu ; ne note pas une justification au mot-clé."""
    from examen import Correction
    if not answers or q.competence!="Application numérique":
        return None
    cherche=re.fullmatch(rf"\s*({N})\s*(j(?:ours?)?)\.?\s*",answers[0],re.I)
    attendu=re.fullmatch(rf"\s*({N}) jours?\s*",q.reponses[0],re.I)
    if not (cherche and attendu):
        return None
    if pars(cherche[1])==pars(attendu[1]):
        return Correction("Correct",("La valeur et l’unité concordent avec le calcul attendu.",),1)
    return Correction("Incorrect",("Le résultat numérique diffère du calcul attendu. Reprends le produit de l’écart par le coefficient.",),0)
