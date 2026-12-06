import re
import os
import unittest
from io import BytesIO
from unittest.mock import patch
import fitz
from docx import Document
from streamlit.testing.v1 import AppTest
from examen import corriger, generer_examen, exact
from atelier import gen_atelier, correction_options, notions_a_revoir
from confort import afficher_note, lecture_lot, noter, points, produire
from moteur import Question, Passage, generer, lire_pdf, lire_word, reponse_exacte

T="""Proximal : situé près de l’origine d’une structure.
Distal : situé loin de l’origine d’une structure.
Médial : situé près du plan médian.
Latéral : situé loin du plan médian.
Une articulation mobile permet le déplacement des surfaces osseuses.
Le tendon transmet la force produite par une contraction musculaire.
La ventilation renouvelle l’air présent dans les voies respiratoires.
La perfusion distribue le sang dans les capillaires du tissu."""

def pdf_data():
    with fitz.open() as d:
        p=d.new_page()
        for i,s in enumerate(T.splitlines()):
            p.insert_text((42,65+i*18),s)
        d.new_page().insert_text((42,65),"Page seconde distincte avec une longue mention lisible.")
        return d.tobytes()

class Moteur(unittest.TestCase):
    def test_questions_source(self):
        for niveau in (1,2,3):
            qs=generer([Passage(T,'Test')],20,niveau,13)
            self.assertGreaterEqual(len(qs),6)
            self.assertEqual(len(qs),len(set(x.citation for x in qs)))
            for q in qs:
                self.assertEqual(q.source,'Test')
                self.assertTrue(set(q.reponses)<=set(q.choix))
                self.assertEqual(len(q.choix),len(set(q.choix)))
                for a in q.reponses:self.assertIn(a,q.citation)
    def test_formats_et_passages(self):
        for mode in ("qcm","ouverte","mixte"):
            items=generer([Passage(T,'Cours · p. 6')],6,2,9,mode=mode)
            self.assertEqual(len(items),6)
            self.assertEqual(len({q.citation for q in items}),6)
            self.assertEqual({q.ouverte for q in items},{"qcm":{False},"ouverte":{True},"mixte":{False,True}}[mode])
            for q in items:
                self.assertIn(q.citation,T)
                self.assertEqual(q.source,'Cours · p. 6')
                self.assertEqual(q.ouverte,not bool(q.choix))
                self.assertIn(q.reponses[0],q.citation)
        self.assertTrue(any("Comment le cours définit-il" in q.texte for q in generer([Passage(T,"Test")],20,2,0,mode="ouverte")))
        self.assertTrue(reponse_exacte("MÉDIAL ! ", "médial."))
        self.assertFalse(reponse_exacte("près du centre", "plus proche du milieu"))

    def test_text_pagination(self):
        pages,scans=lire_pdf(pdf_data(),1,1)
        self.assertEqual((len(pages),scans),(1,[]))
        self.assertIn('Proximal',pages[0].texte)
        self.assertNotIn('distincte',pages[0].texte)
        with self.assertRaises(ValueError):lire_pdf(pdf_data(),2,3)
    def test_scan_local(self):
        with fitz.open(stream=pdf_data(),filetype='pdf') as source, fitz.open() as d:
            pix=source[0].get_pixmap(dpi=210)
            target=d.new_page(width=source[0].rect.width,height=source[0].rect.height)
            target.insert_image(target.rect,pixmap=pix)
            bytes=d.tobytes()
        self.assertEqual(lire_pdf(bytes,1,1,False),([],[1]))
        import shutil,subprocess
        if not shutil.which("tesseract") or "eng" not in subprocess.check_output(["tesseract","--list-langs"],text=True):
            self.skipTest("Tesseract anglais absent")
        passg,scans=lire_pdf(bytes,1,1,True,'eng')
        self.assertEqual(scans,[1])
        self.assertIn('Proximal',passg[0].texte)
    def test_word(self):
        d=Document()
        d.add_paragraph('Titre')
        d.add_paragraph(T)
        b=BytesIO();d.save(b)
        x=lire_word(b.getvalue())
        self.assertIn("Proximal",x[1].texte)
    def test_word_tableau_numerique_niveau_5(self):
        d=Document()
        d.add_paragraph("Deux critères sur un tableau de mesures.")
        tab=d.add_table(rows=5,cols=3)
        vals=[("Lot","Indice de lisibilité","Indice de stabilité"),("A","2","3"),("B","4","5"),("C","4","1"),("D","1","5")]
        for row,values in zip(tab.rows,vals):
            for c,v in zip(row.cells,values):c.text=v
        data=BytesIO();d.save(data)
        p=lire_word(data.getvalue())
        q=produire(p,10,1,"qcm","unique",True,8,examen=True)[0]
        self.assertEqual(q.reponses,("A et B",))
        self.assertEqual(q.niveau,5)
        self.assertIn("Word · tableau", q.source)

    def test_cas_conditions_produit_sans_banque(self):
        p=[Passage("Si la quantité de sédiments augmente, alors la visibilité locale du plan d’eau diminue. Lorsque la quantité de sédiments se stabilise, la visibilité locale peut être mesurée de façon reproductible.", "PDF · page 2")]
        q=produire(p,10,1,"qcm","multiple",True,8,examen=True)[0]
        self.assertEqual(q.niveau,5)
        self.assertEqual(len(q.reponses),2)
        self.assertIn("augment",q.contexte)
        self.assertIn("d’eau",q.explication)

    def test_sans_matiere(self):
        self.assertEqual(generer([Passage("Petit titre","A")],30,2,1),[])
        self.assertEqual(generer([Passage("Incubation : Le protocole expérimental ne doit pas servir de question.","A")],30,2,1),[])

E=T+"""
Systole : phase de contraction d’une cavité cardiaque.
Diastole : phase de relâchement d’une cavité cardiaque.
Cas : Chez un chien, une cavité cardiaque se contracte et éjecte son contenu. Quelle phase est observée ?
Réponse : Systole
"""

