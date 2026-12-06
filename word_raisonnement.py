"""Constructions générales à partir de relations et de tableaux explicitement documentés."""
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from decimal import Decimal
from itertools import combinations
import re

from ancrage import extraire, FILTRE, DOUTE, label, mots
from atelier import Extrait, Option, make, propre
from moteur import EXCLUSION, canon, compact, signature
from variantes import plans

# N'exploite pas de données opératoires ou de consignes ambiguës.
EXCLUS = re.compile(r"\b(?:protocole|posologie|antibiotique|concentrations?|administrer|toxic[io]\w*|culture|virulen\w*|infection|infectieu\w*|transmission|propagation|pathog[èe]ne|virus|souches?|vecteurs?|plasmides?|a[ée]rosols?|incub\w*|ing[ée]nierie|r[ée]plication|toxines?|traitements?)\b",re.I)
RACINE = re.compile(r"^Word · (?:paragraphe|tableau|encadré) \d+$")
FRAGMENT = re.compile(r"^(?:voir|notamment|par |vers |pour |lors de |dans |selon |et |ou |mais |puis |chez |comme |avec |suite à |sans |en raison de )",re.I)
COUPURE = re.compile(r"\s*(?::|(?<!<)=(?!=)|->|→)\s*")
AFFIRM = re.compile(r"^(.{3,78}?) (désigne|correspond à|représente|mesure|exprime|indique|comprend|contient|décrit|regroupe|quantifie|se calcule (?:en|par)|permet de|sert à|maintient|fixe|unit|relie|stabilise|assure|renforce|coiffe|délimite|protège|est (?:la|le|une?|l[’'])) (.{9,145})$",re.I)
UNITE = re.compile(r"\b(?:cm|km|mm|mètres?|secondes?|minutes?|heures?|jours?|semaines?|mois|années?|points?|litres?|watts?|joules?|calories?)\b|%")
ROLES = {
 "désigne":"définition","correspond à":"définition","représente":"définition",
 "est la":"définition","est le":"définition","est une":"définition","est un":"définition","est l’":"définition","est l'":"définition",
 "mesure":"mesure","exprime":"mesure","indique":"mesure","quantifie":"mesure","se calcule par":"mesure","se calcule en":"mesure",
 "comprend":"composition","contient":"composition","regroupe":"composition",
 "permet de":"rôle","sert à":"rôle","décrit":"rôle",
 **dict.fromkeys(("maintient","fixe","unit","relie","stabilise","assure","renforce","coiffe","délimite","protège"),"action explicite"),
}
REPERE = re.compile(r"\b(?:mesure|taux|rapport|indice|durée|densité|proportion|moyenne|fréquence|variation|coefficient|paramètre|pourcentage)\b",re.I)
PROBLEME = re.compile(r"\b(?:chapitre|introduction|objectif|résumé|conclusion|généralités|cycle hormonal|note|exemple|figure|tableau|résultats|section)\b",re.I)


@dataclass(frozen=True)
class Enonce:
    sujet: str
    predicat: str
    detail: str
    famille: str
    preuve: Extrait
    rang: int
    ordre: int


def ok(t):
    return not any(x.search(t) for x in (EXCLUS,EXCLUSION,FILTRE,DOUTE)) and propre(t)


def normal(t):
    return re.sub(r"\s+"," ",canon(t).replace("’","'")).strip(" .;")


def phrase(t):
    return t.strip(" .;")+"."


def joint(verbe, objet):
    return verbe+("" if verbe.endswith(("’","'")) else " ")+objet


