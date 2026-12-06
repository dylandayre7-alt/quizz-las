"""Questions sourcées à partir de listes de diapositives, en français ou en anglais."""
from dataclasses import dataclass, replace
import re
from atelier import Extrait, Option, make, propre
from moteur import canon, compact, unique

BULLET=re.compile(r"^\s*[•●▪◦‣■]\s*(.+)")
LABEL=re.compile(r"^(?:(?:factors?\s+(?:influencing|affecting|determining)|determinants? of|"
    r"advantages of|limitations? of|components? of|causes? of|motivations for|selection based on|markers covering|modelling of|more difficult to implement|effective population size|all markers have an effect|based on a dna sample|gender independent|superior genetic progress|overall genetic value|"
    r"facteurs?\s+(?:influençant|déterminant|modifiant)|déterminants? de|"
    r"avantages? d[eu]|limites? d[eu]|composantes? d[eu]|causes? d[eu]|exemples? d[eu])\b|(?:advantages|limitations|examples|principles|methods|criteria|avantages|limites|exemples|principes|méthodes|critères)\s*[:.]?$)",re.I)
CREDIT=re.compile(r"^(?:slide adapted|from |source\s*:|copyright|adapté d[e’']|fig(?:ure)?\b)",re.I)
HEADER=re.compile(r"^(?:plan|summary|table des matières|outline|objectives|objectifs)\b",re.I)

@dataclass(frozen=True)
class Liste:
    sujet: str
    titre: str
    valeurs: tuple
    source: str
    texte: str

def listes(passages):
    for p in passages:
        items=[]
        for line in p.texte.splitlines():
            raw=line.strip()
            if CREDIT.match(raw):break
            m=BULLET.match(line)
            if m:
                items.append(m[1].strip())
            elif len(items) and raw and not re.fullmatch(r"\d+",raw):
                items[-1]+=" "+raw
        titres=[line.strip() for line in p.texte.splitlines() if line.strip()]
        if not titres or HEADER.match(titres[0]) or len(items)<3:continue
        titre=titres[0][:135].rstrip(" :.!")
        if BULLET.match(titre):titre=""
        marqueurs=[i for i,v in enumerate(items) if LABEL.match(v.rstrip(" :.").strip())]
        groupes=[]
        if re.fullmatch(r"selection strategies|stratégies de sélection",titre,re.I):
            vs=[v for v in items if re.match(r"selection based on|sélection sur",v,re.I)]
            if len(vs)>=3:groupes.append((titre,vs))
        if re.fullmatch(r"advantages of genomic selection|avantages de la sélection génomique",titre,re.I):
            vs=[v for v in items if re.match(r"superior genetic progress|based on a dna sample|gender independent|superior genetic progress|progrès génétique|indépend",v,re.I)]
            if len(vs)>=2:groupes.append((titre,vs))
        for j,i in enumerate(marqueurs):
            fin=marqueurs[j+1] if j+1<len(marqueurs) else len(items)
            label=compact(items[i]).rstrip(" :.")
            if len(label)>108 or "?" in label or re.match(r"^(?:example of an index distribution|examples?)\b",label,re.I):continue
            bouts=items[i+1:fin]
            if re.match(r"^motivations for switching",label,re.I):
                # The slide also provides complete independent rationale statements.
                bouts=[v for v in bouts if len(v)<=125]
            groupes.append((label,bouts))
        for label,bouts in groupes:
            if any(not propre(v) for v in [titre,label,*bouts]):continue
            vs=tuple(unique((compact(v).rstrip(" .;") for v in bouts
                     if 3<=len(v)<=125 and not CREDIT.match(v)
                     and not re.search(r"https?://|\S+@\S+",v)),canon))
            if len(vs)>=2:
                yield Liste(label,titre,vs,p.source,label+"\n"+"\n".join("• "+v for v in vs))


