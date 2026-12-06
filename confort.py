"""Lecture fractionnée, nombre demandé et barème du quiz."""
from dataclasses import replace
from random import Random
import re

from atelier import Extrait, Option, correction_options, gen_atelier, make, propre
from examen import corriger, present
from moteur import WORDS, STOP, canon, lire_pdf, lignes_glossaire, unique


def lecture_lot(data,debut,fin,ocr):
    """Renvoie aussi toute page dont l’OCR a échoué, sans bloquer le document."""
    limite=3 if ocr else 30
    dernier=min(fin,debut+limite-1)
    captures=[]; manquantes=[]
    if not ocr:
        captures, manquantes=lire_pdf(data,debut,dernier,False)
    else:
        for i in range(debut,dernier+1):
            try:
                lectures,_=lire_pdf(data,i,i,True)
            except ValueError:
                lectures,_=lire_pdf(data,i,i,False)
            if lectures:
                captures.extend(lectures)
            else:
                manquantes.append(i)
    return captures,manquantes,dernier+1


def trous(passages, mode, choix, rng):
    """Complément de rappel exact, pas une affirmation de fausseté scientifique."""
    if choix=="multiple" and mode=="qcm":
        return []
    lignes=unique(((s,p.source) for p in passages for s in lignes_glossaire(p.texte) if propre(s)),
                  lambda x:canon(x[0]))[:3000]
    rng.shuffle(lignes)
    mots={}
    for s,src in lignes:
        for w in WORDS.findall(s):
            if len(w)>=6 and not w.isupper() and canon(w) not in STOP:
                mots.setdefault(canon(w),(w,s,src))
        if len(mots)>1400:break
    ret=[]
    for s,src in lignes:
        if not 42<=len(s)<=280 or "?" in s or re.match(r"^(?:cas|vignette|réponse|corrigé|solution)\s*:",s,re.I):
            continue
        targets=[w for w in WORDS.findall(s) if (pair:=mots.get(canon(w))) and pair[0] and not w.isupper()]
        rng.shuffle(targets)
        for word in unique(targets,canon):
            pat=re.compile(r"(?<!\w)"+re.escape(word)+r"(?!\w)",re.I)
            if len(pat.findall(s))!=1:continue
            prev=pat.search(s).start()
            if prev<4:continue
            citation=Extrait(word,s,src)
            qtext="Quel mot exact complète le passage du cours ? « "+pat.sub("[…]",s,count=1)+" »"
            if mode in ("mixte","ouverte"):
                ret.append(make(qtext,[],[word],[citation],1))
            if mode!="ouverte" and choix!="multiple":
                distracteurs=[(w,t,z) for w,t,z in mots.values() if w[0].isupper()==word[0].isupper()
                    and abs(len(w)-len(word))<=5 and not present(w,s)
                    and canon(w).rstrip("s")!=canon(word).rstrip("s")]
                rng.shuffle(distracteurs)
                if len(distracteurs)>=2:
                    opts=[Option(word,(citation,),"Ce mot figure exactement à cet endroit dans le passage.")]
                    opts.extend(Option(w,(Extrait(w,t,z),),"Ce mot apparaît ailleurs dans les notes, pas à l’emplacement demandé.") for w,t,z in distracteurs[:3])
                    ret.append(make(qtext,opts,[word],[citation],1,rng))
            if (ret and ret[-1].citation==s):break
    return ret


def produire(passages,nombre,niveau,mode,choix,completer=True,seed=None):
    rng=Random(seed)
    niveaux=[niveau]
    if completer:
        niveaux+=sorted((n for n in range(1,6) if n!=niveau),
                        key=lambda n:(abs(n-niveau),n))
    result=[]; texts=set(); preuves=set()
    def prendre(items):
        for q in items:
            key=canon(q.texte)
            preuve=tuple(sorted((p.source,canon(p.preuve)) for p in q.preuves))
            if key in texts or preuve in preuves:continue
            result.append(q);texts.add(key);preuves.add(preuve)
            if len(result)>=nombre:return True
        return False

    for n in niveaux:
        if prendre(gen_atelier(passages,max(40,nombre*3),n,mode,choix,rng.randrange(2**30))):
            return result
    if completer:
        prendre(trous(passages,mode,choix,rng))
    return result


def noter(answers,q):
    r=corriger(answers,q)
    if q.ouverte or len(q.reponses)==1 or not answers or r.point==1:
        return r
    discordances=len(set(answers)^set(q.reponses))
    point={1:0.5,2:0.2}.get(discordances,0)
    return replace(r,statut="Partiellement correct" if point else r.statut,point=point)


def points(sets):
    return sum(round(p*10) for p in sets)/10


def afficher_note(p):
    return f"{p:g}".replace(".",",")
