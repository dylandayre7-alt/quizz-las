import csv
from io import StringIO

import fitz
import streamlit as st

from atelier import correction_options, notions_a_revoir
from confort import afficher_note, lecture_lot, noter, points, produire
from dossiers import NIVEAUX_DOSSIER
from moteur import Passage, lire_word, signature
from variantes import empreinte_cours, cle_question

st.set_page_config(page_title="Quiz LAS • Atelier de révision", page_icon="📚", layout="wide")
st.markdown("""
<style>
:root{--ink:#000;--panel:#101015;--edge:#252433;--accent:#b9a2ff;--soft:#a4a0b0}
.stApp,[data-testid="stAppViewContainer"],[data-testid="stMain"]{background:#000}
[data-testid="stSidebar"]{background:#0b0b10;border-right:1px solid #252433}
[data-testid="stHeader"]{background:#000e}
.block-container{max-width:980px;padding-top:2rem;padding-bottom:4rem}
.hero{background:#0b0b10;border:1px solid #30234a;border-radius:20px;padding:1.55rem 1.65rem 1.45rem;color:#f6f3ff;margin-bottom:1.1rem;position:relative;overflow:hidden}
.hero:after{content:"";position:absolute;inset:0;pointer-events:none;background:radial-gradient(ellipse at 98% 0%,#6f43da52,transparent 58%)}
.hero small{display:block;color:#c3a9ff;letter-spacing:.18em;text-transform:uppercase;font-weight:800;font-size:.69rem}
.hero strong{display:block;margin:.41rem 0 .30rem;font-size:clamp(1.75rem,4.7vw,2.7rem);line-height:1.12;font-weight:800}
.hero p{margin:0;color:#b9b4c7;max-width:65ch}
div[data-testid="stVerticalBlockBorderWrapper"],div[data-testid="stExpander"]{border:1px solid #252433;border-radius:15px;background:#101015}
div[data-testid="stMetric"]{padding:.75rem .85rem;background:#111018;border:1px solid #302747;border-radius:14px}
div[data-testid="stMetricValue"]{font-variant-numeric:tabular-nums;color:#cdbbff}
div[data-testid="stText"] pre,div[data-testid="stText"] div{white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.6}
div[data-testid="stCheckbox"] label,div[data-testid="stRadio"] label{min-height:37px}
div[data-testid="stCheckbox"] p,div[data-testid="stRadio"] p{overflow-wrap:anywhere}
</style>
<div class="hero"><small>QUIZ LAS · MÉDECINE &amp; VÉTO</small>
<strong>Atelier de révision</strong><p>Importe ton cours. Entraîne-toi. Reviens sur ce qui t’a posé problème.</p></div>
""",unsafe_allow_html=True)

for k,v in {"erreurs":{}, "essai":0,"quiz":[], "rendu":False, "alternance":[], "config":{}, "info_gen":"", "pdf_job":None, "audit":{}, "publication":None, "déjà_vues":{}}.items():
    if k not in st.session_state: st.session_state[k]=v
ss=st.session_state

with st.sidebar:
    st.header("Réglages du quiz")
    examen=st.toggle("Mode examen",help="Niveau 5 uniquement, sans indice ni remplacement par des questions plus simples.")
    if examen:
        st.slider("Difficulté",1,5,5,key="difficulte_examen",disabled=True,help="Niveau 5 imposé en examen.")
        difficulte=5
    else:
        difficulte=st.slider("Difficulté",1,5,2,key="difficulte_entrainement",help=" • ".join(f"{n} : {nom}" for n,nom in NIVEAUX_DOSSIER.items()))
    format_name=st.radio("Format",["QCM","Questions ouvertes","Mixte"],horizontal=False)
    mode={"QCM":"qcm","Questions ouvertes":"ouverte","Mixte":"mixte"}[format_name]
    choix="tous"
    if mode!="ouverte":
        formats={"Choix unique ou multiple":"tous", "Choix unique uniquement":"unique", "Choix multiple uniquement":"multiple"}
        choix=formats[st.selectbox("Type de QCM",list(formats))]
    nombre=st.number_input("Nombre de questions",min_value=1,max_value=40,value=10,step=1)
    completer=False if examen else st.checkbox("Compléter avec d’autres niveaux si nécessaire",value=True)
    ocr=st.toggle("Lire les pages scannées (OCR)",value=True)
    st.caption("Sans clé API. En ligne, les fichiers transitent par l’hébergement Streamlit.")

def init_quiz(liste, theme, exam, info):
    ss.essai+=1
    ss.quiz=liste
    ss.rendu=False
    ss.alternance=[]
    ss.config={"theme":theme,"examen":exam}
    ss.info_gen=info
    ss.audit={}

