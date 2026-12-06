"""Questions par transformation de relations explicites, sans service externe."""
from collections import defaultdict
from dataclasses import dataclass, replace
import hashlib
import re

from atelier import Extrait, Option, make, propre
from moteur import canon, compact

ACTIONS = (
    (r"est (?:défini(?:e)? comme|un(?:e)?|le processus par lequel|la transformation par laquelle)", "definition"),
    (r"(?:désigne|correspond à|consiste à|se définit comme)", "definition"),
    (r"est (?:la|le|l[’’])", "definition"),
    (r"(?:prend place|se déroule|se produit|a lieu|s’effectue|s'effectue) (?:dans|à|au sein de|sur|au niveau de)", "lieu"),
    (r"(?:se situe|est situé(?:e)?|se trouvent?|est localisé(?:e)?) (?:dans|à|au sein de|sur|au niveau de)", "lieu"),
    (r"(?:transporte|produit|libère|forme|achemine|apporte|renouvelle|évacue|rejette|absorbe|capte|retient|laisse s[’']infiltrer|transmet|traverse|convertit|se transforme en)", "action"),
    (r"(?:permet|assure|facilite|favorise|protège|limite|réduit|augmente|empêche|maintient|contrôle|régule|ralentit|accélère|diminue|stabilise|interrompt)", "fonction"),
    (r"(?:dépend de|résulte de|est causé(?:e)? par|est déclenché(?:e)? par|est déterminé(?:e)? par)", "cause"),
    (r"(?:précède|succède à|intervient avant|intervient après)", "ordre"),
    (r"(?:contient|comporte|comprend|se compose de|est composé(?:e)? de|est constitué(?:e)? de)", "composition"),
    (r"(?:increases?|decreases?|reduces?|prevents?|supports?|enables?|protects?)", "fonction"),
    (r"(?:produces?|releases?|transports?|carries?|retains?)", "action"),
    (r"(?:occurs in|takes? place in|is located in)", "lieu"),
    (r"(?:consists? of|contains?|includes?)", "composition"),
)
PREDICAT=re.compile(r"^(.{3,68}?)\s+("+"|".join(p for p,_ in ACTIONS)+r")\s+(.{6,220})$",re.I)
TYPE=[(re.compile(r"^(?:"+r+")$",re.I),k) for r,k in ACTIONS]
META=re.compile(r"^(?:(?:le|la|les|un|une|des|l['’])\s*)?(?:ceci|cela|ces|cet|cette|il|elle|ils|elles|on|nous|vous|je|tu|"
                r"there|it|this|they|these|which|ici|ensuite|pk|pd|mechanisme|application|exemple|figure|sch[eé]ma|chapitre)\b",re.I)
FILTRE=re.compile(r"\b(?:miam|blabla|etc|todo|voir (?:slide|schéma)|à compléter|doses?|dosage|"
                  r"concentrations?|injection|antibiotique|infection|culture|mutation|variant|souches?|vecteurs?|"
                  r"synthèse d.adn|propagation|dispersion|aérosols?|hôte|plasmide|toxines?|virus|bact[ée]rie|parasite)\b",re.I)
DOUTE=re.compile(r"\b(?:peut-être|possiblement|serait|hypothèse|probablement|parfois|supposons|possibly|might)\b|\?")
INCOMPLET=re.compile(r"\b(?:du|des|de|la|le|les|un|une|dans|pour|par|avec|et|ou|sur|à|of|to|in|the|and|or|for)\s*$",re.I)
CHAPITRE=re.compile(r"^Word · paragraphe (\d+)$")
STOP=set("avec dans cette quand lorsque comme selon avant après toutes chaque autres encore entre pendant permet permett souvent autour doivent plusieurs cours exemple leurs milieu leurs aussi uniquement partie".split())
CONTACT=re.compile(r"\b(?:https?://|www\.|\S+@\S+)")

@dataclass(frozen=True)
class Relation:
    sujet:str
    verbe:str
    objet:str
    famille:str
    preuve:Extrait
    rang:int
    section:int

def mots(s):
    return set(re.findall(r"[^\W\d_]{4,}",canon(s))) - STOP

