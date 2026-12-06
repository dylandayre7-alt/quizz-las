"""Questions de raisonnement à preuves obligatoires et gabarits de corrigé."""
from dataclasses import replace
import re
from atelier import Extrait, Option, make
from moteur import canon, compact
from word_raisonnement import ok
from notions_dossiers import THEMES


def dossiers_notes(passages,rng):
    # On préfère la référence précise au regroupement Word dérivé.
    index=[(p,canon(compact(p.texte))) for p in passages
           if 8 <= len(p.texte) <= 3600 and ok(p.texte)]
    for code, niveau, contexte, enonce, ancres, vrai, faux in THEMES:
        ids=[]
        for ancre in ancres:
            candidats=[p for p,t in index if re.search(ancre,t)]
            if not candidats:
                break
            p=min(candidats,key=lambda p:(p.source.startswith("Word · paragraphes "),len(p.texte)))
            ids.append(Extrait("Passage à relire",p.texte,p.source))
        else:
            preuves=tuple(dict.fromkeys(ids))
            exp=" ".join(vrai)
            def form(q):
                return replace(q,contexte=contexte,explication=exp,
                               cle_dossier="application:notes:"+code,
                               competence="Interpréter et distinguer")
            yield form(make(enonce,[],[exp],preuves,niveau))
            a,b=(Option(x,preuves,x) for x in vrai)
            x,y,z=(Option(f,preuves,m) for f,m in faux)
            yield form(make(enonce,[a,b,x,y,z],[a.texte,b.texte],preuves,niveau,rng))
            # Les quatre combinaisons gardent deux axes de décision. La cinquième
            # est le contre-bilan écrit pour le cas, jamais collé à une affirmation
            # qui pourrait le contredire.
            opts=[]
            for gauche,droite in ((a,b),(a,y),(x,b),(x,y)):
                txt=f"{gauche.texte} {droite.texte}"
                justification=" ".join(o.motif for o in (gauche,droite) if o in (x,y,z)) or exp
                opts.append(Option(txt,preuves,justification))
            opts.append(z)
            yield form(make(enonce+" Choisis le bilan le plus juste.",opts,[opts[0].texte],preuves,niveau,rng))
