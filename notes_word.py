"""Construit des QCM à partir de notes Word structurées ou télégraphiques."""
from collections import Counter
from dataclasses import dataclass, replace
from itertools import combinations
import re

from ancrage import FILTRE, DOUTE, extraire, mots
from atelier import Extrait, Option, make, propre
from moteur import EXCLUSION, canon, compact, signature

ENTREE = re.compile(r"^\s*[•◦▪–-]?\s*(.{3,90}?)\s*(?::|(?<!<)=(?!=)|->|→|⇒)\s*(.+)$")
SUITE = re.compile(r"^(.{3,78})\s*(?::|=)\s*$")
NOUVELLE_PHRASE = re.compile(r"(?<=[.!?;])\s+(?=[A-ZÀ-Ü«])")
POSITION = re.compile(r"^Word · paragraphe (\d+)$")
META = re.compile(r"^(?:(?:les?|la|des?|du|un|une|l[’'])\s*)?(?:chapitre|objectifs?|attention|remarque|quel(?:le)?s?|quand|comment|pour une|il existe|exemples?|conclusions?|résultats?|source|figure|schéma|titre|note|(?:il|elle|ils|elles|ce|cette|cela|ça|on|nous|vous)\b)(?:\b|$)",re.I)
STYLE = re.compile(r"\b(?:voir (?:slide|schéma)|à compléter|todo|blabla|miam|etc|truc)\b",re.I)
SENSITIVE = re.compile(r"\b(?:infection|infectieu\w*|virus|viral\w*|bact[ée]ri\w*|souches?|transmission|transmis\w*|toxines?|a[ée]rosols?|parasites?|plasmides?|mutations?|vectors?|vecteurs?|r[ée]plication|pathog[èe]nes?|[ée]pid[ée]mies?)\b",re.I)
STOP_LAST = re.compile(r"\b(?:de|des|du|un|une|et|ou|à|pour|le|la|les|par|avec|sans|the|of|and|or|for|by|in|to)\s*$",re.I)
DIMENSIONS = (
    (r"\b(?:indicateur|taux|indice|frequence|proportion|mortalite|morbidite|incidence|prevalence|solde|esperance)\b","mesure"),
    (r"\b(?:enquete|questionnaire|registre|observation|echantillon|etude|recueil|sondage)\b","information"),
    (r"\b(?:phase|etape|stade|cycle|transition|seuil|debut)\b","temps"),
)


@dataclass(frozen=True)
class Carte:
    nom: str
    indice: str
    preuve: Extrait
    position: int
    groupe: str


def cle(s):
    return re.sub(r"^(?:(?:le|la|les|un|une|des|the|a|an)\s+|l[’'])", "",canon(compact(s)))


def genre(nom, texte):
    for mot, cat in DIMENSIONS:
        if re.search(mot,canon(nom)):
            return cat
    for mot, cat in DIMENSIONS:
        if re.search(mot,canon(texte)):
            return cat
    return ""


def indice(s):
    # Le premier segment doit être autonome. On ne coupe jamais en milieu de phrase.
    return NOUVELLE_PHRASE.split(s,1)[0].strip().rstrip(" .;:")


def valide_nom(s):
    return (3<=len(s)<=73 and 1<=len(s.split())<=10 and any(c.isalpha() for c in s)
            and not re.search(r"[,!?;/=]|\d|(?:->|→|⇒)|\b(?:qui|dont)\b",s,re.I)
            and not s[0].isdigit() and not META.search(s)
            and not STOP_LAST.search(s) and len(cle(s))>=3)