def label(s):
    return re.sub(r"^(?:(?:le|la|les|un|une|des|the|a|an)\s+|l['’])","",canon(s))

def signature(s):
    return hashlib.sha256(canon(s).encode()).hexdigest()[:20]

def phrases(s):
    for line in compact_texte(s).splitlines():
        # Ne coupe pas les décimales ; préserve la phrase d'origine du document.
        for sentence in re.split(r"(?<=[.!?])\s+(?=[A-ZÀ-Ü«])",line):
            yield sentence.strip().strip("•▪◦‣■\t ").rstrip(".")

def compact_texte(s):
    if re.search(r"^\s*[•▪◦‣■]",s,re.M):
        return "\n".join(compact(x) for x in s.splitlines() if compact(x))
    return compact(s)

def extraire(passages):
    vus=set()
    section=0
    for i,p in enumerate(passages[:3000]):
        contenu=p.texte
        if not contenu.strip() or len(contenu)>18000:
            continue
        if p.source.startswith("Word · paragraphes ") or p.source.startswith("Word · tableau"):
            continue
        if len(contenu.split())<=6 and not PREDICAT.match(compact(contenu)):
            if CHAPITRE.match(p.source):
                section+=1
            continue
        for line in phrases(contenu):
            if not (19<=len(line)<=300 and propre(line)) or FILTRE.search(line) or DOUTE.search(line) or CONTACT.search(line):
                continue
            m=PREDICAT.fullmatch(line)
            if not m:
                continue
            sujet,verbe,objet=m.groups()
            objet=objet.strip(" .")
            if (META.search(sujet) or INCOMPLET.search(sujet) or INCOMPLET.search(objet)
                or re.match(r"^(?:sans|sauf|ni|enfin)\b",sujet,re.I)
                or re.search(r"[;:()!?]|\b(?:et|ou|dont|qui)\b|[0-9]",sujet,re.I)
                or re.search(r"[;!]|…|\b(?:pas|sans|sauf|sauf si|jamais|aucun[e]?|ne)\b",objet,re.I)
                or len(sujet.split())>7 or len(objet.split())<2 or (label(sujet) and re.search(r"(?<!\w)"+re.escape(label(sujet))+r"(?!\w)",canon(objet)))):
                continue
            famille=next(k for pat,k in TYPE if pat.fullmatch(verbe))
            if famille=="definition" and (sujet.casefold().startswith(("un ","une ","a ","an ")) or re.match(r"(?:m[eê]mes?|seul(?:e)?|plus|moins|premi[eè]re?|derni[eè]re?)\b",objet,re.I)):
                continue
            cle=(label(sujet),canon(verbe),canon(objet))
            if cle in vus:
                continue
            vus.add(cle)
            yield Relation(sujet,verbe,objet,famille,Extrait(sujet,line,p.source),i,section)

def accord(a,b):
    if a==b or a.famille!=b.famille or label(a.sujet)==label(b.sujet):
        return False
    if canon(a.objet)==canon(b.objet) or len(mots(a.objet)^mots(b.objet))<1:
        return False
    if abs(a.rang-b.rang)>9:
        return False
    if a.section!=b.section and a.preuve.source!=b.preuve.source:
        return False
    # Une analogie n'est pas une contradiction ; les questions n'attribuent
    # que ce qui figure explicitement dans les passages.
    return a.preuve.source==b.preuve.source or bool(mots(a.objet+" "+a.sujet)&mots(b.objet+" "+b.sujet)) or (
        a.preuve.source.startswith("Word · paragraphe ") and b.preuve.source.startswith("Word · paragraphe ")
        and a.section>0 and abs(a.rang-b.rang)<=3 and canon(a.verbe)==canon(b.verbe))

QUESTIONS={
 "definition":"À quelle notion correspond la description « {objet} » ?",
 "lieu":"Quel phénomène le cours situe {verbe} {objet} ?",
 "action":"Quel élément le cours décrit comme celui qui {verbe} {objet} ?",
 "fonction":"Quel élément est associé au rôle suivant : {verbe} {objet} ?",
 "cause":"Quel phénomène, d’après le cours, {verbe} {objet} ?",
 "ordre":"Quel événement, selon le cours, {verbe} {objet} ?",
 "composition":"Quel élément, d’après le cours, {verbe} {objet} ?",
}