def afficher_preuves(preuves):
    for p in preuves:
        st.caption(p.source)
        st.text(p.preuve)

gen,entra,err=st.tabs(["1 · Préparer","2 · Répondre","3 · Cahier d’erreurs"])
with gen:
    st.subheader("Importer ton cours")
    st.caption("Questions et corrigés tirés uniquement de ton cours. À chaque relance, les questions encore inédites dans cette session passent en premier.")
    g,d=st.columns(2)
    pdf=g.file_uploader("PDF",type=["pdf"],help="Pour une meilleure lecture, utilise un PDF dont le texte peut être sélectionné.")
    word=d.file_uploader("Notes Word (.docx)",type=["docx"],help="Le quiz lit le texte, les listes et les tableaux, pas le texte inclus dans des images.")
    texte=st.text_area("Ou colle des notes",height=120)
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
        tout=st.checkbox(f"Lire tout le PDF ({pages} pages)",value=True)
        if tout:
            debut,fin=1,pages
        else:
            debut,fin=st.slider("Pages du PDF à analyser",1,pages,(1,pages))
    else:
        debut,fin=1,1
    lancer=st.button("Générer le quiz",type="primary",disabled=pdf_invalide or ss.pdf_job is not None or not(pdf or word or texte.strip()))
    if lancer:
        try:
            extra=[]
            word_lu=None
            if word:
                if word.size>8*1024**2:raise ValueError("Le fichier Word dépasse 8 Mo.")
                extraits_word=lire_word(word.getvalue())
                word_lu=sum(not x.source.startswith("Word · paragraphes ") for x in extraits_word)
                extra.extend(extraits_word)
            if len(texte)>120000:raise ValueError("Colle au plus 120 000 caractères à la fois.")
            extra.extend(Passage(p.strip(),f"Notes collées · bloc {i}")
                         for i,p in enumerate(texte.split("\n\n"),1) if p.strip())
            ss.info_gen=""
            ss.publication=None
            ss.pdf_job={"fichier":pdf.file_id if pages else None,"ocr":ocr,"suivante":debut,
                        "debut":debut,"fin":fin if pages else 0,"pdf":[],"absentes":{},"suppl":extra,"pause":False,
                        "params":(int(nombre),difficulte,mode,choix,completer),"examen":examen,"word_lu":word_lu}
        except Exception as e:
            st.error(str(e) if isinstance(e,ValueError) else "Impossible d’ouvrir ce fichier Word.")
    job=ss.pdf_job
    if job is not None:
        if job["fichier"] is not None and (not pdf or pdf.file_id!=job["fichier"]):
            ss.pdf_job=None
            st.warning("Le fichier a changé. Relance la génération pour le nouveau PDF.")
        elif job["suivante"]<=job["fin"]:
            total=job["fin"]-job["debut"]+1
            avance=job["suivante"]-job["debut"]
            st.progress(avance/total,text=f"Lecture du PDF : {avance} / {total} pages")
            c1,c2=st.columns(2)
            if c1.button("Reprendre" if job["pause"] else "Mettre en pause"):
                job["pause"]=not job["pause"]
            if c2.button("Annuler la lecture"):
                ss.pdf_job=None
                st.rerun()
            if not job["pause"]:
                try:
                    lectures,absentes,suivante=lecture_lot(pdf.getvalue(),job["suivante"],job["fin"],job["ocr"],details=True)
                    job["pdf"].extend(lectures)
                    job["absentes"].update(absentes)
                    job["suivante"]=suivante
                except Exception:
                    ss.info_gen="Lecture interrompue : le fichier ou l’hébergement n’a pas pu lire toutes les pages. Les passages déjà lus sont conservés pour ce quiz."
                    job["suivante"]=job["fin"]+1
                st.rerun()
        else:
            nombre_cible,niv,fmt,typ,comp=job["params"]
            passages=job["pdf"]+job["suppl"]
            cle=empreinte_cours(passages)
            deja=ss["déjà_vues"].pop(cle,{})
            with st.spinner("Préparation des questions à partir de tes extraits…"):
                qs=produire(passages,nombre_cible,niv,fmt,typ,comp,examen=job["examen"],historique=deja)
            for q in qs:
                deja[cle_question(q)]=ss.essai+1
            if len(deja)>2000:
                deja=dict(sorted(deja.items(),key=lambda x:x[1])[-2000:])
            ss["déjà_vues"][cle]=deja
            while len(ss["déjà_vues"])>12:
                del ss["déjà_vues"][next(iter(ss["déjà_vues"]))]
            manques=job["absentes"]
            message=f"{len(qs)} / {nombre_cible} question(s)."
            if len(qs)<nombre_cible:
                if job["examen"]:
                    message+=" Le mode examen ne garde que les questions de niveau 5 que le cours permet de justifier. Aucun remplacement par un niveau inférieur."
                else:
                    if not qs:
                        message+=" Le générateur n’a pas trouvé de question fiable pour ce format et ce niveau."
                        if not comp:
                            message+=" Les autres niveaux ne sont pas autorisés dans ces réglages."
                    else:
                        message+=" Le générateur n’a pas trouvé davantage de questions vérifiables avec ces réglages."
            if len(qs)<nombre_cible and fmt in ("qcm","mixte"):
                message+=" Les QCM incomplets ou ambigus ont été écartés. Le format « Questions ouvertes » peut utiliser d’autres passages."
            ajouts=sum(q.niveau!=niv for q in qs)
            if ajouts:
                message+=f" {ajouts} à un autre niveau, indiqué sur la question."
            word_lu=job.get("word_lu")
            if word_lu==0:
                message+=" Aucun texte lisible n’a été extrait du Word. S’il contient des captures, essaie sa version PDF avec l’OCR."
            elif word_lu and not qs:
                message+=f" Word lu : {word_lu} bloc(s) de texte. La limite vient de la génération, pas de l’ouverture du fichier."
            if ss.info_gen:message+=" "+ss.info_gen
            labels={"titre":"diapositive(s) de titre","figure":"figure(s) sans texte exploitable",
                    "vide":"page(s) vide(s)","illisible":"page(s) non déchiffrée(s)",
                    "ocr_desactive":"page(s) non lue(s), OCR désactivé", "ocr_erreur":"page(s) dont la lecture a échoué"}
            for code,label in labels.items():
                pages_raison=[str(i) for i,raison in manques.items() if raison==code]
                if pages_raison:
                    apercu=", ".join(pages_raison[:10])+("…" if len(pages_raison)>10 else "")
                    message+=f" {label[0].upper()+label[1:]} : {apercu}."
            ss.pdf_job=None
            ss.publication=(len(qs)==nombre_cible,message)
            init_quiz(qs,"Ton cours",job["examen"],"")
            st.rerun()
    if ss.publication:
        complet,texte_resultat=ss.publication
        if ss.quiz:
            texte_resultat+=" Ouvre « 2 · Répondre »."
        (st.success if complet else st.warning)(texte_resultat)