class Examen(unittest.TestCase):
    def test_vignettes_qrm_et_provenance(self):
        for mode in ("qcm","ouverte","mixte"):
            qs=generer_examen([Passage(E,"PDF · page 4")],15,mode,seed=8)
            self.assertTrue(qs)
            self.assertEqual(len(qs),len({q.citation for q in qs}))
            self.assertTrue(all(q.source=="PDF · page 4" and all(c.strip() in E for c in q.citation.splitlines()) for q in qs))
            self.assertEqual({q.ouverte for q in qs},{"qcm":{False},"ouverte":{True},"mixte":{False,True}}[mode])
            self.assertTrue(any("Vignette" in q.texte for q in qs))
            if mode!="ouverte":
                rm=next(q for q in qs if q.texte.startswith("QRM"))
                self.assertEqual(len(rm.choix),5)
                self.assertEqual(len(rm.reponses),2)
                self.assertEqual(corriger(rm.reponses,rm).point,1)
                f=next(x for x in rm.choix if x not in rm.reponses)
                self.assertEqual(corriger((rm.reponses[0],f),rm).point,0)
                self.assertEqual(len(corriger((rm.reponses[0],f),rm).details),2)
    def test_notions_et_inversions(self):
        q=Question("Explique la systole",(),("Phase de contraction d’une cavité cardiaque",),"…","PDF · page 4","",True)
        v=corriger(("Une cavité cardiaque se contracte.",),q)
        self.assertIsNone(v.point)
        self.assertTrue(any("repérés" in x and "contraction" in x for x in v.details))
        self.assertTrue(any("Contraste" in x for x in corriger(("Relâchement de la cavité cardiaque.",),q).details))
        self.assertTrue(any("Négation" in x for x in corriger(("La cavité cardiaque ne se contracte jamais.",),q).details))
        self.assertEqual(corriger(q.reponses,q).point,1)
        self.assertTrue(exact("phase de relaxation", "phase de relâchement"))
        self.assertFalse(exact("phase de contraction", "phase de relâchement"))
        self.assertFalse(exact("-0,5 mL","+0,5 mL"))
        self.assertFalse(exact("1,5 mL","15 mL"))
        self.assertFalse(exact("0,5 mL","0,5 L"))
    def test_comparaison_sans_credit_inverse(self):
        qs=generer_examen([Passage(E,"PDF · page 4")],20,"ouverte",seed=6)
        q=next(x for x in qs if set(z.split(":")[0].strip() for z in x.reponses)=={"Systole","Diastole"})
        a,b=[x.split(":",1) for x in q.reponses]
        self.assertEqual(corriger(("\n".join(q.reponses),),q).point,1)
        inv=corriger((a[0]+":"+b[1]+"\n"+b[0]+":"+a[1],),q)
        self.assertIsNone(inv.point)
        self.assertTrue(all("autre notion" in x for x in inv.details))
    def test_refus_remplissage_automatique(self):
        self.assertEqual(generer_examen([Passage("Le tendon transmet la force. Phrase isolée.","A")],20),[])

M="""Proximal : situé près du point de référence dans le plan de comparaison.
Distal : situé loin du point de référence dans le plan de comparaison.
Médial : situé près du plan médian pris comme point de référence.
Latéral : situé loin du plan médian pris comme point de référence.
Crânial : orienté vers la tête dans ce système de référence.
Caudal : orienté vers la queue dans ce système de référence.
Systole : phase de contraction d’une cavité cardiaque.
Diastole : phase de relâchement d’une cavité cardiaque.
Cas : Une cavité se contracte et éjecte son contenu. Quelle phase est observée ? → Systole
Cas : La cavité se relâche après une contraction. Quelle phase est observée ? → Diastole
Cas : L’articulation la plus proche du point de départ du membre est observée. Quel repère la décrit ? → Proximal
Cas : L’articulation la plus éloignée du point de départ du membre est observée. Quel repère la décrit ? → Distal
Cas : Une structure est décalée de côté par rapport au plan médian. Quel repère la décrit ? → Latéral"""

class Atelier(unittest.TestCase):
    def test_niveaux_et_provenance(self):
        for lvl in range(1,6):
            qs=gen_atelier([Passage(M,"PDF · page 4")],15,lvl,format="mixte",seed=3)
            self.assertTrue(qs,lvl)
            for q in qs:
                self.assertEqual(q.niveau,lvl)
                for ex in q.preuves:
                    self.assertTrue(all(l in M for l in ex.preuve.splitlines()))
                for o in q.options:
                    self.assertTrue(all(l in M for p in o.preuves for l in p.preuve.splitlines()))
                    self.assertTrue(any(o.texte in p.preuve for p in o.preuves),o)
                    self.assertTrue(o.motif)

    def test_selecteurs_et_diffusion_attendue(self):
        for lvl,choix,format,nb in ((1,"unique","qcm",1),(2,"unique","qcm",1),(3,"multiple","qcm",2),(4,"multiple","qcm",3),(5,"unique","qcm",1)):
            qs=gen_atelier([Passage(M,"Notes · bloc 1")],10,lvl,format,choix,seed=8)
            self.assertTrue(qs,lvl)
            self.assertTrue(all(len(q.reponses)==nb and not q.ouverte for q in qs))
        self.assertEqual(gen_atelier([Passage("Petit titre","A")],10,5),[])
        self.assertEqual(gen_atelier([Passage("Cas : Une situation biologique pourrait modifier ce résultat. → Inoculation expérimentale","A")],5,5,"ouverte"),[])

    def test_lien_entre_deux_paragraphes_word(self):
        p=[Passage("Cas : Chez un chien, une cavité se contracte et éjecte son contenu.","Word · paragraphe 1"),
           Passage("Réponse : Systole","Word · paragraphe 2")]
        qs=gen_atelier(p,5,5,"ouverte")
        self.assertEqual(len(qs),1)
        self.assertEqual(len(qs[0].preuves),2)
        self.assertEqual(qs[0].reponses,("Systole",))

    def test_pourquoi_et_plan_revision(self):
        q=gen_atelier([Passage(M,"PDF · page 4")],1,3,"qcm","multiple",seed=9)[0]
        bad=next(o.texte for o in q.options if o.texte not in q.reponses)
        res=correction_options((bad,),q)
        self.assertEqual([x[1].texte for x in res if x[2] and not x[3]],[bad])
        self.assertGreater(len(notions_a_revoir((bad,),q)),2)
        self.assertEqual(notions_a_revoir(q.reponses,q),())