def question(a):
    if a.famille=="lieu":
        return f"Quel phénomène {a.verbe} {a.objet}, d’après le cours ?"
    return QUESTIONS[a.famille].format(verbe=a.verbe.lower(),objet=a.objet)

def questions_ancres(passages,rng):
    rs=list(extraire(passages))[:450]
    groupes=defaultdict(list)
    for r in rs:
        groupes[r.famille].append(r)
    for a in rs:
        preuves=(a.preuve,)
        dossier="relation:"+signature(a.preuve.preuve)
        exp=f"Le cours relie « {a.sujet} » à cette information : {a.verbe} {a.objet}."
        niv=1 if a.famille=="definition" else 2
        prompt=question(a)
        def form(q):
            return replace(q,explication=exp,cle_dossier=dossier,competence="Repérer une relation explicite")
        yield form(replace(make(prompt,[],[a.sujet],preuves,niv),equivalents=(a.sujet,label(a.sujet))))
        voisins=[b for b in groupes[a.famille] if accord(a,b)
                 and not any(label(c.sujet)==label(b.sujet) and canon(c.objet)==canon(a.objet) for c in groupes[a.famille])
                 and label(b.sujet) and not re.search(r"(?<!\w)"+re.escape(label(b.sujet))+r"(?!\w)",canon(a.objet))]
        # Dans le même chapitre, une autre notion proche peut servir de
        # distracteur même si sa relation utilise un autre verbe. La question
        # vise l'attribution précise du passage, pas la fausseté hors contexte.
        if len({label(b.sujet) for b in voisins})<4:
            candidats={label(b.sujet) for b in voisins}
            for b in rs:
                if label(b.sujet) in candidats or label(b.sujet)==label(a.sujet):
                    continue
                if b.section!=a.section or abs(b.rang-a.rang)>8 or b.famille==a.famille:
                    continue
                if not (mots(a.objet+" "+a.sujet)&mots(b.objet+" "+b.sujet)):
                    continue
                if any(label(c.sujet)==label(b.sujet) and canon(c.objet)==canon(a.objet) for c in rs):
                    continue
                if re.search(r"(?<!\w)"+re.escape(label(b.sujet))+r"(?!\w)",canon(a.objet)):
                    continue
                voisins.append(b)
                candidats.add(label(b.sujet))
        if not voisins:
            continue
        voisins.sort(key=lambda b:(b.famille!=a.famille,-len(mots(a.objet)&mots(b.objet)),abs(a.rang-b.rang)))
        noms={label(a.sujet)}
        opts=[Option(a.sujet,preuves,exp)]
        for b in voisins:
            if label(b.sujet) in noms:
                continue
            noms.add(label(b.sujet))
            opts.append(Option(b.sujet,(a.preuve,b.preuve),f"Dans le passage utilisé, « {b.sujet} » {b.verbe} {b.objet}. Ce n’est pas l’association recherchée."))
            if len(opts)>=5:
                break
        if len(opts)>=2:
            qcm_prompt=f"Dans le cours, à quelle notion est attribuée cette description : « {a.verbe} {a.objet} » ?"
            yield form(make(qcm_prompt,opts,[a.sujet],preuves,niv,rng))

    for sous in groupes.values():
        retenus=defaultdict(int)
        paries=set()
        sujets=defaultdict(list)
        for a in sous:
            sujets[label(a.sujet)].append(a)
        def opposition_literalement_attestee(a,b):
            # Un cas à combiner doit demander deux liens ET une distinction.
            # Exige deux pôles inverses dans les objets, pas de simple cooccurrence.
            paires=[(r"\baugmente\b|\baugmente\w*\b|\bhausse\b|\bplus e[fl]e\w*\b",r"\bdiminue\w*\b|\bbaisse\b|\bmoins\b"),
                    (r"\bentree\b|\binterieur\b|\binterne\b",r"\bsortie\b|\bexterieur\b|\bexterne\b"),
                    (r"\bavant\b|\ben amont\b",r"\bapres\b|\ben aval\b")]
            x,y=canon(a.objet),canon(b.objet)
            return len(mots(x)&mots(y))>=2 and any(
                (bool(re.search(l,x))!=bool(re.search(l,y))) and
                (bool(re.search(r,x))!=bool(re.search(r,y))) and
                ((re.search(l,x) and re.search(r,y)) or (re.search(r,x) and re.search(l,y)))
                for l,r in paires)
        for a in sous:
            if retenus[a]>=2:
                continue
            for b in sous:
                if retenus[b]>=2 or frozenset((a,b)) in paries or not accord(a,b):
                    continue
                # Si les mêmes objets sont documentés pour les deux sujets, aucune inversion fiable.
                if (any(c.famille==a.famille and canon(c.objet)==canon(b.objet) for c in sujets[label(a.sujet)])
                    or any(c.famille==a.famille and canon(c.objet)==canon(a.objet) for c in sujets[label(b.sujet)])):
                    continue
                preuves=(a.preuve,b.preuve)
                if canon(a.preuve.preuve)==canon(b.preuve.preuve):continue
                niveau=5 if opposition_literalement_attestee(a,b) else (4 if mots(a.objet)&mots(b.objet) else 3)
                ta,tb=f"{a.verbe} {a.objet}",f"{b.verbe} {b.objet}"
                exp=f"Le texte relie « {a.sujet} » à « {ta} » et « {b.sujet} » à « {tb} »."
                contexte=f"Deux éléments proches sont étudiés dans le cours : {a.sujet} et {b.sujet}."
                if niveau==5:
                    contexte+=f" Deux observations distinctes ont été relevées : A, {ta} ; B, {tb}."
                    en=f"Associe les observations A et B à {a.sujet} ou {b.sujet}, puis justifie pourquoi on ne peut pas inverser leurs rôles."
                else:
                    en=f"Quelles associations distinguent correctement « {a.sujet} » et « {b.sujet} » d’après les passages du cours ?"
                dossier="comparaison:"+signature(a.preuve.preuve+"|"+b.preuve.preuve)
                def form(q):
                    return replace(q,explication=exp,contexte=contexte,cle_dossier=dossier,competence="Comparer des relations")
                correcteurs=[Option(f"{a.sujet} : {ta}",(a.preuve,),f"Le cours rattache ce rôle à « {a.sujet} »."),Option(f"{b.sujet} : {tb}",(b.preuve,),f"Le cours rattache ce rôle à « {b.sujet} ».")]
                erreurs=[Option(f"{a.sujet} : {tb}",preuves,f"Cet extrait décrit « {b.sujet} ». Pour « {a.sujet} », le cours donne « {ta} »."),
                         Option(f"{b.sujet} : {ta}",preuves,f"Cet extrait décrit « {a.sujet} ». Pour « {b.sujet} », le cours donne « {tb} ».")]
                qcm_en=f"Quelles associations correspondent au cours pour « {a.sujet} » et « {b.sujet} » ?"
                yield form(make(en,[],[exp],preuves,niveau))
                yield form(make(qcm_en,correcteurs+erreurs,[o.texte for o in correcteurs],preuves,niveau,rng))
                def plan(x,y):return f"{x.texte} ; {y.texte}"
                variantes=[Option(plan(correcteurs[0],correcteurs[1]),preuves,exp),
                           Option(plan(erreurs[0],erreurs[1]),preuves,"Les deux rôles ont été intervertis."),
                           Option(plan(correcteurs[0],erreurs[1]),preuves,f"Ce plan donne le rôle de « {a.sujet} » aux deux éléments. Le second rôle est différent.")]
                yield form(make(f"Quel bilan distingue correctement « {a.sujet} » et « {b.sujet} » ?",variantes,[variantes[0].texte],preuves,niveau,rng))
                retenus[a]+=1; retenus[b]+=1; paries.add(frozenset((a,b)))
                break

