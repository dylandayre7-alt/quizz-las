"""L'échelle mesure l'opération demandée, jamais une équivalence avec une note officielle."""
from dataclasses import dataclass
from itertools import combinations
import random
import re

from moteur import DEFINITION, EXCLUSION, RELATION, Question, canon, lignes_glossaire, unique
from examen import NEGATION, RESTRICT, cases_of, compare_reponse, corriger, notions, present

NIVEAUX = {
    1: ("Repérer", "Retrouver une notion ou un élément indiqué explicitement."),
    2: ("Comprendre", "Identifier une fonction ou départager des notions proches."),
    3: ("Distinguer", "Juger plusieurs associations ou comparer deux définitions."),
    4: ("Relier", "Vérifier ensemble trois informations liées dans le cours."),
    5: ("Appliquer", "Résoudre un cas explicitement accompagné de sa réponse dans le document."),
}

@dataclass(frozen=True)
class Extrait:
    notion: str
    preuve: str
    source: str

@dataclass(frozen=True)
class Option:
    texte: str
    preuves: tuple[Extrait,...]
    motif: str

@dataclass(frozen=True)
class Fiche(Question):
    niveau: int = 1
    preuves: tuple[Extrait,...] = ()
    options: tuple[Option,...] = ()
    liste_attendue: tuple[str,...] = ()
    explication: str = ""
    equivalents: tuple[str,...] = ()
    contexte: str = ""
    competence: str = ""
    cle_dossier: str = ""

@dataclass(frozen=True)
class Fait:
    terme: str
    contenu: str
    preuve: Extrait
    genre: str

def propre(s):
    return not (EXCLUSION.search(s) or RESTRICT.search(canon(s)))

EN_FAIT=re.compile(r"^([A-Z][^:;.!?]{2,62}?) (estimates?|measures?|refers? to|depends? on|includes?|represents?|describes?|is defined as) (.{10,300})$",re.I)
FR_FAIT=re.compile(r"^([A-ZÀ-Ü][^:;.!?]{2,62}?) (mesure(?:nt)?|estime(?:nt)?|dépend(?:ent)? de|contient|contiennent|comprend|comprennent|désigne(?:nt)?|inclut|représente(?:nt)?) (.{10,300})$",re.I)

def question_fait(f, sens):
    if sens=="label":
        return f"Quel terme désigne {f.contenu[0].lower()+f.contenu[1:]} ?"
    if f.genre.startswith("p/"):
        v=f.genre[2:]
        if v in ("estimate","estimates","measure","measures","mesure","mesurent","estime","estiment"):
            return f"Que mesure « {f.terme} » ?"
        if v in ("depend on","depends on","dépend de","dépendent de"):
            return f"De quoi dépend « {f.terme} » ?"
        if v in ("includes","include","comprend","comprennent","inclut","contient","contiennent"):
            return f"Quels éléments sont inclus dans « {f.terme} » ?"
        return f"Que désigne « {f.terme} » ?"
    if f.genre=="fonction":
        return f"Quel rôle est attribué à « {f.terme} » ?"
    return f"Comment définir « {f.terme} » ?"

def lire_faits(passages):
    for p in passages:
        for s in lignes_glossaire(p.texte):
            s=s.lstrip("•●▪◦‣■ ").strip()
            if not propre(s) or re.match(r"^(?:cas(?: clinique)?|vignette|réponse(?: attendue)?|solution|corrigé|chapitre|objectifs?)\s*:",s,re.I):
                continue
            m=EN_FAIT.match(s) or FR_FAIT.match(s)
            if m and not re.search(r"[;!?]",m[3]) and len(m[1].split())<=10:
                t,d=m[1].strip(),m[3].rstrip(".! ")
                if not present(t,d) and not re.search(r"\b(and|or|the following|of|for|by|according|et|ou)$",t,re.I) and not re.match(r"^(the|it|they|this|these|which|a|an|à|ce|cette|il|elle|on)$",t,re.I):
                    yield Fait(t,d,Extrait(t,s,p.source),"p/"+m[2].lower())
                    continue
            m=DEFINITION.match(s)
            if m and len(m[1].split())<=7 and len(m[2].split())>=4:
                t,d=(v.strip(" .") for v in m.groups())
                if (not present(t,d) and not re.search(r"[:,;!?]",t)
                    and not re.match(r"^(?:without|with|challenge|rapid growth|example|note|important|otherwise|more|advantage|limite)\b",t,re.I)
                    and not re.match(r"^(?:[+-]?\d|no\b|not\b|without\b)",d,re.I)):
                    yield Fait(t,d,Extrait(t,s,p.source),"definition")
                    continue
            m=RELATION.match(s)
            if m and ":" not in s and not re.search(r"[,;!?]",m[2]) and not NEGATION.search(canon(m[2])):
                t,d=m[1].strip(),m[2].rstrip(".! ")
                if not present(t,d):
                    yield Fait(t,d,Extrait(t,s,p.source),"fonction")