class Confort(unittest.TestCase):
    def test_six_questions_et_aucun_remplissage_invente(self):
        for niveau in (1,2,3,4,5):
            result=produire([Passage(M,"PDF · page 4")],6,niveau,"qcm","tous",True,seed=30)
            self.assertEqual(len(result),6,niveau)
            self.assertEqual(len({q.texte for q in result}),6)
            self.assertTrue(all(not q.ouverte and all(line in M for p in q.preuves for line in p.preuve.splitlines()) for q in result))
        court=produire([Passage("Petit titre","A")],6,5,"qcm","tous",True,seed=1)
        self.assertEqual(court,[])
        strict=produire([Passage(M,"A")],6,5,"qcm","unique",False,seed=1)
        self.assertTrue(all(x.niveau==5 for x in strict))
        self.assertTrue(all(len(x.reponses)>1 for x in produire([Passage(M,"A")],6,1,"qcm","multiple",True,seed=1)))

    def test_lire_pdf_entier_au_dela_de_15_pages(self):
        with fitz.open() as pdf:
            for i in range(67):
                p=pdf.new_page()
                p.insert_text((55,90),f"Chapitre {i+1} : mots et phrases utiles pour un test de lecture.")
            data=pdf.tobytes()
        all_pages=[];start=1
        while start<=67:
            seen,missing,start=lecture_lot(data,start,67,False)
            self.assertFalse(missing)
            all_pages.extend(seen)
        self.assertEqual(len(all_pages),67)
        self.assertEqual(all_pages[-1].source,"PDF · page 67")
        seen,missing,next_page=lecture_lot(data,31,37,True)
        self.assertEqual((len(seen),missing,next_page),(3,[],34))

    def test_barème_qcm_et_score_sans_arrondi_flottant(self):
        q=gen_atelier([Passage(M,"A")],1,3,"qcm","multiple",seed=3)[0]
        bad=next(v for v in q.choix if v not in q.reponses)
        self.assertEqual(noter(q.reponses,q).point,1)
        self.assertEqual(noter((q.reponses[0],),q).point,0.5)
        self.assertEqual(noter((q.reponses[0],bad),q).point,0.2)
        self.assertEqual(noter((),q).point,0)
        self.assertEqual(afficher_note(points([0.2,0.2,0.2,0.5])),"1,1")

class Diapositives(unittest.TestCase):
    def test_bullets_et_questions_naturelles(self):
        slides=[
          Passage("Selection strategies\n• Selection based on individual performance\n• Selection based on offspring\n• Selection based on parents\n• Selection based on sibling performance","PDF · page 1"),
          Passage("Results\n• Factors influencing genetic progress\n• Accuracy of breeding values\n• Intensity of selection\n• Generation interval\n• Genetic variation","PDF · page 2"),
          Passage("Results\n• Factors affecting the accuracy of breeding values\n• Accuracy of phenotypes\n• Volume of data\n• Direct measurements","PDF · page 3"),
          Passage("Methods\n• More difficult to implement\n• Smaller population\n• Lack of data collection and sharing\n• Fewer offspring","PDF · page 4"),
          Passage("Advantages of genomic selection\n• Superior genetic progress\n• Based on a DNA sample\n• Gender independent","PDF · page 5"),
          Passage("Genomic selection\n• Modelling of the entire genome\n• Not limited to a few regions\n• No prior detection required","PDF · page 6")]
        for mode,choix in (("qcm","unique"),("qcm","multiple"),("mixte","tous"),("ouverte","tous")):
            qs=produire(slides,6,3,mode,choix,True,seed=8)
            self.assertTrue(qs)
            self.assertLessEqual(len(qs),6)
            if mode=="mixte":self.assertEqual({q.ouverte for q in qs},{False,True})
            for q in qs:
                self.assertNotIn("Quel mot exact",q.texte)
                self.assertTrue(q.explication)
                self.assertTrue(all(o.preuves for o in q.options))
        qs=produire(slides,6,3,"ouverte","tous",True,seed=8)
        q=next(z for z in qs if len(z.liste_attendue)>=3)
        self.assertEqual(noter((" ; ".join(q.liste_attendue[-2:]),),q).point,1)

    def test_titre_et_figure_ne_sont_pas_erreurs_ocr(self):
        with fitz.open() as pdf:
            p=pdf.new_page()
            p.insert_text((60,180),"Section title")
            p=pdf.new_page()
            p.insert_text((60,102),"Chart")
            pix=fitz.Pixmap(fitz.csRGB,fitz.IRect(0,0,320,200),False)
            pix.clear_with(210)
            p.insert_image(fitz.Rect(65,145,535,495),pixmap=pix)
            p=pdf.new_page()
            p.insert_text((60,95),"Text copied from six or more words on page three.")
            data=pdf.tobytes()
        got,ignore,nxt=lecture_lot(data,1,3,True,details=True)
        self.assertEqual(ignore,{1:"titre",2:"figure"})
        self.assertEqual(nxt,4)
        self.assertEqual(len(got),1)

DOSSIER_NUM="""The interval between two calvings of a cow is 12 days shorter than average and the heritability is 0.25 (25%), only 3 days would be explained by genetic factors.
An individual is 8 cm taller than average and the heritability is 0.50 (50%), approximately 4 cm will be explained by genetic factors, and 4 cm by other unknown factors."""

class Dossiers(unittest.TestCase):
    def test_niveau_max_strict_et_formats(self):
        for fmt,choix in (("ouverte","tous"),("qcm","unique"),("qcm","multiple"),("mixte","tous")):
            notes=[Passage(DOSSIER_NUM,"PDF · page 13"),Passage(M,"PDF · page 4")]
            q=produire(notes,6,1,fmt,choix,True,seed=8,examen=True)
            self.assertEqual(len(q),1)
            self.assertTrue(all(x.niveau==5 and "12 jours" in x.contexte for x in q))
            self.assertIn("3 jours",q[0].explication)
            if fmt=="qcm":
                self.assertEqual(noter(q[0].reponses,q[0]).point,1)
                self.assertEqual(len(q[0].reponses),1 if choix=="unique" else 2)

    def test_calcul_court_avec_unite(self):
        q=produire([Passage(DOSSIER_NUM,"P")],1,3,"ouverte","tous",False,8)[0]
        self.assertEqual(noter(("3,0 j",),q).point,1)
        self.assertEqual(noter(("12 jours",),q).point,0)
        self.assertIsNone(noter(("3 cm",),q).point)

    def test_demande_de_raisonnement_change_avec_le_curseur(self):
        p=[Passage(DOSSIER_NUM,"PDF · page 13")]
        qs=[produire(p,1,i,"qcm","unique",False,seed=8)[0] for i in [1,3,4,5]]
        self.assertEqual(len({q.texte for q in qs}),4)
        self.assertEqual([q.niveau for q in qs],[1,3,4,5])
        self.assertIn("démarche",qs[-1].texte)
        self.assertEqual(produire([Passage(DOSSIER_NUM.replace("only 3 days","only 2 days"),"P")],6,5,"mixte","tous",True,8,examen=True),[])

