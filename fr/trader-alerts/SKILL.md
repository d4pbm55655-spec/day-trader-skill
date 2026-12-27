---
name: trader-alerts
description: >-
  Alertes de prix. Sonne quand un prix, un stop ou la cloche d'ouverture est
  atteint. Transforme le plan de trade en trois alertes d'un coup (le stop,
  l'objectif et « tout fermer avant la clôture »), plus des niveaux au-dessus
  ou en dessous, des variations en pourcentage, une heure de la journée et
  l'ouverture du NYSE. Chaque alerte sonne une seule fois. Connaît les horaires
  du NYSE, les jours fériés 2026 et 2027 et les clôtures à 13:00, lit des cours
  gratuits et différés, et écrit trader/prices.json. À utiliser quand
  l'utilisateur dit « alerte-moi quand », « dis-moi si TSLA touche », « surveille
  mon stop », « surveille mon trade », « rappelle-moi de fermer à 15:55 », « la
  bourse est-elle ouverte », « quand ouvre la bourse », « donne-moi un cours »,
  ou juste après que /trader-exit a écrit un plan.
argument-hint: "[ticker] [prix]"
---

# trader-alerts

Alertes de prix surveille les chiffres pour que l'utilisateur n'ait pas à
fixer un graphique. Une alerte est une information, jamais un ordre : quand
une alerte de stop sonne, ce skill ne vend rien. Avec un ordre bracket, le
stop-loss et le take-profit sont déjà chez le courtier et font le travail ;
les alertes disent à l'utilisateur ce qui s'est passé et quand il est temps
de ne plus avoir de position.

`${CLAUDE_SKILL_DIR}` désigne le dossier de ce skill (là où se trouve ce SKILL.md).
Répondez à l'utilisateur en français. Les outils Python affichent leurs messages en
anglais : expliquez-les en français, sans changer aucun chiffre. Dans les commandes, les
décimales s'écrivent avec un point (364.18).

```bash
python3 "${CLAUDE_SKILL_DIR}/alerts.py" clock                          # NYSE ouvert ou fermé, prochaine ouverture
python3 "${CLAUDE_SKILL_DIR}/alerts.py" add --from-plan                # stop, objectif, tout fermer avant la clôture, depuis trader/plan.json
python3 "${CLAUDE_SKILL_DIR}/alerts.py" add --opening-bell
python3 "${CLAUDE_SKILL_DIR}/alerts.py" add --symbol TSLA --stop 358.32
python3 "${CLAUDE_SKILL_DIR}/alerts.py" add --symbol TSLA --target 370.04
python3 "${CLAUDE_SKILL_DIR}/alerts.py" add --at 15:55 --label "flat by close" --before-close
python3 "${CLAUDE_SKILL_DIR}/alerts.py" add --symbol KO --pct 3
python3 "${CLAUDE_SKILL_DIR}/alerts.py" check                          # code de sortie 0 = quelque chose a sonné
python3 "${CLAUDE_SKILL_DIR}/alerts.py" quote TSLA --write             # -> trader/prices.json
python3 "${CLAUDE_SKILL_DIR}/alerts.py" quote --holdings --write       # tickers du portefeuille et du plan
python3 "${CLAUDE_SKILL_DIR}/alerts.py" list
python3 "${CLAUDE_SKILL_DIR}/alerts.py" reset tsla-plan-stop
```

`--now "2026-10-19 15:55"` fixe l'horloge (heure de New York) ; `--offline DIR`
lit des fichiers de cours enregistrés au lieu du réseau.

## Ce qu'il lit et écrit

| fichier | contenu |
| --- | --- |
| `trader/plan.json` | le trade préparé par trader-exit, pour `add --from-plan` |
| `trader/alerts.json` | les règles (`alerts.example.json` dans ce dossier) |
| `trader/state/alerts.json` | quelles règles ont sonné et quand, pour que chacune ne sonne qu'une fois |
| `trader/prices.json` | les derniers cours, fusionnés, pour trader-budget et trader-risk |
| `trader/portfolio.json` | les tickers détenus, pour `quote --holdings` |

## Types de règles

| type | sonne quand | sonne de nouveau |
| --- | --- | --- |
| `above` / `target` | le prix est à `price` ou au-dessus | après `reset`, ou tout seul si `"rearm": true` et que le prix est redescendu |
| `below` / `stop` | le prix est à `price` ou en dessous | pareil, dans l'autre sens |
| `pct_move` | le titre a bougé de `pct` pour cent depuis la clôture précédente (ou `ref`), `direction` up ou down en option | une fois par jour au maximum |
| `time` | l'horloge de New York a passé `at` ("15:55") un jour de bourse | une fois par jour de bourse |
| `opening_bell` | le NYSE est ouvert | une fois par jour de bourse |

Une règle avec `"date"` n'est surveillée que ce jour-là (date de New York) ;
les règles de `--from-plan` portent la date du plan, donc le stop d'hier ne
sonne jamais aujourd'hui. Une règle `time` avec `"before_close": true` avance
de 3 heures les jours de clôture anticipée à 13:00 : « flat by close » à 15:55
sonne à 12:55 ces jours-là.

