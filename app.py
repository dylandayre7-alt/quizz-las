import csv
from io import StringIO

import fitz
import streamlit as st

from atelier import NIVEAUX, correction_options, gen_atelier, notions_a_revoir
from examen import corriger
from moteur import Passage, lire_pdf, lire_word, signature

st.set_page_config(page_title="Quiz LAS • Atelier de révision", page_icon="📚", layout="wide")
st.markdown("""
<style>
.block-container{max-width:970px;padding-top:2rem;padding-bottom:4rem}
.hero{background:linear-gradient(112deg,#12312f,#225951);border-radius:24px;padding:1.55rem 1.65rem 1.7rem;color:#fff;box-shadow:0 12px 30px #12312f21;margin-bottom:.75rem}
.hero small{display:block;color:#a8e7d5;letter-spacing:.13em;text-transform:uppercase;font-weight:800;font-size:.73rem}
.hero strong{display:block;margin:.42rem 0 .28rem;font-size:clamp(1.7rem,5vw,2.7rem);line-height:1.14;font-weight:800}
.hero p{margin:0;color:#e3f5ef;max-width:65ch}
div[data-testid="stVerticalBlockBorderWrapper"],div[data-testid="stExpander"]{border-radius:15px}
div[data-testid="stMetric"]{padding:.75rem .85rem;background:#fff;border:1px solid #d5e5e0;border-radius:14px}
div[data-testid="stMetricValue"]{font-variant-numeric:tabular-nums;color:#155a4e}
div[data-testid="stText"] pre,div[data-testid="stText"] div{white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.55}
div[data-testid="stCheckbox"] label,div[data-testid="stRadio"] label{min-height:36px}
div[data-testid="stCheckbox"] p,div[data-testid="stRadio"] p{overflow-wrap:anywhere}
</style>
<div class="hero"><small>Atelier de révision · LAS &amp; vétérinaire</small>
<strong>Ton cours, ton entraînement.</strong><p>Choisis ton niveau, réponds, puis retrouve dans ton document chaque notion à revoir.</p></div>
""",unsafe_allow_html=True)

for k,v in {"erreurs":{}, "essai":0,"quiz":[], "rendu":False, "alternance":[], "config":{}, "info_gen":""}.items():
    if k not in st.session_state: st.session_state[k]=v
ss=st.session_state

with st.sidebar:
    st.header("Réglages du quiz")
    difficulte=st.slider("Difficulté",1,5,2)
    st.caption(f"**{difficulte}/5 · {NIVEAUX[difficulte][0]}**")
    st.caption(NIVEAUX[difficulte][1])
    format_name=st.radio("Format",["QCM","Questions ouvertes","Mixte"],horizontal=False)
    mode={"QCM":"qcm","Questions ouvertes":"ouverte","Mixte":"mixte"}[format_name]
    choix="tous"
    if mode!="ouverte":
        libelle=st.selectbox("Type de QCM",["Choix unique ou multiple","Choix unique uniquement","Choix multiple uniquement"])
        choix=["Choix unique ou multiple","Choix unique uniquement","Choix multiple uniquement"].index(libelle)
        choix=("tous","unique","multiple")[choix]
        if choix=="multiple" and difficulte in (1,2,5):
            st.caption("Le choix multiple est proposé aux niveaux 3 et 4 lorsque le document contient assez d’extraits comparables.")
    nombre=st.number_input("Nombre maximal de questions",min_value=1,max_value=40,value=10,step=1)
    examen=st.toggle("Mode examen",help="Masque les indices jusqu’au corrigé, à n’importe quel niveau.")
    ocr=st.toggle("Lire les pages scannées (OCR)",value=True)
    st.caption("Sans clé API. En ligne, les fichiers transitent par l’hébergement Streamlit.")

def init_quiz(liste, theme, exam, info):
    ss.essai+=1
    ss.quiz=liste
    ss.rendu=False
    ss.alternance=[]
    ss.config={"theme":theme,"examen":exam}
    ss.info_gen=info

def afficher_preuves(preuves):
    for p in preuves:
        st.caption(p.source)
        st.text(p.preuve)