COURS_INEDITS = {
"hydrologie": [
("Parcours de l’eau", [
"L’évaporation est la transformation de l’eau liquide en vapeur.",
"La condensation est la transformation de la vapeur d’eau en eau liquide.",
"La sublimation est la transformation directe de la glace en vapeur d’eau.",
"La solidification est la transformation de l’eau liquide en glace.",
"La fusion est la transformation de la glace en eau liquide.",
"La précipitation est la chute de l’eau condensée vers la surface du sol.",
"La fonte rapide du manteau neigeux entraîne une hausse du débit du torrent.",
"Une hausse du débit du torrent provoque une montée du niveau de la rivière.",
"La baisse du niveau de la rivière provoque le retrait de l’eau des berges.",
"Le retrait de l’eau des berges entraîne l’exposition des sédiments déposés.",
]),
("Pluie et infiltration",[
"Le sol argileux retient l’eau dans ses petits pores.",
"Le sol sableux laisse s’infiltrer rapidement l’eau de pluie.",
"Le fossé végétalisé ralentit l’eau de ruissellement.",
"Le bassin de rétention limite la vitesse d’arrivée de l’eau en aval.",
"Le sol imperméabilisé favorise le ruissellement vers les zones basses.",
"La végétation dense limite le ruissellement à la surface du sol.",
]),
],
"optique":[
("Vision et correction",[
"La réflexion est le renvoi de la lumière par une surface.",
"La réfraction est le changement de direction de la lumière entre deux milieux.",
"La diffraction est l’étalement de la lumière au voisinage d’un obstacle.",
"La dispersion est la séparation de la lumière selon ses longueurs d’onde.",
"La lumière monochromatique contient une seule longueur d’onde.",
"La lumière polychromatique contient plusieurs longueurs d’onde.",
"Le miroir plan produit une image virtuelle de l’objet.",
"Le miroir convexe produit une image droite et réduite de l’objet.",
"Le diaphragme régule la quantité de lumière qui traverse l’appareil.",
"Le filtre coloré réduit la quantité de lumière transmise dans certaines bandes.",
"Le prisme produit une séparation des composantes de la lumière blanche.",
"Le réseau produit des maxima de lumière à des angles déterminés.",
]),
],
}
def docx_cours(chap):
 d=Document()
 for titre,notes in chap:
  d.add_heading(titre,level=1)
  for n in notes:d.add_paragraph(n)
 b=BytesIO();d.save(b);return b.getvalue()

class AncrageGenerique(unittest.TestCase):
    def test_domaines_ordinaires_hors_banque(self):
        for theme,chap in COURS_INEDITS.items():
            source=lire_word(docx_cours(chap))
            for mode,type_q in (("qcm","unique"),("qcm","multiple"),("ouverte","tous"),("mixte","tous")):
                qs=produire(source,10,2,mode,type_q,True,seed=8)
                self.assertLessEqual(len(qs),10)
                if mode in ("mixte","ouverte") or type_q=="unique":
                    self.assertTrue(qs)
                if mode=="mixte":
                    self.assertTrue(any(q.ouverte for q in qs))
                self.assertFalse(any("fiches ont perdu" in q.contexte for q in qs))
                for q in qs:
                    self.assertTrue(q.explication and q.preuves)
                    self.assertNotIn("cas-sources",q.cle_dossier)
                    for e in [*q.preuves,*(p for o in q.options for p in o.preuves)]:
                        self.assertTrue(any(p.source==e.source and e.preuve in p.texte for p in source),e)
                    if not q.ouverte:
                        self.assertEqual(noter(q.reponses,q).point,1)
                        self.assertIsNotNone(next(o for o in q.choix if o not in q.reponses))

    def test_examen_exige_deux_maillons_sans_promouvoir_une_definition(self):
        p=lire_word(docx_cours(COURS_INEDITS["hydrologie"]))
        qs=produire(p,10,2,"mixte","tous",True,seed=8,examen=True)
        self.assertEqual(len(qs),3)
        self.assertTrue(all(q.niveau==5 for q in qs))
        chaines=[q for q in qs if q.cle_dossier.startswith("chaine:")]
        trajets=[q for q in qs if q.cle_dossier.startswith("trajet:")]
        self.assertEqual(len(chaines),2)
        self.assertEqual(len(trajets),1)
        self.assertTrue(all(len(q.preuves)==2 for q in chaines))
        self.assertEqual(len(trajets[0].preuves),3)
        amputes=[x for x in p if "provoque" not in x.texte and "sublimation" not in x.texte]
        self.assertEqual(produire(amputes,10,5,"mixte","tous",True,seed=8,examen=True),[])

    def test_trajet_avance_quand_les_trois_passages_sont_presents(self):
        p=lire_word(docx_cours(COURS_INEDITS["hydrologie"]))
        p=[x for x in p if "transformation" in x.texte]
        for fmt,type_q in (("qcm","unique"),("qcm","multiple"),("ouverte","tous")):
            qs=produire(p,10,5,fmt,type_q,False,seed=8,examen=True)
            self.assertEqual(len(qs),1)
            q=qs[0]
            self.assertIn("Le parcours A",q.contexte)
            self.assertTrue(all(any(z.source==ex.source and ex.preuve in z.texte for z in p) for ex in q.preuves))
            self.assertIn("fusion",q.explication)
            self.assertIn("évaporation",q.explication)
            self.assertIn("sublimation",q.explication)

    def test_pas_de_question_depuis_titre_tronque_ou_hypothese(self):
        mauvais=[Passage("Résultats : à compléter", "A"),Passage("La méthode utilise des", "B"),
                 Passage("Il produit la réponse sous toutes les conditions.", "C"),
                 Passage("La conclusion serait probablement un gain de vitesse.", "D")]
        self.assertEqual(produire(mauvais,10,2,"qcm","tous",True,seed=8),[])

