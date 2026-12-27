---
name: trader-risk
description: >-
  Gestionnaire de risque. Contrôle chaque trade selon vos limites et arrête tout
  ce qui les dépasse avant le courtier. Un stop est obligatoire, la perte au
  stop doit tenir dans votre maximum par trade, le ratio gain/risque dans votre
  minimum, le risque du jour dans votre limite quotidienne, avec un nombre
  maximal de trades et une fenêtre d'entrée. Vérifie aussi tickers bloqués,
  taille, plafond, réserve, marge, découvert, options, cryptos, ordres bracket
  mal formés et doublons. Une sortie n'est jamais bloquée par une limite du
  jour. Affiche PASS ou BLOCK avec la raison et enregistre le verdict pour
  trader-broker. À utiliser quand l'utilisateur dit « vérifie mon ordre »,
  « est-ce prudent », « contrôle du risque », « est-ce que ça respecte mes
  règles », « puis-je prendre ce trade », « combien ai-je risqué aujourd'hui »,
  et toujours avant /trader-broker.
argument-hint: "[chemin vers orders.json]"
---

# trader-risk

Le Gestionnaire de risque est la barrière entre une proposition et le courtier.
Chaque ordre écrit par trader-budget ou par le `flatten` de trader-broker passe
par lui. Un BLOCK est définitif pour cet ordre : il ne va pas à l'utilisateur pour
un `yes`, et il ne va pas au courtier. La plupart des gens qui font du day trading
perdent de l'argent. Ces limites gardent petites chaque perte et les pertes de
chaque journée. Elles ne rendent pas un trade gagnant.

`${CLAUDE_SKILL_DIR}` désigne le dossier de ce skill (là où se trouve ce SKILL.md).
Répondez à l'utilisateur en français. Les outils Python affichent leurs messages en
anglais : expliquez-les en français, sans changer aucun chiffre. Dans les commandes, les
décimales s'écrivent avec un point (364.18).

```bash
python3 "${CLAUDE_SKILL_DIR}/check.py"                           # fichiers de trader/ ; écrit trader/state/risk.json
python3 "${CLAUDE_SKILL_DIR}/check.py" --json
python3 "${CLAUDE_SKILL_DIR}/check.py" --no-write                # regarder sans enregistrer
python3 "${CLAUDE_SKILL_DIR}/check.py" --now "2026-10-19 10:15"  # fixer l'horloge (heure de New York)
```

## Ce qu'il lit et écrit

| fichier | contenu |
| --- | --- |
| `trader/orders.json` | les ordres proposés (trader-budget, ou le flatten de trader-broker) |
| `trader/config.json` | les limites (trader-budget fournit `config.example.json`) |
| `trader/portfolio.json` | liquidités et positions ; s'il manque, un compte neuf doté du budget |
| `trader/prices.json` | un prix récent relève l'entrée servant à mesurer le risque ; sert aussi à valoriser les positions |
| `trader/state/broker.json` | ce qui a été placé aujourd'hui : doublons, trades du jour, perte du jour, day trades |
| `trader/state/risk.json` | les verdicts qu'il écrit, avec une empreinte de chaque ordre exact |

## Entrées et sorties

Une **entrée** ouvre ou augmente une position : un achat, ou une vente qui
passerait à découvert. Une **sortie** ne fait que réduire ce que vous détenez déjà.
Sortir doit toujours rester possible : une sortie n'est donc contrôlée que sur le
format, l'actif et la vente à découvert. Toutes les autres règles (limites du jour,
fenêtre d'entrée, perte, ratio gain/risque, liste bloquée, taille, doublons)
deviennent un avertissement pour une sortie, jamais un BLOCK.

## Les contrôles

Les ordres sont contrôlés dans l'ordre du fichier, comme si chaque ordre validé
avait été exécuté : un lot correct ordre par ordre mais qui dépasse une limite
dans son ensemble est donc détecté.