def extractions(passages):
    src=[p for p in passages if RACINE.fullmatch(p.source) and "tableau" not in p.source]
    uniques={}
    def ajoute(sujet,verbe,detail,famille,ev,r,i):
        if not (4<=len(sujet)<=69 and 3<=len(detail.split())<=22 and len(mots(detail))>=2):
            return
        if PROBLEME.search(sujet) or FRAGMENT.search(sujet) or FRAGMENT.search(detail) or not normal(sujet):
            return
        if re.search(r"[;!?/→=]|\b(?:donc|etc|voir|pourtant|parfois|selon|peut-être)\b",detail,re.I) or re.search(r"\b(?:ne |n[’']|pas\b|aucun\w*\b|jamais\b|seul\w*\b|son\b|sa\b|ses\b)",sujet+" "+detail,re.I):
            return
        if normal(sujet) in normal(detail) or normal(detail) in normal(sujet) or normal(sujet).split()[0] in {"il","elle","ce","cette","cela","on","nous","ils","elles"}:
            return
        if famille=="action explicite" and (
                re.search(r"[:,=;!?()]|\b(?:elle|il|ils|elles|on|qui|dont)\b",sujet,re.I)
                or re.match(r"^(?:les|des|ces|leurs)\b",sujet,re.I)
                or re.search(r"\b(?:et|ou)\b",sujet,re.I)):
            return
        if not ok(ev.preuve):
            return
        k=(label(sujet),famille,normal(detail))
        uniques.setdefault(k,Enonce(sujet,verbe,detail,famille,ev,r,i))
    for j,p in enumerate(src[:2400]):
        contenu=p.texte
        if len(contenu)>10000:continue
        for i,br in enumerate(re.split(r"\n+|(?<=[.!?;])\s+(?=[A-ZÀ-Ü])",contenu)[:35]):
            line=compact(br).strip(" .;")
            if not (18<=len(line)<=240) or not ok(line):continue
            m=AFFIRM.fullmatch(line)
            if m:
                a,v,b=m.groups()
                ajoute(a,v,b,ROLES.get(v.casefold(),"définition"),Extrait(a,line,p.source),j,i)
            else:
                parties=COUPURE.split(line,maxsplit=1)
                if len(parties)==2 and not COUPURE.search(parties[1]):
                    a,b=[t.strip(" :;") for t in parties]
                    if REPERE.search(a) and re.search(r"^(?:rapport|nombre|part|durée|temps|fréquence|moyenne|proportion|total|différence|quantité|fraction)\b",b,re.I):
                        ajoute(a,"—",b,"mesure",Extrait(a,line,p.source),j,i)
    # Réutilise les relations verbales de la version existante et leurs citations.
    for a in list(extraire(src[:2400]))[:500]:
        f={"definition":"définition","action":"rôle","fonction":"rôle","lieu":"lieu","composition":"composition"}.get(a.famille)
        if f:
            ajoute(a.sujet,a.verbe,a.objet,f,a.preuve,a.rang,0)
    return list(uniques.values())[:480]


def proches(a,b):
    if a.famille!=b.famille or label(a.sujet)==label(b.sujet):
        return 0
    if abs(a.rang-b.rang)>24:
        return 0
    va,vb=mots(a.detail),mots(b.detail)
    if va<=vb or vb<=va:
        return 0
    common=len(mots(a.sujet+" "+a.detail)&mots(b.sujet+" "+b.detail))
    if not common and not (abs(a.rang-b.rang)<=3 and a.predicat.casefold()==b.predicat.casefold()):
        return 0
    return 3*common + 1 + (a.predicat.casefold()==b.predicat.casefold())


