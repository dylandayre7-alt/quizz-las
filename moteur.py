"""Questions de restitution sourcées, sans LLM, réseau ou secret."""
from dataclasses import dataclass, replace
from io import BytesIO
import hashlib
import random
import re
import unicodedata
import zipfile

@dataclass(frozen=True)
class Passage:
    texte: str
    source: str

@dataclass(frozen=True)
class Question:
    texte: str
    choix: tuple
    reponses: tuple
    citation: str
    source: str
    indice: str
    ouverte: bool = False

DEFINITION = re.compile(r'^(.{2,85}?)\s*(?::|\s+(?:est défini(?:e)? comme|désigne|correspond à|est un(?:e)?|sont des)\s+)\s*(.{8,500})$',re.I)
RELATION = re.compile(
    r"^(?P<sujet>(?:(?:les?|la|un(?:e)?|des) |l[’']).{2,65}?) "
    r"(?P<predicat>(?:sépare(?:nt)?|transporte(?:nt)?|produi[st](?:ent)?|renouvelle(?:nt)?|distribue(?:nt)?|"
    r"relie(?:nt)?|recouvre(?:nt)?|permet(?:tent)?|transmet(?:tent)?|se divise(?:nt)?|"
    r"se situe(?:nt)?|se trouve(?:nt)?|participe(?:nt)?|rempli(?:t|ssent)|assure(?:nt)?|protège(?:nt)?) .{8,210})[.!]?$",re.I)
WORDS = re.compile(r"[a-zà-öø-ÿ][a-zà-öø-ÿ’-]{3,}",re.I)
STOP=set('avec pour dans chez comme cette leurs elles sont avoir entre plus sans après avant pendant lorsque entre toutes tous même chaque dont puis celui celle ceux donc sous très peut font fait être ainsi aucun alors aussi chapitre page figure toujours parfois souvent jamais encore presque vraiment ensemble simplement directement généralement notamment peut-être table texte enfin voici prochain autre étude exemple simple patient patients selon utilisé plutôt'.split())
# Ne transforme pas les passages opératoires de manipulation microbiologique en exercices.
EXCLUSION=re.compile(r'\b(?:protocole|ensemenc\w*|incub\w*|inocul\w*|virulen\w*|cultiv\w*|milieu de culture|génie génétique|culture microbienne|ingénierie génétique)\b',re.I)
NS="quiz-local-v1"

def canon(s):
    return ''.join(x for x in unicodedata.normalize("NFKD",s.casefold()) if not unicodedata.combining(x)).strip()

def compact(s):
    return " ".join(s.split())

def clean(text):
    return re.sub(r"(?<=\w)[-‐]\s*\n\s*(?=\w)", "", text.replace("\u00ad",""))

def segments(text):
    text=clean(text)
    for paragraph in re.split(r"\n\s*\n|\n\s*(?:[•●▪]|[-–]\s+)",text):
        # Un saut de ligne en PDF peut venir de la largeur de colonne, pas de la syntaxe.
        for item in re.split(r"(?<=[.!?;])\s+(?=[A-ZÀ-Ü«])",compact(paragraph)):
            if item and 20<=len(item)<=500 and not EXCLUSION.search(item):
                yield item

def lignes_glossaire(text):
    # Garde les entrées distinctes des glossaires dont chaque ligne est autonome.
    precedent = []
    for line in clean(text).splitlines():
        value = line.strip()
        m = DEFINITION.match(value)
        if m and ":" in value and len(m[1].split()) <= 8:
            if precedent:
                yield from segments("\n".join(precedent))
                precedent.clear()
            yield from segments(value)
        else:
            precedent.append(line)
    if precedent:
        yield from segments("\n".join(precedent))

def unique(items, key=lambda a:a):
    out=[]; seen=set()
    for x in items:
        k=key(x)
        if k not in seen:
            out.append(x); seen.add(k)
    return out

def tokens(text):
    return unique(WORDS.findall(text),canon)

def signature(phrase):
    return hashlib.sha256((NS+canon(phrase)).encode()).hexdigest()[:16]

def reponse_exacte(a, b):
    # Accents, ponctuation et espaces ne pénalisent pas ; pas de jugement sémantique.
    def key(s):
        return " ".join(re.findall(r"[^\W_]+", canon(s), flags=re.UNICODE))
    return bool(key(a)) and key(a)==key(b)

