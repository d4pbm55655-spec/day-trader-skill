---
name: trader-scanner
description: >-
  Scanner de graphiques. Parcourt des milliers de graphiques à la recherche de
  configurations : cassures du range d'ouverture, drapeaux, rebonds de survente.
  Construit la liste des actions cotées aux États-Unis depuis Nasdaq Trader,
  lance un scan des clôtures quotidiennes avant l'ouverture (plus haut de 20
  jours, drapeau haussier, reprise de la moyenne 20 jours, survente, rebond) et
  un scan intraday des cassures du range d'ouverture, puis écrit
  trader/watchlist.json. Données gratuites de Yahoo. À utiliser quand
  l'utilisateur dit « scanne le marché », « trouve-moi des configurations »,
  « qu'est-ce qui casse à la hausse », « cherche des drapeaux haussiers »,
  « actions survendues », « scan avant l'ouverture », « construis ma
  watchlist », « que regarder aujourd'hui », ou en début de journée, avant
  /trader-news.
argument-hint: "[universe | daily | orb] [--at HH:MM]"
---

# trader-scanner

Le Scanner de graphiques est la première étape d'un day trade. Il lit des milliers
de graphiques gratuits et liste ceux qui correspondent à une règle. C'est tout ce
qu'il fait. Un scan est une liste de graphiques qui correspondent à une règle, pas
une liste d'actions à acheter, et une configuration sur un graphique n'est pas une
prédiction. La plupart des gens qui font du day trading perdent de l'argent ; le
scanner n'y change rien. Il vous évite seulement de feuilleter 5 000 graphiques à
la main.

`${CLAUDE_SKILL_DIR}` désigne le dossier de ce skill (là où se trouve ce SKILL.md).
Répondez à l'utilisateur en français. Les outils Python affichent leurs messages en
anglais : expliquez-les en français, sans changer aucun chiffre. Dans les commandes, les
décimales s'écrivent avec un point (364.18).

```bash
python3 "${CLAUDE_SKILL_DIR}/scan.py" universe                       # -> trader/universe.txt
python3 "${CLAUDE_SKILL_DIR}/scan.py" daily                          # avant l'ouverture -> trader/watchlist.json
python3 "${CLAUDE_SKILL_DIR}/scan.py" daily --symbols TSLA,NVDA,AMD  # ou --watchlist FILE, --limit 200
python3 "${CLAUDE_SKILL_DIR}/scan.py" orb                            # après 9:50 heure de New York -> trader/watchlist.json
python3 "${CLAUDE_SKILL_DIR}/scan.py" orb --at 10:15                 # arrêter l'horloge à 10:15 heure de New York
python3 "${CLAUDE_SKILL_DIR}/scan.py" orb --watchlist trader/watchlist.json --json
```

