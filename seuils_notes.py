"""Applique deux règles numériques complémentaires, même sur deux blocs Word."""
from collections import defaultdict
from dataclasses import dataclass, replace
from decimal import Decimal
import re
from atelier import Extrait, Option, make
from moteur import canon, compact, signature
from word_raisonnement import normal, ok

REGLE=re.compile(r"^(?:si|lorsque|quand)\s+([^,:;!?]{8,90}?)\s+est\s+(strictement\s+inf[ée]rieur[e]?|inf[ée]rieur[e]?\s+ou\s+[ée]gal[e]?|strictement\s+sup[ée]rieur[e]?|sup[ée]rieur[e]?\s+ou\s+[ée]gal[e]?|inf[ée]rieur[e]?|sup[ée]rieur[e]?)\s+à\s+(\d{1,7}(?:[.,]\d{1,4})?)(?:\s*([%a-zéèû]{1,14}))?\s*,\s*(?:alors\s+)?([^,:;!?]{12,145})\.?$",re.I)
INUTILISABLE=re.compile(r"\b(?:elle|il|ils|elles|ceux-ci|cela|ça|on|inject\w*|administ\w*|dose\w*|diagnostic|patient\w*|resistance|toxi\w*|pathogen\w*|microbi\w*|bio\w*|recombin\w*|mortal\w*|antimicrobi\w*|genet\w*|plasmid\w*|ph|temperatur\w*)\b",re.I)

@dataclass(frozen=True)
class Regle:
    sens: str
    nom: str
    valeur: Decimal
    unite: str
    effet: str
    preuve: Extrait
    position: int


def lire_regles(passages):
    vus=set()
    for i,p in enumerate(passages[:3000]):
        if not (p.source.startswith(("Word · paragraphe ","Word · encadré ","Notes collées","p. ","PDF"))) or len(p.texte)>4000:
            continue
        for segment in re.split(r"\n+|(?<=[.!?;])\s+(?=[A-ZÀ-Ü])",p.texte)[:32]:
            txt=compact(segment).strip(" .;•")
            m=REGLE.fullmatch(txt)
            if not m or not ok(txt):
                continue
            nom,sens,v,u,effet=m.groups()
            if INUTILISABLE.search(canon(nom+" "+effet)):
                continue
            k=normal(txt)
            if k in vus:
                continue
            vus.add(k)
            sens=canon(sens)
            signe="<" if "inferieur" in sens else ">"
            if "egal" in sens:
                signe+="="
            yield Regle(signe,nom,Decimal(v.replace(",",".")),u or "",effet,
                        Extrait("Condition et conséquence",txt,p.source),i)


def questions_seuils(passages,rng):
    groupes=defaultdict(list)
    for r in lire_regles(passages):
        groupes[(normal(r.nom),r.valeur,normal(r.unite))].append(r)
    for (nom,val,unite),rs in groupes.items():
        # Au moindre doublon explicite contradictoire, aucun cas n'est posé.
        if len(rs)!=2 or val<2:
            continue
        a,b=sorted(rs,key=lambda r:r.sens)
        if (a.sens,b.sens) not in {("<",">="),("<=",">")} or abs(a.position-b.position)>10:
            continue
        ex,ey=normal(a.effet),normal(b.effet)
        if ex in ey or ey in ex:
            continue
        if not (set(ex.split())^set(ey.split())) or ("sans " in ex+" "+ey):
            continue
        def fmt(x):
            return format(x.normalize(),"f").replace(".",",")+((" "+a.unite) if a.unite else "")
        # La valeur limite est présentée et force le raisonnement sur « ou égal ».
        v=val-1 if a.sens=="<" else val+1
        a_v,b_v=(v,val) if a.sens=="<" else (val,v)
        contexte=f"Deux observations font intervenir « {a.nom} ».\nA : {fmt(a_v)}.\nB : {fmt(b_v)}.\nLa valeur limite est {fmt(val)}."
        en="Pour chaque observation, quelle conséquence suit de la règle correspondante ?"
        refs=(a.preuve,b.preuve)
        def explication(etiquette,nb,r):
            return f"{etiquette} : {fmt(nb)} vérifie la condition {r.sens} {fmt(val)}. Conclusion : {r.effet}."
        ea=explication("A",a_v,a)
        eb=explication("B",b_v,b)
        corrigé=ea+" "+eb
        def option(x,y):
            texte=f"A : {x.effet}. B : {y.effet}."
            why=[]
            if x!=a:why.append(ea)
            if y!=b:why.append(eb)
            return Option(texte,refs," ".join(why) or corrigé)
        limite="B" if a.sens=="<" else "A"
        manquante=Option(f"Aucune règle ne s’applique à {limite}, qui est exactement à la limite.",refs,
                          f"La règle {b.sens if limite=='B' else a.sens} inclut l’égalité. "+(eb if limite=="B" else ea))
        opts=[option(a,b),option(b,a),option(a,a),option(b,b),manquante]
        mult=[Option(f"A : {a.effet}.",refs,ea),Option(f"B : {b.effet}.",refs,eb),
              Option(f"A : {b.effet}.",refs,ea),Option(f"B : {a.effet}.",refs,eb),manquante]
        cle="application:seuil:"+signature(nom+"|"+str(val)+"|"+unite)
        def form(q):
            return replace(q,contexte=contexte,explication=corrigé,cle_dossier=cle,competence="Appliquer des conditions au seuil")
        # Calculer une conséquence au seuil exerce un raisonnement, mais deux
        # règles simples ne sont pas automatiquement promues au niveau examen.
        yield form(make(en,opts,[opts[0].texte],refs,4,rng))
        yield form(make(en,mult,[o.texte for o in mult[:2]],refs,4,rng))
        yield form(make(en+" Justifie le traitement de la valeur limite.",[],[corrigé],refs,4))
