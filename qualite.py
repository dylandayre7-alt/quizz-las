"""Questions contextualisées. Aucun appel réseau, ni distracteur pioché au hasard."""
from collections import Counter
from dataclasses import replace
from itertools import combinations
import re

from atelier import Extrait, Option, extraire_cas, lire_faits, make, propre
from diapositives import listes, libelle
from examen import Correction, exact
from dossiers import questions_dossiers, questions_strategie
from ancrage import questions_ancres, chaines_causales, transitions_documentees
from sources_cas import cas_sourcables, cas_comparaison_tableau, cas_conditions
from moteur import canon, compact, unique
from variantes import cle_question, plans
from notes_word import questions_ratios
from cas_appliques import questions_appliquees, sequences_explicites
from word_raisonnement import comparaisons as comparaisons_word, tableaux as tableaux_word, listes_ordonnees
from contrastes_sourcables import questions_contrastes
from dossiers_notes import dossiers_notes
from seuils_notes import questions_seuils

# Une entrée avec deux-points n'est pas forcément une définition.
FORME_DEFINITION = re.compile(
    r"^(?:situ[eé]e?s?|orient[eé]e?s?|phase|période|processus|structure|position|"
    r"ensemble|quantité|mesure|unité|capacité|propriété|différence|rapport|fraction|"
    r"proportion|mouvement|réaction|distance|tissu|organe|cellule|mécanisme)\b", re.I
)
SOUS_TITRE = re.compile(
    r"^(?:pk|pd|adme|applications?|indications?|m[oó]l[eé]cules?|cibles?(?: moléculaires?)?|"
    r"mécanisme(?:s)?(?: (?:de|d[’'])[^:]+)?|sélectivité|pharmacocinétique(?: .*)?|"
    r"pharmacodynamie(?: .*)?|effets?(?: .*)?|résultats?|observations?|conclusions?)$", re.I
)
ANNOTATION = re.compile(r"\b(?:miam|blabla|etc|todo|à compléter|voir (?:slide|schéma))\b|[!?]{2,}", re.I)
ELLIPSE = re.compile(r"(?:\b(?:de|du|la|le|les|un|une|des|à|par|avec|et|ou|pour|the|of|to|and|or|for|by|from|on|in|a|an)\s*|…|[:;,])$", re.I)

def lisible(s):
    return bool(s and propre(s) and not ANNOTATION.search(s) and not ELLIPSE.search(s.rstrip(" .")))

def nettoie(s):
    return compact(s).rstrip(" .;")

def enonce(s):
    return s[:1].upper() + s[1:]

def ensemble_niveau(g, n):
    return n if len(g.valeurs)>=3 else min(n,2)

# Axes de contraste reconnus, toujours exigés dans les extraits sources.
AXES = (
    (r"\b(?:près|proche)\b", r"\b(?:loin|éloigné)\b"),
    (r"\bcontraction\b", r"\b(?:relâchement|relaxation)\b"),
    (r"\b(?:augmentation|hausse)\b", r"\b(?:diminution|baisse)\b"),
    (r"\b(?:tête|crânial)\b", r"\b(?:queue|caudal)\b"),
)
MOTS = re.compile(r"[a-z]{3,}")
def vocab(s):
    return set(MOTS.findall(canon(s))) - {"des","les","une","dans","pour","avec","chez","sont","comme","est","plus","par","pris","prise","sur","cette","entre"}

def contrastes(a,b):
    if len(vocab(a)&vocab(b))<2:
        return False
    return any(
        ((re.search(x,a,re.I) and re.search(y,b,re.I))
        or (re.search(y,a,re.I) and re.search(x,b,re.I)))
        and not (re.search(x,a,re.I) and re.search(y,a,re.I))
        and not (re.search(x,b,re.I) and re.search(y,b,re.I)) for x,y in AXES
    )

def evaluer(q, explication, equivalents=()):
    return replace(q, explication=explication, equivalents=tuple(equivalents))

