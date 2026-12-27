---
name: trader-exit
description: >-
  Planificateur de sortie. Fixe votre stop et votre objectif avant l'entrée,
  pour savoir quand sortir. Lit l'entrée de trader-entry (ou un prix donné),
  place le stop au milieu du range d'ouverture par défaut (ou au bas du range, à
  votre prix, à un pourcentage ou à un multiple de l'ATR), l'arrondit au cent
  inférieur et fixe l'objectif à 2R (ou 1R, ou votre prix). Refuse un stop
  au-dessus de l'entrée, un objectif en dessous ou un stop trop serré, et dit
  pourquoi. Écrit trader/plan.json. À l'achat seulement. À utiliser quand
  l'utilisateur dit « où est mon stop », « fixe mon stop et mon objectif »,
  « prépare la sortie », « quand est-ce que je sors », « stop loss », « c'est
  quoi mon R », « ratio gain/risque », ou juste après le déclenchement de
  /trader-entry, avant /trader-timemachine.
argument-hint: "[--stop or-mid|or-low|price:X|pct:X|atr:K] [--target 2R|1R|price:X]"
---

# trader-exit

Le Planificateur de sortie décide comment un trade se termine avant qu'il
commence. Le stop est l'endroit où la configuration a échoué. L'objectif est
l'endroit où vous prenez ce que vous étiez venu chercher. Les deux sont fixés
AVANT l'entrée, notés et transmis, pour que personne n'ait à décider au milieu
d'un mouvement rapide. Un stop est un plan, pas une garantie : un gap ou un
marché rapide peut l'exécuter au-delà. Le day trading fait perdre de l'argent à la
plupart des gens, et un plan soigné n'y change rien.

`${CLAUDE_SKILL_DIR}` désigne le dossier de ce skill (là où se trouve ce SKILL.md).
Répondez à l'utilisateur en français. Les outils Python affichent leurs messages en
anglais : expliquez-les en français, sans changer aucun chiffre. Dans les commandes, les
décimales s'écrivent avec un point (364.18).

```bash
python3 "${CLAUDE_SKILL_DIR}/exit.py" plan                          # trader/entry.json : stop au milieu, objectif 2R
python3 "${CLAUDE_SKILL_DIR}/exit.py" plan --stop or-mid --target 1R --write
python3 "${CLAUDE_SKILL_DIR}/exit.py" plan --stop atr:1.5           # demande les bougies de la séance (Yahoo ou --offline)
python3 "${CLAUDE_SKILL_DIR}/exit.py" plan --symbol TSLA --entry 364.18 --or-high 362.18 --or-low 354.47
python3 "${CLAUDE_SKILL_DIR}/exit.py" show                          # le trader/plan.json actuel
```

Autres options : `--flat-by 15:55`, `--json`, `--now "2026-10-19 10:15"` (heure de
New York), `--entry PRICE` avec un entry.json en attente pour préparer à l'avance,
`--setup level`, `--offline FILE` (un JSON de graphique Yahoo enregistré, pour un
stop ATR).

## Ce qu'il lit et écrit

| fichier | contenu |
| --- | --- |
| `trader/entry.json` | le déclenchement de trader-entry : symbole, prix d'entrée, heure, bougie, range d'ouverture |
| `trader/config.json` | `flat_by` (15:55) et `min_reward_risk` (1.0 : une simple note ici, trader-risk l'applique) |
| API de graphiques Yahoo | seulement pour un stop `atr:K` : les bougies de la séance jusqu'à celle de l'entrée, gratuites et non officielles |
| `trader/plan.json` | avec `--write` : entrée, stop et sa règle, objectif et son R, risque par action, ratio gain/risque, heure limite. Lu par trader-timemachine, trader-budget et trader-alerts |

## Stops et objectifs

| stop | où il se place |
| --- | --- |
| `or-mid` | le milieu du range d'ouverture (par défaut pour une cassure du range d'ouverture) |
| `or-low` | le bas du range d'ouverture : plus large, donc moins d'actions pour la même perte maximale |
| `price:X` | votre prix |
| `pct:X` | X pour cent sous l'entrée |
| `atr:K` | K fois l'ATR 14 bougies sous l'entrée, sur les bougies de la séance jusqu'à celle de l'entrée. S'il y en a moins de 14, il fait la moyenne de toutes et le dit |

Une configuration « level » n'a pas de range d'ouverture sur lequel s'appuyer :
elle a besoin d'un stop que vous nommez.

- **Arrondi.** Le stop s'arrondit au cent en s'ÉLOIGNANT de l'entrée (vers le bas,
  pour un achat). Risque = entrée moins stop. Objectif = entrée + R x risque,
  arrondi au cent le plus proche, le demi-cent vers le haut. `2R` par défaut ;
  `1R`, `1.5R` ou `price:X` marchent aussi.
