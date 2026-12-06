# Quiz LAS et vétérinaire

Transforme un PDF, un fichier Word (.docx) ou des notes collées en quiz. Le format se choisit dans la barre latérale : QCM, questions ouvertes ou mixte. Les questions directes issues des définitions et des phrases explicatives passent avant les textes à trous. Chaque corrigé affiche le passage du cours, avec les pages pour les PDF.

Le moteur fonctionne sans Gemini ni autre API. Il ne crée pas de nouveaux cas cliniques. Une réponse ouverte différente du modèle est à relire, sans être considérée fausse automatiquement. Le cahier permet de rejouer les erreurs et les réponses à relire.

## Lancer en local

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Installe Tesseract avec les langues française et anglaise uniquement si tu veux lire des PDF scannés. Sur Streamlit Community Cloud, `packages.txt` installe ces dépendances.

## Tests

```sh
python -m unittest -v
```