def nommer(notion, autre, description, autre_desc, p, par, rng):
    question=f"Entre « {notion} » et « {autre} », quel terme correspond à cette situation : {description} ?"
    correct=f"« {notion} » correspond au cas posé : {description}. « {autre} » correspond à une situation différente : {autre_desc}."
    yield evaluer(make(question,[],[notion],[p,par],3), correct, (notion,))
    opts=[Option(notion,(p,),f"Le critère décisif est le suivant : {description}."),
          Option(autre,(par,),f"« {autre} » correspond à un autre critère : {autre_desc}.")]
    yield evaluer(make(question,opts,[notion],[p,par],3,rng),correct)
    # Tester l'association plutôt que de présenter des morceaux sans sujet.
    # Les deux inversions sont réfutables par les mêmes deux passages.
    opts=[
        Option(f"{notion} : {description}",(p,),f"Le cours associe bien « {notion} » à ce critère."),
        Option(f"{autre} : {autre_desc}",(par,),f"Le cours associe bien « {autre} » à ce critère."),
        Option(f"{notion} : {autre_desc}",(p,par),f"Ce critère caractérise « {autre} ». Pour « {notion} », retiens : {description}."),
        Option(f"{autre} : {description}",(par,p),f"Ce critère caractérise « {notion} ». Pour « {autre} », retiens : {autre_desc}.")]
    syntheses=plans(opts[:2],opts[2:],[p,par],correct)
    yield evaluer(make(f"Quel bilan distingue correctement « {notion} » de « {autre} » ?",syntheses,[syntheses[0].texte],[p,par],3,rng),correct)
    opts.append(Option(f"{notion} et {autre} : ces deux situations ont le même critère distinctif.",(p,par),
                       f"Le cours donne deux critères distincts : {description} / {autre_desc}."))
    yield evaluer(make(f"Quelles associations distinguent correctement « {notion} » de « {autre} » ?",opts,[o.texte for o in opts[:2]],[p,par],4,rng),correct)

CONTACT=re.compile(r"^\W*(?:action\s+)?(?:par\s+)?contact\s*:\s*(.+)$",re.I)
SYSTEMIQUE=re.compile(r"^\W*(?:action\s+)?syst[eé]mique\s*:\s*(.+)$",re.I)

def situations(passages,rng):
    for p in passages:
        ls=p.texte.splitlines()
        for i,line in enumerate(ls):
            s=SYSTEMIQUE.match(line)
            if not s or not lisible(line) or not re.search(r"\b(?:piqu\w*|ing[ée]r\w*)\b",s[1],re.I):
                continue
            for other in ls[max(0,i-5):i+6]:
                c=CONTACT.match(other)
                if not c or not lisible(other) or not re.search(r"\b(?:touch\w*|contact)\b",c[1],re.I):
                    continue
                ps=Extrait("Action systémique",line.strip(),p.source)
                pc=Extrait("Action par contact",other.strip(),p.source)
                yield from nommer("Action systémique","Action par contact",
                                  "le parasite doit piquer et ingérer du sang pour être exposé au produit",
                                  "le parasite est exposé en touchant le produit",ps,pc,rng)

def faits(passages,rng):
    fs=unique((f for f in lire_faits(passages)
               if lisible(f.preuve.preuve) and lisible(f.contenu) and lisible(f.terme)
               and not f.terme.startswith(("→","➜","-","•"))
               and not re.match(r"^(?:between|from|with|without|to|in|among|of|by|par|entre|avec|sans)\b", f.terme,re.I)
               and not re.search(r"\b(?:makes?|obtain|can|which|must|should|dont|qui)\b", f.terme,re.I)
               and not SOUS_TITRE.fullmatch(f.terme)
               and (f.genre!="definition" or ":" not in f.preuve.preuve or FORME_DEFINITION.match(f.contenu))),
              lambda f:(canon(f.terme),canon(f.contenu)))[:550]
    occurrences=Counter(canon(f.terme) for f in fs)
    fs=[f for f in fs if occurrences[canon(f.terme)]==1]
    rng.shuffle(fs)
    for f in fs:
        d=nettoie(f.contenu)
        if f.genre=="definition":
            yield evaluer(make(f"Quel terme du cours correspond à cette définition : {d} ?",[],[f.terme],[f.preuve],1),
                           f"Le terme recherché est « {f.terme} ». Son critère distinctif dans le cours : {d}.", (f.terme,))
        elif f.genre!="fonction": # verbes dont la question suit la relation, pas les titres génériques
            from atelier import question_fait
            yield evaluer(make(question_fait(f,"desc"),[],[d],[f.preuve],2),
                           f"Pour répondre, il faut repérer la relation donnée pour « {f.terme} » : {d}.")
        else:
            yield evaluer(make(f"Quel rôle joue {f.terme[:1].lower()+f.terme[1:]} d’après le cours ?",[],[d],[f.preuve],2),
                           f"Le rôle attendu est de décrire cette action : {d}.")
    for a,b in combinations((f for f in fs if f.genre=="definition"),2):
        if a.preuve.source==b.preuve.source and contrastes(a.contenu,b.contenu):
            yield from nommer(a.terme,b.terme,nettoie(a.contenu),nettoie(b.contenu),a.preuve,b.preuve,rng)

