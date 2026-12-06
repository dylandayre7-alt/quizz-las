"""Questions de restitution sourcées, sans LLM, réseau ou secret."""
from dataclasses import dataclass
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

DEFINITION = re.compile(r'^(.{2,85}?)\s*(?::|\s+(?:est défini(?:e)? comme|désigne|correspond à|est un(?:e)?|sont des)\s+)\s*(.{8,500})$',re.I)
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

def generer(passages, nombre, difficulte, seed=None):
    rng = random.Random(seed)
    lignes = unique(((s,p.source) for p in passages for s in segments(p.texte)),lambda a:canon(a[0]))
    definitions = []
    for s,src in lignes:
        m=DEFINITION.match(s)
        if m and len(m[1].split())<=8 and m[1][0].isalpha() and ':' not in m[2] and len(tokens(m[2]))>=4 and not m[2][0].isdigit():
            definitions.append((m[1].strip(),m[2].strip(),s,src))
    definitions=unique(definitions,lambda d:canon(d[0]))
    pool=unique((w for s,_ in lignes for w in tokens(s) if canon(w) not in STOP),canon)
    tests=[]
    rng.shuffle(definitions);rng.shuffle(lignes)
    if len(definitions)>=3:
        for term,meaning,s,src in definitions:
            simil=[t for t,_,_,_ in definitions if canon(t)!=canon(term) and canon(t) not in canon(meaning) and not (set(canon(term).split())==set(canon(t).split()))]
            rng.shuffle(simil)
            if len(simil)<2 or canon(term) in canon(meaning):continue
            if difficulte>=2:simil.sort(key=lambda t:abs(len(t)-len(term)))
            ch=[term,*simil[:(4 if difficulte==3 else 3)]]
            rng.shuffle(ch)
            tests.append(Question(f'À quel terme cette définition renvoie-t-elle ? « {meaning} »',tuple(ch),(term,),s,src,'Cherche la différence entre les notions proposées, pas seulement un mot en commun.'))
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
    tests=unique(tests,key=lambda x:canon(x.citation))
    rng.shuffle(tests)
    return tests[:nombre]

def lire_pdf(data, debut, fin, ocr=False, lang='fra+eng'):
    import fitz
    ret=[]; scans=[]
    with fitz.open(stream=data,filetype='pdf') as doc:
        if doc.needs_pass:raise ValueError("Le PDF est protégé par mot de passe.")
        if not 1<=debut<=fin<=len(doc):raise ValueError("La plage de pages n’est pas valide.")
        for n in range(debut-1,fin):
            page=doc[n]
            blocks = page.get_text("blocks",sort=True)
            selected = []
            for block in blocks:
                if block[6]!=0:continue
                region = block[1]<page.rect.y0+39 or block[3]>page.rect.y1-39
                single = block[4].strip()
                if region and (single.isdigit() or len(single.splitlines())<=2 and len(single)<135 and (not single.endswith((".", "!", "?")) or single.isupper())):
                    continue
                selected.append(block[4].strip())
            text='\n\n'.join(selected)
            if len(WORDS.findall(text))<5:
                scans.append(n+1)
                if ocr:
                    try:
                        import shutil, subprocess
                        binary = shutil.which('tesseract')
                        if not binary:raise RuntimeError('Tesseract est absent.')
                        pix=page.get_pixmap(dpi=168,alpha=False)
                        proc=subprocess.run([binary,'stdin','stdout','-l',lang],input=pix.tobytes('png'),stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=22,check=True)
                        text=proc.stdout.decode('utf-8','replace')
                    except (OSError,RuntimeError,subprocess.SubprocessError) as e:
                        raise ValueError("OCR indisponible : vérifie que Tesseract et les langues fra/eng sont installés, ou importe le texte dans Word.") from e
            if len(WORDS.findall(text))>=5:
                # Délimite les lignes de type glossaire lorsque le PDF n’exporte pas de paragraphes.
                text=re.sub(r'\n(?=\s*[A-ZÀ-Ü][^\n:]{2,45}:)', '\n\n',text)
                ret.append(Passage(text,f'PDF · page {n+1}'))
    return ret, scans

def lire_word(data):
    import docx
    with zipfile.ZipFile(BytesIO(data)) as archive:
        if sum(x.file_size for x in archive.infolist())>30*1024**2:
            raise ValueError("Document Word décompressé trop volumineux.")
    d=docx.Document(BytesIO(data))
    paras=[Passage(p.text,f'Word · paragraphe {i}') for i,p in enumerate(d.paragraphs,1) if p.text.strip()]
    return paras
