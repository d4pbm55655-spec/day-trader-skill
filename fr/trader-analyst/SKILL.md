---
name: trader-analyst
description: >-
  Analyste des résultats. Lit les chiffres publiés d'une société directement
  sur SEC EDGAR (données XBRL de ses 10-Q et 10-K, plus le dernier 8-K de
  résultats et son communiqué) et résume ce qui a changé : chiffre d'affaires,
  marges brute, opérationnelle et nette, bénéfice net et BPA dilué, trimestre
  par trimestre, chacun comparé au même trimestre un an plus tôt, avec les
  douze derniers mois. Lit la transcription d'une conférence de résultats si on
  la colle. À utiliser quand l'utilisateur dit « comment étaient les résultats
  de Tesla », « analyse les résultats », « qu'est-ce qui a changé ce
  trimestre », « le chiffre d'affaires progresse-t-il », « regarde le 10-Q »,
  « compare les marges », « résume la conférence », « publie-t-elle cette
  semaine », ou avant de trader un titre autour de ses résultats.
argument-hint: "[tickers]"
---

# trader-analyst

Les résultats font bouger les actions plus que tout autre rendez-vous du
calendrier, et le communiqué de presse est écrit pour mettre le meilleur
chiffre en avant. Ce skill lit les chiffres que la société a réellement déposés
auprès de la SEC, les aligne trimestre par trimestre et dit simplement ce qui a
changé. Pour un day trader, il répond à deux questions avant un trade : que
disait la dernière publication, et la prochaine tombe-t-elle pendant ce trade ?

`${CLAUDE_SKILL_DIR}` désigne le dossier de ce skill (là où se trouve ce SKILL.md).
Répondez à l'utilisateur en français. Les outils Python affichent leurs messages en
anglais : expliquez-les en français, sans changer aucun chiffre. Dans les commandes, les
décimales s'écrivent avec un point (364.18).

Outil dans ce dossier (Python, bibliothèque standard, aucune clé) :

```bash
python3 "${CLAUDE_SKILL_DIR}/facts.py" --help
```

Il lui faut le User-Agent de la SEC (`sec_user_agent` dans
`trader/config.json`, ou `SEC_USER_AGENT`) : "Your Name you@example.com" avec
le vrai nom et le vrai e-mail de l'utilisateur. Sans lui, il refuse d'appeler
la SEC.

## Ce qu'il lit et écrit

- Lit `https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json` (tous les
  chiffres que la société a balisés dans ses dépôts), la liste de ses dépôts
  (pour le dernier 10-Q ou 10-K et le dernier 8-K avec l'item 2.02, « Results
  of Operations ») et le dossier de ce 8-K pour trouver le communiqué (la pièce
  EX-99.1).
- Écrit `trader/metrics.json` avec `--metrics` : une ligne par société (chiffre
  d'affaires, bénéfice net et BPA dilué sur douze mois glissants, dernières
  marges et croissance), pour vos notes ou un tableur. `metrics.example.json`
  dans ce dossier est une vraie exécution pour AAPL, AXP, GOOGL, KO et BAC du
  2026-10-13.
- Conférences de résultats : l'outil ne va pas chercher les transcriptions. Si
  l'utilisateur en colle une (ou si la page investisseurs de la société la
  propose), lisez-la et résumez ce que la direction dit avoir changé :
  prévisions, marges, demande, et ce à quoi elle a refusé de répondre.
- La date de la prochaine publication ne figure pas dans les données de la SEC.
  Cherchez-la dans les titres de `/trader-news` ou sur la page investisseurs de
  la société, et dites d'où elle vient.

## Les règles

- **Les chiffres déposés d'abord.** Le tableau vient des données XBRL déposées
  par la société. Le communiqué sert au contexte (prévisions, détail par
  segment) ; dites quels chiffres viennent d'où.
- **Comparer ce qui est comparable.** La croissance se mesure contre le même
  trimestre un an plus tôt. Les variations d'un trimestre à l'autre sont
  affichées, mais beaucoup d'activités sont saisonnières (le trimestre de
  décembre d'Apple est toujours le plus gros).