def comparaisons(passages,rng):
    """Un corrigé vérifie des affirmations, pas l'identité de titres devinés."""
    rs=extractions(passages)
    sujet_index=defaultdict(list)
    for r in rs:
        sujet_index[label(r.sujet)].append(r)
    vus=set()
    usage=Counter()
    for a in rs:
        others=sorted(((proches(a,b),b) for b in rs if b is not a),
                      key=lambda x:(-x[0],abs(a.rang-x[1].rang)))
        for score,b in others[:8]:
            if not score:break
            idi=tuple(sorted((label(a.sujet),label(b.sujet))))
            if idi in vus or any(usage[i]>=2 for i in idi):
                continue
            # Pas de comparaison si l'autre attribution est aussi présente ou ressemble trop à l'attribution réelle.
            def propre_swap(x,y):
                return not any(
                    normal(y.detail) in normal(z.detail) or normal(z.detail) in normal(y.detail) or
                    len(mots(y.detail)&mots(z.detail)) >= .8*min(len(mots(y.detail)),len(mots(z.detail)))
                    for z in sujet_index[label(x.sujet)] if z.famille==x.famille
                )
            if not propre_swap(a,b) or not propre_swap(b,a):
                continue
            # Des formulations communes à une même famille évitent d'attribuer un verbe à la mauvaise entité.
            def compatible(x,y):
                # Verbes d’action au singulier : conserve le groupe verbal entier,
                # ne greffe pas le complément d’un verbe différent.
                return (x.predicat.casefold()==y.predicat.casefold() or
                        (x.famille==y.famille=="action explicite" and
                         bool(mots(x.detail)&mots(y.detail))))
            if not compatible(a,b):
                continue
            c=next((d for n,d in others if n and d not in (a,b) and proches(b,d)
                    and compatible(a,d) and compatible(b,d)
                    and propre_swap(a,d) and propre_swap(b,d)),None)
            if not c:continue
            ev=(a.preuve,b.preuve)
            ev3=(*ev,c.preuve)
            def forme(x,y):
                if x.predicat=="—":
                    det="le" if y.detail.lower().split()[0] in {"rapport","nombre","temps","total"} else "la"
                    return phrase(f"Le cours définit « {x.sujet} » comme {det} {y.detail[:1].lower()+y.detail[1:]}")
                return phrase(x.sujet+" "+joint(y.predicat,y.detail))
            vrai=[Option(forme(a,a),(a.preuve,),f"Le cours décrit cette relation pour « {a.sujet} »."),
                  Option(forme(b,b),(b.preuve,),f"Le cours décrit cette relation pour « {b.sujet} ».")]
            faux=[Option(forme(a,b),ev,f"Cette description est celle de « {b.sujet} », pas celle donnée pour « {a.sujet} »."),
                  Option(forme(b,a),ev,f"Cette description est celle de « {a.sujet} », pas celle donnée pour « {b.sujet} »."),
                  Option(forme(a,c),ev3,f"Le cours rattache ce critère à « {c.sujet} ».")]
            if len({normal(o.texte) for o in vrai+faux})!=5:continue
            vus.add(idi);usage.update(idi)
            en={
                "mesure":f"Un compte rendu utilise « {a.sujet} » et « {b.sujet} ». Quelles différences entre les deux indicateurs doit-il respecter ?",
                "lieu":f"Quelles localisations faut-il retenir pour distinguer « {a.sujet} » et « {b.sujet} » ?",
                "composition":f"Quels éléments permettent de distinguer la composition de « {a.sujet} » de celle de « {b.sujet} » ?",
                "action explicite":f"Dans le mécanisme décrit par le cours, comment distinguer les actions de « {a.sujet} » et de « {b.sujet} » ?",
                "rôle":f"Quelles affirmations distinguent le rôle de « {a.sujet} » de celui de « {b.sujet} » dans le cours ?",
                "définition":f"Pour éviter de confondre « {a.sujet} » et « {b.sujet} », que faut-il retenir de chaque notion ?",
            }[a.famille]
            exp=" ".join(x.texte for x in vrai)
            def f(q):
                return replace(q,explication=exp,cle_dossier="word-relation:"+signature("|".join(idi)),
                               competence="Distinguer des relations documentées")
            yield f(make(en,vrai+faux,[v.texte for v in vrai],ev,2,rng))
            if a.famille=="action explicite":
                couple=((a,b),(b,a),(c,b),(a,c),(b,c))
                choices=[]
                for x,y in couple:
                    erreur=[]
                    for sujet, attribution in ((a,x),(b,y)):
                        if sujet!=attribution:
                            erreur.append(f"Le cours rattache « {joint(attribution.predicat,attribution.detail)} » à « {attribution.sujet} », pas à « {sujet.sujet} » dans cette comparaison.")
                    choices.append(Option(forme(a,x)+" "+forme(b,y),ev3," ".join(erreur) or exp))
                if len({normal(o.texte) for o in choices})!=5:
                    continue
            else:
                choices=plans(vrai,faux,ev3,exp)
            # Une seule synthèse : formulations et longueur comparables.
            yield f(make(en+" Choisis le bilan complet.",choices,[choices[0].texte],ev,2,rng))
            yield f(make(en,[],[exp],ev,2))
            break