gen,entra,err=st.tabs(["1 · Préparer","2 · Répondre","3 · Cahier d’erreurs"])
with gen:
    st.subheader("Importer ton cours")
    st.caption("Les annales ont servi à définir les formats et la progression. Les choix, les réponses et leurs justifications viennent de ton cours, sans recherche externe.")
    g,d=st.columns(2)
    pdf=g.file_uploader("PDF",type=["pdf"],help="Pour une meilleure lecture, utilise un PDF dont le texte peut être sélectionné.")
    word=d.file_uploader("Notes Word",type=["docx"])
    texte=st.text_area("Ou colle des notes",height=120)
    if difficulte==5:
        st.info("Au niveau 5, il faut un cas déjà corrigé dans le cours. Le moteur reconnaît notamment « Cas : énoncé → réponse » et « Cas : énoncé » suivi de « Réponse : … ». Aucun cas n’est inventé.")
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
    lancer=st.button("Générer le quiz",type="primary",disabled=pdf_invalide or not(pdf or word or texte.strip()))
    if lancer:
        try:
            passages=[]; scans=[]
            with st.spinner("Préparation du quiz à partir de tes extraits…"):
                if pages:
                    if ocr and fin-debut+1>15:raise ValueError("Avec l’OCR activé, traite au plus 15 pages à la fois.")
                    passages,scans=lire_pdf(pdf.getvalue(),debut,fin,ocr)
                if word:
                    if word.size>8*1024**2:raise ValueError("Le fichier Word dépasse 8 Mo.")
                    passages.extend(lire_word(word.getvalue()))
                if len(texte)>120000:raise ValueError("Colle au plus 120 000 caractères par lot.")
                passages.extend(Passage(p.strip(),f"Notes collées · bloc {i}")
                                for i,p in enumerate(texte.split("\n\n"),1) if p.strip())
                qs=gen_atelier(passages,int(nombre),difficulte,mode,choix)
            if not qs:
                st.warning("Pas de question vérifiable pour ce niveau et ce format. Élargis les pages, choisis un autre type de QCM ou baisse le niveau. Le site ne complète pas avec des informations extérieures.")
            else:
                message=f"{len(qs)} question(s) prête(s). Ouvre « 2 · Répondre »."
                if len(qs)<nombre:message+=" Le nombre demandé est un maximum ; seuls les extraits exploitables ont été retenus."
                if mode=="mixte" and len({q.ouverte for q in qs})<2:message+=" Un seul des deux formats était exploitable."
                if scans and ocr:message+=" Pages traitées par OCR : " + ", ".join(map(str,scans)) + ". Relis la citation en cas de doute."
                if scans and not ocr:message+=" Pages sans texte ignorées : " + ", ".join(map(str,scans)) + "."
                init_quiz(qs,"Ton cours",examen,message)
        except ValueError as e:
            st.error(str(e))
        except Exception:
            st.error("Import impossible. Essaie un PDF non protégé ou un document Word valide.")
    if ss.info_gen:st.success(ss.info_gen)

