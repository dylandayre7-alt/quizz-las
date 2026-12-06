"""Lecture fractionnée, nombre demandé et barème du quiz."""
from dataclasses import replace
from random import Random
import re

from atelier import gen_atelier
from examen import corriger
from diapositives import quiz_listes
from moteur import canon, lire_pdf


def etat_page(page):
    """Sépare un titre ou un schéma d'une page de texte scannée."""
    texte=page.get_text("text",sort=True)
    utiles=[s.strip() for s in texte.splitlines() if s.strip() and not s.strip().isdigit()]
    courts=sum(len(s.split()) for s in utiles)
    aire=page.rect.get_area()
    visu=max((max(0,m["bbox"][2]-m["bbox"][0])*max(0,m["bbox"][3]-m["bbox"][1])/aire
              for m in page.get_image_info()),default=0)
    if 0<courts<=5 and len(utiles)<=2 and visu<.10:
        return "titre"
    if 0<courts<=8 and len(utiles)<=3 and .10<=visu<.85:
        return "figure"
    if not utiles and visu==0 and not page.get_drawings():
        return "vide"
    return "a_lire"

def lecture_lot(data,debut,fin,ocr,details=False):
    """Renvoie aussi toute page dont l’OCR a échoué, sans bloquer le document."""
    import fitz
    dernier=min(fin,debut+(3 if ocr else 30)-1)
    captures=[]; manquantes={}
    with fitz.open(stream=data,filetype="pdf") as doc:
        for i in range(debut,dernier+1):
            try:
                etat=etat_page(doc[i-1])
            except (ValueError,RuntimeError):
                etat="a_lire"
            if etat!="a_lire":
                manquantes[i]=etat
                continue
            try:
                lectures,_=lire_pdf(data,i,i,ocr)
            except ValueError:
                lectures,_=lire_pdf(data,i,i,False)
            if lectures:
                captures.extend(lectures)
            else:
                manquantes[i]="illisible" if ocr else "ocr_desactive"
    return captures,manquantes if details else list(manquantes),dernier+1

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

    listes=quiz_listes(passages,mode,choix,rng)
    for n in niveaux:
        items=[q for q in listes if q.niveau==n]
        items+=gen_atelier(passages,max(40,nombre*3),n,mode,choix,rng.randrange(2**30))
        if prendre(items):return result
    return result


def noter(answers,q):
    if getattr(q,"liste_attendue",()) and answers:
        from examen import Correction, exact
        parts=[p.strip().lstrip("•- ") for p in re.split(r"[;\n]+",answers[0]) if p.strip()]
        valid=set(i for p in parts for i,v in enumerate(q.liste_attendue) if exact(p,v))
        if len(parts)==2 and len(valid)==2:
            return Correction("Correct",("Tes deux éléments figurent dans la liste du cours.",),1)
        return Correction("À vérifier",(f"{len(valid)} élément(s) reconnu(s) mot pour mot. D’autres reformulations peuvent être justes.",),None)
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