def tableaux(passages,rng):
    """Fait comparer des mesures de même unité, sans nombre ajouté ni verdict médical."""
    nombre=re.compile(r"^[+-]?\d{1,8}(?:[.,]\d{1,6})?$")
    def d(x):
        return Decimal(x.replace(",","."))
    def fmt(x):
        return format(x.normalize(),"f").replace(".",",")
    for p in passages:
        if not p.source.startswith("Word · tableau ") or not ok(p.texte):
            continue
        grille=[(l,tuple(c.strip() for c in l.split(" | "))) for l in p.texte.splitlines() if l.strip()]
        if not 4<=len(grille)<=35:
            continue
        ent=grille[0][1]
        if not 2<=len(ent)<=8 or len(ent)!=len(set(map(normal,ent))) or any(not t for t in ent):
            continue
        if not all(len(c)==len(ent) and c[0] for _,c in grille[1:]):
            continue
        noms=[c[0] for _,c in grille[1:]]
        if len(set(map(normal,noms)))!=len(noms):
            continue
        for j,titre in enumerate(ent[1:],1):
            if not UNITE.search(titre) or re.search(r"\b(?:dose|mg|ml|ph|âge du patient)\b",titre,re.I):
                continue
            if not all(nombre.fullmatch(c[j]) for _,c in grille[1:]):
                continue
            rows=[(c[0],d(c[j]),Extrait("Ligne à consulter",l,p.source)) for l,c in grille[1:]]
            rng.shuffle(rows)
            for batch in range(0,len(rows)-1,2):
                (a,x,ea),(b,y,eb)=rows[batch:batch+2]
                if x==y:continue
                grand,petit=(a,b) if x>y else (b,a)
                hi,lo=(x,y) if x>y else (y,x)
                ec=hi-lo
                rep=f"« {grand} » a la valeur la plus élevée. L’écart est de {fmt(hi)} − {fmt(lo)} = {fmt(ec)} dans l’unité du tableau."
                preuves=(Extrait("Colonnes",grille[0][0],p.source),ea,eb)
                contexte=f"On compare « {a} » et « {b} » sur la colonne « {titre} ». Un compte rendu doit préciser quelle valeur est la plus élevée et de combien."
                en="Quel bilan respecte les valeurs et leur écart ?"
                # Varie les confusions d'ordre, de somme et de valeur brute.
                vals=[
                    Option(f"{grand} est au-dessus de {petit}, avec un écart de {fmt(ec)}.",preuves,rep),
                    Option(f"{petit} est au-dessus de {grand}, avec un écart de {fmt(ec)}.",preuves,"Le calcul de l'écart est correct, mais l’ordre est inversé."),
                    Option(f"{grand} est au-dessus de {petit}, avec un écart de {fmt(hi+lo)}.",preuves,"Le résultat additionne les valeurs alors qu’il faut faire une différence."),
                    Option(f"{petit} est au-dessus de {grand}, avec un écart de {fmt(hi+lo)}.",preuves,"L’ordre est inversé et ce résultat est une somme."),
                    Option(f"{a} et {b} ont la même valeur sur cette colonne.",preuves,"Les deux valeurs du tableau sont différentes."),
                ]
                if len({normal(o.texte) for o in vals})<5:continue
                mult=[
                    Option(f"« {grand} » a la valeur la plus élevée.",preuves,rep),
                    Option(f"L’écart entre les valeurs est de {fmt(ec)}.",preuves,rep),
                    Option(f"« {petit} » a la valeur la plus élevée.",preuves,"L’ordre est inversé par rapport aux valeurs du tableau."),
                    Option("Il faut additionner les deux valeurs pour mesurer l’écart.",preuves,"L’écart s’obtient par soustraction."),
                    Option(f"« {a} » et « {b} » ont la même valeur.",preuves,"Les lignes citent deux valeurs différentes."),
                ]
                def f(q):
                    return replace(q,contexte=contexte,explication=rep,competence="Calculer et interpréter un écart",
                       cle_dossier="word-mesure:"+signature(p.source+"|"+titre+"|"+"|".join(sorted((a,b)))))
                yield f(make(en,vals,[vals[0].texte],preuves,3,rng))
                yield f(make("Quelles conclusions faut-il garder dans le compte rendu ?",mult,[o.texte for o in mult[:2]],preuves,3,rng))
                yield f(make(en+" Montre ton calcul.",[],[rep],preuves,3))


