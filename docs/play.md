# Jouer et analyser une partie

[Retour au projet](../README.md) · [Configurer l’arène](evaluation.md)

Ouvrir **Règles** pour les exemples illustrés et l’exercice de poussée. Le globe à côté permet de changer de langue, même pendant une partie. Le navigateur mémorise le choix sur cet appareil.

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
python -m siam.checkpoints.sync HOST:siam-alphazero/runs/first/latest.pt
python play.py
```

Le modèle reste fixe pendant une partie. Le bouton **Copier la partie** exporte les coups et les budgets de simulation en JSON. Pour comparer deux versions, démarrer
la seconde avec un autre port, par exemple `python play.py --port 8766`.

## Choisir les joueurs

Pour jouer avec les modèles classés dans [l’arène locale](evaluation.md), lancer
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
python -m unittest tests.test_players
```

## Analyser une partie

Le bouton **Copier la partie** ne transmet rien au serveur d’entraînement.
Pour examiner la séquence copiée, utiliser PowerShell depuis le dépôt.

```powershell
Get-Clipboard -Raw | python -m siam.evaluation.analyse_game
```

On peut aussi enregistrer le JSON dans un fichier et exécuter
`python -m siam.evaluation.analyse_game partie.json`. Le résultat signale les gains forcés
manqués et les coups qui concèdent une défaite lorsque des alternatives
subsistent dans la profondeur vérifiée. Le champ `ply` commence à 1.
Le champ `side` vaut 0 pour les éléphants et 1 pour les rhinocéros.
Une preuve négative compte les demi-coups jusqu’à la défaite, coup joué
compris. Une alternative sans réfutation à cet horizon peut perdre plus tard.
