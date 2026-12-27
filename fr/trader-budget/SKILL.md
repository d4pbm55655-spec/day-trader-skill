---
name: trader-budget
description: >-
  Gestionnaire de budget. Dimensionne chaque position selon votre budget et
  votre perte maximale par trade. Lit le plan de trader-exit (entrée, stop,
  objectif), calcule le nombre d'actions entières qui tient dans quatre limites
  (perte maximale par trade, plafond par position, ordre maximal, liquidités
  après la réserve), dit quelle limite a décidé, et écrit UN ordre bracket dans
  trader/orders.json au format exact de place_stock_order d'Alpaca. Un stop
  trop éloigné est un refus clair. Rien n'est placé. À utiliser quand
  l'utilisateur dit « combien d'actions », « calcule la taille de ce trade »,
  « combien dois-je acheter », « j'ai 5 000 $ », « je veux risquer 50 $ par
  trade », « définis mes règles », « garde 10 % en liquide », ou après que
  /trader-exit a écrit un plan.
argument-hint: "[budget en dollars]"
---

# trader-budget

Le Gestionnaire de budget transforme un plan (« acheter TSLA à 364.18, stop
358.32 ») en ordre exact (« acheter 8 actions »), dans des règles que
l'utilisateur fixe une seule fois. C'est le stop qui décide de la taille : plus
il est loin, moins il y a d'actions. Il n'écrit qu'une proposition. trader-risk
la contrôle et trader-broker demande oui ou non à l'utilisateur. Le day trading
fait perdre de l'argent à la plupart des gens. Dimensionner selon une perte
maximale garde chaque perte petite ; cela ne rend pas un trade gagnant.

`${CLAUDE_SKILL_DIR}` désigne le dossier de ce skill (là où se trouve ce SKILL.md).
Répondez à l'utilisateur en français. Les outils Python affichent leurs messages en
anglais : expliquez-les en français, sans changer aucun chiffre. Dans les commandes, les
décimales s'écrivent avec un point (364.18).

```bash
python3 "${CLAUDE_SKILL_DIR}/size.py"                        # trader/plan.json + trader/config.json
python3 "${CLAUDE_SKILL_DIR}/size.py" --write                # écrit trader/orders.json
python3 "${CLAUDE_SKILL_DIR}/size.py" --limit --write        # un ordre limite au prix d'entrée du plan
python3 "${CLAUDE_SKILL_DIR}/size.py" --limit 364.00 --json  # un ordre limite à 364.00
python3 "${CLAUDE_SKILL_DIR}/size.py" --weights AAPL=40,KO=60 --config split.json   # mode pondérations, plus bas
```

`--now "2026-10-19 10:15"` fixe l'horloge (heure de New York). Un plan d'un autre
jour est refusé : refaites-en un avec trader-exit.

## Ce qu'il lit et écrit

| fichier | contenu |
| --- | --- |
| `trader/config.json` | les règles (partez de `config.example.json` dans ce dossier) |
| `trader/plan.json` | le trade : entrée, stop, objectif, configuration, heure limite (écrit par trader-exit) |
| `trader/prices.json` | facultatif : un prix récent au-dessus de l'entrée du plan veut dire un risque plus grand (écrit par trader-alerts) |
| `trader/portfolio.json` | facultatif : ses liquidités plafonnent la taille (tenu par trader-broker) |
| `trader/orders.json` | l'unique ordre bracket proposé, écrit avec `--write` |

## Étape 1 : fixer les règles une fois

Si `trader/config.json` n'existe pas, copiez `config.example.json` vers
`trader/config.json` et demandez chaque valeur à l'utilisateur avec des mots
simples :

- **budget** : la somme prévue pour cela. Seulement de l'argent qu'il peut se
  permettre de perdre.
- **cash_buffer_pct** : la part qui reste toujours en liquide (10 par défaut).
- **max_loss_per_trade_usd** : le plus qu'un trade peut perdre si le stop
  s'exécute au prix du stop (50 par défaut).
- **max_position_pct**, **max_order_usd**, **min_order_usd** : la plus grosse
  position (75% du budget), le plus gros ordre (4 000 $) et le plus petit (5 $).
- Les limites du jour appliquées par trader-risk : **max_daily_loss_usd** (150),
  **max_trades_per_day** (3), **min_reward_risk** (1.0), **require_stop** (true),
  **no_entries_before** / **no_entries_after** ("09:45" / "15:30") et **flat_by**
  ("15:55"), toutes à l'heure de New York.
- **blocked** : les tickers qu'il ne veut jamais trader.
- Gardez **paper** à true tant qu'il ne l'a pas vu fonctionner sur un compte
  paper (simulation).

## Étape 2 : dimensionner le trade

```bash
python3 "${CLAUDE_SKILL_DIR}/size.py" --write
```

Actions entières seulement : Alpaca n'accepte pas de fractions dans un ordre
bracket. La taille est la plus petite de quatre limites :

| limite | actions |
| --- | --- |
| perte maximale | `max_loss_per_trade_usd` / risque par action (entrée moins stop) |
| plafond par position | budget x `max_position_pct` / entrée |
| ordre maximal | `max_order_usd` / entrée |
| liquidités | (budget moins la réserve) / entrée, jamais plus que les liquidités de `trader/portfolio.json` |

