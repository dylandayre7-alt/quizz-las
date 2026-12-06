from datetime import datetime
import csv
from io import StringIO

import fitz
import streamlit as st
from moteur import Passage, generer, lire_pdf, lire_word, signature, reponse_exacte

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

with st.sidebar:
    st.header("Réglages")
    matiere=st.selectbox("Matière",["Anatomie et physiologie","Bactériologie / Virologie","Parasitologie / Pathologie","Gestion de clinique","Biochimie","Autre cours"])
    niveau=st.selectbox("Difficulté",["Découverte","Approfondissement","Soutenu"],index=1,help="Les niveaux avancés rapprochent les propositions et peuvent demander deux réponses.")
    difficulte=["Découverte","Approfondissement","Soutenu"].index(niveau)+1
    libelle=st.selectbox("Format des questions",["QCM","Questions ouvertes","Mixte"],index=2,help="En mode mixte, les deux formats sont proposés si le cours contient suffisamment de passages adaptés.")
    mode={"QCM":"qcm","Questions ouvertes":"ouverte","Mixte":"mixte"}[libelle]
    nombre=st.number_input("Nombre de questions",min_value=1,max_value=40,value=10,step=1)
    examen=st.toggle("Mode examen",help="Les indices sont masqués pendant ce quiz.")
    ocr=st.toggle("Lire les pages scannées (OCR)",value=True,help="Utilise Tesseract sur la machine qui fait tourner Streamlit, sans service distant.")
    st.caption("Aucun appel à Gemini ni autre API d’IA. En ligne, les fichiers transitent par l’hébergement Streamlit ; pour les garder sur l’ordinateur, lance l’application en local.")

def init_quiz(liste, theme, exam, info):
    ss.essai+=1
    ss.quiz=liste
    ss.rendu=False
    ss.alternance=[]
    ss.config={"theme":theme,"examen":exam}
    ss.info_gen=info

def resultat(selection, q):
    return bool(selection) and (reponse_exacte(selection[0],q.reponses[0]) if q.ouverte else set(selection)==set(q.reponses))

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
        qs=generer([DEMO],min(int(nombre),10),difficulte,mode=mode)
        init_quiz(qs,"Démo · anatomie",examen,f"{len(qs)} questions prêtes. Ouvre l’onglet Entraînement.")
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
                qs=generer(passages,int(nombre),difficulte,mode=mode)
            if not qs:
                st.warning("Pas assez de passages adaptés à ce format. Pour les questions ouvertes, essaie un chapitre avec des définitions ou des phrases complètes.")
            else:
                message=f"{len(qs)} question(s) prête(s). Ouvre l’onglet Entraînement."
                if len(qs)<nombre:message+=" Le cours n’offrait pas assez de passages distincts pour le nombre demandé."
                if mode=="mixte" and len({q.ouverte for q in qs})<2:message+=" Un seul format était exploitable sur ces passages."
                if scans and ocr:message+=" OCR tenté pour les pages " + ", ".join(map(str,scans)) + ". Vérifie la citation : un scan peut contenir des erreurs de lecture."
                if scans and not ocr:message+=" Pages sans texte ignorées : " + ", ".join(map(str,scans)) + "."
                init_quiz(qs,matiere,examen,message)
        except ValueError as e:
            st.error(str(e))
        except Exception:
            st.error("Lecture impossible. Essaie un PDF non protégé ou un document Word valide.")
    if ss.info_gen:st.success(ss.info_gen)
    st.caption("Les questions sont tirées de tes notes, sans IA générative. En question ouverte, une réponse formulée autrement est à comparer au corrigé.")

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
                    picks.append(st.multiselect(f"Réponse à la question {i}",q.choix,key=f"s{ss.essai}_{i}",disabled=ss.rendu,help=f"{len(q.reponses)} bonne(s) réponse(s)."))
                if not(ss.config["examen"] or ss.rendu):
                    with st.expander("Indice"):st.write(q.indice)
                st.divider()
            submit=st.form_submit_button("Corriger le quiz",type="primary",disabled=ss.rendu)
        if submit and not ss.rendu:
            ss.rendu=True
            ss.alternance=picks
            for q,a in zip(ss.quiz,picks):
                if not resultat(a,q):
                    ss.erreurs[signature(ss.config["theme"]+'|'+q.texte+'|'+q.source)]={"date":datetime.now().isoformat(timespec='minutes'),"theme":ss.config["theme"],"q":q,"choix":tuple(a)}
            st.rerun()
        if ss.rendu:
            st.subheader("Résultats et corrigé",anchor="resultats")
            corrigibles=[(q,a) for q,a in zip(ss.quiz,ss.alternance) if not q.ouverte or not a or resultat(a,q)]
            bons=sum(resultat(a,q) for q,a in corrigibles)
            nb_a_relire=len(ss.quiz)-len(corrigibles)
            if corrigibles:
                st.metric("Score automatique" if nb_a_relire else "Score",f"{bons} / {len(corrigibles)}")
            if nb_a_relire:
                st.info(f"{nb_a_relire} réponse(s) ouverte(s) à relire : une formulation différente peut être correcte et n’est pas notée automatiquement.")
            for i,(q,a) in enumerate(zip(ss.quiz,ss.alternance),1):
                ok=resultat(a,q)
                statut="✓" if ok else ("À relire" if q.ouverte and a else "✗")
                with st.expander(f"{statut} Question {i} · {q.source}",expanded=not ok):
                    st.text(q.texte)
                    st.write("**Ta réponse :**" if q.ouverte else "**Tes choix :**")
                    st.text(" ; ".join(a) or "Aucune réponse")
                    st.write("**Réponse attendue :**")
                    st.text(" ; ".join(q.reponses))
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
