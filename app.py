from datetime import datetime
import csv
from io import StringIO

import fitz
import streamlit as st
from moteur import Passage, generer, lire_pdf, lire_word, signature
from examen import corriger, generer_examen

st.set_page_config(page_title="Quiz LAS • Atelier de révision", page_icon="📚", layout="wide")
st.markdown("""
<style>
.block-container{max-width:980px;padding-top:2rem}
.hero{padding:1.75rem 1.8rem;border:1px solid #b8ddd2;border-radius:20px;background:#e8f7f1;color:#102a32;margin-bottom:1.25rem}
.hero small{display:block;color:#12695c;letter-spacing:.11em;text-transform:uppercase;font-weight:800}
.hero h1{font-size:clamp(1.7rem,4vw,2.7rem);margin:.23rem 0 .4rem;color:#102a32;padding:0}
.hero p{margin:0;color:#315b5e;max-width:68ch}
</style>
<div class="hero"><small>Atelier de révision · Sans clé API</small>
<h1>Quiz LAS &amp; Vétérinaire</h1>
<p>Transforme tes notes en QCM ou questions ouvertes, puis retrouve tes erreurs et le passage exact du cours à revoir.</p></div>
""",unsafe_allow_html=True)

for k,v in {"erreurs":{}, "essai":0,"quiz":[], "rendu":False, "alternance":[], "config":{}, "info_gen":""}.items():
    if k not in st.session_state: st.session_state[k]=v
ss=st.session_state

DEMO=Passage("""
Proximal : situé plus près de l’origine d’un membre ou d’une structure.
Distal : situé plus loin de l’origine d’un membre ou d’une structure.
Latéral : situé à distance du plan médian.
Médial : situé plus près du plan médian.
Ventilation : renouvellement de l’air jusqu’aux régions respiratoires.
Perfusion : apport de sang à un tissu par les vaisseaux.
Cartilage : tissu conjonctif de soutien riche en matrice extracellulaire.
Tendon : structure qui relie le muscle à son attache, généralement osseuse.
Ligament : structure fibreuse qui contribue à stabiliser une articulation.
Systole : phase de contraction d’une cavité cardiaque.
Diastole : phase de relâchement d’une cavité cardiaque.
L’hémoglobine transporte l’oxygène dans les globules rouges. Le diaphragme sépare la cavité thoracique de la cavité abdominale.
Le pancréas remplit des fonctions endocrines et exocrines. Les reins participent à la régulation des liquides et des électrolytes.
""","Démo · anatomie et vocabulaire")

EXAM_DEMO=Passage("""
Proximal : situé plus près de l’origine d’un membre ou d’une structure.
Distal : situé plus loin de l’origine d’un membre ou d’une structure.
Latéral : situé à distance du plan médian.
Médial : situé plus près du plan médian.
Systole : phase de contraction d’une cavité cardiaque.
Diastole : phase de relâchement d’une cavité cardiaque.
Ventilation : renouvellement de l’air jusqu’aux régions respiratoires.
Perfusion : apport de sang à un tissu par les vaisseaux.
Cas : Sur une échographie cardiaque d’un chien, le ventricule se contracte et éjecte du sang. Quelle phase est observée ? → Systole
Cas : Au cours d’une observation cardiaque, une cavité se relâche après sa contraction. Quelle phase est observée ? → Diastole
Cas : Chez un animal quadrupède, on compare les articulations d’un membre par rapport à son point d’attache. Quel terme décrit la plus proche ? → Proximal
Cas : Chez un animal quadrupède, on compare les articulations d’un membre par rapport à son point d’attache. Quel terme décrit la plus éloignée ? → Distal
Cas : On décrit la position d’une structure sur le côté, à distance du plan médian. Quel terme convient ? → Latéral
Cas : L’air est renouvelé dans les régions respiratoires grâce aux mouvements respiratoires. Quel processus est décrit ? → Ventilation
Cas : Le sang circule dans les vaisseaux et arrive à un tissu. Quel processus est décrit ? → Perfusion
""","Démo · médecine et vétérinaire · exemples pédagogiques")

with st.sidebar:
    st.header("Réglages")
    matiere=st.selectbox("Matière",["Anatomie et physiologie","Bactériologie / Virologie","Parasitologie / Pathologie","Gestion de clinique","Biochimie","Autre cours"])
    niveau=st.selectbox("Difficulté",["Découverte","Approfondissement","Soutenu"],index=1,help="Les niveaux avancés rapprochent les propositions et peuvent demander deux réponses.")
    difficulte=["Découverte","Approfondissement","Soutenu"].index(niveau)+1
    libelle=st.selectbox("Format des questions",["QCM","Questions ouvertes","Mixte"],index=2,help="En mode mixte, les deux formats sont proposés si le cours contient suffisamment de passages adaptés.")
    mode={"QCM":"qcm","Questions ouvertes":"ouverte","Mixte":"mixte"}[libelle]
    nombre=st.number_input("Nombre de questions",min_value=1,max_value=40,value=10,step=1)
    examen=st.toggle("Mode examen",help="Utilise des comparaisons, des QRM à 5 propositions et les vignettes déjà présentes dans le cours. Les indices et le nombre de bonnes réponses sont masqués.")
    if examen:st.caption("Examen : le moteur utilise seulement les passages adaptés. Le réglage Difficulté s’applique à l’entraînement.")
    ocr=st.toggle("Lire les pages scannées (OCR)",value=True,help="Utilise Tesseract sur la machine qui fait tourner Streamlit, sans service distant.")
    st.caption("Aucun appel à Gemini ni autre API d’IA. En ligne, les fichiers transitent par l’hébergement Streamlit ; pour les garder sur l’ordinateur, lance l’application en local.")