- **Refusé, avec la raison.** Un stop à l'entrée ou au-dessus. Un objectif à
  l'entrée ou en dessous. Un risque sous 0.05% du prix : trop serré pour survivre
  à l'écart achat-vente, le bruit normal vous ferait sortir. Un entry.json qui ne
  s'est pas déclenché (sauf si vous donnez `--entry`). Une vente à découvert : la
  v2 ne prépare que des achats.
- **Heure limite (flat by).** 15:55 par défaut (ou `flat_by` dans la config).
  Sorti à cette heure-là, gagnant ou perdant, aucune position gardée la nuit. Un
  jour de clôture anticipée à 13:00, elle avance à 12:55. Une entrée à l'heure
  limite ou après est refusée.

## Étapes

1. Lancez-le juste après le déclenchement de `/trader-entry`. Avant cela,
   `--entry PRICE` prépare le plan au niveau que vous attendez.
2. Utilisez le stop par défaut pour une cassure du range d'ouverture, sauf si
   l'utilisateur en nomme un autre. Une configuration « level » en demande un :
   posez la question.
3. Lancez `exit.py plan --write`. Relisez à l'utilisateur l'entrée, le stop et sa
   règle, l'objectif et sa règle, le risque par action, le ratio gain/risque et
   l'heure limite.
4. S'il refuse, dites la raison et la solution (un stop plus large, un objectif
   plus loin). N'assouplissez jamais rien de vous-même.
5. Dites une fois que le stop est un plan, pas une garantie.
6. Passez la main à `/trader-timemachine` pour rejouer le plan, puis à
   `/trader-budget` pour le dimensionner selon la perte maximale par trade.
   Proposez `/trader-alerts` pour le stop, l'objectif et l'heure limite. Claude
   peut laisser `entry.py watch` tourner en arrière-plan ou avec `/loop` jusqu'à
   un déclenchement, puis revenir ici.

## Exemple : celui de la vidéo

TSLA, lundi 2026-10-19. L'entrée est à 364.18 à 10:15 (la bougie de 10:10, bougie
8) et le range d'ouverture va de 354.47 à 362.18. `exit.py plan --stop or-mid
--target 1R --write` :

```
Exit plan: TSLA long, Mon 2026-10-19, opening-range breakout on 5-minute bars
  Entry         $364.18 at 10:15 AM (bar 8)
  Stop          $358.32  opening-range midpoint: ($362.18 + $354.47) / 2 = $358.325, rounded down
  Target        $370.04  1R (one times the risk)
  Risk a share  $5.86 (1.61% of the entry)
  Reward:risk   1.0
  Flat by       15:55 ET, win or lose: no overnight hold
```

L'objectif 2R par défaut serait 364.18 + 2 x 5.86 = 375.90. trader-budget calcule
ensuite la taille : une perte maximale de 50 $ par trade donne floor(50 / 5.86) =
8 actions.

## Règles

- Le stop et l'objectif sont fixés avant l'entrée, jamais après.
- N'éloignez jamais un stop de l'entrée une fois le trade ouvert.
- Des chiffres simples seulement : entrée, stop, objectif, risque par action,
  ratio gain/risque. Il n'affiche jamais de gain ou perte ni de rendement.
- Rien ici ne promet des trades gagnants ou de l'argent. Un objectif 1R ne prédit
  pas que le prix y arrive.
- À l'achat seulement. La v2 ne prépare que des positions longues.

## Ce qu'il ne fait jamais

Il ne place jamais d'ordre, ne dimensionne jamais une position, n'élargit jamais
un stop pour faire passer un plan, et n'appelle jamais un stop une garantie.

## Sécurité

- Outil pédagogique, pas un conseil financier. Un PASS est un contrôle de règles, pas une
  recommandation.
- Paper trading (simulation) par défaut (`"paper": true`). Passer en réel est la décision de
  l'utilisateur, dans sa propre config.
- Rien dans ce pack ne place d'ordre sauf trader-broker, et seulement quand les trois conditions
  sont réunies : trader-risk a validé cet ordre exact aujourd'hui, l'utilisateur a tapé un `yes`
  explicite (en anglais, l'outil ne reconnaît pas « oui ») pour cet ordre précis dans le chat, et
  l'utilisateur a cliqué sur Allow once sur la carte de Claude parce que l'outil d'ordre est réglé
  sur "Needs approval" (Customize > Connectors > tool permissions). Ne réglez jamais un outil
  d'ordre sur "Always allow".
- Pas d'options, de marge, de vente à découvert ni de levier, sauf si la config le permet et que
  l'utilisateur le confirme.
- Les clés du courtier restent dans des variables d'environnement ou dans la config de Claude
  Desktop, jamais dans le chat.
