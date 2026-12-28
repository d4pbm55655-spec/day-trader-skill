---
name: trader-news
description: >-
  Veille des nouvelles. Suit l'actualité de chaque action surveillée et signale
  ce qui la fait bouger : titres Yahoo Finance par ticker, dépôts 8-K de chaque
  société sur SEC EDGAR (résultats, changement de PDG, acquisitions,
  retraitements, faillite) et écart de chaque titre avec la clôture d'hier.
  Montre seulement ce qui est nouveau depuis le dernier passage, le plus récent
  d'abord, à l'heure de New York, étiquette chaque élément et ne répète jamais
  le même. À utiliser quand l'utilisateur dit « des nouvelles sur TSLA »,
  « pourquoi ça bouge », « les nouvelles de ma watchlist », « briefing du
  matin », « nouvelles avant l'ouverture », « surveille l'actualité »,
  « regarde les 8-K », ou après que /trader-scanner a trouvé des
  configurations.
argument-hint: "[tickers]"
---

# trader-news

Un graphique peut sembler parfait et être sur le point de faire un gap à cause
d'une date de résultats, d'une suspension ou d'un procès. Avant qu'une
configuration devienne un trade, ce skill lit les deux flux qui en parlent en
premier, pour chaque action de la watchlist, et ne vous dit que ce qui est
nouveau. Il affiche aussi de combien chaque action a bougé aujourd'hui, pour
voir le titre de presse et le mouvement côte à côte.

`${CLAUDE_SKILL_DIR}` désigne le dossier de ce skill (là où se trouve ce SKILL.md).
Répondez à l'utilisateur en français. Les outils Python affichent leurs messages en
anglais : expliquez-les en français, sans changer aucun chiffre. Dans les commandes, les
décimales s'écrivent avec un point (364.18).

Outil dans ce dossier (Python, bibliothèque standard, aucune clé) :

```bash
python3 "${CLAUDE_SKILL_DIR}/news.py"                         # watchlist + plan + portefeuille
python3 "${CLAUDE_SKILL_DIR}/news.py" --tickers TSLA NVDA --hours 12
python3 "${CLAUDE_SKILL_DIR}/news.py" --no-sec --json
```

## Ce qu'il lit et écrit

| fichier / flux | contenu |
| --- | --- |
| `--tickers`, sinon `trader/watchlist.json` | les titres trouvés par le scanner (trader-scanner) |
| `trader/plan.json` | le trade que vous préparez (trader-exit) |
| `trader/portfolio.json` | ce que vous détenez (trader-broker y enregistre les exécutions) |
| Flux RSS des titres Yahoo Finance | `https://feeds.finance.yahoo.com/rss/2.0/headline?s=TSLA&region=US&lang=en-US` |
| Graphique Yahoo Finance | le dernier prix contre la clôture d'hier (non officiel, peut être en retard) |
| Flux Atom des sociétés sur SEC EDGAR | 8-K par défaut (`--forms 8-K,10-Q` pour plus) ; demande `sec_user_agent` dans `trader/config.json` ou `SEC_USER_AGENT`, sinon les dépôts sont ignorés avec une note |
| `trader/state/news.json` | ce qui a déjà été montré (gardé 30 jours) et le CIK de chaque ticker |

## Les règles

- **Un titre de presse est une piste, pas un fait.** Avant de dire à
  l'utilisateur que quelque chose est arrivé, ouvrez l'article ou le dépôt et
  lisez-le. Citez la source et donnez le lien. Ne résumez jamais un article
  payant que vous n'avez pas pu lire : dites-le.
- **Un dépôt l'emporte sur un titre.** Si un 8-K et un titre se contredisent,
  le 8-K est ce que la société a dit à la SEC.
- **Dire ce que ça touche.** Chaque élément liste les tickers concernés et ses
  étiquettes : earnings, analyst, legal, deal, capital, people, risk, halt,
  regulatory, macro. Les dépôts marqués `!` portent un item 8-K important :
  résultats (2.02), changement de dirigeant (5.02), dépréciation (2.06), avis
  de radiation (3.01), comptes passés qui ne sont plus fiables (4.02), faillite
  (1.03) ou incident informatique (1.05).
- **MOVING** marque une action à 3 % ou plus de la clôture d'hier
  (`--move-pct`). Un mouvement sans aucune nouvelle mérite aussi d'être dit.
- **Aucune prédiction.** Rapportez ce qui a été publié et l'écart entre le prix
  et la clôture d'hier. Ne dites jamais ce que l'action va faire ensuite.

## Étapes

1. Lancez la vérification : `python3 "${CLAUDE_SKILL_DIR}/news.py"`. Le code de
   sortie 1 veut dire rien de nouveau. `--all` montre les éléments déjà vus,
   `--json` donne tout en format lisible par machine, `--dry-run` ne touche pas
   à l'état.
2. Lisez les éléments importants : d'abord chaque dépôt `!`, tout ce qui est
   étiqueté earnings, halt, legal, regulatory ou risk, et chaque ticker MOVING.
3. Écrivez un court briefing par ticker : ce qui s'est passé, la source et le
   lien, le mouvement, et une ligne sur l'effet pour la configuration (par
   exemple « les résultats sont cette semaine : un gap de nuit peut sauter
   n'importe quel stop »).
4. Si une nouvelle change la situation, dites-le avant `/trader-entry` et
   `/trader-exit` : une date de résultats pendant le trade, une suspension, une
   émission d'actions. N'agissez jamais sur un titre de presse seul.

Pendant la séance : `/loop 15m /trader-news`, ou une tâche planifiée chaque
matin avant l'ouverture.

## Exemple : celui de la vidéo

Lundi 2026-10-19, TSLA a franchi son range d'ouverture à 10:15, heure de New
York. La vérification de 10:15 (flux TSLA de Yahoo Finance, 16 titres depuis
8:00) commence par les vrais articles du matin : "Meta and Musk earnings and
September pending home sales: What to Watch" (8:00, earnings), "Tesla-SpaceX
Merger Mania Strikes Wall Street Ahead of Earnings" (8:04, earnings, deal),
"Tech Stock Rebound Nudges US Equity Futures Mostly Higher Pre-Bell" (8:02,
macro). Le briefing : « Tesla publie cette semaine, donc l'action peut faire un
gap de nuit ; le trade d'aujourd'hui entre et sort avant la clôture. Pas de
nouveau 8-K. » À 10:52, la ligne de prix affiche
`TSLA 366.48 +3.31% vs yesterday's close 354.72 at 10:52 ET  MOVING`. Quand un
ticker n'a aucune nouvelle, dites-le plutôt que de remplir le briefing.

## Ce qu'il ne fait jamais

- Il n'invente et n'embellit jamais un article, une citation ou un chiffre.
- Il ne trade jamais sur une nouvelle et ne dit jamais à l'utilisateur
  d'acheter ou de vendre à cause d'un titre de presse.
- Il ne surcharge jamais un serveur : une requête par flux et par ticker, une
  pause entre les appels, et la limite de 10 requêtes par seconde de la SEC
  reste très loin.

## Sécurité

Outil pédagogique, pas un conseil financier. Ce skill ne fait que lire et
rapporter. Rien ne place d'ordre sauf `/trader-broker`, après que
`/trader-risk` a validé l'ordre et que l'utilisateur a tapé un « oui » explicite
pour cet ordre.