def comparaisons_documentees(passages,rng):
    # Ces formats ne s'appliquent que si les deux preuves exigées sont présentes.
    def preuve(label,motif,*indices):
        for p in passages:
            lignes=[compact(x) for x in p.texte.splitlines() if compact(x)]
            for i,l in enumerate(lignes):
                if not re.search(motif,l,re.I):
                    continue
                context=[l]
                for x in lignes[i+1:i+9]:
                    if re.match(r"^(?:slide adapted|from |source\s*:)",x,re.I):
                        break
                    context.append(x)
                    if all(re.search(v," ".join(context),re.I) for v in indices):
                        preuve="\n".join(context)
                        if propre(preuve):
                            return Extrait(label,preuve,p.source)
        return None

    g=preuve("Sélection sur ADN",r"^\W*Based on a DNA sample$",r"available from birth")
    t=preuve("Sélection sur descendance",r"^\W*Selection based on offspring",r"late and expensive")
    if g and t:
        yield from nommer("Sélection sur ADN","Sélection sur descendance",
            "l’information de sélection est disponible dès la naissance", "l’information s’obtient tardivement",g,t,rng)

    h=preuve("Héritabilité au sens large",r"^\W*Broad.sense heritability",r"variation between individuals due to their genotypes")
    a=preuve("Héritabilité au sens étroit",r"^\W*Narrow.sense heritability",r"Additive genetic variance alone")
    if h and a:
        yield from nommer("Héritabilité au sens étroit","Héritabilité au sens large",
            "seule la variance génétique additive est retenue",
            "on retient la fraction de variation entre individus due à leurs génotypes",a,h,rng)

    strategies_vues=set()
    for g in listes(passages):
        if canon(g.sujet)!="selection strategies":
            continue
        traductions={
            "individual performance":("performance individuelle","les performances propres de l’animal"),
            "offspring":("descendance","les performances de la descendance"),
            "parents":("parents","les informations sur les parents de l’animal"),
            "sibling performance":("frères et sœurs","les performances des frères et sœurs"),
        }
        options=[]
        for value in g.valeurs:
            m=re.match(r"^Selection based on (individual performance|offspring|parents|sibling performance)\b",value,re.I)
            if m:
                nom,critere=traductions[m[1].lower()]
                options.append((nom,critere,Extrait(nom,value,g.source)))
        if len(options)>=3:
            rng.shuffle(options)
            for cible in options:
                nom,critere,p=cible
                if nom in strategies_vues or len(strategies_vues)>=2:
                    continue
                strategies_vues.add(nom)
                others=[v for v in options if v!=cible]
                q=f"Un éleveur fonde sa décision sur {critere}. Quelle stratégie du cours utilise-t-il ?"
                rationale=f"Le critère de décision, ce sont {critere}. C’est donc une sélection sur {nom}."
                yield evaluer(make(q,[],[f"Sélection sur {nom}"],[p],3),rationale,(f"Sélection sur {nom}",nom))
                opts=[Option(f"Sélection sur {n}",(x,),f"Cette stratégie s’appuie sur {c}.") for n,c,x in [cible,*others]]
                yield evaluer(make(q,opts,[opts[0].texte],[p],3,rng),rationale)
            if len(options)>=3:
                (n1,c1,p1),(n2,c2,p2),(n3,_,p3)=options[:3]
                preuves=(p1,p2,p3)
                exp=f"Le profil A utilise {c1} : sélection sur {n1}. Le profil B utilise {c2} : sélection sur {n2}."
                a,b=Option(f"A : sélection sur {n1}",(p1,),exp),Option(f"B : sélection sur {n2}",(p2,),exp)
                faux=[
                    Option(f"A : sélection sur {n2}",preuves,f"Ce critère appartient au profil B : {c2}."),
                    Option(f"B : sélection sur {n1}",preuves,f"Ce critère appartient au profil A : {c1}."),
                    Option(f"A : sélection sur {n3}",preuves,f"A utilise {c1}, pas la troisième stratégie."),
                ]
                contexte=f"Deux élevages choisissent des critères différents. Le profil A utilise {c1}. Le profil B utilise {c2}."
                def form(fiche):
                    return replace(evaluer(fiche,exp),contexte=contexte,cle_dossier="comparaison-strategies:"+str(g.source))
                yield form(make("Quelles attributions restituent les stratégies dans les deux profils ?",[a,b,*faux],[a.texte,b.texte],preuves,3,rng))
                solutions=plans([a,b],faux,preuves,exp)
                yield form(make("Quel bilan identifie correctement les stratégies des deux profils ?",solutions,[solutions[0].texte],preuves,3,rng))