| contrôle | bloque quand |
| --- | --- |
| format | pas de symbole, side autre que buy ou sell, qty et notional tous deux présents ou tous deux absents, un ordre notional qui n'est pas market + day (règle d'Alpaca), un ordre limite sans prix limite ; un bracket qui n'est pas en actions entières, pas `day` ou `gtc`, ou sans stop-loss ou take-profit |
| asset | un symbole d'option alors que `allow_options` est false ; une crypto ou tout ce qui n'est pas un ticker d'action ou d'ETF américain |
| short | une vente de plus que ce que vous détenez (`allow_short` false) |
| blocked | (entrées) le ticker est dans la liste `blocked` |
| size | (entrées) sous `min_order_usd` ou au-dessus de `max_order_usd` |
| position | (entrées) l'action dépasserait `max_position_pct` du compte |
| cash | (entrées) l'achat laisserait moins que la réserve de liquidités, ou demanderait de la marge |
| stop | (entrées) pas de stop alors que `require_stop` est true (un `stop_loss_stop_price` de bracket, ou le stop du plan de l'ordre) ; un stop du mauvais côté de l'entrée |
| loss | (entrées) qty x (entrée moins stop) au-dessus de `max_loss_per_trade_usd` |
| reward:risk | (entrées) (objectif moins entrée) / (entrée moins stop) sous `min_reward_risk` |
| daily loss | (entrées) les pertes maximales au stop des entrées du jour, plus celle-ci, au-dessus de `max_daily_loss_usd` |
| trades | (entrées) `max_trades_per_day` entrées déjà placées aujourd'hui |
| window | (entrées) avant `no_entries_before` ou après `no_entries_after`, ou marché fermé |
| pdt | (entrées, seulement avec `pdt_guard` true) déjà 3 day trades sur les 5 derniers jours ouvrés |
| duplicate | (entrées) le même symbole et le même sens deux fois dans un lot, ou déjà placé aujourd'hui |
| daily limit | (entrées) `max_orders_per_day` ordres déjà placés aujourd'hui |

Comment les chiffres sont calculés :

- **L'entrée de référence** : le prix limite pour un ordre limite. Pour un ordre au
  marché, le PLUS HAUT entre l'entrée du plan et un prix récent de
  `trader/prices.json` (moins de 15 minutes). Un plan écrit à 10:15 ne peut pas
  sous-estimer le risque à 10:55 après une hausse. Un prix plus ancien n'est pas
  utilisé, et il le dit.
- **La perte du jour** compte la perte maximale complète de chaque entrée placée
  aujourd'hui, gagnante ou perdante, telle que trader-broker l'a notée. Trois
  trades à pleine taille épuisent une journée à 150 $.
- **La fenêtre** est à l'heure de New York, calculée dans l'outil (heure d'été
  comprise), jamais selon le fuseau de l'ordinateur. Les week-ends et jours fériés
  du NYSE sont fermés. Un jour de clôture anticipée à 13:00, la fenêtre se termine
  elle aussi 3 heures plus tôt. Mettez les deux `no_entries_*` à null pour
  désactiver la fenêtre.
- **pdt_guard** (désactivé par défaut) compte comme day trade un symbole acheté et
  vendu le même jour dans le journal, plus toute entrée placée aujourd'hui (elle
  est censée être fermée avant la clôture). La FINRA a supprimé le minimum de
  25 000 $ pour les pattern day traders (Regulatory Notice 26-10, en vigueur le 4
  juin 2026 ; les courtiers ont jusqu'au 20 octobre 2027 pour l'appliquer), donc
  certains courtiers suivent encore l'ancienne règle : activez `pdt_guard` si
  c'est le cas du vôtre.

Les avertissements ne bloquent pas, mais dites-les à l'utilisateur : un compte LIVE
(réel), un nombre envoyé comme nombre au lieu de texte, un stop qui n'existe que
dans le plan et pas chez le courtier, un prix trop ancien pour servir, une clôture
anticipée aujourd'hui.

## Étapes

1. Si le prix a pu bouger depuis le plan, rafraîchissez-le d'abord (trader-alerts :
   `alerts.py quote TSLA --write`).
2. Lancez `check.py`. Le code de sortie 0 veut dire que tous les ordres sont
   validés, 1 qu'au moins un est bloqué.
3. Donnez le résultat à l'utilisateur en mots simples, ordre par ordre : la perte
   maximale au stop, le ratio gain/risque, et la part des limites du jour utilisée.
   Pour un BLOCK, donnez la raison et la solution (moins d'actions, un stop plus
   proche via trader-exit, attendre la fenêtre, ou renoncer au trade). Ne changez
   jamais une limite vous-même.
4. Si l'ordre change de quelque façon que ce soit, relancez le contrôle.
   trader-broker associe chaque ordre à son verdict par empreinte : un ordre
   modifié n'est pas prêt tant qu'il n'est pas validé de nouveau, et un verdict
   d'hier ne compte pas aujourd'hui.

## Exemple : celui de la vidéo

Le bracket TSLA de trader-budget à 10:15 le lundi 2026-10-19, sur un compte paper
neuf de 5 000 $ avec la config d'exemple :

```
PASS  #1 buy TSLA 8 shares, entry
          entry 364.18 (the plan's entry), stop 358.32, target 370.04: risk 5.86 a share
          max loss $46.88 (limit $50), reward:risk 1.00 (min 1)
          today before this: 0 of 3 trades, $0 of $150 daily loss

1 passed, 0 blocked at 2026-10-19 10:15 New York. Cash after the passed orders: $2,086.56 (paper account).
```

Une action de plus et l'ordre est bloqué :

```
BLOCK #1 buy TSLA 9 shares, entry
          entry 364.18 (the plan's entry), stop 358.32, target 370.04: risk 5.86 a share
          max loss $52.74 (limit $50), reward:risk 1.00 (min 1)
          today before this: 0 of 3 trades, $0 of $150 daily loss
        - loss: 9 shares x 5.86 risk a share = $52.74 at the stop, over your $50 max loss per trade
```

Les mêmes 8 actions contrôlées à 10:55 avec le vrai cours de 10:52 (366.48) dans
`trader/prices.json` sont bloquées deux fois : 8 x 8.16 = 65.28 $ au stop, et un
ratio gain/risque de 0.44. À 9:40, elles sont bloquées par la fenêtre (pas de
nouvelle entrée avant 9:45). La vente de 15:55 qui ferme la position est validée,
même après la limite d'entrée de 15:30 : c'est une sortie.

## Règles

- Un PASS veut seulement dire que l'ordre peut être montré à l'utilisateur. Ce
  n'est pas un `yes`.
- Chaque chiffre vient de la config, de l'ordre, du portefeuille, des prix ou du
  journal du courtier.
- Les prix gratuits de Yahoo sont non officiels et peuvent être en retard ; le prix
  du courtier est celui de l'exécution, et un stop peut s'exécuter à un prix pire
  que le sien dans un marché rapide.

## Ce qu'il ne fait jamais

Il ne place jamais d'ordre, ne modifie jamais un ordre pour le faire passer,
n'assouplit jamais une limite, ne bloque jamais une vente qui ne fait que sortir
l'utilisateur, et ne prend jamais un PASS pour le `yes` de l'utilisateur.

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