class Physiologie(unittest.TestCase):
    def test_comparaison_ovarienne_exige_les_deux_regions(self):
        p=[
            Passage("Le cortex correspond à la partie externe de l’ovaire. Il contient des follicules ovariens à différents stades.", "Word · paragraphe 3"),
            Passage("La médullaire profonde contient des cellules musculaires lisses près des vaisseaux.", "Word · paragraphe 4"),
        ]
        for fmt,choix in (("qcm","unique"),("qcm","multiple"),("ouverte","tous")):
            qs=produire(p,10,5,fmt,choix,examen=True,seed=8)
            self.assertEqual(len(qs),1)
            q=qs[0]
            self.assertEqual(q.niveau,5)
            self.assertTrue(q.contexte and q.explication)
            self.assertIn("Word · paragraphe 3",q.source)
            self.assertIn("Word · paragraphe 4",q.source)
            self.assertEqual(noter(q.reponses,q).point,1)
        self.assertEqual(produire(p[:1],10,5,"mixte","tous",examen=True,seed=8),[])

PROGRESSIONS = [
    "Le croquis initial évolue en maquette en papier puis en modèle en volume.",
    "Le devis provisoire évolue en estimation détaillée puis en dossier validé.",
    "Le projet de classe devient un atelier pratique puis une exposition publique.",
    "La parcelle semée évolue en couverture végétale puis en prairie permanente.",
    "Le dossier incomplet devient un formulaire acceptable puis une demande enregistrée.",
    "Le signal brut évolue en tracé corrigé puis en courbe étalonnée.",
    "Le concept préliminaire évolue en schéma fonctionnel puis en prototype utilisable.",
    "Le relevé papier évolue en tableau numérique puis en graphique mensuel.",
    "Le projet local évolue en accord de principe puis en contrat définitif.",
    "Le texte manuscrit devient un brouillon annoté puis une version révisée.",
    "Le plan provisoire évolue en plan révisé puis en schéma définitif.",
]

class Interface(unittest.TestCase):
    def app(self):
        return AppTest.from_file('app.py',default_timeout=12).run()

    def bouton(self,app,label):
        return next(x for x in app.button if x.label==label)

    def start(self,app,level):
        next(x for x in app.slider if x.label=="Difficulté").set_value(level)
        app.text_area[0].set_value(M).run()
        self.bouton(app,"Générer le quiz").click().run()
        self.assertFalse(app.exception)
        return app.session_state["quiz"]

    def test_relance_prefere_questions_inedites_et_cinq_cases(self):
        from variantes import cle_question
        app=self.app()
        app.number_input[0].set_value(3).run()
        notes=docx_cours(COURS_INEDITS["hydrologie"] + [("Évolutions documentées", PROGRESSIONS)])
        passages=lire_word(notes)
        app.text_area[0].set_value("\n\n".join(p.texte for p in passages if "paragraphes" not in p.source)).run()
        self.bouton(app,"Générer le quiz").click().run()
        self.assertFalse(app.exception)
        a=app.session_state["quiz"]
        self.assertEqual(len(a),3)
        self.bouton(app,"Générer le quiz").click().run()
        self.assertFalse(app.exception)
        b=app.session_state["quiz"]
        self.assertEqual(len(b),3)
        self.assertFalse({cle_question(q) for q in a}&{cle_question(q) for q in b})
        self.assertEqual(len([c for c in app.checkbox if re.match(r"^[A-E]\. ",c.label)]),15)
        self.assertTrue(all(len(q.options)==5 and len(set(q.choix))==5 and noter(q.reponses,q).point==1 for q in a+b))

    def test_app_import_d_un_word_hors_banque_et_corrige(self):
        from streamlit.delta_generator import DeltaGenerator
        class Fichier(BytesIO):
            def __init__(self,data):
                super().__init__(data)
                self.size=len(data)
        fichier=Fichier(docx_cours(COURS_INEDITS["hydrologie"] + [("Évolutions documentées", PROGRESSIONS)]))
        def upload(self,label,*args,**kwargs):
            return fichier if label.startswith("Notes Word") else None
        with patch.object(DeltaGenerator,"file_uploader",upload):
            app=self.app()
            self.bouton(app,"Générer le quiz").click().run()
            self.assertFalse(app.exception)
            self.assertTrue(any("10 / 10" in x.value for x in app.success))
            self.bouton(app,"Corriger le quiz").click().run()
            self.assertFalse(app.exception)
            self.assertTrue(any("Ce qu’il fallait comprendre" in m.value for m in app.markdown))
            self.assertTrue(any("Word · paragraphe" in c.value for c in app.caption))

    def test_app_assemble_un_quiz_de_six_sur_pdf_long(self):
        from streamlit.delta_generator import DeltaGenerator
        class Fichier(BytesIO):
            file_id="fixture-pdf"
            def __init__(self,data):
                super().__init__(data)
                self.size=len(data)
        with fitz.open() as pdf:
            for i in range(34):
                p=pdf.new_page()
                p.insert_text((55,76),f"Chapitre {i+1} : mots et phrases utiles pour un test de lecture.")
                if i==33:
                    for j,line in enumerate(M.splitlines()[:8]):
                        p.insert_text((55,102+j*19),line)
            data=pdf.tobytes()
        file=Fichier(data)
        def upload(self,label,*args,**kwargs):
            return file if label=="PDF" else None
        with patch.object(DeltaGenerator,"file_uploader",upload):
            app=self.app()
            next(x for x in app.toggle if x.label.startswith("Lire les pages scannées")).set_value(False)
            next(x for x in app.number_input if x.label=="Nombre de questions").set_value(6).run()
            self.bouton(app,"Générer le quiz").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.session_state["quiz"]),6)
        self.assertTrue(any("6 / 6" in x.value for x in app.success))
        self.assertTrue(any("34" in q.source for q in app.session_state["quiz"]))

    def test_session_choix_unique(self):
        app=self.app()
        app.selectbox[0].set_value("Choix unique uniquement")
        qs=self.start(app,2)
        self.assertTrue(all(len(item.reponses)==1 for item in qs))
        q=qs[0]
        self.assertEqual(len(q.reponses),1)
        self.assertFalse(any(r.label.startswith("Réponse à la question") for r in app.radio))
        self.assertEqual(app.selectbox[0].label,"Type de QCM")
        cases=list(app.checkbox)[:len(q.choix)]
        self.assertTrue(all(not c.value for c in cases))
        cases[q.choix.index(q.reponses[0])].check()
        self.bouton(app,"Corriger le quiz").click().run()
        self.assertFalse(app.exception)
        self.assertTrue(app.metric[0].value.startswith("1 /"))
        self.bouton(app,"Refaire uniquement mes erreurs").click().run()
        self.assertFalse(app.exception)

    def test_session_cases_a_cocher_et_explications(self):
        app=self.app()
        next(x for x in app.toggle if x.label=="Mode examen").set_value(True)
        app.selectbox[0].set_value("Choix multiple uniquement")
        next(x for x in app.slider if x.label=="Difficulté").set_value(2)
        app.text_area[0].set_value(DOSSIER_NUM).run()
        self.assertTrue(next(x for x in app.slider if x.label=="Difficulté").disabled)
        self.assertEqual(next(x for x in app.slider if x.label=="Difficulté").value,5)
        self.assertFalse(any(c.label.startswith("Compléter") for c in app.checkbox))
        self.bouton(app,"Générer le quiz").click().run()
        self.assertFalse(app.exception)
        qs=app.session_state["quiz"]
        self.assertTrue(qs and all(len(item.reponses)>1 and item.niveau==5 for item in qs))
        self.assertTrue(any("Aucun remplacement" in x.value for x in app.warning))
        q=qs[0]
        self.assertFalse(any(x.label=="Indice" for x in app.expander))
        bad=next(o.texte for o in q.options if o.texte not in q.reponses)
        app.checkbox[q.choix.index(bad)].check()
        self.bouton(app,"Corriger le quiz").click().run()
        self.assertFalse(app.exception)
        self.assertTrue(any("Cochée à tort" in x.value for x in app.caption))
        self.assertTrue(any("Bonne réponse oubliée" in x.value for x in app.caption))
        self.assertTrue(any("Ce qu’il fallait comprendre" in x.value for x in app.markdown))
        self.assertTrue(any("notions et passages" in x.label for x in app.expander))

    def test_reponse_ouverte_non_determinable(self):
        app=self.app()
        next(x for x in app.radio if x.label=="Format").set_value("Questions ouvertes")
        self.start(app,5)
        app.text_area[1].set_value("Ma réponse rédigée autrement.")
        self.bouton(app,"Corriger le quiz").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[1].value,"1")
        next(x for x in app.radio if "je juge" in x.label).set_value("Juste").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[1].value,"0")
        self.assertTrue(app.metric[0].value.startswith("1 /"))
        self.assertTrue(any("Note sur 20" in x.value for x in app.caption))

