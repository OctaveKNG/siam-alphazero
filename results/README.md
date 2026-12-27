# Tournoi de l’itération 2 200

Le modèle **2 100** remporte le tournoi avec **300 points sur 448**. Les modèles
2 200 et 2 000 ont le même bilan. La 2 200 a remporté leur duel direct 37 à 27.

| Rang | Itération | Victoires | Nulles | Défaites | Points |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 2 100 | 295 | 10 | 143 | 300 |
| 2 | 2 200 | 284 | 6 | 158 | 287 |
| 3 | 2 000 | 284 | 6 | 158 | 287 |
| 4 | 1 900 | 261 | 7 | 180 | 264,5 |
| 5 | 1 800 | 211 | 5 | 232 | 213,5 |
| 6 | 1 600 | 201 | 7 | 240 | 204,5 |
| 7 | 1 300 | 191 | 8 | 249 | 195 |
| 8 | 1 000 | 40 | 1 | 407 | 40,5 |

## Quel camp gagne le plus souvent ?

Les éléphants commencent toujours. Parmi les quatre premiers, ils remportent
les deux parties à camps inversés dans 104 paires sur 192. Les rhinocéros y
parviennent dans 11 paires. Chaque duel entre ces modèles donne une majorité
de victoires aux éléphants.

| Modèles | Parties | Éléphants | Rhinocéros | Nulles |
| --- | ---: | ---: | ---: | ---: |
| 1 900 et 2 000 | 64 | 46 | 16 | 2 |
| 1 900 et 2 100 | 64 | 47 | 16 | 1 |
| 1 900 et 2 200 | 64 | 46 | 16 | 2 |
| 2 000 et 2 100 | 64 | 52 | 9 | 3 |
| 2 000 et 2 200 | 64 | 49 | 15 | 0 |
| 2 100 et 2 200 | 64 | 44 | 18 | 2 |
| **Quatre premiers** | **384** | **284 (74,0 %)** | **90 (23,4 %)** | **10 (2,6 %)** |
| Tournoi complet | 1 792 | 1 183 (66,0 %) | 584 (32,6 %) | 25 (1,4 %) |

Chaque confrontation reprend les 32 mêmes ouvertures de deux demi-coups
avec inversion des camps et 96 simulations par coup. Les positions initiales
sont donc partagées entre les duels. Ces proportions décrivent les modèles et
les ouvertures testés. Elles ne suffisent pas à établir l’avantage théorique
du premier joueur. Une partie sans gagnant à 200 demi-coups vaut une nulle
dans cette évaluation.

## Départ normal à 512 simulations

Les quatre premiers ont aussi joué une partie par camp contre chacun des
trois autres depuis la position de départ, sans ouverture imposée. Sur ces
12 parties, les éléphants en ont gagné 8 et les rhinocéros 3. La dernière
issue est une nulle entre la 2 000 et la 1 900. Dès le 18ᵉ demi-coup,
les deux modèles ont répété une séquence de quatre rotations jusqu’au plafond.
Ce petit échantillon est compté séparément du tournoi.

## Données

- [Classement et 28 rencontres](tournament-02200.json) · Chaque ligne de
  `matches` contient les deux itérations puis les victoires, nulles et
  défaites de la première.
- [Résultats par camp](sides-02200.jsonl) · Les 28 rencontres rejouées sur
  les mêmes machines ont toutes reproduit leur score. Chaque paire d’entrées
  de `winners` correspond à une ouverture. Le premier modèle commence la
  première partie de la paire, puis les camps sont inversés.
- [Les 12 parties depuis le plateau initial](standard-02200.jsonl) · Les
  coups et les deux adversaires sont fournis pour chaque partie.

Dans les deux fichiers JSONL, `0` désigne une victoire des éléphants,
`1` celle des rhinocéros et `null` une partie arrêtée à la limite.
