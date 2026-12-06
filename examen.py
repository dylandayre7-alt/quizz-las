"""Questions d'examen et correction prudente à partir du texte fourni."""
from dataclasses import dataclass
from itertools import combinations
import random
import re

from moteur import DEFINITION, EXCLUSION, Question, canon, lignes_glossaire, unique


# Correspondances limitées. Les contraires restent des concepts distincts.
CONCEPTS = {
    "contraction": r"contraction[s]?|se contracte(?:nt)?",
    "relâchement": r"relachement[s]?|relaxation[s]?|se relache(?:nt)?",
    "renouvellement de l’air": r"(?:renouvellement|renouveler|renouvelle|se renouvelle).{0,35}\bair|\bair\b.{0,30}(?:renouvellement|renouvele|se renouvelle)",
    "apport de sang": r"(?:apport|amene|distribution|distribue|arrivee).{0,25}\bsang|\bsang\b.{0,25}(?:arrive|est apporte|est distribue)",
    "proximité": r"plus pres|pres|proche|proximite",
    "éloignement": r"plus loin|loin|eloigne(?:ment)?|a distance",
    "augmentation": r"augmentation|augmente|augmente[rs]|hausse|s[' ]eleve",
    "diminution": r"diminution|diminue|diminue[rs]|baisse|decroit",
}
MATCH = {k: re.compile(r"\b(?:"+v+r")\b") for k,v in CONCEPTS.items()}
OPPOSES = [("contraction","relâchement"),("proximité","éloignement"),("augmentation","diminution")]
NEGATION = re.compile(r"\b(?:pas|jamais|aucun\w*|sans|ni|contrairement)\b|\bn['’]")
NUMBER = re.compile(r"(?<!\w)(?:[<>≤≥±=]\s*)?[+\-−]?\s*\d+(?:[.,]\d+)?(?:\s*(?:mg|kg|g|ml|l|cm|mm|ms|min|h|s|%|°c)\b|\s*%)?",re.I)
MATH = re.compile(r"[+±=<>≤≥/*^−]|(?<!\w)-(?=\s*\d)")
BASICS = set("avec cette dans des est ete elle entre leur leurs les par pas phase pour plus que qui sans ses sont sur une vers chez comme aux selon fait tout toute toutes tous peut peuvent donc alors niveau cours role partie".split())
KEY = re.compile(r"[a-z]{4,}")
CASE = re.compile(r"^(?:cas(?: clinique)?|vignette)\s*:\s*(.{12,330}?)\s*(?:→|=>|(?:réponse(?: attendue)?|corrigé|solution)\s*:)\s*(.{3,105})$",re.I)
RESTRICT = re.compile(r"\b(?:armes?|bioterror\w*|aerosolis\w*|manipul\w*|modifi\w* le genome|transfect\w*|pathogen(?:icite|ique)|dissémin\w*)\b",re.I)


def exact(a,b):
    def metrics(x):
        return ([re.sub(r"\s","",n).replace("−","-").replace(",",".") for n in NUMBER.findall(canon(x))],
                MATH.findall(canon(x).replace("−","-")))
    def equivalences(x):
        x=canon(x)
        for pattern,value in (
            (r"\brelaxation\b","relachement"),
            (r"\bplus proche de\b","plus pres de"),
            (r"\bplus eloigne de\b","plus loin de"),
            (r"\bglobules rouges\b","erythrocytes"),
        ):
            x=re.sub(pattern,value,x)
        return re.findall(r"[^\W_]+",x,flags=re.UNICODE)
    return bool(a.strip()) and equivalences(a)==equivalences(b) and metrics(a)==metrics(b)


def notions(s):
    t=canon(s)
    matched={k for k,p in MATCH.items() if p.search(t)}
    remaining=t
    for k in matched:
        remaining=MATCH[k].sub(" ",remaining)
    words={w for w in KEY.findall(remaining) if w not in BASICS}
    return matched,words


def tokens(s):
    return notions(s)[1]


def present(term, s):
    return bool(re.search(r"(?<!\w)"+re.escape(canon(term))+r"(?!\w)",canon(s)))