def init_quiz(liste, theme, exam, info):
    ss.essai+=1
    ss.quiz=liste
    ss.rendu=False
    ss.alternance=[]
    ss.config={"theme":theme,"examen":exam}
    ss.info_gen=info

def creer_questions(passages, nb):
    return generer_examen(passages,nb,mode) if examen else generer(passages,nb,difficulte,mode=mode)

def message_pret(qs, n):
    msg=f"{len(qs)} question(s) prête(s). Ouvre l’onglet Entraînement."
    if len(qs)<n:msg+=" Pas assez de passages distincts pour atteindre le nombre demandé."
    if mode=="mixte" and len({q.ouverte for q in qs})<2:msg+=" Un seul format était exploitable."
    return msg

gen,entra,err=st.tabs(["Préparer","Entraînement","Cahier d’erreurs"])
with gen:
    st.subheader("Importer un cours")
    g,d=st.columns(2)
    pdf=g.file_uploader("PDF",type=["pdf"],help="Le PDF peut être un scan ; l’OCR dépend de la lisibilité.")
    word=d.file_uploader("Notes Word",type=["docx"],help="Le fichier Word peut aussi être utilisé seul.")
    texte=st.text_area("Ou colle des notes",height=110,placeholder="Ex. Proximal : situé plus près de l’origine d’un membre…")
    pages=0; pdf_invalide=False
    if pdf is not None:
        try:
            if pdf.size>40*1024**2:raise ValueError("Le fichier dépasse 40 Mo. Découpe-le en plusieurs parties.")
            with fitz.open(stream=pdf.getvalue(),filetype="pdf") as handle:
                if handle.needs_pass:raise ValueError("Le PDF est protégé par mot de passe.")
                pages=len(handle)
        except Exception as e:
            pdf_invalide=True
            st.warning(str(e) if isinstance(e,ValueError) else "Ce PDF ne peut pas être ouvert.")
    if pages>1:
        debut,fin=st.slider("Pages du PDF à analyser",1,pages,(1,min(pages,7)))
    else:
        debut,fin=1,1
        if pages==1:st.caption("PDF d’une page : page 1 sélectionnée.")
    c1,c2=st.columns([2,1])
    lancer=c1.button("Générer le quiz",type="primary",disabled=pdf_invalide or not(pdf or word or texte.strip()),use_container_width=True)
    demo=c2.button("Essayer la démo",use_container_width=True)
    if demo:
        n=min(int(nombre),10)
        qs=creer_questions([EXAM_DEMO if examen else DEMO],n)
        init_quiz(qs,"Démo · médecine et vétérinaire" if examen else "Démo · anatomie",examen,message_pret(qs,n))
    if lancer:
        try:
            passages=[]; scans=[]
            with st.spinner("Lecture et préparation des questions…"):
                if pages:
                    if ocr and fin-debut+1>15:raise ValueError("Avec l’OCR activé, traite au plus 15 pages à la fois pour éviter de bloquer le serveur. Tu peux lancer autant de lots que nécessaire.")
                    passages,scans=lire_pdf(pdf.getvalue(),debut,fin,ocr)
                if word:
                    if word.size>8*1024**2:raise ValueError("Le fichier Word dépasse 8 Mo.")
                    passages.extend(lire_word(word.getvalue()))
                if len(texte)>120000:raise ValueError("Colle au plus 120 000 caractères par lot.")
                if texte.strip():
                    passages.extend(Passage(p.strip(),f'Notes collées · bloc {i}') for i,p in enumerate(texte.split('\n\n'),1) if p.strip())
                qs=creer_questions(passages,int(nombre))
            if not qs:
                st.warning(
                    "Pas assez de passages adaptés au mode examen. Essaie un extrait avec des notions à comparer ou des cas corrigés (ex. « Cas : énoncé → réponse »)."
                    if examen else "Pas assez de passages adaptés à ce format. Essaie un chapitre avec des définitions ou des phrases complètes.")
            else:
                message=message_pret(qs,int(nombre))
                if scans and ocr:message+=" OCR tenté pour les pages " + ", ".join(map(str,scans)) + ". Vérifie la citation : un scan peut contenir des erreurs de lecture."
                if scans and not ocr:message+=" Pages sans texte ignorées : " + ", ".join(map(str,scans)) + "."
                init_quiz(qs,matiere,examen,message)
        except ValueError as e:
            st.error(str(e))
        except Exception:
            st.error("Lecture impossible. Essaie un PDF non protégé ou un document Word valide.")
    if ss.info_gen:st.success(ss.info_gen)
    st.caption("Les questions sont tirées de tes notes, sans IA générative. Le correcteur indique les éléments repérés, manquants ou à vérifier, avec le passage de référence.")