def cartes_word(passages):
    sources = [p for p in passages if p.source.startswith("Word · ") and not
               p.source.startswith(("Word · paragraphes ","Word · tableau"))]
    cartes=[]
    def ajoute(nom,desc,preuves,rang,groupe=""):
        nom=nom.strip(" .:;–-")
        desc=indice(desc)
        original=preuves.preuve
        if not (valide_nom(nom)
                and 17<=len(desc)<=255 and len(desc.split())>=3
                and len(mots(desc))>=2 and not STOP_LAST.search(desc)
                and not (FILTRE.search(original) or EXCLUSION.search(original) or SENSITIVE.search(original)
                         or DOUTE.search(desc) or STYLE.search(desc) or "?" in desc)
                and not re.search(r"^\s*[+-]?\d+(?:[.,]\d+)?\s*%?\s*$",desc)
                and not re.search(r"(?<!\w)"+re.escape(cle(nom))+r"(?!\w)",canon(desc))
                and propre(desc)):
            return
        cartes.append(Carte(nom,desc,replace(preuves,notion=nom),rang,groupe or genre(nom,desc)))
    for i,p in enumerate(sources[:2500]):
        contenu=compact(p.texte)
        if not contenu or len(contenu)>1800:
            continue
        parties=p.texte.splitlines() if "\n" in p.texte else [contenu]
        for ligne in parties[:18]:
            ligne=compact(ligne)
            m=ENTREE.fullmatch(ligne)
            if m:
                desc=m[2].lstrip(" :=")
                # En particulier, ne pas déduire une relation d'en-têtes imbriqués.
                if desc and not ENTREE.fullmatch(indice(desc)):
                    ajoute(m[1],desc,Extrait(m[1],ligne,p.source),i)
        lisible=SUITE.fullmatch(contenu)
        if lisible and i+1<len(sources):
            nxt=sources[i+1]
            num, nr=POSITION.fullmatch(p.source),POSITION.fullmatch(nxt.source)
            val=compact(nxt.texte)
            # Une définition séparée du libellé est prise avec son vrai paragraphe.
            # Impose l'adjacence et un signal fort (formule écrite après « = »).
            if num and nr and int(nr[1])==int(num[1])+1 and contenu.endswith("=") and "/" in val:
                ajoute(lisible[1],val,Extrait(lisible[1],contenu+"\n"+val,
                    f"{p.source} + {nxt.source}"),i)
    # Les phrases classiques participent aussi aux comparaisons avec les fiches.
    for r in extraire(sources[:2500]):
        if r.famille in {"definition","fonction","composition","action"}:
            ajoute(r.sujet,r.objet,r.preuve,r.rang,genre(r.sujet,r.objet))
    # Ne pas utiliser une étiquette qui désigne plusieurs passages incompatibles.
    noms={}
    for c in cartes:
        noms.setdefault(cle(c.nom),[]).append(c)
    result=[]
    for cs in noms.values():
        bruts={canon(c.indice) for c in cs}
        if len(bruts)==1:
            result.append(cs[0])
            continue
        # Un même indice peut être répété, avec ou sans précision en fin de phrase.
        if any(all(v==canon(c.indice) or v.startswith(canon(c.indice)+" ") for v in bruts) for c in cs):
            result.append(min(cs,key=lambda c:len(c.indice)))
    return sorted(result,key=lambda c:c.position)[:350]


def distinct(a,b):
    x,y=canon(a.indice),canon(b.indice)
    return x not in y and y not in x and not (
        cle(a.nom) in y or cle(b.nom) in x
    ) and not (mots(x)<=mots(y) or mots(y)<=mots(x))


def proximite(a,b):
    commun=len(mots(a.nom+" "+a.indice)&mots(b.nom+" "+b.indice))
    if a.groupe and a.groupe==b.groupe:
        return 12+commun
    if abs(a.position-b.position)<=7 and commun>=1:
        return 5+commun
    if commun>=2:
        return commun
    return 0


def questions_word(passages,rng):
    cards=cartes_word(passages)
    if len(cards)<2:
        return
    essais=set()
    deja=Counter()
    for a in cards:
        proches=[b for b in cards if b!=a and distinct(a,b) and proximite(a,b)]
        proches.sort(key=lambda b:(-proximite(a,b),abs(a.position-b.position)))
        if len(proches)>=4:
            en=f"Un étudiant doit retrouver la notion à laquelle ses notes rattachent cette description : « {a.indice} ». Quelle étiquette doit-il utiliser ?"
            exp=f"Le passage attribue cette description à « {a.nom} »."
            refs=(a.preuve,)
            opts=[Option(a.nom,refs,exp)]
            opts.extend(Option(b.nom,(a.preuve,b.preuve),f"Dans les notes, « {b.nom} » est associé à « {b.indice} » et non à la description demandée.") for b in proches[:4])
            q=make(en,opts,[a.nom],refs,1,rng)
            yield replace(q,explication=exp,cle_dossier="word-fiche:"+signature(cle(a.nom)),competence="Identifier l’information utile")
        for b in proches[:12]:
            pa,pb=a.preuve,b.preuve
            tiers=next((c for c in proches if c!=b and distinct(b,c) and proximite(b,c)),None)
            if tiers is None or deja[cle(a.nom)]>=2 or deja[cle(b.nom)]>=2:
                continue
            paire=tuple(sorted((cle(a.nom),cle(b.nom))))
            if paire in essais:
                continue
            essais.add(paire)
            deja.update(paire)
            pc=tiers.preuve
            contexte=(f"Deux fiches ont perdu leur étiquette. La fiche A indique : « {a.indice} ». "
                      f"La fiche B indique : « {b.indice} ».")
            exp=f"Le passage sur « {a.nom} » justifie la fiche A ; le passage sur « {b.nom} » justifie la fiche B."
            preuves=(pa,pb)
            ca=Option(f"Fiche A : {a.nom}",(pa,),f"A reprend la description donnée pour « {a.nom} ».")
            cb=Option(f"Fiche B : {b.nom}",(pb,),f"B reprend la description donnée pour « {b.nom} ».")
            swaps=[
                Option(f"Fiche A : {b.nom}",preuves,f"« {b.nom} » décrit la fiche B."),
                Option(f"Fiche B : {a.nom}",preuves,f"« {a.nom} » décrit la fiche A."),
                Option(f"Fiche B : {tiers.nom}",(pb,pc),f"« {tiers.nom} » décrit un autre passage : « {tiers.indice} »."),
            ]
            def form(q):
                return replace(q,contexte=contexte,explication=exp,
                    cle_dossier="word-paire:"+signature("|".join(paire)),competence="Distinguer deux notions proches")
            en="Quelles attributions restituent correctement les descriptions du cours ?"
            yield form(make(en,[ca,cb,*swaps],[ca.texte,cb.texte],preuves,2,rng))
            parcours=[
                (a,b,exp,preuves),
                (b,a,"Les descriptions A et B ont été interverties.",preuves),
                (b,tiers,swaps[0].motif+" "+swaps[2].motif,(pa,pb,pc)),
                (tiers,a,f"« {tiers.nom} » ne décrit pas A. De plus, « {a.nom} » décrit A, pas B.",(pa,pb,pc)),
                (a,tiers,swaps[2].motif,(pb,pc)),
            ]
            opts=[Option(f"A : {x.nom} ; B : {y.nom}",ev,motif) for x,y,motif,ev in parcours]
            yield form(make("Quel classement restitue correctement les deux fiches ?",opts,[opts[0].texte],preuves,2,rng))
            # Les énoncés génériques sont variés aussi après normalisation dans le sélecteur.
            # Les intitulés visibles ne révèlent pas l'appariement.
            q=f"Retrouve les étiquettes « {b.nom} » et « {a.nom} » et justifie chaque attribution."
            yield form(make(q,[],[exp],preuves,2))