class Qualite(unittest.TestCase):
    def test_libelles_de_notes_ne_deviennent_pas_des_definitions(self):
        notes=[
            Passage("PK : Nécessite un repas complet le matin.\nApplications : concerne trois exemples du chapitre.\nPharmacocinétique du composé A : absorption lente et presque totale.\nMolécules : alpha, beta, gamma et delta.", "A"),
            Passage("L’application mesure rapidement la.\nBetween two classes makes it possible to obtain estimates more quickly.", "B"),
        ]
        for format in ("qcm","ouverte","mixte"):
            self.assertEqual(produire(notes,10,3,format,"tous",True,8),[])

    def test_deux_situations_coherentes_et_correc_expliquee(self):
        notes=[Passage("Action de deux produits\nContact : le parasite meurt en touchant le produit.\nSystémique : le parasite doit piquer et ingérer le sang.", "p. 5")]
        for f in ("qcm","ouverte","mixte"):
            q=produire(notes,6,3,f,"tous",True,4)[0]
            self.assertIn("ingérer du sang",q.texte + q.explication)
            self.assertIn("Action systémique",q.reponses[0])
            self.assertIn("en touchant",q.explication)
            self.assertEqual(q.source,"p. 5")
            if q.ouverte:
                self.assertEqual(noter(("Une action systémique.",),q).point,1)
                self.assertIsNone(noter(("Ce n’est pas une action systémique.",),q).point)
            else:
                self.assertEqual(len(set(q.choix)),5)
                faux=next(o for o in q.choix if o not in q.reponses)
                self.assertEqual(noter((faux,),q).point,0)
                self.assertEqual(noter(q.reponses,q).point,1)

    def test_qcm_multireponses_options_de_la_meme_question(self):
        qs=produire([Passage(M,"Source")],6,4,"qcm","multiple",False,3)
        self.assertTrue(qs)
        for q in qs:
            self.assertEqual(len(q.choix),5)
            self.assertEqual(len(q.reponses),2)
            self.assertNotIn("deux",q.texte)
            self.assertEqual(noter(q.reponses,q).point,1)
            self.assertEqual(noter((q.reponses[0],),q).point,.5)
            self.assertTrue(all(":" in o.texte and o.motif for o in q.options))