L'entrée utilisée pour le calcul : le prix limite avec `--limit`. Pour un ordre
au marché, l'entrée du plan, ou le prix de `trader/prices.json` s'il est récent
(moins de 15 minutes) et plus haut. Un prix qui a monté depuis le plan veut dire
une perte plus grande au même stop, donc moins d'actions. Un prix plus bas ne
réduit jamais le risque.

Il refuse, et n'écrit aucun ordre, quand : la taille est de zéro action, l'ordre
est sous le minimum, le ratio gain/risque est sous `min_reward_risk`, le stop
n'est pas sous l'entrée, l'objectif n'est pas au-dessus (le mouvement a déjà eu
lieu), le plan est d'un autre jour, le ticker est bloqué, ou le plan est une
vente à découvert. Donnez la raison à l'utilisateur en une ligne.

## Étape 3 : montrer à l'utilisateur

Montrez les quatre limites, celle qui a décidé de la taille, le nombre
d'actions, le montant et la perte maximale au stop. Dites clairement qu'un stop
est un ordre, pas une promesse : dans un marché rapide, il peut s'exécuter sous
le stop. Puis passez la main à `/trader-risk`.

## Exemple : celui de la vidéo

TSLA, lundi 2026-10-19. Cassure du range d'ouverture : entrée 364.18 à 10:15,
stop 358.32 (le milieu du range d'ouverture), objectif 370.04 (1R). Risque de
5.86 par action. La config d'exemple : budget de 5 000 $, réserve de 10%, perte
maximale de 50 $.

| limite | le calcul | actions |
| --- | --- | --- |
| perte maximale | 50 $ / 5.86 | **8 (elle décide)** |
| plafond par position | 75% de 5 000 $ = 3 750 $ / 364.18 | 10 |
| ordre maximal | 4 000 $ / 364.18 | 10 |
| liquidités | 5 000 $ moins 500 $ = 4 500 $ / 364.18 | 12 |

8 actions = 2 913.44 $. Perte maximale au stop : 8 x 5.86 = 46.88 $. Il écrit :

```json
{"symbol": "TSLA", "side": "buy", "qty": "8", "type": "market", "time_in_force": "day",
 "order_class": "bracket", "take_profit_limit_price": "370.04", "stop_loss_stop_price": "358.32",
 "why": "opening-range breakout on TSLA: 8 shares, bound by your $50 max loss per trade (8 x 5.86 = $46.88 at the stop)",
 "plan": {"entry": 364.18, "stop": 358.32, "target": 370.04, "risk_per_share": 5.86, "max_loss": 46.88,
          "setup": "orb", "entry_time": "10:15 AM", "flat_by": "15:55"}}
```

`why` et `plan` sont des notes pour trader-risk et trader-broker. Ils ne sont
jamais envoyés à Alpaca. Avec un stop à 300.00, une seule action risquerait
64.18, plus que la perte maximale de 50 $ : aucun ordre. À 10:52, le vrai cours
était de 366.48, donc le même plan donne 6 actions à 8.16 de risque chacune, et
le ratio gain/risque tombe à 0.44 : refusé, car le mouvement attendu a déjà eu
lieu en grande partie.

## Mode pondérations (conservé de la v1)

`--weights AAPL=22.04,KO=10.86` ou `--targets FILE` (`targets.example.json` ici)
répartit un budget sur une liste selon des poids : la réserve est retirée
d'abord, les poids sont ramenés à 100, toute action au-dessus de
`max_position_pct` est fixée au plafond et son excédent partagé, les parts sous
l'ordre minimal sont abandonnées, et les montants sont arrondis au dollar pour
que rien ne reste inutilisé par accident. Avec `"max_position_pct": 25` et
`"fractional": true`, le fichier d'exemple donne AAPL 1 250 $ (plafonné), AXP
1 119 $, GOOGL 823 $, KO 708 $, BAC 600 $. Avec `"fractional": false` (la config
d'exemple), il achète des actions entières et a besoin des prix (`--prices
trader/prices.json`). Ce sont de simples achats sans stop : trader-risk les
bloque tant que `require_stop` est true et compte chacun dans
`max_trades_per_day`. Utilisez une config à part (`--config`) pour une
répartition à long terme.

## Règles

- Des propositions seulement. Ce skill n'appelle jamais un outil de courtier.
- Ne dimensionnez jamais avec de l'argent que l'utilisateur n'a pas dit réserver
  à cela. Demandez le budget et la perte maximale.
- Chaque chiffre vient de la config, du plan ou des prix. Rien n'est deviné.
- Aucune projection : ne dites jamais ce qu'un trade va rapporter. Un objectif
  est un plan, pas une prévision.
- Les prix gratuits de Yahoo sont non officiels et peuvent être en retard. Le
  prix du courtier est celui de l'exécution.

## Ce qu'il ne fait jamais

Il ne place, n'approuve et ne programme jamais un ordre, ne relève jamais une
limite de lui-même, ne resserre jamais un stop pour faire entrer plus d'actions,
et ne dimensionne jamais d'options, de marge ni de positions à découvert.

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