FORMULE = re.compile(r"^([^/*]{12,115})/([^/*]{12,115})\*\s*(1000|100|10000)\s*$")

def questions_ratios(passages,rng):
    """Un cas de calcul n'est créé que si les deux formules sont écrites dans les notes."""
    cards=cartes_word(passages)
    ratios=[]
    for c in cards:
        m=FORMULE.fullmatch(c.indice)
        if m and c.groupe=="mesure":
            ratios.append((c,*[x.strip() for x in m.groups()]))
    for p,q in list(combinations(ratios,2))[:15]:
        a,na,da,unit_a=p
        b,nb,db,unit_b=q
        if canon(na)!=canon(nb) or canon(da)==canon(db) or unit_a!=unit_b:
            continue
        if re.search(r"\b(?:et|ou|hors|sans|pond[ée]r\w*)\b",da+" "+db,re.I):
            continue
        preuves=(a.preuve,b.preuve)
        f=int(unit_a)
        n,d1,d2=18,900,300
        x,y=n*f//d1,n*f//d2
        contexte=(f"Deux rapports comparent « {a.nom} » et « {b.nom} » sur des données fictives. "
                  f"Le numérateur commun vaut {n}. Les dénominateurs disponibles sont {d1} (« {da} ») et {d2} (« {db} »). "
                  "Un collègue propose de réutiliser le même dénominateur pour les deux rapports.")
        exp=(f"Pour « {a.nom} », il faut utiliser {d1} : {n} ÷ {d1} × {f} = {x}. "
             f"Pour « {b.nom} », il faut utiliser {d2} : {n} ÷ {d2} × {f} = {y}. "
             "La différence vient du dénominateur, pas du nombre commun au numérateur.")
        def construit(q):
            return replace(q,contexte=contexte,explication=exp,cle_dossier="word-ratio:"+signature(cle(a.nom)+"|"+cle(b.nom)),competence="Calculer et contrôler le choix du dénominateur")
        vals=[
            Option(f"{a.nom} : {x} ; {b.nom} : {y}",preuves,exp),
            Option(f"{a.nom} : {y} ; {b.nom} : {x}",preuves,"Les dénominateurs ont été intervertis."),
            Option(f"{a.nom} : {x} ; {b.nom} : {x}",preuves,f"Utiliser {d1} pour le second indicateur contredit la seconde formule."),
            Option(f"{a.nom} : {y} ; {b.nom} : {y}",preuves,f"Utiliser {d2} pour le premier indicateur contredit la première formule."),
            Option(f"{a.nom} : {n} ; {b.nom} : {n}",preuves,"Les nombres donnés correspondent au numérateur seul ; il manque le calcul des rapports."),
        ]
        en="Quels résultats permettent de vérifier et, si nécessaire, de corriger les deux rapports ?"
        yield construit(make(en,vals,[vals[0].texte],preuves,5,rng))
        mult=[
            Option(f"{a.nom} : {n} ÷ {d1} × {f} = {x}",(a.preuve,),f"La première formule utilise le dénominateur « {da} »."),
            Option(f"{b.nom} : {n} ÷ {d2} × {f} = {y}",(b.preuve,),f"La seconde formule utilise le dénominateur « {db} »."),
            Option(f"{a.nom} : {n} ÷ {d2} × {f} = {y}",preuves,"Ce dénominateur est celui de l’autre indicateur."),
            Option(f"{b.nom} : {n} ÷ {d1} × {f} = {x}",preuves,"Ce dénominateur est celui de l’autre indicateur."),
            Option("Il suffit de reprendre le numérateur commun comme résultat dans les deux rapports.",preuves,"Chacune des formules demande de diviser, puis d’appliquer le facteur d’échelle."),
        ]
        yield construit(make(en,mult,[o.texte for o in mult[:2]],preuves,5,rng))
        yield construit(make(en+" Justifie tes dénominateurs et montre les calculs.",[],[exp],preuves,5))