def categorie(s):
    s=canon(s)
    for tag in ("advantages","avantages","limitations","limites","factors","facteurs","causes","components","composantes"):
        if s.startswith(tag+" "):
            return {"avantages":"advantages","limites":"limitations","facteurs":"factors","composantes":"components"}.get(tag,tag)
    return ""

def groupes(passages,rng):
    group=unique((g for g in listes(passages) if all(lisible(v) for v in g.valeurs) and not re.match(r"^selection based on sibling performance$",g.sujet,re.I)),lambda g:(canon(g.sujet),tuple(map(canon,g.valeurs))))
    sujets=Counter(canon(g.sujet) for g in group)
    for g in group:
        if sujets[canon(g.sujet)]>1:
            continue
        p=Extrait(g.sujet,g.texte,g.source)
        prompt=libelle(g)
        if prompt.startswith("Quels éléments sont associés à"):
            continue
        exp=f"Le passage rattache ces éléments à « {g.sujet} ». Les autres éléments du cours ne sont pas automatiquement des réponses à cette question."
        q=make(prompt+" Donne deux éléments distincts, un par ligne.",[],g.valeurs[:2],[p],ensemble_niveau(g,2))
        yield evaluer(replace(q,liste_attendue=g.valeurs),exp)
        tag=categorie(g.sujet)
        if not tag:
            continue
        # Comparer deux listes de même nature et portant sur un sujet lié.
        for h in group:
            if g is h or not (tag==categorie(h.sujet) and vocab(g.sujet)&vocab(h.sujet)):
                continue
            def cle(s):
                return re.sub(r"s\b","",canon(s))
            positifs=list(g.valeurs)
            tiers=[v for v in h.valeurs if all(cle(v) not in cle(z) and cle(z) not in cle(v) for z in positifs)]
            if len(tiers)<2:
                continue
            hp=Extrait(h.sujet,h.texte,h.source)
            rng.shuffle(positifs);rng.shuffle(tiers)
            for n in (1, min(3,len(positifs))):
                good=positifs[:n]
                positive=[Option(v,(p,),f"« {v} » est cité sous « {g.sujet} », le cadre visé ici.") for v in good]
                negative=[Option(v,(hp,p),f"« {v} » est cité sous « {h.sujet} », mais pas sous « {g.sujet} ». Cela ne le rend pas faux hors de cette question.") for v in tiers[:3]]
                en=f"{prompt} Appuie-toi sur les éléments explicitement cités sous ce thème dans le cours."
                yield evaluer(make(en,positive+negative,good,[p],2 if n==1 else 3,rng),exp)
            break

def cas(passages):
    for situation, reponse, preuves in extraire_cas(passages):
        if not situation.endswith("?") or not all(lisible(p.preuve) for p in preuves):
            continue
        q=make(situation,[],[reponse],preuves,3)
        yield evaluer(q,"Le document donne explicitement cette réponse pour ce cas. Il n’en fournit pas nécessairement la justification.", (reponse,))