def libelle(g):
    s=g.sujet
    translations=(
      (r"^all markers have an effect$", "Comment les effets des marqueurs sont-ils pris en compte ?"),
      (r"^based on a dna sample$", "Quels avantages apporte l’utilisation d’un échantillon d’ADN en sélection génomique ?"),
      (r"^gender independent$", "Quelles possibilités sont liées au fait que la sélection génomique ne dépend pas du sexe ?"),
      (r"^selection strategies$", "Quelles stratégies de sélection sont présentées ?"),
      (r"^advantages of genomic selection$", "Quels avantages présente la sélection génomique ?"),
      (r"^advantages of the tested bulls$", "Quels avantages sont associés aux taureaux testés ?"),
      (r"^more difficult to implement$", "Quels éléments compliquent la sélection génomique chez les bovins BBB ?" if "bbb" in g.titre.lower() else f"Quelles difficultés de mise en œuvre sont présentées sous « {g.titre} » ?"),
      (r"^motivations for switching to genomic selection in cattle$", "Qu’est-ce qui a motivé le passage à la sélection génomique chez les bovins ?"),
      (r"^markers covering the entire genome$", "Quelles caractéristiques présentent les marqueurs couvrant tout le génome ?"),
      (r"^modelling of the entire genome$", "Qu’implique la modélisation de l’ensemble du génome ?"),
      (r"^selection based on offspring.*$", "Quelles caractéristiques présente la sélection sur descendance ?"),
      (r"^factors? (?:influencing|affecting|determining) (?:the )?genetic progress.*$","Quels facteurs influencent le progrès génétique ?"),
      (r"^factors? (?:influencing|affecting|determining) (?:the )?accuracy of breeding values.*$","Quels facteurs influencent la précision des valeurs génétiques ?"),
      (r"^factors? (?:influencing|affecting|determining) (.+)$","Quels éléments influencent « {x} » ?"),
      (r"^(?:facteurs? influençant|facteurs? déterminant) (.+)$","Quels facteurs influencent « {x} » ?"),
      (r"^advantages of (.+)$","Quels avantages sont associés à « {x} » ?"),
      (r"^limitations? of (.+)$","Quelles limites sont associées à « {x} » ?"),
      (r"^causes? of (.+)$","Quelles causes sont citées pour « {x} » ?"),
      (r"^components? of (.+)$","Quelles sont les composantes de « {x} » ?"),
    )
    for pat,forme in translations:
        m=re.match(pat,s,re.I)
        if m:return forme.format(x=m[1] if m.lastindex else "")
    if g.titre and re.fullmatch(r"advantages|avantages",s,re.I):
        return f"Quels avantages sont présentés pour « {g.titre} » ?"
    return f"Quels éléments sont associés à « {s} » ?"

def quiz_listes(passages, mode, choix, rng):
    groupes=unique(listes(passages),lambda g:(canon(g.sujet),tuple(map(canon,g.valeurs))))
    rng.shuffle(groupes)
    result=[]
    for g in groupes:
        question=libelle(g)
        precedent=Extrait(g.sujet,g.texte,g.source)
        different=[]
        mots={canon(x).rstrip("s") for x in g.valeurs}
        for h in groupes:
            if canon(h.sujet)==canon(g.sujet) or h.source==g.source:continue
            # Une proposition provenant d'une autre liste ne doit pas presque dupliquer la bonne.
            for valeur in h.valeurs:
                key=canon(valeur).rstrip("s")
                if key in mots or any(key in v or v in key for v in mots):continue
                different.append(Option(valeur,(Extrait(h.sujet,h.texte,h.source),),
                  f"Cet élément figure sous « {h.sujet} », pas dans la liste demandée."))
        rng.shuffle(different)
        different=unique(different,lambda x:canon(x.texte))
        if mode in ("mixte","ouverte"):
            q=make(question+" Cite deux éléments.",[],[" ; ".join(g.valeurs[:2])],[precedent],3)
            result.append(replace(q,liste_attendue=g.valeurs))
        if mode=="ouverte":continue
        requis=1 if choix=="unique" else min(3,len(g.valeurs))
        if len(different)<5-requis:continue
        vals=list(g.valeurs);rng.shuffle(vals);vals=vals[:requis]
        assert all(v in g.texte for v in vals)
        bonnes=[Option(v,(precedent,),"Cet élément est explicitement rattaché à la notion dans la diapositive.") for v in vals]
        if requis==1:
            question=question+" Sélectionne une proposition."
        result.append(make(question,bonnes+different[:5-requis],vals,[precedent],2 if requis==1 else 3,rng))
    if mode=="mixte":
        groupes={}
        for q in result:
            key=tuple((p.source,p.preuve) for p in q.preuves)
            groupes.setdefault(key,[]).append(q)
        choisis=[]
        for i,variants in enumerate(groupes.values()):
            prefer_ouverte=bool(i%2)
            q=next((x for x in variants if x.ouverte==prefer_ouverte),variants[0])
            choisis.append(q)
        return choisis
    return result
