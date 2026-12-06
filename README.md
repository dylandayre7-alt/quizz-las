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

## Mode examen médecine / vétérinaire

Les indices et le nombre de bonnes réponses ne sont pas affichés. L’examen utilise des associations à plusieurs réponses, des comparaisons entre deux notions et les cas explicitement corrigés dans le document. Pour les notes, on peut écrire `Cas : énoncé → réponse` sur une ligne ou mettre `Réponse : terme` sur la ligne suivante. Le nombre demandé est un maximum : les exercices simples ne servent pas à remplir une épreuve si les extraits ne s’y prêtent pas. La démo utilise des exemples pédagogiques intégrés, pas des annales officielles.

La note automatique couvre les choix cochés et les réponses ouvertes qui correspondent au modèle, y compris quelques synonymes reconnus. Pour les formulations différentes, l’application met en évidence des notions repérées, des éléments non détectés et des contradictions possibles (négation, sens opposé, chiffre ou unité). Elle affiche toujours le passage source et laisse les réponses incertaines hors note. Sans modèle de langue, elle ne valide pas toutes les paraphrases ni la justesse médicale d’une réponse.
