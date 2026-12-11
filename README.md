# VeriClaim Hackathon

VeriClaim est un prototype de tri et d'arbitrage de sinistres d'assurance. Le systeme recoit un dossier de sinistre automobile et produit une decision traceable, un score de risque de fraude et un projet de lettre.

Ce depot est le kit de depart des equipes. Il contient le sujet, le perimetre recommande, les contrats d'echange, un dossier de demonstration et la grille d'evaluation.

## Demarrage rapide

### Soumission interactive privacy-first

Le parcours principal est disponible dans l'interface web via `/submit` : l'utilisateur
depose chaque document individuellement par categorie, le systeme extrait les champs,
revise les valeurs extraites localement, puis confirme le dossier. Aucun LLM externe,
aucune API OCR externe et aucun `claim.json` prepare par l'utilisateur ne sont requis.

Le parcours ZIP historique reste disponible via `/upload` et `POST /api/claims` pour
compatibilite avec les fixtures et les tests existants. Voir [STATUS.md](STATUS.md) pour
la frontiere de confidentialite et les fonctions encore futures.

La file `/review` conserve les dossiers transmis a un humain avec leurs copies locales.
Une explication Gemini est facultative : elle s'active uniquement avec `GEMINI_API_KEY` dans
un `.env` local et recoit le registre structure, la decision et les signaux de revue, pas
les fichiers PDF ou images bruts. Le parcours principal reste fonctionnel sans cette cle.

### Extraction et controle du contrat (phases 2 et 3)

Depuis la racine du depot, avec Python 3.12 recommande :

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
vericlaim --claim-id CLM-SYN-001
vericlaim --claim-id CLM-SYN-001 --decision
python -m pytest
```

Pour la demo d'un dossier sans devis : `vericlaim --claim-id CLM-SYN-002 --decision`.
Le JSON affiche `issues` (source, type d'erreur, detail) et `next_steps` (actions
de revue). Un devis illisible ou partiel bloque l'acceptation automatique;
une photo illisible reste visible dans `issues` mais ne bloque pas a elle seule
une decision etayee par les autres preuves.

Pour les mesures et le deroule de la soutenance, voir [les resultats de phase 6](results/README.md).

### Devis scannes et photos de documents (PaddleOCR)

```sh
python -m pip install -e '.[ocr]'
vericlaim --source path/to/claim.json
vericlaim --source path/to/claim.json --decision
```

Avec Python 3.12, PaddleOCR tourne localement sur CPU et telecharge ses modeles
au premier usage. Les PDF avec du texte exploitable restent lus par `pypdf`;
les pages scannees passent par PDFium et PaddleOCR. Dans `attachments`, indiquer
`{"type": "document", "path": "devis.jpg"}` pour une photo du devis, et garder
`"type": "image"` pour une photo des dommages (YOLO). Les chemins sont relatifs
au fichier JSON du sinistre. Les fichiers TXT et PDF existants restent compatibles.

Le parseur recherche des champs libelles : reference, date, zone et total TTC en
EUR. Les preuves OCR indiquent la page, la ligne et le score de reconnaissance.
Un champ OCR sous 0,85 est ecarte; un devis illisible, incomplet ou contradictoire
est soumis a revue quand une decision depend de ce document. Les mises en page
arbitraires et les tableaux complexes ne sont pas pris en charge par ce parseur.

### Recherche dans les contrats

Chaque police peut fixer le contrat applicable dans `policies.json` avec
`"contract": {"version": "synthetic-v1", "file": "auto-policy-synthetic.md"}`.
Le fichier est resolu dans le dossier du contrat fourni par `--contract`. Seules
les anciennes polices sans liaison utilisent directement ce fichier de repli.
Une version introuvable ne bascule pas vers une autre version.

La recherche BM25 est limitee a ce contrat. Les regles recuperent aussi les
clauses requises par ID et suivent les renvois : l'absence d'une exclusion dans
le classement ne suffit pas a l'ecarter. Le registre conserve le texte, la
version, la reference et, si disponible, le score de recherche (distinct de
la confiance). Une clause modifiee ou supplementaire non prise en charge
declenche une revue; les regles ne reinterpretent pas ses termes automatiquement.

```sh
python evaluation/evaluate_retrieval.py --top-k 3
```

Cette mesure teste le rappel lexical sur six requetes synthetiques, dont une
exclusion et un avenant. Elle ne mesure pas la justesse juridique des decisions.

La commande produit un EvidenceStore valide avec les observations du formulaire,
du devis et de l'illustration SVG, les faits de la police et les clauses citees.
Chaque controle de clause dans `attributes.checks` fournit un statut (`met`,
`not_met` ou `unknown`) et les identifiants des preuves utilisees. Les regles
correspondent au contrat synthetique fourni. Utiliser `--extract-only` pour
executer uniquement les extracteurs. L'observation SVG est une annotation connue,
pas une prediction.

`--decision` affiche la couverture, le routage, le montant eligible le cas echeant
et les citations. Pour `CLM-SYN-001`, le resultat attendu est `covered`, avec
1 550 EUR eligibles. `citations` contient les identifiants `ev-*` du registre et
`clause_ids` les identifiants des clauses. Le score est un indicateur de tri non
calibre (seuil initial 0,60); une contradiction materielle relevant de `C-04`
peut aussi entrainer une revue. Une photo sans detection ne constitue pas une
preuve d'absence de dommage. La confiance de sortie resume la confiance minimale
des preuves citees pour une decision automatique, et vaut 0 si la couverture reste indeterminee.

Pour preparer VehiDE et entrainer un detecteur local :

```sh
python -m pip install -e '.[vision]'
python scripts/train_vision.py --device mps
vericlaim --source path/to/claim.json --weights data/raw/vehide-yolo/detector/weights/best.pt --imgsz 416
```

Utiliser `--device 0` pour CUDA ou `--device cpu` sans GPU. Ajouter
`--prepare-only` pour convertir les annotations sans entrainer (choisir un
nouveau `--output` pour le prochain lancement). Le sous-ensemble de `validation/`
est reserve au test final; le script preleve l'ensemble de mise au point dans
`image/`. Le JSON de sinistre doit referencer une vraie photo pour utiliser le modele.

Pour relancer YOLO11n sur VehiDE complet sans ecraser le premier entrainement :

```sh
python scripts/train_vision.py --full --device mps
```

`--full` utilise 11 521 images pour l'entrainement, conserve les 100 images de
validation du premier entrainement et reserve les 2 324 images de `validation/`
au test. Par defaut : 50 epochs maximum, arret anticipe apres 10 epochs sans
amelioration, taille 640, lot de 8. Utiliser `--batch 4` si la memoire est
insuffisante. Les poids sont enregistres dans
`data/raw/vehide-yolo-full/detector/weights/best.pt`. Depuis la racine du depot,
le CLI utilise ce checkpoint a 640 par defaut pour les photos reelles ;
`--weights` et `--imgsz` permettent de choisir un autre modele ou une autre taille.
Un resultat sans detection reste inconclusif : le registre ne contient aucune
preuve d'absence de dommage, et la decision repose sur les autres pieces.

```sh
vericlaim --source path/to/claim.json --decision
```

Pour evaluer ce checkpoint sans remplacer le rapport de reference :

```sh
python evaluation/evaluate_vision.py --device mps \
  --data data/raw/vehide-yolo-full/data.yaml \
  --weights data/raw/vehide-yolo-full/detector/weights/best.pt \
  --imgsz 640 --output results/vision-metrics-full.json