def extraire_cas(passages):
    for i,p in enumerate(passages):
        inline=list(cases_of(p.texte))
        for situation,attendu,preuve in inline:
            if len(attendu.split())<=8 and not present(attendu,situation):
                yield situation,attendu,(Extrait("Cas et corrigé",preuve,p.source),)
        if i+1==len(passages):
            continue
        suivant=passages[i+1]
        # Permet les cas Word dont le corrigé occupe le paragraphe suivant.
        if not (p.source.startswith("Word ·") and suivant.source.startswith("Word ·")):
            continue
        m=re.fullmatch(r"\s*(?:cas(?: clinique)?|vignette)\s*:\s*(.{12,330})\s*",p.texte,re.I)
        ans=re.fullmatch(r"\s*(?:réponse(?: attendue)?|corrigé|solution)\s*:\s*(.{3,105})\s*",suivant.texte,re.I)
        gap=re.search(r"(\d+)$",p.source),re.search(r"(\d+)$",suivant.source)
        if m and ans and all(gap) and int(gap[1][1])==int(gap[0][1])+1 and propre(p.texte+" "+suivant.texte):
            solution=ans[1].strip(" .")
            if len(solution.split())<=8 and not present(solution,m[1]):
                yield m[1].strip(),solution,(Extrait("Énoncé",p.texte,p.source),Extrait("Corrigé du document",suivant.texte,suivant.source))

def make(texte, options, reponses, preuves, lvl, rng=None):
    options=list(options)
    if rng:rng.shuffle(options)
    preuves=tuple(unique(preuves,lambda p:(p.source,p.preuve)))
    sources=unique((p.source for p in preuves))
    return Fiche(texte,tuple(o.texte for o in options),tuple(reponses),
                 "\n".join(p.preuve for p in preuves)," + ".join(sources),
                 "Relis le contexte de la notion ou l’association explicitement donnée dans tes notes.",
                 not options,lvl,preuves,tuple(options))

def near(a,b):
    if canon(a.terme)==canon(b.terme):return 0
    return len(notions(a.contenu)[1]&notions(b.contenu)[1])

def groupe_options(cibles,source,minimum,limite):
    """Toutes les propositions sont des extraits tels qu'ils figurent dans les notes."""
    exacts={canon(f.contenu) for f in cibles}
    tiers=[f for f in source if f not in cibles and canon(f.contenu) not in exacts
           and all(not present(c.terme,f.contenu) for c in cibles)
           and any(near(c,f)>0 for c in cibles)]
    tiers=unique(tiers,lambda f:canon(f.contenu))
    tiers.sort(key=lambda f:max(near(c,f) for c in cibles),reverse=True)
    if len(tiers)<minimum:return []
    oui=[Option(f.contenu,(f.preuve,),f"Le cours donne cet extrait pour « {f.terme} ».") for f in cibles]
    non=[Option(f.contenu,(f.preuve,),f"Dans le document, cet extrait décrit « {f.terme} », qui n’est pas une des notions demandées.") for f in tiers[:limite]]
    return oui+non