LIEN=re.compile(r"^(.{5,75}?) (provoque|entraîne|déclenche|cause|engendre|induit) (.{5,120})$",re.I)

def chaines_causales(passages,rng):
    """Relie uniquement des maillons dont le sujet et l'objet se correspondent."""
    regles=[]
    for i,p in enumerate(passages[:3000]):
        if p.source.startswith("Word · paragraphes ") or len(p.texte)>12000:
            continue
        for line in phrases(p.texte):
            m=LIEN.fullmatch(line)
            if not m or not propre(line) or FILTRE.search(line) or DOUTE.search(line):
                continue
            a,_,b=m.groups()
            if any(META.search(v) or INCOMPLET.search(v) or re.search(r"[;:()!?0-9]|\b(?:et|ou|sans|pas|si|parfois|selon|qui)\b",v,re.I) for v in (a,b)):
                continue
            if not all(map(label,(a,b))) or label(a)==label(b):
                continue
            regles.append((a,b,Extrait("Lien de cause à effet",line,p.source),i))
    suivant=defaultdict(list)
    for r in regles:suivant[label(r[0])].append(r)
    vus=set()
    for a,b,px,i in regles:
        for milieu,c,py,j in suivant[label(b)]:
            if abs(i-j)>9 or len({label(a),label(b),label(c)})!=3:
                continue
            if len(suivant[label(b)])!=1 or any(label(z[1])==label(a) for z in suivant[label(c)]):
                continue
            if any(label(z[1])==label(c) for z in suivant[label(a)]):continue
            cle=tuple(map(label,(a,b,c)))
            if cle in vus:continue
            vus.add(cle)
            def haut(s):return s[0].upper()+s[1:]
            contexte=f"Dans le modèle décrit par le cours, le point de départ est « {a} ». L’observation finale est « {c} ». Explique comment passer de l’un à l’autre sans sauter le mécanisme intermédiaire."
            exp=f"Le cours décrit deux liens successifs : « {px.preuve} », puis « {py.preuve} ». Le maillon intermédiaire est « {b} »."
            preuves=(px,py)
            def form(q):
                return replace(q,explication=exp,contexte=contexte,cle_dossier="chaine:"+signature("|".join(cle)),competence="Reconstituer un raisonnement en deux étapes")
            yield form(make(f"Reconstitue la chaîne du cours de « {a} » à « {c} » et justifie chaque étape.",[],[exp],preuves,5))
            o1=Option(f"{haut(a)} → {b}",(px,),"C’est le premier lien indiqué dans le cours.")
            o2=Option(f"{haut(b)} → {c}",(py,),"C’est le second lien indiqué dans le cours.")
            o3=Option(f"{haut(c)} → {b}",preuves,"Le passage décrit le sens inverse à ce stade de la chaîne.")
            o4=Option(f"{haut(b)} → {a}",preuves,"Le passage décrit le sens inverse à ce stade de la chaîne.")
            en=f"Quels liens, dans leur bon sens, reconstituent le mécanisme de « {a} » à « {c} » décrit dans le cours ?"
            o5=Option(f"{haut(a)} → {c} (sans étape intermédiaire)",preuves,"Le mécanisme documenté passe par un maillon intermédiaire.")
            yield form(make(en,[o1,o2,o3,o4,o5],[o1.texte,o2.texte],preuves,5,rng))
            chaines=[Option(f"{haut(a)} → {b} → {c}",preuves,exp),
                     Option(f"{haut(a)} → {c} → {b}",preuves,"L’observation finale n’est pas le maillon intermédiaire."),
                     Option(f"{haut(c)} → {b} → {a}",preuves,"La chaîne est présentée à l’envers par rapport au cours."),
                     Option(f"{haut(b)} → {a} → {c}",preuves,"Le maillon intermédiaire ne précède pas le point de départ."),
                     Option(f"{haut(a)} → {c}",preuves,"Cette chaîne saute le lien intermédiaire explicité dans le cours.")]
            yield form(make(f"Quelle chaîne représente le mécanisme expliqué entre « {a} » et « {c} » ?",chaines,[chaines[0].texte],preuves,5,rng))


