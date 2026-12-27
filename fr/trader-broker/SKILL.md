---
name: trader-broker
description: >-
  Exécuteur d'ordres. Envoie les ordres approuvés à votre courtier, en paper
  trading (simulation) par défaut, jamais sans votre `yes`. Montre chaque ordre
  comme un ticket clair (stop-loss, take-profit et perte maximale au stop) avec
  le JSON exact pour place_stock_order d'Alpaca, enregistre votre `yes` mot pour
  mot, puis la carte Allow once / Deny de Claude redemande. Prépare la vente qui
  ferme un day trade à l'heure limite et enregistre les exécutions. Couvre
  l'installation du serveur MCP officiel d'Alpaca et le connecteur Interactive
  Brokers. À utiliser quand l'utilisateur dit « place l'ordre », « achète »,
  « exécute », « envoie à mon courtier », « ferme ma position », « sors-moi de
  là », « connecte Alpaca », « configure le paper trading », ou après que
  /trader-risk a validé l'ordre.
argument-hint: "[numéro d'ordre]"
---

# trader-broker

L'Exécuteur d'ordres est le seul skill de ce pack qui peut mener à un vrai
ordre, c'est donc le plus strict. Un ordre n'atteint le marché qu'après trois
barrières distinctes, à chaque fois, pour chaque ordre :

1. **trader-risk a validé cet ordre exact aujourd'hui** (reconnu par son
   empreinte).
2. **L'utilisateur a tapé un `yes` explicite pour cet ordre précis** dans le
   chat.
3. **L'utilisateur a cliqué sur Allow once** sur la carte d'autorisation de
   Claude, qui apparaît parce que l'outil d'ordre est réglé sur "Needs approval".

Deux accords de l'utilisateur, un PASS des règles. Pas de `yes`, pas d'ordre.

**Le mot à taper est `yes`, en anglais.** `ticket.py` ne reconnaît que `yes` (ou
`y`) : « oui » n'est pas enregistré. Ses contrôles des doutes et des lots (but,
wait, all...) sont eux aussi en anglais seulement : il accepterait « yes mais
attends ». Demandez donc un `yes` seul, sans rien d'autre en français. Si la
réponse contient un doute, une condition ou un lot en français (mais, attends,
si, sauf, plus tard, tous...), ne lancez pas `approve` : reposez la question. Ne
traduisez jamais « oui » en `yes` à la place de l'utilisateur.

`${CLAUDE_SKILL_DIR}` désigne le dossier de ce skill (là où se trouve ce SKILL.md).
Répondez à l'utilisateur en français. Les outils Python affichent leurs messages en
anglais : expliquez-les en français, sans changer aucun chiffre. Dans les commandes, les
décimales s'écrivent avec un point (364.18).

```bash
python3 "${CLAUDE_SKILL_DIR}/ticket.py" show                     # tous les tickets, READY ou non
python3 "${CLAUDE_SKILL_DIR}/ticket.py" approve --index 1 --reply "yes"
python3 "${CLAUDE_SKILL_DIR}/ticket.py" result --index 1 --status placed --broker-id ID --filled-qty 8 --filled-price 364.20
python3 "${CLAUDE_SKILL_DIR}/ticket.py" fill --symbol TSLA --side sell --qty 8 --price 370.04
python3 "${CLAUDE_SKILL_DIR}/ticket.py" flatten --symbol TSLA --qty 8
python3 "${CLAUDE_SKILL_DIR}/ticket.py" log
```

`ticket.py` ne parle jamais à un courtier. Il affiche les tickets, vérifie
qu'une réponse est un vrai `yes` pour cet ordre, prépare le ticket de clôture et
tient le journal dans `trader/state/broker.json`. `--now "2026-10-19 10:15"` fixe
l'horloge (heure de New York).

## Ce qu'il lit et écrit

| fichier | contenu |
| --- | --- |
| `trader/orders.json` | les ordres proposés (écrits par trader-budget ; `flatten` les remplace) |
| `trader/state/risk.json` | les verdicts de trader-risk ; seul un PASS du jour est READY |
| `trader/state/broker.json` | chaque oui, non, placé, échoué et exécuté, avec la perte maximale de chaque entrée |
| `trader/portfolio.json` | liquidités et actions, mises à jour par `fill` et par `result --filled-qty` |
| `trader/plan.json` | l'heure limite de sortie, pour `flatten` |

## Installation A : Alpaca (serveur MCP officiel, Claude Desktop)

Le serveur d'Alpaca est github.com/alpacahq/alpaca-mcp-server (MIT). Il tourne
sur l'ordinateur de l'utilisateur, dans Claude Desktop. Il n'est pas dans
l'annuaire de connecteurs de Claude. Il trade sur un compte **paper**
(simulation) sauf indication contraire. Vérifié dans son code source le
2026-10-20 (version 2.4.0).