def gen_atelier(passages, nombre, lvl, format="qcm", choix="tous", seed=None):
    if lvl not in NIVEAUX:raise ValueError("Choisis un niveau de 1 à 5.")
    rng=random.Random(seed)
    facts=unique(lire_faits(passages),lambda f:(canon(f.terme),canon(f.contenu)))[:550]
    rng.shuffle(facts)
    # Si un terme a plusieurs définitions ou emplois dans la source, ne pas s'en servir comme distracteur.
    ambigu={canon(f.terme) for f in facts if sum(canon(z.terme)==canon(f.terme) for z in facts)>1}
    facts=[f for f in facts if canon(f.terme) not in ambigu]
    generated=[]
    if lvl<=2:
        for a in facts:
            inverser=lvl==2 or a.genre!="definition"
            if lvl==1 and a.genre=="definition":
                question=f"À quelle notion correspond cette définition ? « {a.contenu} »"
            else:
                question=question_fait(a,"desc")
            exact=a.contenu if inverser else a.terme
            peers=[b for b in facts if b.genre==a.genre and b!=a and not present(b.terme,a.contenu)
                   and canon(b.contenu)!=canon(a.contenu) and not present(a.terme,b.contenu)]
            if lvl==2:
                peers=[b for b in peers if near(a,b)]
                peers.sort(key=lambda b:near(a,b),reverse=True)
            generated.append(make(question,[],[exact],[a.preuve],lvl))
            if len(peers)<2:continue
            opts=[Option(exact,(a.preuve,),"Cette proposition correspond au passage du cours.")]
            for b in peers[:4 if lvl==2 else 3]:
                opts.append(Option(b.contenu if inverser else b.terme,(a.preuve,b.preuve),
                                   f"Dans le cours, cette proposition renvoie à « {b.terme} », pas à la notion visée par la question."))
            if len({canon(o.texte) for o in opts})==len(opts):
                generated.append(make(question,opts,[exact],[a.preuve],lvl,rng))
    elif lvl in (3,4):
        for i,a in enumerate(facts):
            linked=[b for b in facts[i+1:] if near(a,b)>=2 and canon(a.contenu)!=canon(b.contenu) and not present(a.terme,b.contenu) and not present(b.terme,a.contenu) and canon(a.contenu)!=canon(b.contenu)]
            linked.sort(key=lambda b:near(a,b),reverse=True)
            for b in linked[:3]:
                if lvl==3:
                    good=(a,b); proofs=[a.preuve,b.preuve]
                    text=f'Qu’est-ce qui distingue « {a.terme} » de « {b.terme} » ? Donne une description pour chaque notion, au format « notion : description ».'
                    correct=[f"{f.terme} : {f.contenu}" for f in good]
                    generated.append(make(text,[],correct,proofs,lvl))
                    n=f"« {a.terme} » et « {b.terme} »"
                    opts=groupe_options(good,facts,2,3)
                    if opts:
                        generated.append(make(f'Quelles propositions permettent de caractériser {n} ?',opts,[a.contenu,b.contenu],proofs,lvl,rng))
                    if choix=="unique":
                        solo=groupe_options([a],facts,2,4)
                        if solo:
                            generated.append(make(f'Quel extrait décrit « {a.terme} » plutôt que « {b.terme} » ?',solo,[a.contenu],proofs,lvl,rng))
                else:
                    third=[c for c in facts if c not in (a,b) and near(a,c)>=2 and near(b,c)>=2 and all(not present(c.terme,d.contenu) and not present(d.terme,c.contenu) and canon(d.contenu)!=canon(c.contenu) for d in (a,b))]
                    for c in third[:1]:
                        good=(a,b,c); proofs=[f.preuve for f in good]
                        sujets=", ".join(f"« {f.terme} »" for f in good)
                        correct=[f"{f.terme} : {f.contenu}" for f in good]
                        generated.append(make(f'Associe chacune des trois notions à sa description : {sujets}. Fais trois lignes au format « notion : description ».',[],correct,proofs,lvl))
                        opts=groupe_options(good,facts,2,2)
                        if opts:
                            generated.append(make(f'Quelles propositions caractérisent {sujets} ?',opts,[f.contenu for f in good],proofs,lvl,rng))
                        if choix=="unique":
                            solo=groupe_options([c],facts,3,4)
                            if solo:
                                generated.append(make(f'Parmi les extraits liés aux notions {sujets}, lequel décrit précisément « {c.terme} » ?',solo,[c.contenu],proofs,lvl,rng))
    else:
        cases=list(extraire_cas(passages))
        for situation,ans,preuves in cases:
            question=situation.rstrip(".!?")+". Quelle notion permet d’expliquer cette situation ?"
            if situation.endswith("?"):question=situation
            generated.append(make(question,[],[ans],preuves,lvl))
            # Les options de la vignette sont des réponses réellement données à d'autres cas
            # du même extrait, pas des diagnostics inventés ni déclarés faux sans preuve.
            voisins=[(b,p) for s,b,p in cases if canon(b)!=canon(ans) and p[0].source==preuves[0].source and not present(b,situation)]
            voisins=unique(voisins,lambda x:canon(x[0]))
            if len(voisins)>=3:
                opts=[Option(ans,preuves,"C’est la réponse donnée pour cette vignette dans le document.")]
                opts.extend(Option(b,preuves+p,"Ce terme est la réponse d’une autre vignette du cours, pas celle retenue ici.") for b,p in voisins[:4])
                generated.append(make(question,opts,[ans],preuves,lvl,rng))
    def accepte(q):
        if q.ouverte:return format in ("ouverte","mixte")
        return format in ("qcm","mixte") and (choix=="tous" or (choix=="unique" and len(q.reponses)==1) or (choix=="multiple" and len(q.reponses)>1))
    candidates=[q for q in generated if accepte(q)]
    rng.shuffle(candidates)
    if format=="mixte":
        libres=[q for q in candidates if q.ouverte]; fermes=[q for q in candidates if not q.ouverte]
        candidates=[]
        for i in range(max(len(libres),len(fermes))):
            for pool in (fermes,libres):
                if i<len(pool):candidates.append(pool[i])
    return unique(candidates,lambda q:tuple(sorted((p.source,canon(p.preuve)) for p in q.preuves)))[:nombre]

def correction_options(answers, q):
    """Chaque option incorrecte conserve l'extrait pertinent d'origine."""
    return [(chr(65+i),o,o.texte in answers,o.texte in q.reponses) for i,o in enumerate(q.options)]

def notions_a_revoir(answers, q):
    if corriger(answers,q).point==1:
        return ()
    if q.ouverte:
        return q.preuves
    pre=list(q.preuves)
    for _,o,c,v in correction_options(answers,q):
        if c!=v:pre.extend(o.preuves)
    return tuple(unique(pre,lambda p:(p.source,p.preuve)))
