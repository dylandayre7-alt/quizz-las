"""Formes de QCM dont les distracteurs sont réfutables par les preuves."""
from hashlib import sha256

from atelier import Option
from moteur import canon, compact


def plans(bonnes, fausses, preuves, explication):
    """Cinq plans de même forme. Chaque plan faux contient une erreur sourcée."""
    if len(bonnes) != 2 or len(fausses) < 2:
        return []
    a, b = bonnes
    x, y = fausses[:2]
    paires = ((a, b), (a, x), (y, b), (x, y), (x, b))
    return [
        Option(" / ".join(o.texte.rstrip(".") for o in paire)+".", preuves,
               " ".join(o.motif for o in paire if o in fausses) or explication)
        for paire in paires
    ]


def empreinte_cours(passages):
    h = sha256()
    for p in passages:
        for champ in (p.source, p.texte):
            bloc = champ.encode("utf-8")
            h.update(len(bloc).to_bytes(8, "big"))
            h.update(bloc)
    return h.hexdigest()


def cle_question(q):
    """Même notion quand seuls l’ordre, la formulation ou le format changent."""
    if q.cle_dossier:
        return q.cle_dossier
    return tuple(sorted({(p.source, canon(compact(p.preuve))) for p in q.preuves}))