def listes_ordonnees(passages,rng):
    """Utilise un ordre explicitement numéroté, pas l’ordre visuel de n’importe quelles puces."""
    reg=re.compile(r"^(?:(?:étape|phase|stade)\s+)?([1-9]\d?)\s*[.)–:-]\s*(.{12,120})$",re.I)
    paragraph=re.compile(r"^Word · paragraphe (\d+)$")
    sequences=[]
    serie=[]
    def ajoute():
        if len(serie)>=5 and 1<=serie[0][0]<=2:
            sequences.append(tuple(serie))
    for p in passages:
        idx=paragraph.fullmatch(p.source)
        if not idx:
            continue
        brut=compact(p.texte)
        m=reg.fullmatch(brut)
        if (not m or not ok(brut) or not re.search(r"\b(?:étapes?\s|phases?\s|stades?\s)",brut,re.I)
                or re.search(r"\b(?:patient|fièvre|symptômes?|urgence|prélèvement|intervention|agresseur|armes?)\b",brut,re.I)):
            ajoute()
            serie=[]
            continue
        num=int(m[1])
        if serie and (num!=serie[-1][0]+1 or int(idx[1])!=serie[-1][1]+1):
            ajoute()
            serie=[]
        serie.append((num,int(idx[1]),m[2].strip(" ."),Extrait("Étape numérotée du cours",brut,p.source)))
    ajoute()
    for seq in sequences:
        if len({normal(i[2]) for i in seq})!=len(seq):
            continue
        for start in range(0,len(seq)-4,2):
            rows=seq[start:start+5]
            a,b,c,d,e=rows
            refs=tuple(r[3] for r in rows)
            cle="word-progression:"+signature("|".join(r[2] for r in rows[1:3]))
            exp=f"Dans le cours, « {b[2]} » suit « {a[2]} », puis vient « {c[2]} »."
            contexte=f"L’étape « {a[2]} » est terminée. Un compte rendu doit indiquer les étapes qui viennent juste après, dans le bon ordre."
            opts=[]
            for x,y in ((b,c),(c,b),(b,d),(d,e),(c,e)):
                opts.append(Option(f"{x[2]} → {y[2]}",refs,
                    exp if (x,y)==(b,c) else f"Le cours place « {x[2]} » en position {x[0]} et « {y[2]} » en position {y[0]}. {exp}"))
            def f(q):
                return replace(q,contexte=contexte,explication=exp,cle_dossier=cle,competence="Suivre une progression documentée")
            yield f(make("Quel enchaînement faut-il inscrire dans le compte rendu ?",opts,[opts[0].texte],refs,3,rng))
            ordre=[Option(f"L’étape suivante est : {b[2]}.",refs,exp),
                   Option(f"L’étape qui suit immédiatement « {b[2]} » est : {c[2]}.",refs,exp),
                   Option(f"Il faut passer directement à « {c[2]} ».",refs,"Cela saute l’étape intermédiaire."),
                   Option(f"Il faut placer « {d[2]} » avant « {b[2]} ».",refs,f"Le cours donne l’ordre inverse ({b[0]} avant {d[0]})."),
                   Option(f"L’étape suivante est : {e[2]}.",refs,"La dernière étape n’est pas celle qui suit immédiatement.")]
            yield f(make("Quelles affirmations respectent l’enchaînement du cours ?",ordre,[o.texte for o in ordre[:2]],refs,3,rng))
            yield f(make("Quels événements doivent suivre, et dans quel ordre ?",[],[exp],refs,3))