TRANSFORMATION=re.compile(
    r"^(.{4,62}?) (?:est|désigne|correspond à) (?:la )?transformation(?: directe)? "
    r"(?:de\s+|du\s+)(.{3,64}?)\s+en\s+(.{4,68})$",re.I
)
ETATS_EAU={
    "glace":"glace","eau solide":"glace","eau a l’etat solide":"glace",
    "eau liquide":"eau liquide","eau a l’etat liquide":"eau liquide",
    "vapeur":"vapeur d’eau","vapeur d’eau":"vapeur d’eau","vapeur d'eau":"vapeur d’eau",
    "eau a l’etat gazeux":"vapeur d’eau",
}

def transitions_documentees(passages,rng):
    """Met en scène un trajet sans ajouter de chiffre ni de transformation."""
    arcs=defaultdict(list)
    for i,p in enumerate(passages[:3000]):
        if not propre(p.texte) or FILTRE.search(p.texte) or len(p.texte)>12000:
            continue
        for line in phrases(p.texte):
            m=TRANSFORMATION.fullmatch(line)
            if not m or DOUTE.search(line):
                continue
            nom,x,y=m.groups()
            if META.search(nom) or any(re.search(r"[;!?(),:]|\b(?:et|ou|sans|seulement|si|sauf|selon|dans ce cas)\b",v,re.I) for v in m.groups()):
                continue
            src,dst=label(x),label(y)
            if src in ETATS_EAU and dst in ETATS_EAU:
                src,dst=ETATS_EAU[src],ETATS_EAU[dst]
            if not src or not dst or src==dst or not label(nom):
                continue
            arcs[(src,dst)].append((nom,Extrait(nom,line,p.source),i))
    uniques={key:rows[0] for key,rows in arcs.items() if len({label(v[0]) for v in rows})==1}
    depart=defaultdict(list)
    for a,b in uniques:
        depart[a].append(b)
    vus=set()
    for (a,c),direct in uniques.items():
        if not re.search(r"\btransformation directe\b",canon(direct[1].preuve)):
            continue
        for b in depart[a]:
            if b==c or (b,c) not in uniques or (a,b) not in uniques:
                continue
            first,second=uniques[(a,b)],uniques[(b,c)]
            if max(v[2] for v in (direct,first,second))-min(v[2] for v in (direct,first,second))>12:
                continue
            if len({label(v[0]) for v in (direct,first,second)})!=3:
                continue
            # Ne réutilise pas les mêmes trois passages dans un autre habillage.
            preuves=(direct[1],first[1],second[1])
            k=tuple(sorted((p.source,canon(p.preuve)) for p in preuves))
            if k in vus:continue
            vus.add(k)
            contexte=(f"Deux parcours partent de « {a} » et doivent aboutir à « {c} ». "
                      f"Le parcours A va directement à l’arrivée. Le parcours B doit d’abord passer par « {b} ».")
            def nom_affiche(v):
                return re.sub(r"^(?:(?:le|la|les|un|une|des|the|a|an)\s+|l['’])","",v,flags=re.I).lower()
            ns,nt,nu=(nom_affiche(v[0]) for v in (direct,first,second))
            pa=f"Parcours A : {ns}."
            pb=f"Parcours B : {nt}, puis {nu}."
            rationale=(f"Le trajet direct est « {a} → {c} ». Pour le second, il faut effectuer "
                       f"« {a} → {b} », puis « {b} → {c} ». Le cours attribue un nom à chacun de ces trois passages.")
            exp=f"{pa} {pb} {rationale}"
            def form(q):
                return replace(q,explication=exp,contexte=contexte,cle_dossier="trajet:"+signature(str(k)),competence="Comparer deux parcours sous contraintes")
            yield form(make(f"Quels phénomènes du cours conduisent de « {a} » à « {c} » dans chacun des deux parcours ? Justifie l’ordre.",[],[exp],preuves,5))
            bonnes=[Option(pa,(direct[1],),f"Cette transformation relie directement « {a} » à « {c} »."),
                    Option(pb,(first[1],second[1]),f"Le premier phénomène permet d’atteindre « {b} ». Le second part de cet état et mène à « {c} ».")]
            fausses=[
                Option(f"Parcours B : {nu}, puis {nt}.",preuves,f"Cet ordre commence par une transformation dont le point de départ est « {b} », pas « {a} »."),
                Option(f"Parcours A : {nt} uniquement.",preuves,f"Ce phénomène s’arrête à l’état « {b} », pas à l’état final."),
                Option(f"Les parcours A et B utilisent uniquement {ns}.",preuves,f"Le trajet B impose un passage par « {b} », que la transformation directe ne décrit pas."),
            ]
            yield form(make(f"Quels choix respectent le trajet direct et le trajet imposé par « {b} » ?",bonnes+fausses,[x.texte for x in bonnes],preuves,5,rng))
            synthese=[
                Option(f"A : {ns}. B : {nt} puis {nu}.",preuves,rationale),
                Option(f"A : {ns}. B : {nu} puis {nt}.",preuves,fausses[0].motif),
                Option(f"A : {nt}. B : {nt} puis {nu}.",preuves,fausses[1].motif),
                Option(f"A : {ns}. B : {ns}.",preuves,fausses[2].motif),
                Option(f"A : {nt} puis {nu}. B : {ns}.",preuves,"Ce plan inverse les contraintes : c’est le parcours B qui doit passer par l’état intermédiaire."),
            ]
            yield form(make(f"Quel plan respecte les deux parcours de « {a} » à « {c} » ?",synthese,[synthese[0].texte],preuves,5,rng))


