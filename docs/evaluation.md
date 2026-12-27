# Arène, tournois et modèles

[Retour au projet](../README.md) · [Entraînement](training.md) · [Jouer](play.md)

## Jouer contre plusieurs bots sans serveur distant

1. Crée un dossier `models/` à la racine du projet. Télécharge le [champion actuel](https://github.com/OctaveKNG/siam-alphazero/releases/latest) et quelques [anciens adversaires](https://github.com/OctaveKNG/siam-alphazero/releases/tag/champion-11100). Garde leurs noms d’origine `siam-*.pt` dans ce dossier. Le fichier `SHA256SUMS` de chaque version permet de vérifier ses téléchargements.
2. Lance l’arène pour classer les modèles. Elle joue 64 parties par duel. Le [module de recherche natif](engine.md#recherche-tactique) peut accélérer cette étape.
3. Une fois le classement terminé, lance le jeu sans `--model`.

```bash
python -m siam.evaluation.arena
python play.py
```

Le menu de chaque camp propose le champion local et jusqu’à trois adversaires moins bien classés. Tu peux conserver le dossier `models/arena/` entre les sessions pour retrouver le classement.

## Suivre les modèles

Lancer un seul évaluateur sur le PC, dans un terminal séparé. Il traite les
copies locales siam-*.pt, puis échantillonne la dernière sauvegarde du serveur
SSH toutes les 120 secondes après chaque évaluation. Remplacer HOST par le
nom du serveur. Le dossier models/arena conserve les versions et les résultats.
Les poids, les journaux et les résultats locaux sont ignorés par Git.

```bash
python -m siam.evaluation.arena --source HOST:siam-alphazero/runs/fleet/latest.pt
```

Sans `--source`, seules les copies locales sont évaluées. Pour jouer, utiliser `python play.py` dans un autre terminal.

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

## Tournois et classement

[Résultats de la première édition et victoires par camp](../results/README.md)

Le tournoi compare huit versions figées du réseau avec MCTS-Solver. Chaque
paire de modèles joue 32 ouvertures communes à toute l’édition, une fois par
camp. Les deux premiers demi-coups de chaque ouverture sont imposés. Ensuite
chaque coup dispose de 96 simulations, sans bruit. Une victoire vaut un point.
À 200 demi-coups sans victoire, la partie est comptée nulle et chaque camp
reçoit un demi-point. Les ex æquo sont départagés par les points entre eux,
puis par le nombre de victoires et enfin par l’ancienneté du modèle.

Lancer `python -m siam.evaluation.tournament ROOT RANG` sur le stockage partagé, avec un
rang distinct de 0 à 27. `ROOT` désigne le répertoire de l’entraînement
distribué qui contient les modèles `opponents/step-*.pt`. Chaque processus
attend les modèles nécessaires. Après l’édition 2 200, les quatre premiers
affrontent quatre nouveaux modèles à l’itération 4 000, puis toutes les
4 000 itérations jusqu’à 32 000. Les rapports sont dans `cups/`. Les
résultats par camp sont dans `sides/`. Pour retrouver un relevé plus ancien,
`python -m siam.evaluation.tournament ROOT RANG --replay 2200` rejoue le duel et vérifie
que son score est identique avant d’enregistrer le détail.

Sur le poste de jeu, lancer les deux commandes dans des terminaux distincts.
Remplacer `HOTE` et le chemin par ceux de l’entraînement.

```powershell
python -m siam.evaluation.arena --cups --source HOTE:siam-alphazero/runs/fleet/marathon/latest.pt
python play.py
```

Le bouton **Classement** donne accès aux tournois et aux duels. Un vainqueur
de tournoi encore inédit est évalué contre le champion. Pour prendre le titre,
il faut obtenir au moins 55 % des points sur 64 parties. Une partie commencée
garde le même adversaire jusqu’au bout.

Pour comparer deux modèles depuis le plateau initial dans les conditions
de l’interface, utiliser `python -m siam.evaluation.standard_duel modele-a.pt modele-b.pt`.
La commande joue une partie par camp à 512 simulations et imprime les deux
parties en JSON, une par ligne.

## Sauvegarde des champions sur GitHub

Sur la machine qui exécute l’arène, `python -m siam.checkpoints.publish` prépare et
vérifie la sélection hors ligne. Avec `--publish`, le script utilise
l’authentification Git HTTPS configurée pour le dépôt privé
`OctaveKNG/siam-alphazero`. Il vérifie l’empreinte de chaque fichier local et
de chaque fichier envoyé avant de publier le brouillon. Une nouvelle exécution
conserve les fichiers déjà vérifiés.

```bash
python -m siam.checkpoints.publish --publish
```

Pour suivre une arène en cours, installer `psutil` puis remplacer `PID` par le
numéro de processus de `siam.evaluation.arena`. Le suivi vérifie le champion courant, puis
publie chaque nouvelle promotion dans une Release distincte. Il s’arrête avec
l’arène. L’entraînement et les duels continuent si GitHub est indisponible.

```bash
python -m pip install psutil
python -m siam.checkpoints.publish --publish --watch-pid PID
```

L’option ponctuelle `--include-history` permet de préparer une première sélection
avec les anciens champions de solver-v3, le meilleur Elo et les gagnants des
tournois. Attendre que l’arène ait évalué tous les vainqueurs avant de l’utiliser.