def selection(passages,nombre,niveau,mode,choix,completer,rng,historique=None):
    historique=historique or {}
    candidats=list(transitions_documentees(passages,rng))+list(chaines_causales(passages,rng))+list(questions_ancres(passages,rng))+list(cas_conditions(passages,rng))+list(cas_comparaison_tableau(passages,rng))+list(cas_sourcables(passages,rng))+list(questions_dossiers(passages,rng))+list(questions_strategie(passages,rng))+list(situations(passages,rng))+list(questions_appliquees(passages,rng))+list(sequences_explicites(passages,rng))+list(dossiers_notes(passages,rng))+list(questions_seuils(passages,rng))+list(questions_contrastes(passages,rng))+list(comparaisons_word(passages,rng))+list(tableaux_word(passages,rng))+list(listes_ordonnees(passages,rng))+list(questions_ratios(passages,rng))+list(faits(passages,rng))+list(comparaisons_documentees(passages,rng))+list(groupes(passages,rng))+list(cas(passages))
    def accepte(q):
        if re.search(r"fiches? ont perdu|rétablir les légendes|restitue .*fiches",q.texte+" "+q.contexte,re.I):
            return False
        if not q.ouverte and any(re.fullmatch(r"(?:le |la |les )?(?:cycle hormonal|introduction|généralités|conclusion|résultats|méthodes)",r.strip(),re.I)
                                  for r in q.reponses):
            return False
        if not completer and q.niveau!=niveau:
            return False
        if q.ouverte:
            return mode in ("ouverte","mixte")
        return (mode in ("qcm","mixte") and (choix=="tous" or (choix=="unique")== (len(q.reponses)==1))
                and len({canon(compact(o.texte)) for o in q.options}) >= 5
                and all(o.preuves and o.motif for o in q.options)
                and 0 < len(set(q.reponses)) < 5
                and len({canon(compact(r)) for r in q.reponses})==len(q.reponses)
                and set(q.reponses) <= set(q.choix)
                and all(o.texte in q.reponses or canon(compact(o.texte)) not in
                        {canon(compact(r)) for r in q.reponses} for o in q.options))
    def cinq(q):
        if q.ouverte:
            return q
        options=unique(q.options,lambda o:canon(compact(o.texte)))
        assert all(any(o.texte==r for o in options) for r in q.reponses)
        bonnes=[o for o in options if o.texte in q.reponses]
        mauvaises=[o for o in options if o.texte not in q.reponses]
        retenues=bonnes+mauvaises[:5-len(bonnes)]
        rng.shuffle(retenues)
        return replace(q,options=tuple(retenues),choix=tuple(o.texte for o in retenues))
    candidats=[cinq(q) for q in candidats if accepte(q)]
    rng.shuffle(candidats)
    candidats.sort(key=lambda q:(historique.get(cle_question(q),0),abs(niveau-q.niveau),
                                not bool(q.contexte),q.niveau<niveau,
                                not q.cle_dossier.startswith(("application:","cas-sources:","chronologie:"))))
    ouverts=[q for q in candidats if q.ouverte]
    fermes=[q for q in candidats if not q.ouverte]
    result=[]; vus=set(); formes=set(); dossiers=set()
    def preuve_cle(q):
        preuves=tuple(sorted({(p.source,canon(p.preuve)) for p in q.preuves}))
        # Deux compétences réellement différentes peuvent mobiliser le même
        # paragraphe. En revanche un même cas ne doit pas revenir en QCM et ouvert.
        return (q.cle_dossier, preuves) if q.cle_dossier.startswith("application:notes:") else preuves
    for _ in range(nombre):
        if mode=="mixte":
            pools=(fermes,ouverts) if len(result)%2==0 else (ouverts,fermes)
        else:
            pools=(ouverts,) if mode=="ouverte" else (fermes,)
        def prochaine(pool):
            for q in pool:
                key=preuve_cle(q)
                if key not in vus and (canon(q.texte),canon(q.contexte)) not in formes and (not q.cle_dossier or q.cle_dossier not in dossiers):
                    return historique.get(cle_question(q),0)
            return float("inf")
        if historique and mode=="mixte":
            pools=sorted(pools,key=prochaine)
        ajout=False
        for pool in pools:
            while pool:
                q=pool.pop(0)
                key=preuve_cle(q)
                forme=(canon(q.texte),canon(q.contexte))
                if key not in vus and forme not in formes and (not q.cle_dossier or q.cle_dossier not in dossiers):
                    result.append(q);vus.add(key);formes.add(forme);ajout=True
                    if q.cle_dossier:dossiers.add(q.cle_dossier)
                    break
            if ajout:break
        if not ajout:break
    return result

def verifier_terme(raw, q):
    if not q.equivalents:
        return None
    candidat=raw.strip()
    candidat=re.sub(r"^(?:(?:il s’agit d[e’']|c’est)\s*|(?:une?|l[’']|la|le)\s+)+","",candidat,flags=re.I)
    candidats=list(q.equivalents)
    if q.equivalents[0].startswith("Action "):
        candidats.append(q.equivalents[0].split(" ",1)[1])
    if any(exact(candidat,v) for v in candidats):
        return Correction("Correct",("Tu as identifié le terme demandé.",),1)
    return None