def generer(passages, nombre, difficulte, seed=None, mode="qcm"):
    rng = random.Random(seed)
    lignes = unique(((s,p.source) for p in passages for s in lignes_glossaire(p.texte)),lambda a:canon(a[0]))
    definitions = []
    for s,src in lignes:
        m=DEFINITION.match(s)
        if m and len(m[1].split())<=8 and m[1][0].isalpha() and ':' not in m[2] and len(tokens(m[2]))>=4 and not m[2][0].isdigit():
            definitions.append((m[1].strip(),m[2].strip(),s,src))
    definitions=unique(definitions,lambda d:canon(d[0]))
    pool=unique((w for s,_ in lignes for w in tokens(s) if canon(w) not in STOP),canon)
    tests=[]; directs=[]; ouvertes=[]
    rng.shuffle(definitions);rng.shuffle(lignes)
    for term,meaning,s,src in definitions:
        ouvertes.append(Question(f'Comment le cours définit-il « {term} » ?',(),(meaning,),s,src,
            'Explique l’idée dans tes propres mots, puis compare les points importants avec le corrigé.',True))
        simil=[t for t,_,_,_ in definitions if canon(t)!=canon(term) and canon(t) not in canon(meaning) and not (set(canon(term).split())==set(canon(t).split()))]
        rng.shuffle(simil)
        if len(simil)<2 or canon(term) in canon(meaning):continue
        if difficulte>=2:simil.sort(key=lambda t:abs(len(t)-len(term)))
        ch=[term,*simil[:(4 if difficulte>=2 else 3)]]
        rng.shuffle(ch)
        directs.append(Question(f'À quel terme correspond cette définition ? « {meaning} »',tuple(ch),(term,),s,src,'Cherche la différence entre les notions proposées, pas seulement un mot en commun.'))
    relations = [(m[1], m[2].rstrip('.! '), s, src) for s,src in lignes if (m:=RELATION.match(s)) and ':' not in s and not re.search(r'[,;!?]|\b(?:ne|pas|ni)\b',m[2],re.I)]
    for sujet,predicat,s,src in relations:
        sujet_canon=canon(sujet)
        if sujet_canon in canon(predicat):
            continue
        if predicat.startswith(('se situe ', 'se situent ', 'se trouve ', 'se trouvent ', 'se divise ', 'se divisent ')):
            ouvertes.append(Question(f'Qu’est-ce qui {predicat} ?',(),(sujet,),s,src,
                'Réponds avec la structure ou l’élément expliqué dans le cours.',True))
        else:
            ouvertes.append(Question(f'Quel rôle le cours attribue-t-il à cet élément : {sujet[0].lower()+sujet[1:]} ?',(),(s,),s,src,
                'Explique la fonction, puis compare ton idée avec le passage.',True))
        pool_sujets = unique((t for t,_,_,_ in relations if canon(t)!=sujet_canon and canon(t) not in canon(predicat)),canon)
        rng.shuffle(pool_sujets)
        if len(pool_sujets)>=3:
            choix=[sujet,*pool_sujets[:4]];rng.shuffle(choix)
            directs.append(Question(f'D’après le passage étudié, qu’est-ce qui {predicat} ?',tuple(choix),(sujet,),s,src,
                'Retrouve l’élément cité dans le cours.'))
    for s,src in lignes:
        if len(s)<46 or len(s)>340:continue
        targets=[w for w in tokens(s) if canon(w) not in STOP and len(w)>4 and not canon(w).endswith('ment') and not w.isupper() and len(re.findall(r"(?<!\w)"+re.escape(w)+r"(?!\w)",s,re.I))==1]
        rng.shuffle(targets)
        targets.sort(key=lambda w:len(w),reverse=difficulte>=2)
        for word in targets:
            present={canon(w) for w in tokens(s)}
            root=re.sub(r'(?:es|s)$','',canon(word))
            opts=[w for w in pool if canon(w) not in present and re.sub(r'(?:es|s)$','',canon(w))!=root and w[0].isupper()==word[0].isupper()]
            rng.shuffle(opts)
            if difficulte>=2:opts.sort(key=lambda w:(w[-1:]!=word[-1:],abs(len(w)-len(word))))
            if len(opts)<2:continue
            # Rappel exact, pas une affirmation de la fausseté scientifique des autres propositions.
            cloze=re.sub(r"(?<!\w)"+re.escape(word)+r"(?!\w)","[…] ",s,count=1)
            ch=[word,*opts[:(4 if difficulte==3 else 3)]]
            rng.shuffle(ch)
            tests.append(Question(f'Quel mot figure dans le cours à la place du blanc ? « {compact(cloze)} »',tuple(ch),(word,),s,src,'Relis la phrase entière ; les propositions viennent également du document.'))
            break
    if difficulte==3:
        trous=[x for x in tests if x.texte.startswith('Quel mot figure')]
        for a,b in zip(trous[::2],trous[1::2]):
            if a.source!=b.source or canon(a.reponses[0])==canon(b.reponses[0]):continue
            correct=a.reponses+b.reponses
            distracteurs=unique((x for x in a.choix+b.choix if canon(x) not in {canon(t) for t in correct}),canon)
            if len(distracteurs)<3:continue
            pa=a.texte.split('« ',1)[1].rstrip(' »')
            pb=b.texte.split('« ',1)[1].rstrip(' »')
            choix=list(correct)+distracteurs[:3];rng.shuffle(choix)
            tests.append(Question(f'Sélectionne les deux mots exacts qui manquent. ① « {pa} » ② « {pb} »',tuple(choix),correct,a.citation+'\n\n'+b.citation,a.source,'Il faut trouver les deux mots, sans en ajouter.'))
    rng.shuffle(directs);rng.shuffle(tests);rng.shuffle(ouvertes)
    # Les formulations directes passent avant les textes à trous.
    qcm=unique(directs+tests,key=lambda x:canon(x.citation))
    libres=unique(ouvertes,key=lambda x:canon(x.citation))
    if mode=="ouverte":
        return libres[:nombre]
    if mode=="mixte":
        result=[]; seen=set()
        # Réserve les passages éligibles aux questions ouvertes avant de compléter en QCM.
        paires=((libres,(nombre+1)//2),(qcm,nombre//2),(libres+qcm,nombre))
        for pool_questions, quota in paires:
            if not quota:
                continue
            for q in pool_questions:
                key=canon(q.citation)
                if key in seen: continue
                seen.add(key);result.append(q);quota-=1
                if not quota or len(result)==nombre: break
            if len(result)==nombre: break
        rng.shuffle(result)
        return result
    return qcm[:nombre]

def mots_lisibles(texte):
    return [canon(m) for m in re.findall(r"[^\W\d_]{3,}",texte) if "\ufffd" not in m]

def texte_ocr(page,lang="fra+eng"):
    import fitz, shutil, subprocess
    bin=shutil.which("tesseract")
    if not bin:
        raise RuntimeError("Tesseract est absent")
    # Sorties limitées même pour les PDF dont la surface de page n'est pas standard.
    cote=max(page.rect.width,page.rect.height)
    dpi=min(230,max(70,int(2700*72/max(1,cote))))
    for psm in (3, 11):
        pix=page.get_pixmap(matrix=fitz.Matrix(dpi/72,dpi/72),alpha=False)
        p=subprocess.run([bin,"stdin","stdout","-l",lang,"--psm",str(psm)],
                         input=pix.tobytes("png"),stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=16)
        extrait=p.stdout.decode("utf-8","replace")
        if p.returncode==0 and len(mots_lisibles(extrait))>=10 and len(mots_lisibles(extrait))>=.55*len(extrait.split()):
            return extrait
        if p.returncode and "eng" in lang and lang!="eng":
            return texte_ocr(page,"eng")
        if p.returncode:
            raise RuntimeError("Tesseract ne peut pas lire la page")
    return extrait

def lire_page(page,n,ocr=False,lang="fra+eng"):
    blocks=page.get_text("blocks",sort=True)
    layout=page.get_text("text",sort=False)
    texte="\n\n".join(b[4].strip() for b in blocks if b[6]==0)
    # La présence d'un micro-titre ou d'un numéro en bordure ne doit pas
    # être confondue avec un bloc de cours entier ni faire écarter son contenu.
    texte="\n".join(l for l in texte.splitlines() if not l.strip().isdigit())
    natif=mots_lisibles(texte)
    usage=False; panne=False
    surface=max(1,page.rect.get_area())
    images=page.get_image_info()
    image_importante=any(max(0,(b:=x["bbox"])[2]-b[0])*max(0,b[3]-b[1])/surface>=.09 for x in images)
    if ocr and ((len(natif)<22 and image_importante) or len(natif)<5):
        try:
            lu=texte_ocr(page,lang)
            lus=mots_lisibles(lu)
            nouveaux=set(lus)-set(natif)
            if len(lus)>=8 and len(lus)>=.55*len(lu.split()) and len(nouveaux)>=5 and len(lus)>=len(natif)+4:
                # Ne pas perdre des légendes déjà lisibles en récupérant le texte des images.
                texte=(texte+"\n\n"+lu) if natif else lu
                usage=True
        except (OSError,ValueError,RuntimeError,TimeoutError):
            panne=True
        except Exception as e:
            import subprocess
            if isinstance(e,subprocess.SubprocessError):
                panne=True
            else:
                raise
    if len(mots_lisibles(texte))<5:
        return None,usage,panne
    # Garde l'ordre natif comme seconde vue lorsqu'un schéma ou un tableau
    # possède une structure de colonnes distincte. Les moteurs dédoublonnent les preuves.
    if not usage and image_importante and len(natif)>=10 and compact(layout)!=compact(texte):
        texte+="\n\n"+layout.strip()
    return Passage(texte,f"PDF · page {n}"),usage,panne

def lire_pdf(data, debut, fin, ocr=False, lang="fra+eng"):
    import fitz
    ret=[]; scans=[]
    with fitz.open(stream=data,filetype="pdf") as doc:
        if doc.needs_pass:raise ValueError("Le PDF est protégé par mot de passe.")
        if not 1<=debut<=fin<=len(doc):raise ValueError("La plage de pages n’est pas valide.")
        for n in range(debut,fin+1):
            page=doc[n-1]
            if len(mots_lisibles(page.get_text()))<5:
                scans.append(n)
            p,_,_=lire_page(page,n,ocr,lang)
            if p:ret.append(p)
    return ret,scans

def lire_word(data):
    import docx
    from docx.text.paragraph import Paragraph
    from docx.table import Table
    with zipfile.ZipFile(BytesIO(data)) as archive:
        if sum(x.file_size for x in archive.infolist())>30*1024**2:
            raise ValueError("Document Word décompressé trop volumineux.")
    d=docx.Document(BytesIO(data))
    paras=[]; i=0; t=0
    for node in d.element.body.iterchildren():
        if node.tag.endswith("}p"):
            i+=1
            q=Paragraph(node,d)
            v=q.text.strip()
            if v:
                src=f"Word · paragraphe {i}"
                paras.append(Passage(v,src))
        elif node.tag.endswith("}tbl"):
            t+=1
            table=Table(node,d)
            lignes=[tuple(compact(c.text) for c in r.cells) for r in table.rows]
            src=f"Word · tableau {t}"
            texte="\n".join(" | ".join(r) for r in lignes if any(r))
            if texte:paras.append(Passage(texte,src))
    # Certaines fiches contiennent des encadrés ou des contrôles de contenu.
    # Leur texte est dans le corps du document mais hors des paragraphes
    # de premier niveau ; ne lis ni commentaires ni parties externes.
    from docx.oxml.ns import qn
    encadres=[]
    for box in d.element.body.iter():
        if box.tag not in (qn("w:txbxContent"),qn("w:sdtContent")):
            continue
        for para in box.iter(qn("w:p")):
            val=compact(Paragraph(para,d).text)
            if val:
                encadres.append(val)
    deja={canon(compact(x.texte)) for x in paras}
    for n,val in enumerate(encadres,1):
        if canon(val) not in deja:
            paras.append(Passage(val,f"Word · encadré {n}"))
            deja.add(canon(val))
    # Les listes Word perdent leurs marqueurs à l'extraction. Restitue aussi
    # leur contexte en conservant les numéros des paragraphes originaux.
    paragraphs=d.paragraphs
    for j,intr in enumerate(paragraphs):
        v=intr.text.strip()
        if not v or not v.endswith(":"):
            continue
        items=[]
        for nxt in paragraphs[j+1:j+13]:
            val=nxt.text.strip()
            style=nxt.style.name if nxt.style else ""
            if not val or not (style.lower().startswith(("list","liste")) or nxt._p.xpath("./w:pPr/w:numPr")):
                break
            items.append(val)
        if len(items)>=2:
            paras.append(Passage(v+"\n"+"\n".join("• "+x for x in items),
                f"Word · paragraphes {j+1} à {j+1+len(items)}"))
    return paras