with entra:
    if not ss.quiz:
        st.info("Génère un quiz ou ouvre la démo dans Préparer.")
    else:
        st.subheader(ss.config["theme"])
        st.caption(f"{len(ss.quiz)} questions · {'Examen' if ss.config['examen'] else 'Entraînement'}")
        with st.form(f"quiz_{ss.essai}"):
            picks=[]
            for i,q in enumerate(ss.quiz,1):
                st.text(f"{i}. {q.texte}")
                if q.ouverte:
                    libre=st.text_area(f"Ta réponse à la question {i}",key=f"s{ss.essai}_{i}",disabled=ss.rendu,max_chars=1500,height=80)
                    picks.append((libre.strip(),) if libre.strip() else ())
                else:
                    picks.append(st.multiselect(f"Réponse à la question {i}",q.choix,key=f"s{ss.essai}_{i}",disabled=ss.rendu,help=None if ss.config["examen"] else f"{len(q.reponses)} bonne(s) réponse(s)."))
                if not(ss.config["examen"] or ss.rendu):
                    with st.expander("Indice"):st.write(q.indice)
                st.divider()
            submit=st.form_submit_button("Corriger le quiz",type="primary",disabled=ss.rendu)
        if submit and not ss.rendu:
            ss.rendu=True
            ss.alternance=picks
            for q,a in zip(ss.quiz,picks):
                if corriger(a,q).point!=1:
                    ss.erreurs[signature(ss.config["theme"]+'|'+q.texte+'|'+q.source)]={"date":datetime.now().isoformat(timespec='minutes'),"theme":ss.config["theme"],"q":q,"choix":tuple(a)}
            st.rerun()
        if ss.rendu:
            st.subheader("Résultats et corrigé",anchor="resultats")
            corrections=[corriger(a,q) for q,a in zip(ss.quiz,ss.alternance)]
            notes=[r.point for r in corrections if r.point is not None]
            nb_a_relire=len(corrections)-len(notes)
            if notes:
                st.metric("Score automatique" if nb_a_relire else "Score",f"{sum(notes)} / {len(notes)}")
            if nb_a_relire:
                st.info(f"{nb_a_relire} réponse(s) à vérifier, hors score automatique. Le détail indique les correspondances et les écarts repérés.")
            for i,(q,a,r) in enumerate(zip(ss.quiz,ss.alternance,corrections),1):
                statut=("✓ " if r.point==1 else "")+r.statut
                with st.expander(f"{statut} · Question {i} · {q.source}",expanded=r.point!=1):
                    st.text(q.texte)
                    st.write("**Ta réponse :**" if q.ouverte else "**Tes choix :**")
                    st.text(" ; ".join(a) or "Aucune réponse")
                    st.write("**Réponse attendue :**")
                    st.text("\n".join(q.reponses))
                    st.write("**Comparaison avec ta réponse :**")
                    for detail in r.details:
                        st.text(detail)
                    st.write("**Passage exact du cours :**")
                    st.text(q.citation)

with err:
    st.subheader("Cahier d’erreurs")
    if not ss.erreurs:
        st.info("Tes erreurs apparaîtront ici après le corrigé.")
    else:
        st.caption("Le cahier inclut les réponses ouvertes à relire, sans présumer qu’elles sont fausses.")
        if st.button("Refaire uniquement mes erreurs"):
            ret=sorted(ss.erreurs.values(),key=lambda x:x["date"],reverse=True)
            init_quiz([x["q"] for x in ret],"Révision des erreurs",examen,"Quiz d’erreurs prêt dans Entraînement.")
            st.rerun()
        buff=StringIO()
        out=csv.writer(buff,delimiter=';')
        out.writerow(["Date","Matière","Question","Tes choix","Attendu","Source","Passage"])
        def cell(x):
            x=str(x)
            return "'"+x if x.lstrip().startswith(('=','+','-','@')) else x
        for e in reversed(list(ss.erreurs.values())):
            q=e["q"]
            with st.expander(f"{e['theme']} · {q.source} · {q.texte[:75]}"):
                st.text(q.texte)
                st.text("Tes choix : "+(" ; ".join(e["choix"]) or "Aucune réponse"))
                st.text("Attendu : "+" ; ".join(q.reponses))
                st.text(q.citation)
            out.writerow([cell(x) for x in [e["date"],e["theme"],q.texte," ; ".join(e["choix"])," ; ".join(q.reponses),q.source,q.citation]])
        st.download_button("Télécharger le cahier (CSV)",buff.getvalue().encode('utf-8-sig'),"cahier_erreurs.csv","text/csv")
        st.caption("Les erreurs restent dans cette session. Exporte le CSV avant de fermer l’onglet si tu veux les conserver.")