Options : `--min-price 5` et `--min-volume` (1 000 000 pour daily, 0 pour orb),
`--or-minutes 15`, `--max-confirm 200` (étape 2 de orb),
`--now "2026-10-19 10:15"` (heure de New York) pour fixer l'horloge, `--offline
PATH` pour lire des fichiers Yahoo enregistrés, `--no-write`, `--show N`, `--json`.
Code de sortie 0 quand le scan a trouvé quelque chose, 1 quand il n'a rien trouvé
ou n'a pas pu tourner (la raison tient en une ligne claire).

## Ce qu'il lit et écrit

| fichier | contenu |
| --- | --- |
| `trader/universe.txt` | écrit par `universe` : un `SYMBOL\|Name` par ligne, lu par `daily` et `orb` |
| `trader/watchlist.json` | écrit par `daily` et `orb` : `mode`, `as_of`, `universe`, `scanned`, `failed`, `hits[]`. trader-news et trader-entry lisent `hits[].symbol` |
| `trader/config.json` | lu par `orb` : `no_entries_after` (15:30 par défaut) |

## L'univers

`universe` télécharge `nasdaqlisted.txt` et `otherlisted.txt` depuis
nasdaqtrader.com/dynamic/SymDir et garde une ligne quand, dans cet ordre :

1. Ce n'est ni une valeur de test, ni un ETF, ni un NextShares.
2. C'est un ticker simple : 1 à 5 lettres, ou 1 à 4 lettres plus une lettre de
   classe après un point (BRK.B). Une action de préférence en `$` (ABR$D) est
   exclue, comme un suffixe `.U`, `.W` ou `.R` (unités, warrants, droits).
3. Exclus, quoi que dise le reste du nom : warrants ; unités et droits de SPAC
   ("Units, each consisting of", "Rights to receive") ; notes, ETN, débentures ; un
   coupon en % ; les "Depositary Shares" qui ne sont ni American ni Global (elles
   portent une action de préférence).
4. Gardé : le nom parle de common stock, common shares ou units, ordinary shares,
   shares of beneficial interest, ADS / ADR / American ou Global depositary shares,
   ou de parts de partnership ou de trust.
5. Exclu : le nom contient encore unit, right, bond, preferred ou preference.
6. Gardé : tout le reste (des noms simples comme "AMETEK, Inc.").

Sur les fichiers du 19 octobre 2026, cela garde 5 943 titres. La vidéo disait
5 259 : ce compte venait d'un filtre improvisé (les noms qui disent common ou
ordinary, sans ADR). Ces 5 259 sont tous dans cette liste ; les 684 en plus sont
surtout des ADR, des fonds fermés et des parts de partnership. Les fichiers du 20
octobre donnaient 5 942.

## Le scan quotidien (avant l'ouverture)

Le point d'accès spark de Yahoo renvoie les clôtures de 20 symboles par requête :
5 942 symboles prennent donc 298 requêtes. Le 20 octobre 2026, cela a pris 145
secondes avec la pause de politesse (0.3 s). La liquidité vient des métadonnées
spark : dernier prix d'au moins `--min-price` et volume de la dernière séance d'au
moins `--min-volume`. Lancez-le avant l'ouverture ou après la clôture : pendant la
séance, le volume est celui de la journée en cours, et la bougie du jour est
laissée de côté jusqu'à 16:00.

Les configurations sont calculées sur les clôtures quotidiennes seulement (spark ne
donne ni plus hauts ni plus bas) ; elles sont donc de proches cousines du
`refs/scan.py` de la vidéo, qui utilisait les plus hauts et les plus bas :

| configuration | la règle sur les clôtures |
| --- | --- |
| `breakout_20d` | la dernière clôture est au-dessus de toutes celles des 20 séances précédentes |
| `bull_flag` | hausse de plus de 10 % sur les 10 séances avant les 5 dernières, puis les 5 dernières clôtures dans une fourchette de 5 % |
| `reclaim_ma20` | la clôture précédente était sous sa moyenne 20 jours, la dernière est au-dessus |
| `oversold` | RSI 14 (Wilder) sous 30 |
| `oversold_bounce` | le RSI 14 était sous 30 hier et la clôture du jour est en hausse |

Une cassure d'un plus haut en clôture se produit plus souvent que celle d'un plus
haut intraday (KO, le 16 octobre, a cassé son plus haut de 20 jours en clôture, pas
son plus haut intraday). Les titres trouvés sont classés du plus échangé au moins
échangé (prix fois volume).

## Le scan des cassures du range d'ouverture (pendant la séance)

Le range d'ouverture correspond aux premières `--or-minutes` (15) de la séance : les
bougies de cinq minutes de 9:30, 9:35 et 9:40. Un titre est retenu à la première
bougie de 5 minutes terminée qui CLÔTURE au-dessus du haut du range, à l'heure de
clôture de cette bougie.

1. Étape 1, tous les symboles : les clôtures spark des bougies de 5 minutes du jour,
   20 par requête. Un graphique ne continue que si une bougie terminée après le
   range a clôturé à la plus haute clôture du range ou au-dessus. C'est une
   condition nécessaire (le haut du range est au moins égal à chaque clôture du
   range), donc aucune cassure n'est perdue.
2. Étape 2, chaque candidat : le graphique v8 avec les vrais plus hauts et plus bas,
   une requête chacun. Haut du range = le plus haut des bougies du range, bas du
   range = le plus bas. Un matin de forte hausse, la plupart des graphiques sont
   candidats : l'étape 2 en contrôle donc au plus `--max-confirm` (200), les plus
   échangés d'abord (prix fois volume jusque-là), et affiche PARTIAL avec le nombre
   laissé de côté. `--max-confirm 0` les contrôle tous.

Durées, en direct le mardi 20 octobre 2026 (un matin de forte hausse) : 100 noms
liquides à 10:01 ont pris 35 secondes (5 requêtes spark, 70 graphiques v8, 51 des 91
graphiques utilisables ont cassé). L'univers entier à 10:03 a pris environ 4 minutes
(298 requêtes spark, puis 200 graphiques v8) : 2 448 graphiques utilisables, 1 782
candidats, les 200 plus échangés contrôlés, dont 119 cassures. Pour une réponse
rapide, scannez la watchlist du jour ou une liste de titres que vous tradez
(`--watchlist`, `--symbols`).

Un graphique n'est utilisable que si toutes les bougies de 5 minutes de 9:30 à
l'heure limite sont là ; une bougie manquante signale une suspension ou un titre peu
échangé. Les clôtures nulles sont écartées, une bougie hors de la grille de 5
minutes (le tick en direct, comme 10:58:07) est écartée, et une bougie ne compte
qu'une fois complète (début + 5 minutes). Avant 9:50, un week-end ou un jour férié,
après la clôture, ou après `no_entries_after` (configuration expirée), il affiche une
ligne claire et n'écrit rien. Les clôtures anticipées à 13:00 sont dans le
calendrier.

## Données et limites

- Les points d'accès chart et spark de Yahoo sont gratuits, non officiels et peuvent
  être en retard. Les bougies sont de 5 minutes, bougie par bougie, jamais tick par
  tick. query2 d'abord, query1 sur une 429 ou une 5xx, un nouvel essai après 5
  secondes d'attente sur une 429.
- Un résultat partiel est annoncé comme partiel : "Fetched 4,980 of 5,259 charts (279
  failed or had no data)". N'arrondissez jamais un scan partiel en « tout le marché ».
- Jours fériés et clôtures anticipées du NYSE pour 2026 et 2027 (nyse.com, lu le
  2026-10-13).

## Étapes

1. Environ une fois par semaine : `scan.py universe`.
2. Avant l'ouverture : `scan.py daily`. Donnez à l'utilisateur les comptes (reçus,
   liquides, scannés, trouvés) et les premiers titres par configuration.
3. Après 9:50 heure de New York (10:15 est le classique) : `scan.py orb`. Dites
   combien de graphiques utilisables ont cassé leur range et quand, et qu'une cassure
   plus tardive est plus proche du prix actuel.
4. L'utilisateur choisit un graphique. Transmettez-le : `/trader-news TICKER` (ce qui
   le fait bouger), puis `/trader-entry TICKER` (l'entrée bougie par bougie). Ne
   choisissez jamais à sa place.

## Exemple : celui de la vidéo

Lundi 19 octobre 2026, scan à 10:15 sur le mur de 234 tickers de la vidéo
(`tests/fixtures/trader-scanner/wall5m-2026-10-19.json.gz` dans le dépôt, de vrais
graphiques Yahoo) :

```
python3 scan.py orb --offline wall5m-2026-10-19.json.gz --now "2026-10-19 10:15" --min-price 0
Fetched 233 of 234 charts (1 failed or had no data); 231 usable; 95 candidates, 95 confirmed with real highs and lows.
42 of 231 charts closed above their opening-range high by 10:15 AM:
   9:50 AM  AMC         $2.97  range 2.90 to 2.96  +0.50% over
  ...
  10:15 AM  TSLA      $364.18  range 354.47 to 362.18  +0.55% over