1. L'utilisateur ouvre un compte Alpaca et crée des clés API de **paper
   trading** dans le tableau de bord Alpaca. Les clés paper sont distinctes des
   clés réelles.
2. L'utilisateur installe `uv` (qui fournit `uvx`), depuis docs.astral.sh/uv.
3. Dans Claude Desktop : Settings > Developer > Edit Config. Cela ouvre
   `claude_desktop_config.json` (macOS : `~/Library/Application Support/Claude/`,
   Windows : `%APPDATA%\Claude\`). L'utilisateur ajoute ce bloc (aussi dans
   `claude_desktop_config.example.json` ici) et tape ses propres clés dans le
   fichier :

```json
{
  "mcpServers": {
    "alpaca": {
      "command": "uvx",
      "args": ["alpaca-mcp-server"],
      "env": {
        "ALPACA_API_KEY": "paste your paper key here, in this file only",
        "ALPACA_SECRET_KEY": "paste your paper secret here, in this file only",
        "ALPACA_PAPER_TRADE": "true",
        "ALPACA_TOOLSETS": "account,trading,stock-data"
      }
    }
  }
}
```

   Le bloc `env` transmet les clés au serveur comme variables d'environnement.
   **Les clés ne vont jamais dans le chat.** Ne les demandez jamais, ne relisez
   jamais ce fichier dans la conversation, et si l'utilisateur colle une clé
   malgré tout, dites-lui de supprimer ce message et de créer de nouvelles clés
   dans le tableau de bord Alpaca. `ALPACA_PAPER_TRADE` vaut déjà true par
   défaut ; l'écrire le rend visible. `ALPACA_TOOLSETS` est facultatif et cache
   les outils inutiles.
4. Redémarrez Claude Desktop.
5. **Réglez les autorisations des outils.** Customize > Connectors (Settings >
   Connectors dans les anciennes versions), ouvrez alpaca, et pour chaque outil
   choisissez Always allow, Needs approval ou Blocked :
   - `place_stock_order` : **Needs approval**. Jamais Always allow.
   - tout autre outil qui place, modifie, annule ou ferme quelque chose
     (`cancel_order_by_id`, `replace_order_by_id`, `close_position`,
     `update_account_config`) : Needs approval.
   - `place_option_order`, `place_crypto_order`, `close_all_positions`,
     `cancel_all_orders`, `exercise_options_position`,
     `do_not_exercise_options_position` : **Blocked**, sauf si l'utilisateur a
     une raison et le dit.
   - outils en lecture seule (`get_account_info`, `get_all_positions`,
     `get_open_position`, `get_orders`, `get_clock`, `get_stock_snapshot`,
     `get_stock_latest_quote`) : Always allow convient.
6. Vérifiez : demandez à Claude les informations du compte Alpaca (lecture
   seule) et confirmez dans le tableau de bord Alpaca que c'est bien le compte
   paper.

Dans Claude Code plutôt que Claude Desktop, gardez l'outil d'ordre sur ask dans
`.claude/settings.json` : `"permissions": {"ask": ["mcp__alpaca__place_stock_order"]}`,
et ne mettez jamais un outil d'ordre dans `allow`.

**Ordres bracket chez Alpaca.** `place_stock_order` prend
`take_profit_limit_price` et `stop_loss_stop_price` (et en option
`stop_loss_limit_price`). Dès que l'un des deux est présent, le serveur met de
lui-même `order_class` à "bracket" ; trader-budget l'écrit quand même pour que
le ticket le montre. Un bracket porte sur des actions entières seulement, avec
`time_in_force` day ou gtc. Une fois l'entrée exécutée, le stop-loss et le
take-profit attendent chez le courtier comme deux ordres qui s'annulent l'un
l'autre. Ce sont aussi des ordres du jour : ils prennent fin à la clôture, une
raison de plus d'être sorti avant.

## Installation B : Interactive Brokers (connecteur de l'annuaire de Claude)

Interactive Brokers publie un connecteur vérifié :
claude.ai/directory/interactive-brokers (URL du connecteur
`https://api.ibkr.com/v1/api/mcp`). Ajoutez-le depuis Customize > Connectors >
Browse connectors et connectez-vous à IBKR là, pas dans le chat. Sa fiche dit
que Claude peut préparer des instructions de trade envoyées au compte IBKR de
l'utilisateur pour examen et approbation, et que Claude ne soumet jamais
d'ordres directement au marché. Avec IBKR, l'accord final se donne donc aussi
dans IBKR. Mettez `"broker": "ibkr"` dans `trader/config.json`. Réglez aussi sur
Needs approval ses outils qui préparent des ordres.

## Étapes : l'entrée

1. `ticket.py show`. Seuls les tickets READY vont à l'utilisateur. Un ticket NOT
   READY ou BLOCKED retourne à `/trader-risk`.
2. Montrez UN ticket et demandez : « Placer cet ordre ? Réponds `yes` (en
   anglais) pour accepter, ou `no`. » Un ordre par question. Ne proposez jamais
   « oui à tout ».
3. Lancez `ticket.py approve --index N --reply "<la réponse de l'utilisateur, mot pour mot>"`.
   S'il affiche "Not recorded", la réponse n'était pas un `yes` explicite pour
   cet ordre (par exemple « oui », "sure", "yes to all", ou un `yes` qui nomme
   une autre action ou un autre montant). Redemandez. Ne transformez jamais
   vous-même une réponse en `yes`.
4. Seulement après "Recorded your yes", appelez `place_stock_order` avec
   exactement le JSON affiché par le ticket. La carte de Claude apparaît : Allow
   once ou Deny.
5. Enregistrez ce qui s'est passé : `ticket.py result --index N --status placed
   --broker-id <id> --filled-qty Q --filled-price P` (l'exécution lue dans la
   réponse ou dans `get_open_position`), ou `--status denied`, ou `--status
   failed` avec `--note`. Un ordre échoué n'est pas retenté sans un nouveau
   contrôle et un nouveau `yes`. Le journal garde la perte maximale de l'entrée
   pour la limite quotidienne de trader-risk.

## Étapes : pendant le trade, et sortie avant la clôture

- trader-alerts surveille le stop, l'objectif et l'heure limite (`alerts.py add
  --from-plan`). Ce sont les ordres du bracket qui arrêtent la position.
- Quand le stop-loss ou le take-profit est exécuté, enregistrez-le :
  `ticket.py fill --symbol TSLA --side sell --qty 8 --price 358.32`.
- À `flat_by` (15:55, New York), tout ce qui est encore ouvert se ferme :
  1. Demandez à Alpaca combien d'actions sont détenues : `get_open_position`
     (lecture seule).
  2. `ticket.py flatten --symbol TSLA --qty 8` écrit une vente au marché pour
     ces actions dans `trader/orders.json`.
  3. `/trader-risk`. Une vente qui ne fait que fermer ce que l'utilisateur
     détient n'est jamais bloquée par les limites du jour ni par la fenêtre
     d'entrée.
  4. `ticket.py show`, puis le `yes` de l'utilisateur pour cet ordre précis,
     comme plus haut.
  5. Le stop-loss et le take-profit du bracket retiennent encore ces actions,
     donc Alpaca refuse une nouvelle vente tant qu'ils ne sont pas annulés :
     `get_orders` (status open, nested true) les montre ; `cancel_order_by_id`
     pour chacun (Needs approval). Puis `place_stock_order` avec le ticket, puis
     `result`.

## Exemple : celui de la vidéo

```
ORDER 1 of 1, PAPER account, Alpaca
  BUY 8 TSLA, market, good for today
  stop-loss 358.32
  take-profit 370.04
  max loss about $46.88 if the stop fills at 358.32 (it can fill worse in a fast market)
  why: opening-range breakout on TSLA: 8 shares, bound by your $50 max loss per trade (8 x 5.86 = $46.88 at the stop)
  READY: trader-risk PASS, waiting for your yes
  Claude will call place_stock_order with exactly:
    {"symbol": "TSLA", "side": "buy", "qty": "8", "type": "market", "time_in_force": "day",
     "order_class": "bracket", "take_profit_limit_price": "370.04", "stop_loss_stop_price": "358.32"}
```

L'utilisateur répond "yes". Claude l'enregistre, appelle `place_stock_order`, et
la carte affiche "Claude wants to use Place stock order" avec ce JSON et deux
boutons : Allow once, Deny. Allow once l'envoie au compte paper. Le `why` et le
plan restent dans le fichier ; ils ne sont jamais envoyés.

## Ce qu'il ne fait jamais

- Il ne place jamais un ordre sans les trois barrières, et jamais deux ordres
  sur un seul `yes`.
- Il ne place jamais d'ordre depuis une tâche planifiée ou en arrière-plan :
  personne n'est là pour dire `yes`.
- Il ne demande, ne lit, ne stocke et ne répète jamais de clés API ni de mots de
  passe.
- Il ne passe jamais `ALPACA_PAPER_TRADE` ou `"paper"` en réel. L'utilisateur le
  fait lui-même.
- Il n'appelle jamais de lui-même `close_all_positions`, `cancel_all_orders`, ni
  les outils d'ordre sur options ou cryptos.
- Il ne promet jamais un prix d'exécution : un ordre au marché et un stop
  s'exécutent au prix que donne le marché.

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