def recoupements(passages, rng):
    """Met en parallèle deux observations explicites, sans conclure au-delà des passages."""
    from variantes import plans

    relations=list(extraire(passages))[:450]
    vus=set()
    for i,a in enumerate(relations):
        retenus=0
        for b in relations[i+1:i+13]:
            if not accord(a,b):
                continue
            if not (a.preuve.source==b.preuve.source or mots(a.objet)&mots(b.objet) or
                    (a.section==b.section and abs(a.rang-b.rang)<=3
                    and a.preuve.source.startswith("Word · paragraphe ")
                    and b.preuve.source.startswith("Word · paragraphe "))):
                continue
            if (min(len(mots(a.objet)-mots(b.objet)),len(mots(b.objet)-mots(a.objet)))<1
                or a.rang==b.rang and a.preuve.preuve==b.preuve.preuve):
                continue
            if (any(label(r.sujet)==label(a.sujet) and canon(r.objet)==canon(b.objet) for r in relations)
                or any(label(r.sujet)==label(b.sujet) and canon(r.objet)==canon(a.objet) for r in relations)):
                continue
            if re.search(r"\b(?:à la fois|également|notamment|respectivement|comme|tels?)\b",a.objet+" "+b.objet,re.I):
                continue
            preuves=(a.preuve,b.preuve)
            racine="recoupement:"+signature("|".join(sorted((a.preuve.preuve,b.preuve.preuve))))
            if racine in vus:
                continue
            vus.add(racine)
            contexte=f"Deux observations ont été séparées de leur légende. A : « {a.objet} ». B : « {b.objet} »."
            exp=f"Le cours relie A à « {a.sujet} » ({a.verbe} {a.objet}) et B à « {b.sujet} » ({b.verbe} {b.objet})."
            bons=[
                Option(f"A correspond à « {a.sujet} »",(a.preuve,),f"Le premier passage nomme « {a.sujet} »."),
                Option(f"B correspond à « {b.sujet} »",(b.preuve,),f"Le second passage nomme « {b.sujet} »."),
            ]
            faux=[
                Option(f"A correspond à « {b.sujet} »",preuves,f"Le cours rattache précisément cette observation à « {a.sujet} »."),
                Option(f"B correspond à « {a.sujet} »",preuves,f"Le cours rattache précisément cette observation à « {b.sujet} »."),
                Option("Une seule des deux légendes suffit pour restituer les deux attributions du cours",preuves,"Les deux passages donnent des légendes distinctes."),
            ]
            def form(q):
                return replace(q,contexte=contexte,explication=exp,cle_dossier=racine,competence="Recouper deux passages")
            q=f"Comment rétablir les légendes « {a.sujet} » et « {b.sujet} » d’après les deux passages ?"
            yield form(make(q,[],[exp],preuves,3))
            yield form(make(q,bons+faux,[o.texte for o in bons],preuves,3,rng))
            synth=plans(bons,faux,preuves,exp)
            yield form(make(q+" Choisis le bilan complet.",synth,[synth[0].texte],preuves,3,rng))
            retenus+=1
            if retenus>=2:
                break