```

Le mur de la vidéo n'avait pas de prix plancher (AMC à 2.97 $ fait partie des 42),
d'où `--min-price 0` ; avec le plancher par défaut de 5 $, il y en a 41. Le range de
TSLA correspond aux bougies de 9:30 à 9:40, haut 362.18, bas 354.47 ; la bougie de
10:10 a clôturé à 364.18, 0.55 % au-dessus du haut, à 10:15. L'utilisateur choisit
TSLA et Claude le transmet à `/trader-news TSLA`, puis `/trader-entry TSLA`. Dans la
vidéo, l'univers comptait 5 259 actions américaines ; la règle de cet outil en donne
5 943 sur les mêmes fichiers.

Le scan avant l'ouverture de ce matin-là (clôtures jusqu'au vendredi 16 octobre, les
graphiques quotidiens de la vidéo) étiquette BLK, CI, XOM et HD en cassure de 20
jours, CCL en drapeau haussier, F, JPM et GE en reprise de la moyenne 20 jours, et
BAC, MS, RIVN et PLUG en survente, comme la vidéo. Sur les clôtures, il étiquette
aussi KO (cassure), RCL (drapeau) et PNC (un rebond de survente).

## Règles

- Dites ce qui a été scanné : combien de symboles, combien de graphiques reçus,
  combien d'utilisables, et l'heure des données.
- Dites « correspond à une règle », jamais « à acheter », « un gagnant » ou « un bon
  trade ».
- N'affichez jamais de gain ou perte, de rendement ni de chiffre de profit.
- Un résultat est périmé dès que le prix a bougé. Relancez avant d'agir dessus.

## Ce qu'il ne fait jamais

Il ne place, ne dimensionne et ne contrôle jamais un ordre, ne dit jamais quelle
action acheter, ne qualifie jamais les données de temps réel, et ne promet jamais
qu'une configuration fonctionne.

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