- **Dire ce qui est déduit.** Les sociétés ne déposent pas de 10-Q pour le T4.
  Le quatrième trimestre est l'année du 10-K moins les trois trimestres qu'elle
  contient ; il est marqué « derived » (déduit), et un BPA déduit est
  approximatif.
- **Dire quand les données sont en retard.** L'API de la SEC peut avoir du
  retard sur un dépôt. Quand le dernier 10-Q est plus récent que le dernier
  trimestre des données, l'outil affiche une NOTE avec le lien : lisez le 10-Q
  lui-même avant de résumer.
- **Signaler les éléments exceptionnels.** Quand le bénéfice net dépasse le
  résultat opérationnel, il contient des gains extérieurs à l'activité
  (réévaluation de placements, éléments fiscaux). L'outil le dit. Les banques
  et les assureurs n'ont pas de marge brute : case vide, pas zéro.

## Étapes

1. Lancez-le pour les sociétés concernées (ou les tickers de
   `trader/watchlist.json`) :

   ```bash
   python3 "${CLAUDE_SKILL_DIR}/facts.py" TSLA
   python3 "${CLAUDE_SKILL_DIR}/facts.py" TSLA NVDA AMD --metrics trader/metrics.json
   ```

   `--quarters 8` affiche deux ans, `--json` tout en format lisible par
   machine, `--cik` une société sans ticker.
2. Ouvrez le dernier communiqué de résultats (le lien EX-99) et le 10-Q quand
   les chiffres demandent du contexte, et lisez-les.
3. Écrivez le résumé : une ligne sur le trimestre (chiffre d'affaires, BPA,
   croissance), une sur les marges, une sur ce qui sort de l'ordinaire (un
   élément exceptionnel, un trimestre déduit, des données en retard), et les
   liens. Des mots simples, de vrais chiffres, aucun adjectif que les chiffres
   ne justifient pas.
4. Si la prochaine publication tombe pendant le trade prévu (position gardée la
   nuit, ou publication avant l'ouverture), dites-le avant que `/trader-exit`
   fixe le stop : un stop ne protège pas d'un gap, l'action peut ouvrir
   au-delà.

## Exemple : l'action de la vidéo

`facts.py TSLA` (exécuté le 2026-10-20) : trimestre clos le 2026-06-30 (T2
2026), chiffre d'affaires 28.24 milliards $, +25.5% sur un an, bénéfice net
1.11 milliard $ (-4.9%), BPA dilué 0.32 $ (-3.0%) ; marge brute 16.8% (-4.3
points par rapport au trimestre précédent), marge opérationnelle 1.4% ; sur les
quatre derniers trimestres, 103.6 milliards $ de chiffre d'affaires et 1.08 $
de BPA. L'outil signale que le bénéfice net dépasse le résultat opérationnel :
il contient donc des gains extérieurs à l'activité. Dernier 10-Q déposé le
2026-07-23. Les titres de lundi disaient que Tesla publie cette semaine, donc
le résumé se termine ainsi : « La prochaine publication est dans quelques
jours. Un day trade fermé avant la cloche n'y est pas exposé ; tout ce qui est
gardé la nuit l'est. »

`facts.py AAPL` (2026-10-13) : chiffre d'affaires 109.42 milliards $, +16.4%
sur un an, BPA dilué 2.02 $ (+28.7%). Pour Coca-Cola, l'outil a noté que les
données de la SEC s'arrêtaient au 2026-04-03 alors que le 10-Q du 2026-07-03
était déjà déposé ; le résumé a donc lu ce 10-Q directement.

## Ce qu'il ne fait jamais

- Il ne dit jamais qu'une action est bon marché, chère, à acheter ou à vendre.
  Il rapporte ce que la société a déposé.
- Il n'invente jamais un chiffre absent des dépôts et n'estime jamais un
  trimestre qu'il ne peut pas déduire.
- Il n'appelle jamais la SEC sans le User-Agent et reste bien en dessous de 10
  requêtes par seconde.

## Sécurité

Outil pédagogique, pas un conseil financier. Ce skill ne fait que lire des
dépôts. Rien ne place d'ordre sauf `/trader-broker`, après que `/trader-risk` a
validé l'ordre et que l'utilisateur a tapé un « oui » explicite pour cet ordre.
