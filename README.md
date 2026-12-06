# Quiz LAS · Atelier de révision

Importe un PDF ou un Word, ou colle tes notes. Choisis le niveau, le format et, pour les QCM, le nombre de réponses autorisées. Les choix uniques utilisent des boutons radio sans sélection par défaut. Les choix multiples utilisent des cases indépendantes. Le mode examen masque les indices.

## Difficulté

| Niveau | Exercice | Ce qui doit figurer dans le cours |
|---|---|---|
| 1 · Repérer | Retrouver un terme ou un élément | Une définition explicite ou une phrase complète |
| 2 · Comprendre | Relier la description ou la fonction à la bonne notion parmi des notions proches | Des extraits comparables |
| 3 · Distinguer | Comparer deux notions ou sélectionner leurs deux descriptions | Des définitions proches et, en QCM, des extraits distracteurs attestés |
| 4 · Relier | Vérifier trois associations liées, QCM ou réponse structurée | Au moins trois extraits liés et assez de choix attestés |
| 5 · Appliquer | Traiter un cas fourni avec sa solution | Un cas et son corrigé dans le même extrait, ou deux paragraphes Word consécutifs |

Pour le niveau 5, le format le plus fiable est `Cas : énoncé → réponse` ou `Cas : énoncé` suivi de `Réponse : …`. Le QCM de niveau 5 n'est produit que si ce passage fournit assez d'autres vignettes corrigées pour les choix ; sinon, choisir Questions ouvertes. Le choix multiple est possible aux niveaux 3 et 4 avec suffisamment d'extraits. Le générateur indique s'il ne peut pas produire le nombre demandé : pas de remplissage avec des connaissances externes.

## Ce qui vient des annales et ce qui n'en vient pas