class WordTelegraphique(unittest.TestCase):
    def test_ne_convertit_plus_des_bribes_en_cartes(self):
        d=Document()
        for texte in ("Cycle hormonal : le fsh stimule la croissance des follicules phase folliculaire",
                      "Progestérone : par le corps jaune durant la phase lutéale",
                      "L’ovocyte : noyau et du corps vitellin de Balbiani",
                      "Sélection préovulatoire : phase terminale de croissance"):
            d.add_paragraph(texte)
        b=BytesIO();d.save(b)
        for k in ("unique","multiple"):
            self.assertEqual(produire(lire_word(b.getvalue()),10,2,"qcm",k,False,seed=8),[])

    def test_progressions_appliquees_dix_qcm_et_preuves(self):
        p=lire_word(docx_cours([("Évolutions documentées", PROGRESSIONS)]))
        for choix in ("unique","multiple"):
            got=produire(p,10,3,"qcm",choix,False,seed=12)
            self.assertEqual(len(got),10)
            for q in got:
                self.assertTrue(q.cle_dossier.startswith("chronologie:"))
                self.assertEqual(len(set(q.choix)),5)
                self.assertEqual(noter(q.reponses,q).point,1)
                self.assertEqual(len(q.reponses),1 if choix=="unique" else 2)
                for proof in (*q.preuves,*(x for option in q.options for x in option.preuves)):
                    self.assertTrue(any(x.source==proof.source and proof.preuve in x.texte for x in p))

    def test_formules_reparties_sur_plusieurs_paragraphes(self):
        d=Document()
        for val in ("Taux de réponse =", "Nombre de formulaires retournés / totalité des formulaires envoyés * 100",
                    "Taux de réponse du panel =", "Nombre de formulaires retournés / formulaires du panel initial * 100"):
            d.add_paragraph(val)
        b=BytesIO();d.save(b)
        p=lire_word(b.getvalue())
        for choix in ("unique","multiple"):
            q=produire(p,10,5,"qcm",choix,examen=True,seed=4)
            self.assertEqual(len(q),1)
            self.assertIn("Word · paragraphe 4",q[0].source)
            self.assertEqual(len(q[0].choix),5)
            self.assertEqual(noter(q[0].reponses,q[0]).point,1)
        self.assertEqual(produire(p[:-1],10,5,"mixte","tous",examen=True,seed=4),[])

    def test_le_moteur_ne_remplit_pas_avec_des_titres(self):
        d=Document()
        for t in ("Introduction", "Résultats : à compléter", "Note : voir schéma", "Conclusion"):
            d.add_paragraph(t)
        b=BytesIO();d.save(b)
        self.assertEqual(produire(lire_word(b.getvalue()),10,2,"qcm","unique",True,seed=4),[])

MESURES=[
("Taux de réponse","part des participants ayant renvoyé un questionnaire complet"),
("Taux de refus","part des participants ayant décliné l’entretien avec l’équipe"),
("Taux de suivi","part des participants joints lors du second rendez-vous"),
("Taux de rappel","part des participants contactés plus d’une fois par téléphone"),
("Taux de validation","part des questionnaires retenus après vérification formelle"),
("Taux de doublons","part des questionnaires transmis plusieurs fois par le même participant"),
("Taux d’abandon","part des participants qui arrêtent avant la fin du suivi"),
("Taux de contact","part des participants auxquels une invitation a été envoyée"),
("Taux de présence","part des participants venus au rendez-vous de groupe"),
("Taux de report","part des rendez-vous repoussés vers une autre semaine"),
("Taux de rendez-vous tenus","part des rendez-vous terminés dans le délai prévu"),
("Taux de consentement","part des participants ayant signé le formulaire requis"),
("Taux de retour postal","part des questionnaires revenus par courrier postal"),
("Taux de réponse en ligne","part des questionnaires transmis par le portail"),
("Taux de réinscription","part des participants qui demandent un second rendez-vous"),
("Taux de fiches incomplètes","part des questionnaires qui ne contiennent pas le code demandé"),
("Taux d’annulation","part des rendez-vous annulés sans nouvelle date"),
("Taux de réservation","part des rendez-vous confirmés par écrit avant la date"),
("Taux de réclamation","part des participants ayant signalé une difficulté administrative"),
("Taux d’accueil","part des personnes accueillies au guichet prévu"),
("Taux de satisfaction","part des participants qui déclarent être satisfaits du service"),
("Taux de demandes instruites","part des demandes analysées par un agent dans la semaine"),
("Taux d’envoi","part des demandes transmises à l’équipe régionale"),
("Taux de traitement","part des dossiers clôturés par le service compétent"),
]
def data(d):
 b=BytesIO();d.save(b);return b.getvalue()

def doc77():
 d=Document()
 d.add_heading("Suivi d’une enquête administrative",1)
 for i,(k,v) in enumerate(MESURES): d.add_paragraph(k+(" : " if i%2 else " = ")+v)
 for i in range(52): d.add_paragraph("Repère de navigation "+str(i+1))
 return data(d)

def doc_tables():
 d=Document()
 for i in range(4):
  d.add_heading("Séries de mesures "+str(i+1),1)
  t=d.add_table(rows=7,cols=4)
  for j,st in enumerate(("Échantillon","Longueur (cm)","Temps (secondes)","Score (points)")):t.cell(0,j).text=st
  for x in range(1,7):
   for j,v in enumerate(("Série "+str(i+1)+"-"+str(x),x+i+1,3*x+i+2,2*x+i+4)):t.cell(x,j).text=str(v)
 return data(d)

def doc_fonctions():
 d=Document()
 groupes={
   "Atelier de papier":["Le bac bleu contient les feuilles déjà découpées.","Le bac vert contient les chutes de papier pliées.","Le bac gris contient les feuilles vierges.","Le bac blanc contient les gabarits de pliage."],
   "Équipement de salle":["Le placard nord contient les affiches de bienvenue.","Le placard sud contient les feuilles dédiées aux exercices.","Le placard est contient les badges des nouveaux visiteurs.","Le placard ouest contient les fournitures de papeterie."],
   "Équipement de terrain":["La mallette bleue contient les boîtes de rangement vides.","La mallette rouge contient les filtres à poussière propres.","La mallette verte contient les cartes plastifiées du secteur.","La mallette grise contient les sangles de maintien noires."],
   "Équipement du musée":["Le casier central contient les invitations des visiteurs.","Le casier ouvert contient les programmes du week-end.","Le casier supérieur contient les catalogues des expositions.","Le casier fermé contient les fiches des œuvres prêtées."],
   "Historiques":["Le dossier rouge contient les plans des salles anciennes.","Le dossier noir contient les comptes rendus administratifs.","Le dossier bleu contient les descriptions des objets exposés.","Le dossier vert contient les horaires des visites guidées."],
 }
 for ch,ps in groupes.items():
  d.add_heading(ch,1)
  for p in ps:d.add_paragraph(p)
 return data(d)

