"""Lecture fractionnée, nombre demandé et barème du quiz."""
from dataclasses import replace
from random import Random
import re

from qualite import selection, verifier_terme
from dossiers import noter_dossier
from examen import corriger
from moteur import canon, lire_page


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
            if etat in ("titre","vide"):
                manquantes[i]=etat
                continue
            try:
                extrait,recupere,panne=lire_page(doc[i-1],i,ocr)
                if extrait:
                    captures.append(extrait)
                else:
                    manquantes[i]="ocr_erreur" if panne else ("figure" if etat=="figure" else
                                   ("illisible" if ocr else "ocr_desactive"))
            except (ValueError,RuntimeError):
                manquantes[i]="ocr_erreur" if ocr else "illisible"
    return captures,manquantes if details else list(manquantes),dernier+1

def produire(passages,nombre,niveau,mode,choix,completer=True,seed=None,examen=False,historique=None):
    if examen:
        niveau,completer=5,False
    return selection(passages,nombre,niveau,mode,choix,completer,Random(seed),historique)

def noter(answers,q):
    if q.ouverte and answers:
        r=noter_dossier(answers,q) or verifier_terme(answers[0],q)
        if r is not None:
            return r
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
