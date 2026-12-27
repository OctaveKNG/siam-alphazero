# Moteur et recherche

[Retour au projet](../README.md) · [Entraînement](training.md)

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

## Recherche tactique

Avant de lancer un entraînement ou un serveur, compiler le module depuis la racine du dépôt. Sous Linux, utiliser la commande suivante.

```bash
g++ -std=c++17 -O3 -shared -fPIC siam/engine/proof.cpp -o siam/engine/siam_proof.so
```

Sous Windows, avec Zig 0.13 installé dans le PATH, utiliser PowerShell.

```powershell
zig c++ -std=c++17 -O3 -fno-exceptions -fno-rtti -nostdlib++ -shared siam/engine/proof.cpp -o siam/engine/siam_proof.dll
```

Vérifier le chargement avec `python -c "from siam.engine import proof; print(bool(proof.NATIVE))"`.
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

## Augmentation des données

À chaque tirage dans le tampon, `siam.training.train.batch` applique indépendamment à chaque
position une des huit symétries du carré choisie uniformément. L'identité est
incluse. La transformation permute cases, orientations, déplacements, actions
et probabilités de visite, en conservant le masque des coups illégaux. La valeur
du point de vue du joueur au trait est inchangée. Le tampon reste de taille fixe.
Le test `tests/test_symmetry.py` vérifie la cohérence avec les règles pour les six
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