- [EDN, médecine, octobre 2024, épreuve P1 (CNG)](https://www.cng.sante.fr/sites/default/files/media/2024-10/edn_p1_oct_2024.pdf), notamment questions isolées et dossiers : inspiration pour les choix uniques, les choix multiples et les vignettes.
- [Formats EDN (UNESS)](https://assistance.uness.fr/mod/page/view.php?id=90) : distinction des formats et entre questions isolées et dossiers progressifs. Le site ne simule pas le barème national ni les dossiers progressifs complets.
- [Concours Agro-Véto BCPST 2025, analyse de documents, rapport officiel](https://www.concours-agro-veto.net/IMG/pdf/rapport_epreuve_sur_document_2025_vdef-2.pdf) et [exemples d'oral de biologie en annexe](https://www.concours-agro-veto.net/IMG/pdf/rapportdejury_oralbio_2025_vdef.pdf#page=22) : justification sur document et mise en relation de plusieurs indices, pas des annales cliniques d'école vétérinaire.

Le curseur mesure une **progression pédagogique** inspirée de ces formats, sans équivalence officielle de niveau. Aucun énoncé, réponse ou fait provenant des annales n'est injecté dans l'application. À l'exécution, le moteur ne consulte ni le Web ni une IA : toutes les propositions sont des termes/descriptions du cours, y compris les distracteurs.

## Corrigé

Il montre la réponse donnée, la réponse attendue, les raisons liées à chaque option et les passages source. Le plan de révision est construit à partir des questions ratées et des options confondues. Une option appartenant à un autre extrait est non attendue ici, pas déclarée scientifiquement fausse hors contexte. Les formulations ouvertes non vérifiables restent hors score automatique. Une erreur de lecture du document, notamment via OCR, reste à contrôler dans l'extrait cité.

## Lancer et tester

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
python -m unittest -v
```

Installe Tesseract avec le français et l'anglais pour les scans. L'application n'utilise aucune API payante.

## Confort de révision et PDF longs

Le fond noir (#000) est appliqué par défaut. Le curseur n'affiche plus de texte explicatif fixe au-dessous. Si le cours permet de produire le nombre choisi, le site s'y arrête exactement. Au besoin, et si l'option correspondante est active, il prend en complément des questions d'autres niveaux, indiquées sur la carte de chaque question, sans changer le format demandé. Les listes de diapositives et les phrases expliquant un rôle, un facteur ou un mécanisme peuvent compléter le quiz. Les textes à trous ne sont plus ajoutés automatiquement. Il n'y a pas de remplissage artificiel si le document ne suffit pas.

Pour un PDF, l'intégralité des pages est sélectionnée par défaut. Le site traite les pages successivement, par lots, en gardant les extraits lus pendant la session. Le plafond de 15 pages n'existe plus. La taille de téléversement reste de 40 Mo par PDF. Les scans demandent plus de temps ; garde l'onglet ouvert jusqu'à la fin. Le bilan distingue titres seuls, figures sans légende textuelle exploitable, pages vides et pages dont le texte n'a pas été déchiffré. Le logiciel n'interprète pas les valeurs d'un graphique sans données textuelles.

La note distingue le score automatique et les réponses ouvertes à vérifier. Le barème des QCM multiples attribue 1 point sans écart, 0,5 avec un écart, 0,2 avec deux écarts et 0 avec davantage d'écarts ou sans réponse. Une fois les réponses ouvertes vérifiées et évaluées manuellement, la note finale sur 20 s'affiche.

### Qualité et corrigés
Les trois formats partagent la même sélection des questions, en entraînement et en examen. Les QCM ont tous des cases à cocher, sans mention du nombre de réponses attendues. Le réglage Type de QCM permet de choisir des questions à choix unique, à choix multiple ou de mélanger les deux. Le nombre exact de bonnes réponses n’est pas montré dans l’énoncé.

Le moteur sans IA distante privilégie les contrastes justifiés, les situations déductibles des notions présentées et les cas déjà corrigés dans le cours. Il écarte les notes trop elliptiques ou ambiguës au lieu de remplir le quota. Un exposé du raisonnement ou de la relation figure dans le corrigé, séparé du passage source. Les réponses ouvertes non reconnues sont laissées à vérifier, pas classées fausses sur la base de mots-clés.

### Difficulté et mode examen
Le curseur règle le travail attendu : 1 repérer, 2 appliquer, 3 calculer/interpréter, 4 comparer/repérer une erreur, 5 croiser des données et justifier une conclusion. Le mode examen ne garde que le niveau 5, masque les indices et ne remplace jamais une question manquante par un niveau inférieur.

Les dossiers quantitatifs ne sont créés que si les données **et** le résultat du modèle sont présents et cohérents dans le cours. Les dossiers de décision exigent les passages nécessaires pour justifier les options. Ces familles ne couvrent pas encore toutes les matières : le mode examen peut proposer moins de questions que demandé ou aucune. Un cas de cours avec une réponse à restituer n’est pas, à lui seul, classé au niveau maximal.

### Import PDF et Word
Les fichiers Word .docx passent par le même moteur de questions et de corrigés que le PDF. Le lecteur conserve les paragraphes, les listes et les tableaux textuels. Des exercices peuvent exploiter des tableaux numériques à deux critères ou des règles conditionnelles clairement énoncées. Les images intégrées à Word ne sont pas lues.

Le mode examen reste strict. Des cas supplémentaires sont proposés en histologie et sur la maturation de l’ARNm lorsque toutes les preuves nécessaires sont retrouvées. La couverture dépend du cours et de son format. Dans un PDF, l’OCR tente aussi les pages mixtes ou les illustrations peu textuelles ; leurs légendes ne sont pas utilisées si elles ne sont pas suffisamment lisibles.

### Questions hors des chapitres prédéfinis
Le moteur peut aussi fabriquer de nouveaux énoncés à partir de définitions complètes et de relations explicites : rôle, localisation, composition, ordre ou lien de cause à effet. Le corrigé reste lié aux extraits du document. Pour une comparaison à étapes, le moteur exige deux maillons dont les termes correspondent dans le cours. En l’absence de preuves ou de choix suffisamment pertinents, il ne complète pas avec des faits extérieurs. Le mode examen ne descend jamais sous le niveau 5.

Word : les paragraphes, listes, tableaux et encadrés textuels sont lus ; une capture d’écran dans Word ne devient pas du texte. Le diagnostic distingue un fichier sans texte d’un fichier lu mais insuffisant pour le format sélectionné.

En mode examen, le moteur peut inventer une consigne (par exemple comparer un trajet direct et un trajet indirect). Il ne l’accepte que si chaque transition, y compris le trajet marqué direct, est explicitement dans le document. Ce contrôle ne garantit pas la correction de tous les supports ni la fiabilité des faits eux-mêmes.

Les dossiers d’anatomie et de physiologie de l’appareil génital féminin nécessitent la présence des passages justificatifs correspondants. Ils servent à l’étude d’un cours, pas à une décision médicale. L’absence d’un extrait empêchant de justifier un cas doit le retirer du quiz.

### Cinq propositions et relances

- Tous les QCM affichent cinq propositions distinctes. Les propositions incorrectes ont une justification et des passages de référence. Si un QCM ne peut pas réunir ces conditions, il n’est pas affiché ; le mode mixte peut utiliser des questions ouvertes.
- À chaque relance dans une même session, le moteur privilégie les questions inédites sur les mêmes passages, puis les moins récentes. L’historique est propre à la session de révision et n’est pas enregistré dans un compte.
- Les rapprochements de deux passages ajoutent des questions sans appeler d’API. Le mode examen ne garde que les questions de niveau 5, sans promesse de quantité pour un document donné.

### Notes Word abrégées

Le générateur reconnaît les fiches courtes (« notion : description », « notion = description », flèches) et certaines formules sur deux paragraphes. Il sélectionne des notions voisines pour proposer cinq choix dont chaque corrigé renvoie aux notes. Les titres isolés et les descriptions ambiguës ne servent pas à remplir le quiz. Les images seules et les formules sans texte exploitable restent des limites ; le niveau 5 exige toujours un raisonnement démontrable.

### Questions d'application

Les questions de reclassement d'étiquettes ne sont plus proposées. Les nouveaux cas visent une décision, une distinction utile, un calcul ou un enchaînement. Ils ne sont affichés que si les passages nécessaires sont trouvés. Une même notion ne compte pas deux fois parce qu'elle existe en entraînement et en examen. Cinq propositions par QCM sont conservées. Les formules et progressions explicites peuvent aussi donner des exercices sans banque de cas spécifique.

### Génération générale pour Word

Le générateur peut maintenant comparer des relations écrites dans le cours, interpréter les écarts d'un tableau numérique et tester un enchaînement si les étapes sont explicitement numérotées. Ces questions ne demandent pas de deviner un titre et ne dépendent pas d'un chapitre préprogrammé. Les distracteurs sont construits sur les mêmes passages, et les éléments ambigus restent exclus. La quantité réellement générée est affichée ; aucun nombre n'est garanti pour un fichier arbitraire.

### Word : contrastes dans les notes abrégées

Les phrases qui attribuent des actions explicites à des éléments proches peuvent être comparées, même quand les verbes ne sont pas identiques. Les propositions incorrectes échangent des attributions que les extraits permettent de comparer, et le corrigé cite ces extraits. Les titres composés et les sujets ambigus ne sont pas reformulés automatiquement.
Les cas de tissus musculaires sont proposés seulement quand toutes les observations nécessaires sont présentes dans le document. Le niveau d’un cas dépend du raisonnement demandé ; en examen, rien n’est remonté artificiellement à 5/5.

### Révisions de cours abrégés

Les dossiers d’anatomie masculine, de tissu osseux, d’hématologie descriptive et de biologie cellulaire sont proposés uniquement si le cours importé contient les preuves nécessaires. Les corrigés comparent les profils ou expliquent l’erreur de chaque option. Deux questions peuvent utiliser un même paragraphe si elles examinent deux notions distinctes ; les variantes ouverte et QCM d’un même cas ne sont pas cumulées.

Hors de ces thèmes, le générateur peut aussi croiser des règles de seuil complémentaires écrites dans des blocs séparés, en utilisant notamment le cas d’égalité pour construire le raisonnement. La difficulté demeure indiquée pour chaque question ; on ne promet ni dix questions de niveau 5 ni une génération sur tout document. Aucun service supplémentaire, compte ou abonnement.