with entra:
    if not ss.quiz:
        st.info("Importe un cours, puis lance la génération dans « 1 · Préparer ».")
    else:
        st.subheader(ss.config["theme"])
        st.caption(f"{len(ss.quiz)} question(s) · {'Examen' if ss.config['examen'] else 'Entraînement'}")
        with st.form(f"quiz_{ss.essai}"):
            picks=[]
            for i,q in enumerate(ss.quiz,1):
                with st.container(border=True):
                    type_q="Question ouverte" if q.ouverte else "QCM"
                    st.markdown(f"**Question {i:02d}** · {type_q} · {q.niveau}/5")
                    if q.contexte:
                        st.markdown("**Situation**")
                        st.text(q.contexte)
                    st.text(q.texte)
                    if q.ouverte:
                        libre=st.text_area(f"Ta réponse à la question {i}",key=f"s{ss.essai}_{i}",disabled=ss.rendu,max_chars=1500,height=80)
                        picks.append((libre.strip(),) if libre.strip() else ())
                    else:
                        st.caption("Coche toutes les propositions que tu juges exactes.")
                        picks.append(tuple(o for j,o in enumerate(q.choix) if st.checkbox(
                            f"{chr(65+j)}. {o}",key=f"c_{ss.essai}_{i}_{j}",disabled=ss.rendu)))
                    if q.ouverte and not(ss.config["examen"] or ss.rendu):
                        with st.expander("Indice"):st.write(q.indice)
            submit=st.form_submit_button("Corriger le quiz",type="primary",disabled=ss.rendu)
        if submit and not ss.rendu:
            ss.rendu=True
            ss.alternance=picks
            for q,a in zip(ss.quiz,picks):
                if noter(a,q).point!=1:
                    ss.erreurs[signature(q.contexte+'|'+q.texte+'|'+q.citation)]={"q":q,"choix":tuple(a)}
            st.rerun()
        if ss.rendu:
            st.header("Ton bilan",anchor="resultats")
            corrections=[noter(a,q) for q,a in zip(ss.quiz,ss.alternance)]
            notes=[r.point if r.point is not None else ss.audit.get(i) for i,r in enumerate(corrections)]
            notees=[n for n in notes if n is not None]
            pending=len(corrections)-len(notees)
            a1,a2,a3=st.columns(3)
            total_points=points(notees)
            a1.metric("Score automatique" if not ss.audit else "Score révisé",
                      f"{afficher_note(total_points)} / {len(notees)}" if notees else "Non noté")
            a2.metric("Réponses à vérifier",pending)
            if notees:
                if pending:st.caption(f"Note provisoire : {pending} réponse(s) ouverte(s) sont hors calcul.")
                else:st.caption(f"Note sur 20 : {afficher_note(round(20*total_points/len(notees),2))} / 20.")
            if any(not q.ouverte and len(q.reponses)>1 for q in ss.quiz):
                st.caption("Barème par QCM multiple : 1 pt sans écart, 0,5 pt pour 1 écart, 0,2 pt pour 2 écarts, puis 0. Une case juste oubliée ou une case fausse cochée compte pour un écart. Aucune réponse = 0.")
            revue={}
            for i,(q,a) in enumerate(zip(ss.quiz,ss.alternance)):
                for v in (() if notes[i]==1 else notions_a_revoir(a,q)):
                    revue.setdefault((v.notion,v.source,v.preuve),v)
            a3.metric("Extraits à revoir",len(revue))
            if revue:
                with st.expander("Plan de révision · notions et passages à reprendre",expanded=True):
                    for _,v in revue.items():
                        st.text(f"{v.notion} · {v.source}")
                        st.text(v.preuve)
            for i,(q,a,r) in enumerate(zip(ss.quiz,ss.alternance,corrections),1):
                pt=notes[i-1]
                prefix="À vérifier" if pt is None else f"{afficher_note(pt)} / 1"
                with st.expander(f"{prefix} · Question {i:02d} · {q.source}",expanded=pt!=1):
                    if q.contexte:
                        st.markdown("**Situation**")
                        st.text(q.contexte)
                    st.text(q.texte)
                    st.markdown("**Ta réponse**")
                    st.text(" ; ".join(a) or "Aucune réponse")
                    st.markdown("**Corrigé attendu**")
                    if q.ouverte:
                        st.text("\n".join(q.liste_attendue or q.reponses))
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
                    if q.explication:
                        st.markdown("**Ce qu’il fallait comprendre**")
                        st.text(q.explication)
                    st.markdown("**Extrait(s) du cours pour cette question**")
                    afficher_preuves(q.preuves)
                    if r.point is None:
                        key=f"audit_{ss.essai}_{i}"
                        def choisir(key=key,index=i-1,q=q,a=a):
                            value=ss[key]
                            sig=signature(q.contexte+'|'+q.texte+'|'+q.citation)
                            if value=="À vérifier":
                                ss.audit.pop(index,None)
                            else:
                                ss.audit[index]=int(value=="Juste")
                            if value=="Juste":
                                ss.erreurs.pop(sig,None)
                            else:
                                ss.erreurs[sig]={"q":q,"choix":tuple(a)}
                        st.radio(f"Après avoir relu la source, je juge ma réponse {i} :",["À vérifier","Juste","Fausse"],
                                 horizontal=True,key=key,on_change=choisir)

