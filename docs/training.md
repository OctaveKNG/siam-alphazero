# Entraîner un modèle

[Retour au projet](../README.md) · [Moteur et compilation](engine.md) · [Évaluation](evaluation.md)

Exécuter les commandes depuis la racine du dépôt. Les dossiers de travail sont dans `runs/`.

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
python -m siam.training.local_ddp --cpu --iterations 1 --games 2 --sims 3 --limit 8 --updates 2 --batch 8 --out runs/ddp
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

## Plusieurs machines sur stockage partagé

Utiliser un dossier de lots neuf et privé, un seul apprenant et un numéro distinct
par producteur sur chaque machine. Le chemin partagé des poids doit être
réservé à ce calcul. Exemple depuis la racine du dépôt, avec une sauvegarde
existante du réseau standard 64×5 et un répertoire `runs/mixed` déjà créé.

```bash
python -m siam.training.fleet runs/mixed learn --resume runs/seed.pt --latest runs/mixed/latest.pt --target 1000
python -m siam.training.fleet runs/mixed 0 --latest runs/mixed/latest.pt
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
