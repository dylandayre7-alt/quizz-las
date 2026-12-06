import os
import unittest
from io import BytesIO
from unittest.mock import patch
import fitz
from docx import Document
from streamlit.testing.v1 import AppTest
from examen import corriger, generer_examen, exact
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

class Interface(unittest.TestCase):
    def test_demo_examen_et_corrige(self):
        app=AppTest.from_file('app.py',default_timeout=12).run()
        next(x for x in app.toggle if x.label=="Mode examen").set_value(True).run()
        next(x for x in app.button if x.label=="Essayer la démo").click().run()
        qs=app.session_state["quiz"]
        self.assertTrue(app.multiselect)
        self.assertGreater(len(app.text_area),1)
        self.assertFalse(any(v.label=="Indice" for v in app.expander))
        self.assertTrue(any(q.texte.startswith(("QRM","Vignette","Compare")) for q in qs))
        app.multiselect[0].set_value(list(next(q for q in qs if not q.ouverte).reponses))
        app.text_area[1].set_value("Ma réponse rédigée autrement.")
        next(x for x in app.button if x.label=="Corriger le quiz").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value,f"1 / {len(qs)-1}")
        self.assertTrue(any("À vérifier" in x.label for x in app.expander))

    def test_session_complete(self):
        app=AppTest.from_file('app.py',default_timeout=12).run()
        self.assertFalse(app.exception)
        self.assertTrue(all('gemini' not in x.label.lower() for x in app.text_input))
        next(x for x in app.selectbox if x.label=="Format des questions").select("QCM").run()
        next(x for x in app.button if x.label=="Essayer la démo").click().run()
        self.assertGreaterEqual(len(app.multiselect),6)
        self.assertGreater(len(app.expander),0)
        qs=app.session_state["quiz"]
        app.multiselect[0].set_value(list(qs[0].reponses))
        next(x for x in app.button if x.label=="Corriger le quiz").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value,f"1 / {len(qs)}")
        self.assertEqual(len(app.session_state["erreurs"]),len(qs)-1)
        next(x for x in app.button if x.label=="Refaire uniquement mes erreurs").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.multiselect),len(qs)-1)
        self.assertTrue(all(not v.value for v in app.multiselect))
    def test_questions_ouvertes_interface(self):
        app=AppTest.from_file('app.py',default_timeout=12).run()
        next(x for x in app.selectbox if x.label=="Format des questions").select("Questions ouvertes").run()
        app.text_area[0].set_value(T).run()
        next(x for x in app.button if x.label=="Générer le quiz").click().run()
        qs=app.session_state["quiz"]
        self.assertEqual(len(app.multiselect),0)
        self.assertGreaterEqual(len(qs),6)
        app.text_area[1].set_value(qs[0].reponses[0])
        app.text_area[2].set_value("Ma réponse rédigée autrement.")
        next(x for x in app.button if x.label=="Corriger le quiz").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value,f"1 / {len(qs)-1}")
        self.assertTrue(any("À vérifier" in x.label for x in app.expander))
        next(x for x in app.button if x.label=="Refaire uniquement mes erreurs").click().run()
        self.assertEqual(len(app.text_area),len(qs))

    def test_coller_mode_examen(self):
        app=AppTest.from_file('app.py',default_timeout=12).run()
        next(x for x in app.toggle if x.label=="Mode examen").set_value(True)
        app.text_area[0].set_value(T).run()
        next(x for x in app.button if x.label=="Générer le quiz").click().run()
        self.assertFalse(app.exception)
        self.assertTrue(app.multiselect)
        self.assertFalse(any(v.label=="Indice" for v in app.expander))
if __name__=="__main__":unittest.main()