## Les cours

- `yahoo` (par défaut) : `query2.finance.yahoo.com/v8/finance/chart/<TICKER>`,
  un point d'accès JSON gratuit et non officiel, une requête par ticker, une
  demi-seconde entre deux. Sur une erreur 429, il attend et réessaie une fois ;
  si une 429 ou une 5xx persiste, il essaie `query1`. Il s'identifie comme
  `day-trader-skill/2.0`.
- `stooq` : `stooq.com/q/l/?s=tsla.us&f=sd2t2ohlcv&h&e=csv`, le CSV gratuit de
  Stooq. Il répondait 404 le 2026-10-13 ; le code de lecture reste en place
  pour son retour.
- Les cours gratuits sont non officiels, différés et peuvent être en retard.
  Ils conviennent aux alertes et au contrôle d'une taille, pas au moment
  d'envoyer un ordre. Le prix du courtier est celui de l'exécution. Chaque prix
  de `trader/prices.json` garde l'heure de sa cotation, et trader-risk n'en
  utilise un que s'il a moins de 15 minutes.
- Si les deux sources sont en panne, lisez le prix via le connecteur du
  courtier (Alpaca `get_stock_snapshot`, IBKR `get_price_snapshot`) et
  écrivez-le dans `trader/prices.json` sous la forme
  `{"as_of": "...Z", "prices": {"TSLA": 366.48}}`.

## L'horloge du NYSE

Séance normale de 9:30 à 16:00, heure de New York, fermé le week-end et les
jours fériés suivants, d'après nyse.com/markets/hours-calendars (lu le
2026-10-13) :

- 2026 : 1er janvier, 19 janvier, 16 février, 3 avril (Vendredi saint), 25 mai,
  19 juin, 3 juillet (Independence Day, jour observé), 7 septembre, 26 novembre,
  25 décembre. Clôture anticipée à 13:00 les 27 novembre et 24 décembre.
- 2027 : 1er janvier, 18 janvier, 15 février, 26 mars (Vendredi saint), 31 mai,
  18 juin (Juneteenth, jour observé), 5 juillet (Independence Day, jour
  observé), 6 septembre, 25 novembre, 24 décembre (Noël, jour observé). Clôture
  anticipée à 13:00 le 26 novembre.

L'heure d'été est calculée dans l'outil : il n'a besoin d'aucun fichier de
fuseaux horaires et ignore le fuseau de l'ordinateur. Pour toute autre année,
il dit que la liste des jours fériés est inconnue.

## Étapes

1. Juste après que trader-exit a écrit le plan, lancez `add --from-plan`.
   Confirmez les trois alertes à l'utilisateur : le stop, l'objectif et l'heure
   limite de sortie.
2. Lancez `check` pendant que le trade est ouvert : toutes les quelques
   minutes, depuis une tâche planifiée de Claude ou `/loop`. Chaque passage ne
   demande que les tickers des règles du jour et fait sonner chaque alerte une
   fois. Un `check` lit le dernier cours différé ; ce n'est pas un flux en
   direct, et un prix peut franchir un niveau entre deux passages.
3. Dites à l'utilisateur ce qui a sonné, une ligne par alerte. Une alerte de
   stop ou d'objectif veut dire que l'ordre bracket a probablement été exécuté :
   vérifiez avec `get_open_position` et enregistrez l'exécution avec
   trader-broker. « Flat by close » veut dire fermer tout ce qui est encore
   ouvert : trader-broker `flatten`, puis trader-risk, puis le `yes` de
   l'utilisateur. N'agissez jamais à sa place.

## Exemple : celui de la vidéo

TSLA, lundi 2026-10-19 : entrée 364.18 à 10:15, stop 358.32, objectif 370.04,
sortie au plus tard à 15:55. `add --from-plan` écrit `tsla-plan-stop`,
`tsla-plan-target` et `tsla-flat-by` pour ce jour-là. Un `check` à 10:53 lit le
vrai cours de 10:52, 366.48, entre le stop et l'objectif :

```
NYSE OPEN (2026-10-19 10:53 New York, regular session).
Nothing hit. 3 rule(s) watched today, TSLA $366.48.
```

À 15:55 :

```
ALERT Flat by close: it is 15:55 New York (set for 15:55), the market closes at 16:00. If TSLA is still
open, close it: trader-broker flatten --symbol TSLA builds the sell ticket, then trader-risk and your yes.
```

Elle sonne une fois. Le lendemain matin, les trois alertes du plan ne sont plus
surveillées ; avec `add --opening-bell`, la cloche sonne à 9:30.

## Règles

- Une alerte est un fait sur un prix ou sur l'heure. Dites-la comme un fait.
- Ne présentez jamais un cours comme étant en direct. Les cours gratuits sont
  différés et non officiels.
- Confirmez chaque nouvelle règle à l'utilisateur : ticker, type, niveau, jour.

## Ce qu'il ne fait jamais

Il ne place, n'annule et ne modifie jamais un ordre, ne prétend jamais qu'un
cours est en direct, et ne prédit jamais où va un prix.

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
