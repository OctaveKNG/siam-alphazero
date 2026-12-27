# Siam AlphaZero

L’entraînement PyTorch de Siam(5,5) part de poids aléatoires et utilise
l’autojeu. Le moteur local `siam_rules.py` conserve sa licence MIT.
L’apprentissage utilise exclusivement le jeu standard et les poids du projet.

## Télécharger un modèle entraîné

La [dernière version](https://github.com/OctaveKNG/siam-alphazero/releases/latest)
indique quel fichier `.pt` télécharger pour jouer contre le champion. Les fichiers
sont des pièces jointes des Releases du dépôt privé. Un clone Git seul contient
le code. La [première sélection](https://github.com/OctaveKNG/siam-alphazero/releases/tag/champion-11100)
rassemble douze modèles, dont le champion 11 100, le meilleur Elo du relevé
(11 657) et les vainqueurs des quatre premiers tournois.

Pour essayer le champion de cette sélection, déposer `siam-11100.pt` à la
racine du dépôt puis lancer les commandes suivantes avec Python 3.11 ou 3.12.

```bash
python -m pip install -r requirements.txt
python play.py --model siam-11100.pt
```

Le fichier `SHA256SUMS` de la version permet de vérifier les téléchargements.
Les sauvegardes incluent le réseau, la configuration, le numéro d’itération et
l’état de l’optimiseur pour la reprise. Le tampon d’autojeu repart vide.

## Recherche tactique

Avant de lancer un entraînement ou un serveur, compiler le module dans le
répertoire du dépôt. Sous Linux, utiliser la commande suivante.

```bash
g++ -std=c++17 -O3 -shared -fPIC proof.cpp -o siam_proof.so
```

Sous Windows, avec Zig 0.13 installé dans le PATH, utiliser PowerShell.

```powershell
zig c++ -std=c++17 -O3 -fno-exceptions -fno-rtti -nostdlib++ -shared proof.cpp -o siam_proof.dll
```

Vérifier le chargement avec `python -c "import proof; print(bool(proof.NATIVE))"`.
Sans bibliothèque, la référence Python traite les quatre premiers demi-coups à
la racine. Elle est plus lente. La variable SIAM_PYTHON_ONLY=1 force ce mode.

Le solveur distingue la preuve d’une victoire ou défaite et une estimation.
À la racine, le premier demi-coup est celui du joueur. Un coup est réfuté si
l’adversaire peut ensuite forcer une victoire en trois demi-coups au plus.
Avec le module natif, une recherche d’au moins 128 simulations vérifie aussi
les gains en cinq demi-coups. À 512 simulations, le contrôle va jusqu’à six
demi-coups pour écarter les réponses qui donnent à l’adversaire un gain forcé
en cinq. L’arbre remonte une victoire dès qu’un coup
gagne avec certitude, mais il faut réfuter tous les coups pour prouver une
défaite. Une branche cyclique reçoit une estimation neutre sans preuve de nulle.
La recherche mémorise les évaluations du réseau pendant un appel. L’autojeu
conserve le sous-arbre choisi quand les deux côtés utilisent le même réseau.

## Démarrer

Utiliser Python 3.11 ou 3.12 dans un environnement dédié. Pour NVIDIA, installer
d'abord [PyTorch avec CUDA](https://pytorch.org/get-started/locally/) adapté à la machine.

```bash
python -m pip install -r requirements.txt
python -c "import torch; print(torch.__version__, torch.cuda.device_count())"
python -m unittest -v
python train.py --cpu --iterations 1 --games 2 --sims 4 --limit 12 --updates 2 --batch 8 --out runs/smoke
```

Vérifier le nombre de GPU détectés. Sans CUDA le programme utilise le CPU.
Pour un GPU, lancer `python train.py --out runs/solo`.

### Plusieurs GPU sur une machine Linux

Exemple pour deux cartes. Adapter le nombre de processus au nombre de GPU visibles.
Chaque processus affecte ses parties et son tampon à une carte. DDP synchronise
les gradients à chaque mise à jour. La génération des coups et les arbres restent
sur CPU et peuvent limiter le débit. Comparer les positions par seconde en variant
`--games` avant un entraînement long. NCCL est utilisé si disponible sur CUDA.

```bash
torchrun --standalone --nproc-per-node=2 train.py --games 32 --sims 96 --iterations 1000 --out runs/siam
```

Sous Windows, si torchrun échoue faute de libuv, le lanceur local à deux processus
utilise Gloo et un fichier temporaire. Test CPU reproduisible avec la commande suivante.

```bash
python local_ddp.py --cpu --iterations 1 --games 2 --sims 3 --limit 8 --updates 2 --batch 8 --out runs/ddp
```

### Reprise

Le rang zéro remplace atomiquement latest.pt après chaque itération. Utiliser
un répertoire distinct par expérience. Pour continuer jusqu'à 2000 itérations au total :

```bash
torchrun --standalone --nproc-per-node=2 train.py --out runs/siam --resume runs/siam/latest.pt --iterations 2000
```

Garder les mêmes valeurs de `--width` et `--blocks`. Les poids et l'optimiseur
(y compris son taux d'apprentissage) sont restaurés. Le tampon repart vide.
La configuration initiale figure dans le checkpoint, les autres options sont
à redonner au lancement. La trajectoire après reprise peut donc changer.

## Conventions

- Plateau 5×5, rochers en b3, c3, d3, cinq animaux par camp. Les éléphants
  commencent. Les 64 ouvertures sont admises, sorties volontaires illimitées.
- Une poussée doit avoir une force nette au moins égale à 1 et au nombre de
  rochers. Le dernier animal orienté dans le sens de la poussée avant le rocher
  expulsé gagne pour son camp, même si le camp adverse a joué.
- Pour borner le coût de l’autojeu, une
  partie encore en cours à `--limit 200` demi-coups reçoit la valeur 0.
  Aucune nulle automatique par répétition. Surveiller la colonne E/R/cap
  (victoires de chaque camp puis parties tronquées). Augmenter la limite si
  les troncatures dominent. Ces résultats d'autojeu ne mesurent pas la force de jeu.

## Modèle et apprentissage

Le joueur au trait est normalisé en couleur 0. Dix plans binaires codent
les cases vides, les rochers et les huit types d'animaux orientés.
Cinq blocs résiduels de largeur 64 avec GroupNorm alimentent une valeur tanh
et 33 canaux de politique par case. Les canaux 0–15 codent entrée, entrée
avec poussée, rotation et poussée selon quatre directions. Le canal 16 code
la sortie, les 16 suivants le déplacement et l'orientation finale.

La recherche PUCT (c = 1,5) évalue une feuille par partie active dans un même
lot. Une victoire immédiate est prioritaire. À la racine, le bruit de Dirichlet
(α = 0,15) pèse 25 %. Les 20 premiers demi-coups sont échantillonnés selon
les visites, puis le coup le plus visité est joué. Les coups illégaux sont masqués
à la recherche et dans l'entropie croisée. La cible de valeur est le résultat
final vu du joueur au trait, avec perte quadratique.

Par défaut, chaque rang génère 32 parties par itération, effectue 96 simulations
par coup et conserve 100 000 positions. Il effectue au plus 32 mises à jour AdamW
par itération avec 128 positions par rang et par mise à jour. Voir
`python train.py --help` pour les options. Ces valeurs sont des points de départ.

## Jouer contre le modèle

Depuis le dossier du projet, lancer le serveur local avec le checkpoint choisi.

```bash
python play.py --model runs/siam/latest.pt
```

Le navigateur ouvre http://127.0.0.1:8765/ sur ce PC. Choisir son camp
démarre une nouvelle partie. Cliquer sur une case du bord pour entrer,
ou sur un animal puis sa destination. Confirmer avec une flèche.
Sur un animal en bordure, le menu propose aussi les entrées en force légales.
Le réglage de recherche change le nombre de simulations par coup.
Annuler revient au tour humain précédent. La page conserve les coups
en mémoire jusqu’au rechargement. Les parties humaines ne sont pas plafonnées.

Pour utiliser un serveur SSH avec un répertoire de travail distant, remplacer
HOST par son nom. Chaque copie validée reçoit un nom daté dans models/.
Sans `--model` et sans résultats locaux, le serveur choisit la dernière copie au démarrage.

```bash
python sync_model.py HOST:siam-alphazero/runs/first/latest.pt
python play.py
```

Le modèle reste fixe pendant une partie. Le bouton **Copier la partie** exporte les coups et les budgets de simulation en JSON. Pour comparer deux versions, démarrer
la seconde avec un autre port, par exemple `python play.py --port 8766`.

## Jouer contre le champion

Lancer un seul évaluateur sur le PC, dans un terminal séparé. Il traite les
copies locales siam-*.pt, puis échantillonne la dernière sauvegarde du serveur
SSH toutes les 120 secondes après chaque évaluation. Remplacer HOST par le
nom du serveur. Le dossier models/arena conserve les versions et les résultats.
Les poids, les journaux et les résultats locaux sont ignorés par Git.

```bash
python arena.py --source HOST:siam-alphazero/runs/fleet/latest.pt
```

Sans `--source`, seules les copies locales sont évaluées. Pour le jeu, lancer
`python play.py`. Le sélecteur à côté de chaque animal propose jusqu’à quatre
bots et **Toi**. Changer de joueur démarre une nouvelle partie. Pour changer
de camp, choisir **Toi** du côté opposé.

| Joueur | Niveau | Modèle visé | Simulations par défaut |
| --- | --- | --- | ---: |
| Trompinou | Débutant | 1 | 32 |
| Pousse-Caillou | Amateur | 676 | 32 |
| Éléphantôme | Expert | 2 100 | 128 |
| RhinocéRoche | Champion | Champion de l’arène | 512 |

Le navigateur choisit les modèles parmi les poids évalués localement. Si une
version manque, il utilise les cotes Elo pour répartir les profils disponibles.
Avec `--model`, seul le modèle demandé est disponible. Survoler un portrait
indique le numéro du modèle et sa cote éventuelle. Le classement signale les
modèles en jeu. Les identifiants restent fixes pendant la partie, annulations
comprises. RhinocéRoche adopte le dernier champion au début de la partie suivante.

### Observer un duel

Choisir un bot dans chaque camp, puis **Lancer**. **Pause** suspend la partie
et **Un coup** permet de la suivre pas à pas. Chaque camp peut utiliser 32, 128
ou 512 simulations. Le changement s’applique au prochain calcul de ce camp.
La vitesse de lecture agit sur les animations et le délai entre deux coups.
Après 200 demi-coups sans victoire, le duel est nul. Les parties de démonstration
ne modifient pas le classement. Le JSON copié contient les deux joueurs dans
l’ordre éléphants puis rhinocéros et le budget effectivement utilisé à chaque coup.

Les tests d’interface facultatifs utilisent Playwright et Chromium. Le serveur
et les modèles sont simulés, les règles sont celles du jeu.

```bash
python -m pip install playwright
python -m playwright install chromium
python -m unittest test_players
```

### Règles des duels de classement

Le premier modèle sert de référence. Le tournoi compare les nouveaux candidats
sur 32 ouvertures de deux demi-coups renouvelées à chaque duel, avec inversion des camps, 96 simulations
par coup sans bruit et une limite de 200 demi-coups. Une nulle rapporte un
demi-point. La promotion exige au moins 55 % des points. Une victoire serrée
peut ainsi laisser le titre au champion. Les cotes relatives sont recalculées en ajustant un modèle de Bradley-Terry
régularisé sur tout l’historique, avec une moyenne de 1 500. Il inclut les
anciens duels à 32 simulations. Ce classement
est indicatif et peut différer du titre. Les résultats dépendent des ouvertures
et du budget de recherche. Seules les sauvegardes effectivement évaluées
participent. Une erreur SSH conserve les résultats et entraîne une nouvelle
tentative au cycle suivant. L'évaluateur doit rester actif pour la synchronisation.

### Sauvegarde des champions sur GitHub

Sur la machine qui exécute l’arène, `python publish_models.py` prépare et
vérifie la sélection hors ligne. Avec `--publish`, le script utilise
l’authentification Git HTTPS configurée pour le dépôt privé
`OctaveKNG/siam-alphazero`. Il vérifie l’empreinte de chaque fichier local et
de chaque fichier envoyé avant de publier le brouillon. Une nouvelle exécution
conserve les fichiers déjà vérifiés.

```bash
python publish_models.py --publish
```

Pour suivre une arène en cours, installer `psutil` puis remplacer `PID` par le
numéro de processus de `arena.py`. Le suivi vérifie le champion courant, puis
publie chaque nouvelle promotion dans une Release distincte. Il s’arrête avec
l’arène. L’entraînement et les duels continuent si GitHub est indisponible.

```bash
python -m pip install psutil
python publish_models.py --publish --watch-pid PID
```

L’option ponctuelle `--include-history` permet de préparer une première sélection
avec les anciens champions de solver-v3, le meilleur Elo et les gagnants des
tournois. Attendre que l’arène ait évalué tous les vainqueurs avant de l’utiliser.

## Augmentation des données

À chaque tirage dans le tampon, train.batch applique indépendamment à chaque
position une des huit symétries du carré choisie uniformément. L'identité est
incluse. La transformation permute cases, orientations, déplacements, actions
et probabilités de visite, en conservant le masque des coups illégaux. La valeur
du point de vue du joueur au trait est inchangée. Le tampon reste de taille fixe.
Le test test_symmetry.py vérifie la cohérence avec les règles pour les six
familles de coups. Le tournoi et les parties humaines gardent leur repère initial.

## Correction de l’autojeu

La moitié des parties de chaque lot pair commence à la position standard.
Les autres utilisent 2, 4 ou 6 demi-coups aléatoires légaux. Ces préfixes ne
contribuent pas aux cibles. Pendant les dix premiers demi-coups exploratoires,
l’action jouée mélange les visites tempérées avec 12 % de choix uniforme
parmi les candidats tactiques. La politique cible conserve les visites MCTS.
À la racine, la recherche privilégie une victoire immédiate et évite de donner
la victoire au prochain coup si une défense existe. Le test du détecteur
compare ses résultats au moteur de référence pour les deux camps.

Le nombre de mises à jour est plafonné par la quantité de positions fraîches
(environ deux tirages par nouvelle position, au minimum un lot par cycle).
En DDP, le plafond est calculé avec la moyenne des rangs.

### Calcul asynchrone sur stockage partagé privé

Utiliser un dossier de lots neuf et privé, un seul apprenant et un numéro distinct
par producteur sur chaque machine. Le chemin partagé des poids doit être
réservé à ce calcul. Exemple depuis la racine du dépôt, avec une sauvegarde
existante du réseau standard 64×5 et un répertoire runs/mixed déjà créé.

```bash
python fleet_train.py runs/mixed learn --resume runs/seed.pt --latest runs/mixed/latest.pt --target 1000
python fleet_train.py runs/mixed 0 --latest runs/mixed/latest.pt
```

Lancer les commandes simultanément dans des processus distincts. Chaque producteur
utilise un cœur CPU et 96 simulations par coup. L’apprenant reprend les poids et
l’état AdamW avec un taux de 0,0005. Le tampon commence vide. Les lots en retard
de plus de 32 versions sont ignorés. Chaque ligne JSON indique les totaux de
parties et de positions depuis la reprise. Les champs standard_* et varied_*
portent sur le cycle courant et distinguent victoires par camp, parties tronquées
et longueur totale hors préfixes. Les résultats d’autojeu servent à détecter les
déséquilibres. Pour mesurer la force de jeu, utiliser les duels à camps inversés.

## Reprise avec adversaires historiques

Placer des copies de sauvegardes compatibles dans le sous-dossier
`opponents/` du répertoire des lots. Les producteurs actualisent la liste tous
les dix lots. Lorsqu’elle est disponible, un quart des lots en moyenne utilise
un adversaire archivé avec les camps tirés au sort. Seuls les choix du réseau
courant alimentent le tampon dans ces parties. Une copie datée par itération
est ajoutée tous les 100 cycles. Utiliser `--device cuda` sur l’apprenant
pour les mises à jour GPU. Chaque producteur utilise le CPU.

Jusqu’à un sixième du mini-lot est réservé aux gains forcés en trois
demi-coups et aux positions indécises avec au plus quatre options encore
plausibles. Les positions démontrées fournissent une cible de valeur exacte.
Les autres gardent le résultat de la partie. Les champs JSON `tactical`,
`plies` et `historical_games` permettent de suivre cette répartition.


## Analyser une partie

Le bouton **Copier la partie** ne transmet rien au serveur d’entraînement.
Pour examiner la séquence copiée, utiliser PowerShell depuis le dépôt.

```powershell
Get-Clipboard -Raw | python analyse_game.py
```

On peut aussi enregistrer le JSON dans un fichier et exécuter
`python analyse_game.py partie.json`. Le résultat signale les gains forcés
manqués et les coups qui concèdent une défaite lorsque des alternatives
subsistent dans la profondeur vérifiée. Le champ `ply` commence à 1.
Le champ `side` vaut 0 pour les éléphants et 1 pour les rhinocéros.
Une preuve négative compte les demi-coups jusqu’à la défaite, coup joué
compris. Une alternative sans réfutation à cet horizon peut perdre plus tard.

## Tournois et classement

[Résultats de la première édition et victoires par camp](results/README.md)

Le tournoi compare huit versions figées du réseau avec MCTS-Solver. Chaque
paire de modèles joue 32 ouvertures communes à toute l’édition, une fois par
camp. Les deux premiers demi-coups de chaque ouverture sont imposés. Ensuite
chaque coup dispose de 96 simulations, sans bruit. Une victoire vaut un point.
À 200 demi-coups sans victoire, la partie est comptée nulle et chaque camp
reçoit un demi-point. Les ex æquo sont départagés par les points entre eux,
puis par le nombre de victoires et enfin par l’ancienneté du modèle.

Lancer `python tournament.py ROOT RANG` sur le stockage partagé, avec un
rang distinct de 0 à 27. `ROOT` désigne le répertoire de l’entraînement
distribué qui contient les modèles `opponents/step-*.pt`. Chaque processus
attend les modèles nécessaires. Après l’édition 2 200, les quatre premiers
affrontent quatre nouveaux modèles à l’itération 4 000, puis toutes les
4 000 itérations jusqu’à 32 000. Les rapports sont dans `cups/`. Les
résultats par camp sont dans `sides/`. Pour retrouver un relevé plus ancien,
`python tournament.py ROOT RANG --replay 2200` rejoue le duel et vérifie
que son score est identique avant d’enregistrer le détail.

Sur le poste de jeu, lancer les deux commandes dans des terminaux distincts.
Remplacer `HOTE` et le chemin par ceux de l’entraînement.

```powershell
python arena.py --cups --source HOTE:siam-alphazero/runs/fleet/marathon/latest.pt
python play.py
```

Le bouton **Classement** donne accès aux tournois et aux duels. Un vainqueur
de tournoi encore inédit est évalué contre le champion. Pour prendre le titre,
il faut obtenir au moins 55 % des points sur 64 parties. Une partie commencée
garde le même adversaire jusqu’au bout.

Pour comparer deux modèles depuis le plateau initial dans les conditions
de l’interface, utiliser `python standard_duel.py modele-a.pt modele-b.pt`.
La commande joue une partie par camp à 512 simulations et imprime les deux
parties en JSON, une par ligne.