class WordRelationsGenerales(unittest.TestCase):
    def test_trois_structures_word_hors_banque(self):
        from variantes import cle_question
        for fab,level in ((doc77,2),(doc_tables,3),(doc_fonctions,2)):
            p=lire_word(fab())
            if fab==doc77:
                self.assertEqual(len(p),77)
            for choix in ("unique","multiple"):
                for seed in range(3):
                    qs=produire(p,10,level,"qcm",choix,False,seed=seed)
                    self.assertEqual(len(qs),10, (fab.__name__,choix,seed))
                    self.assertEqual(len({cle_question(q) for q in qs}),10)
                    self.assertEqual({q.niveau for q in qs},{level})
                    for q in qs:
                        self.assertEqual(len(set(q.choix)),5)
                        self.assertEqual(noter(q.reponses,q).point,1)
                        self.assertTrue(q.explication and all(o.motif and o.preuves for o in q.options))
                        self.assertNotIn("fiche A indique",q.contexte)
                        self.assertTrue(all(any(x.source==ev.source and ev.preuve in x.texte for x in p) for ev in q.preuves))
    def test_ordre_explicite_seulement(self):
        from word_raisonnement import listes_ordonnees
        from random import Random
        d=Document()
        for i,nom in enumerate(("Étudier les services existants","Consulter les responsables de quartier",
                   "Définir les critères du projet","Présenter le budget prévisionnel","Publier le calendrier prévisionnel"),1):
            d.add_paragraph(f"Étape {i} : {nom}")
        ps=lire_word(data(d))
        q=list(listes_ordonnees(ps,Random(9)))
        self.assertEqual(len(q),3)
        self.assertTrue(all(len(x.choix)==5 for x in q if not x.ouverte))
        self.assertEqual(list(listes_ordonnees(ps[:2]+ps[3:],Random(9))),[])

    def test_ambiguite_ecartee_sans_chercher_des_faux_ailleurs(self):
        d=Document()
        for nom in ("Taux de groupe A","Taux de groupe B","Taux de groupe C","Taux de groupe D"):
            d.add_paragraph(nom+" : part des participants présents au premier rendez-vous")
        self.assertEqual(produire(lire_word(data(d)),10,2,"qcm","tous",False,8),[])


class ContrastesWord(unittest.TestCase):
    def test_actions_distinctes_sur_un_cours_hors_banque(self):
        from word_raisonnement import comparaisons
        from random import Random
        notes = [
            "Une traverse stabilise les panneaux extérieurs de la charpente.",
            "Une entretoise relie les panneaux intérieurs de la charpente.",
            "Une équerre fixe les panneaux latéraux de la charpente.",
        ]
        cours = [Passage(t, f"Word · paragraphe {i}") for i,t in enumerate(notes,1)]
        qs=[q for q in comparaisons(cours,Random(2)) if not q.ouverte]
        self.assertTrue(any(len(q.reponses)==1 for q in qs))
        self.assertTrue(any(len(q.reponses)==2 for q in qs))
        for q in qs:
            self.assertEqual(len(set(q.choix)),5)
            self.assertTrue(all(o.motif and o.preuves for o in q.options))
            self.assertEqual(noter(q.reponses,q).point,1)
        self.assertFalse(list(comparaisons(cours[:2],Random(2))))

    def test_refuse_sujet_telegraphique_ambigu(self):
        from word_raisonnement import extractions
        cours = [Passage("La pièce B : placée au milieu elle relie les panneaux intérieurs du plancher.",
                        "Word · paragraphe 1")]
        self.assertFalse(any(x.famille=="action explicite" for x in extractions(cours)))

    def test_cas_anatomique_exige_toutes_les_preuves(self):
        from contrastes_sourcables import questions_contrastes
        from random import Random
        phrases = [
            "La strie Z sert de point d’ancrage aux filaments fins.",
            "Un sarcomère est compris entre 2 stries Z.",
            "La ligne M se trouve au milieu de la zone H et relie les filaments épais."
        ]
        cours = [Passage(t, f"Word · paragraphe {i}") for i,t in enumerate(phrases,1)]
        qs = list(questions_contrastes(cours,Random(3)))
        self.assertEqual(len(qs),3)
        self.assertTrue(all(q.niveau==5 for q in qs))
        self.assertTrue(all({e.source for e in q.preuves}=={p.source for p in cours} for q in qs))
        self.assertFalse(list(questions_contrastes(cours[1:],Random(3))))


class MiniDossiersNotes(unittest.TestCase):
    def test_deux_questions_distinctes_sur_un_meme_paragraphe(self):
        src="Word · paragraphe 21"
        p=[Passage("Sert a absorber les fluides en excès (tête et corps). Maturation des spz acquisition de la mobilité ; aptitude à se fixer sur une zone pellucide. Stockage des spz (queue).",src)]
        for choix in ("unique","multiple"):
            qs=produire(p,10,2,"qcm",choix,True,seed=4)
            self.assertEqual({q.cle_dossier for q in qs},{
                 "application:notes:r-epi-maturation","application:notes:r-epi-fonc"})
            self.assertTrue(all(len(set(q.choix))==5 and noter(q.reponses,q).point==1 for q in qs))

    def test_ne_neglige_pas_un_indice_source_requis(self):
        passage=Passage("Hypothalamus libère de la gonadolibérine (GnRH).","Word · paragraphe 1")
        qs=produire([passage],10,2,"qcm","unique",True,seed=4)
        self.assertFalse(any(q.cle_dossier=="application:notes:r-axe" for q in qs))

    def test_seuil_regles_separees_dans_word(self):
        notes=[
          "Si l’indice de stabilité est inférieur à 15 points, le dossier est classé provisoire.",
          "Lorsque l’indice de stabilité est supérieur ou égal à 15 points, le dossier est classé définitif."
        ]
        d=Document()
        for note in notes:
            d.add_paragraph(note)
        b=BytesIO();d.save(b)
        ps=lire_word(b.getvalue())
        for choix in ("unique","multiple"):
            qs=produire(ps,10,4,"qcm",choix,False,seed=4)
            q=next(q for q in qs if q.cle_dossier.startswith("application:seuil:"))
            self.assertEqual(len(set(q.choix)),5)
            self.assertEqual(noter(q.reponses,q).point,1)
            self.assertIn("B : 15 points vérifie",q.explication)
            self.assertIn("classé définitif",q.explication)
            self.assertTrue(all(o.preuves and o.motif for o in q.options))
        # Un trou à la limite ne permet pas de trancher le cas.
        ps[1]=Passage(ps[1].texte.replace(" ou égal",""),ps[1].source)
        self.assertFalse(any(q.cle_dossier.startswith("application:seuil:")
                         for q in produire(ps,10,4,"qcm","unique",False,seed=4)))

if __name__=="__main__":unittest.main()