def cases_of(text):
    lines=text.splitlines()
    for i,line in enumerate(lines):
        line=line.strip()
        m=CASE.match(line)
        if not m and i+1<len(lines) and re.match(r"^\s*(?:réponse(?: attendue)?|corrigé|solution)\s*:",lines[i+1],re.I):
            line+="\n"+lines[i+1].strip()
            m=CASE.match(line)
        if m and not EXCLUSION.search(line) and not RESTRICT.search(canon(line)):
            yield m[1].strip(" ."),m[2].strip(" ."),line

def defs(passages):
    for p in passages:
        for line in lignes_glossaire(p.texte):
            match=DEFINITION.match(line)
            if not match or RESTRICT.search(canon(line)) or re.match(r"^(?:cas(?: clinique)?|vignette|réponse(?: attendue)?|solution|corrigé)\s*:",line,re.I):
                continue
            term, desc=(x.strip(' .:') for x in match.groups())
            if 1<=len(term.split())<=6 and len(desc.split())>=4 and not present(term,desc):
                yield term,desc,line,p.source


def comparer(a,b):
    if a[3] != b[3]:
        return False
    ka,wa=notions(a[1]); kb,wb=notions(b[1])
    return len(wa&wb)>=2 and any(
        (x in ka and y in kb) or (y in ka and x in kb) for x,y in OPPOSES
    )


def generer_examen(passages,nombre,mode="mixte",seed=None):
    rng=random.Random(seed)
    definitions=unique(defs(passages),lambda x:(x[3],canon(x[0])))
    rng.shuffle(definitions)
    exam=[]; seen_cases=set()
    # Un cas n'est jamais extrapolé : contexte et solution sont explicitement reliés dans le cours.
    for p in passages:
        cases=list(cases_of(p.texte))
        for situation,ans,line in cases:
            if len(ans.split())>7 or present(ans,situation) or canon(line) in seen_cases:
                continue
            seen_cases.add(canon(line))
            peers=unique((d[0] for d in definitions if d[3]==p.source and not present(d[0],situation) and not present(d[0],ans)),canon)
            for other_situation,other,_ in cases:
                if len(other.split())<=7 and not present(other,situation) and not present(other,ans):
                    peers.append(other)
            peers=unique((v for v in peers if canon(v)!=canon(ans)),canon)
            rng.shuffle(peers)
            opts=[ans,*peers[:4]]
            rng.shuffle(opts)
            c=line
            enonce=situation if situation.endswith("?") else situation.rstrip("!")+". Quel terme le cours associe-t-il à cette situation ?"
            if len(opts)==5:
                exam.append(Question(f"Vignette du cours : {enonce}",tuple(opts),(ans,),c,p.source,"Relis les éléments discriminants."))
            exam.append(Question(f"Vignette du cours : {enonce} Donne le terme attendu.",(),(ans,),c,p.source,"Appuie-toi sur les éléments discriminants.",True))

    # Limite les comparaisons au même passage et à des notions qui se distinguent vraiment.
    by_src={}
    for d in definitions:
        by_src.setdefault(d[3],[]).append(d)
    for src, pool in by_src.items():
        for a,b in combinations(pool[:90],2):
            if not comparer(a,b):
                continue
            ta,da,sa,_=a; tb,db,sb,_=b
            if any(not t or present(t,da+" "+db) for t in (ta,tb)):
                continue
            citation=f"{sa}\n{sb}"
            buckets=[f"{ta} : {da}", f"{tb} : {db}"]
            exam.append(Question(
                f"Compare « {ta} » et « {tb} » sur le point qui les distingue. Réponds sur 2 lignes : « {ta} : … », puis « {tb} : … ».",
                (),tuple(buckets),citation,src,"Précise la différence, pas seulement le point commun.",True))
            true=(f"{ta} : {da}",f"{tb} : {db}")
            false=[f"{ta} : {db}",f"{tb} : {da}"]
            alternatives=[d for d in pool if d not in (a,b) and not any(present(term,d[1]) for term in (ta,tb))]
            if alternatives:
                false.append(f"{rng.choice((ta,tb))} : {rng.choice(alternatives)[1]}")
                choices=unique([*true,*false],canon)
                if len(choices)==5:
                    rng.shuffle(choices)
                    exam.append(Question(f"QRM · À propos de « {ta} » et « {tb} », quelles associations sont conformes au cours ?",tuple(choices),true,citation,src,"Vérifie chaque association indépendamment."))
    libres=unique((q for q in exam if q.ouverte),lambda q:canon(q.citation))
    qcm=unique((q for q in exam if not q.ouverte),lambda q:canon(q.citation))
    rng.shuffle(libres);rng.shuffle(qcm)
    if mode=="ouverte":return libres[:nombre]
    if mode=="qcm":return qcm[:nombre]
    results=[]; seen=set()
    # Réserve un passage à chaque format quand deux citations distinctes existent.
    if nombre>=2 and libres and qcm:
        pair=next(((l,q) for l in libres for q in qcm if canon(l.citation)!=canon(q.citation)),None)
        if pair:
            results.extend(pair)
            seen={canon(q.citation) for q in pair}
    for i in range(max(len(libres),len(qcm))):
        for pool in (libres,qcm):
            if len(results)>=nombre:
                rng.shuffle(results);return results
            if i>=len(pool):continue
            q=pool[i]; k=canon(q.citation)
            if k not in seen:
                results.append(q);seen.add(k)
    rng.shuffle(results)
    return results