with err:
    st.subheader("Cahier d’erreurs")
    if not ss.erreurs:
        st.info("Les questions à revoir apparaîtront ici après le corrigé.")
    else:
        if st.button("Refaire uniquement mes erreurs"):
            ret=list(reversed(list(ss.erreurs.values())))
            qs=[x["q"] for x in ret if not examen or x["q"].niveau==5]
            if not qs:
                st.info("Aucune erreur de niveau 5 dans ce cahier pour le mode examen.")
            else:
                init_quiz(qs,"Révision des erreurs",examen,"Quiz d’erreurs prêt dans « 2 · Répondre ».")
                st.rerun()
        buf=StringIO()
        out=csv.writer(buf,delimiter=";")
        out.writerow(["Question","Ta réponse","Réponse attendue","Source","Extrait"])
        def cell(x):
            return "'"+x if x.lstrip().startswith(("=","+","-","@")) else x
        for e in reversed(list(ss.erreurs.values())):
            q=e["q"]
            with st.expander(f"{q.source} · {q.texte[:75]}"):
                if q.contexte:st.text(q.contexte)
                st.text(q.texte)
                st.text("Ta réponse : "+(" ; ".join(e["choix"]) or "Aucune réponse"))
                st.text("Corrigé : "+" ; ".join(q.reponses))
                afficher_preuves(q.preuves)
            out.writerow([cell(x) for x in ["\n".join(filter(None,(q.contexte,q.texte)))," ; ".join(e["choix"])," ; ".join(q.reponses),q.source,q.citation]])
        st.download_button("Télécharger le cahier (CSV)",buf.getvalue().encode("utf-8-sig"),"cahier_erreurs.csv","text/csv")
        st.caption("Les erreurs restent dans cette session. Exporte le CSV pour les conserver.")