```

1. Lire [BRIEF.md](BRIEF.md), puis choisir un niveau d'ambition.
2. Prendre connaissance du contrat [contracts/evidence-store.schema.json](contracts/evidence-store.schema.json).
3. Executer la chaine sur [data/sample-claim](data/sample-claim/).
4. Mesurer le resultat avec [EVALUATION.md](EVALUATION.md).
5. Pour noter les equipes, suivre [EVALUATOR_GUIDE.md](EVALUATOR_GUIDE.md).
6. Completer [SUBMISSION.md](SUBMISSION.md) avant la soutenance.
7. Pour le workflow des branches et les acces directs, suivre [COLLABORATION.md](COLLABORATION.md).
8. Pour les resultats et metriques a fournir, suivre [RESULTS_EXPECTATIONS.md](RESULTS_EXPECTATIONS.md).

## Travail demande aux equipes

Construire un prototype qui transforme un dossier de sinistre automobile en decision exploitable et verifiable.

Le prototype doit au minimum :

- recevoir et valider un dossier de sinistre ;
- analyser au moins deux modalites, par exemple formulaire + image ou formulaire + document ;
- produire des conclusions structurees dans l'EvidenceStore ;
- rechercher les clauses pertinentes du contrat et citer les preuves utilisees ;
- calculer un score de risque de fraude avec des signaux explicables ;
- prendre une decision ou orienter le dossier vers une revue humaine ;
- gerer au moins un fichier manquant, une information contradictoire ou une sortie invalide ;
- fournir une demonstration, des tests et des mesures ;
- documenter les choix techniques, les limites, la latence et le cout estime.

Les equipes peuvent choisir le niveau de base, intermediaire ou avance decrit dans [BRIEF.md](BRIEF.md). Elles doivent privilegier une chaine complete et mesuree plutot qu'une couverture superficielle de toutes les modalites.

## Dataset principal recommande

Le projet recommande **VehiDE** pour l'analyse des dommages automobiles. Il contient environ 13 945 photos haute resolution et plus de 32 000 instances annotees. La page du dataset indique une licence Apache 2.0. Les instructions de telechargement reproductibles sont dans [data/vehide/README.md](data/vehide/README.md).

Les images ne sont pas incluses dans GitHub en raison de leur taille ; chaque equipe les telecharge localement.

Le pack de cas synthetiques inclut aussi des declarations, polices, clauses de contrat et resultats attendus pour tester le flux complet : [data/synthetic-dataset/README.md](data/synthetic-dataset/README.md).



## Principes non negociables

- Les donnees de demonstration sont synthetiques : ne jamais deposer de donnees personnelles reelles.
- L'arbitre ne lit que l'EvidenceStore, jamais les pieces brutes.
- Toute affirmation de decision doit citer un `evidence_id` existant.
- Une sortie invalide doit etre rejetee explicitement et rester observable.
- Les secrets restent dans un fichier `.env` local et ne sont jamais commites.

## Structure

```text
BRIEF.md                 Sujet et objectifs
ARCHITECTURE.md          Architecture cible et flux de demo
DATASETS.md              Donnees autorisees et regles de confidentialite
EVALUATION.md            Mesures et grille de notation
SUBMISSION.md            Checklist de rendu des equipes
EVALUATOR_GUIDE.md       Procedure de notation commune
contracts/               Contrats JSON de l'interface entre agents
data/sample-claim/       Dossier synthetique de demonstration
data/synthetic-dataset/  Cas, polices et contrat synthetiques
data/vehide/             Instructions pour le dataset image principal
```

## Services optionnels

Une implementation locale est acceptable. Les services suivants sont facultatifs : un fournisseur LLM, Supabase pour la persistance et Langfuse pour la tracabilite. Les equipes doivent documenter leurs choix et les limites de leur prototype.

## Licence des donnees

Chaque equipe doit verifier la licence des jeux de donnees externes utilises et l'indiquer dans sa presentation. Le dossier `data/sample-claim` est synthetique et fourni uniquement pour la demonstration.