@dataclass(frozen=True)
class Correction:
    statut: str
    details: tuple[str,...]
    point: int | None


def corriger(a,q):
    if not a:
        return Correction("Sans réponse",("Aucun élément n’a été donné.",),0)
    if not q.ouverte:
        manquants=[x for x in q.reponses if x not in a]; ajouts=[x for x in a if x not in q.reponses]
        if not manquants and not ajouts:
            return Correction("Correct",("Tes choix correspondent au corrigé du cours.",),1)
        details=tuple((["Réponse(s) attendue(s) non cochée(s) : "+" ; ".join(manquants)] if manquants else [])
            + (["Proposition(s) cochée(s) qui ne correspondent pas au corrigé : "+" ; ".join(ajouts)] if ajouts else []))
        return Correction("Incorrect",details,0)

    raw=a[0]
    if len(q.reponses)>1:
        parts={}
        for line in re.split(r"[\n;]+",raw):
            if ":" in line:
                key,value=line.split(":",1)
                parts[canon(key)]=value.strip()
        attendu=[x.split(":",1) for x in q.reponses]
        if all(exact(parts.get(canon(k),""),v) for k,v in attendu) and len(parts)==len(attendu) and len([line for line in re.split(r"[\n;]+",raw) if line.strip()])==len(attendu):
            return Correction("Correct",("Les deux associations correspondent au cours.",),1)
        details=[]
        for k,v in attendu:
            proposed=parts.get(canon(k))
            if not proposed:
                details.append(f"{k} : association non repérée. Précise la notion sur une ligne séparée.")
            elif any(exact(proposed,ov) for ok,ov in attendu if ok!=k) and not exact(proposed,v):
                details.append(f"{k} : tu as donné la définition attendue pour l’autre notion.")
            else:
                details.extend(f"{k} : {line}" for line in compare_reponse(proposed,v))
        return Correction("À vérifier",tuple(details),None)
    expected=q.reponses[0]
    if exact(raw,expected):
        return Correction("Correct",("Ta réponse correspond au modèle du cours, éventuellement avec un synonyme reconnu.",),1)
    return Correction("À vérifier",tuple(compare_reponse(raw,expected)),None)


def compare_reponse(raw,expected):
    rn,rw=notions(raw); en,ew=notions(expected)
    details=[]
    if NEGATION.search(canon(raw)) or NEGATION.search(canon(expected)):
        details.append("Négation ou exclusion repérée : vérifie que le sens n’est pas inversé.")
    if any((x in en and y in rn and y not in en) or (y in en and x in rn and x not in en) for x,y in OPPOSES):
        details.append("Contraste possible avec le cours : vérifie le sens, pas seulement les mots communs.")
    nums=NUMBER.findall(canon(expected))
    if nums and not set(canon(x) for x in nums).issubset(canon(x) for x in NUMBER.findall(canon(raw))):
        details.append("La valeur, le signe ou l’unité ne sont pas retrouvés à l’identique. Vérifie aussi les conversions.")
    if rn&en or rw&ew:
        details.append("Notions ou termes repérés : "+", ".join(sorted((rn&en)|(rw&ew))[:9])+".")
    if en-rn or ew-rw:
        details.append("Éléments attendus non repérés automatiquement : "+", ".join(sorted((en-rn)|(ew-rw))[:9])+". Vérifie si tu les as exprimés autrement.")
    if not details:
        details.append("Formulation différente : compare le sens et les précisions avec le passage du cours.")
    return details