with entra:
    if not ss.quiz:
        st.info("Importe un cours, puis lance la génération dans « 1 · Préparer ».")
    else:
        st.subheader(ss.config["theme"])
        st.caption(f"{len(ss.quiz)} questions · Niveau {ss.quiz[0].niveau}/5 · {'Examen' if ss.config['examen'] else 'Entraînement'}")
        with st.form(f"quiz_{ss.essai}"):
            picks=[]
            for i,q in enumerate(ss.quiz,1):
                with st.container(border=True):
                    type_q="Question ouverte" if q.ouverte else ("Choix unique" if len(q.reponses)==1 else "Choix multiple")
                    st.markdown(f"**Question {i:02d}** · {type_q}")
                    st.text(q.texte)
                    if q.ouverte:
                        libre=st.text_area(f"Ta réponse à la question {i}",key=f"s{ss.essai}_{i}",disabled=ss.rendu,max_chars=1500,height=80)
                        picks.append((libre.strip(),) if libre.strip() else ())
                    elif len(q.reponses)==1:
                        val=st.radio(f"Réponse à la question {i}",list(range(len(q.choix))),index=None,
                            format_func=lambda j,q=q:f"{chr(65+j)}. {q.choix[j]}",
                            key=f"r_{ss.essai}_{i}",disabled=ss.rendu,label_visibility="collapsed")
                        picks.append((q.choix[val],) if val is not None else ())
                    else:
                        st.caption("Coche toutes les propositions que tu juges exactes.")
                        picks.append(tuple(o for j,o in enumerate(q.choix) if st.checkbox(
                            f"{chr(65+j)}. {o}",key=f"c_{ss.essai}_{i}_{j}",disabled=ss.rendu)))
                    if not(ss.config["examen"] or ss.rendu):
                        with st.expander("Indice"):st.write(q.indice)
            submit=st.form_submit_button("Corriger le quiz",type="primary",disabled=ss.rendu)
        if submit and not ss.rendu:
            ss.rendu=True
            ss.alternance=picks
            for q,a in zip(ss.quiz,picks):
                if corriger(a,q).point!=1:
                    ss.erreurs[signature(q.texte+'|'+q.citation)]={"q":q,"choix":tuple(a)}
            st.rerun()
        if ss.rendu:
            st.header("Ton bilan",anchor="resultats")
            corrections=[corriger(a,q) for q,a in zip(ss.quiz,ss.alternance)]
            notes=[r.point for r in corrections if r.point is not None]
            pending=len(corrections)-len(notes)
            a1,a2,a3=st.columns(3)
            a1.metric("Score automatique",f"{sum(notes)} / {len(notes)}" if notes else "Non noté")
            a2.metric("Réponses à vérifier",pending)
            revue={}
            for q,a in zip(ss.quiz,ss.alternance):
                for v in notions_a_revoir(a,q):
                    revue.setdefault((v.notion,v.source,v.preuve),v)
            a3.metric("Extraits à revoir",len(revue))
            if pending:
                st.info("Les réponses ouvertes dont le sens n’a pas pu être vérifié sont hors score automatique.")
            if revue:
                with st.expander("Plan de révision · notions et passages à reprendre",expanded=True):
                    for _,v in revue.items():
                        st.text(f"{v.notion} · {v.source}")
                        st.text(v.preuve)
            for i,(q,a,r) in enumerate(zip(ss.quiz,ss.alternance,corrections),1):
                prefix={0:"À revoir",1:"Correct",None:"À vérifier"}[r.point]
                with st.expander(f"{prefix} · Question {i:02d} · {q.source}",expanded=r.point!=1):
                    st.text(q.texte)
                    st.markdown("**Ta réponse**")
                    st.text(" ; ".join(a) or "Aucune réponse")
                    st.markdown("**Corrigé attendu**")
                    if q.ouverte:
                        st.text("\n".join(q.reponses))
                        st.markdown("**Comparaison avec ta réponse**")
                        for detail in r.details:st.text(detail)
                    else:
                        opts=correction_options(a,q)
                        st.text(" ; ".join(f"{letter}. {o.texte}" for letter,o,_,valid in opts if valid))
                        st.markdown("**Pourquoi chaque choix est juste ou faux d’après le cours**")
                        for letter,o,coche,valid in opts:
                            etat=("Bonne réponse cochée" if coche else "Bonne réponse oubliée") if valid else ("Cochée à tort" if coche else "Non attendue")
                            st.caption(f"{letter} · {etat}")
                            st.text(o.texte)
                            st.text(o.motif)
                            afficher_preuves(o.preuves)
                    st.markdown("**Extrait(s) du cours pour cette question**")
                    afficher_preuves(q.preuves)

with err:
    st.subheader("Cahier d’erreurs")
    if not ss.erreurs:
        st.info("Les questions à revoir apparaîtront ici après le corrigé.")
    else:
        if st.button("Refaire uniquement mes erreurs"):
            ret=list(reversed(list(ss.erreurs.values())))
            init_quiz([x["q"] for x in ret],"Révision des erreurs",examen,"Quiz d’erreurs prêt dans « 2 · Répondre ».")
            st.rerun()
        buf=StringIO()
        out=csv.writer(buf,delimiter=";")
        out.writerow(["Question","Ta réponse","Réponse attendue","Source","Extrait"])
        def cell(x):
            return "'"+x if x.lstrip().startswith(("=","+","-","@")) else x
        for e in reversed(list(ss.erreurs.values())):
            q=e["q"]
            with st.expander(f"{q.source} · {q.texte[:75]}"):
                st.text(q.texte)
                st.text("Ta réponse : "+(" ; ".join(e["choix"]) or "Aucune réponse"))
                st.text("Corrigé : "+" ; ".join(q.reponses))
                afficher_preuves(q.preuves)
            out.writerow([cell(x) for x in [q.texte," ; ".join(e["choix"])," ; ".join(q.reponses),q.source,q.citation]])
        st.download_button("Télécharger le cahier (CSV)",buf.getvalue().encode("utf-8-sig"),"cahier_erreurs.csv","text/csv")
        st.caption("Les erreurs restent dans cette session. Exporte le CSV pour les conserver.")
