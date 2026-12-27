---
name: trader-entry
description: >-
  Minuteur d'entrée. Surveille une configuration bougie par bougie et dit le
  moment d'entrer. Lit les bougies gratuites de Yahoo (1 ou 5 minutes),
  construit le range d'ouverture (les 15 premières minutes par défaut) et
  signale l'entrée à la première bougie terminée qui CLÔTURE au-dessus du haut
  du range, ou d'un niveau donné, avec un contrôle du volume en option. Dit en
  attente et à quelle distance, déclenché avec l'heure et le prix, expiré ou
  pas encore ouvert, et écrit trader/entry.json pour /trader-exit. À l'achat
  seulement. Ne place jamais d'ordre. À utiliser quand l'utilisateur dit
  « dis-moi quand entrer », « surveille TSLA », « est-ce que ça a cassé »,
  « a-t-il cassé le range d'ouverture », « signal d'entrée », « vérifie ma
  watchlist », ou après /trader-scanner et /trader-news, avant /trader-exit.
argument-hint: "[TICKER] [--setup orb|level] [--interval 5m|1m]"
---

# trader-entry

Le Minuteur d'entrée ramène une configuration à un seul moment : la bougie qui
la confirme. Il lit des bougies de 1 ou 5 minutes et attend que chacune se
termine. Un prix qui dépasse le plus haut au milieu d'une bougie n'est pas une
entrée. Une bougie qui CLÔTURE au-dessus en est une. Il dit alors l'heure et le
prix, les note pour le Planificateur de sortie, et s'arrête. Il n'achète jamais
rien. Le day trading fait perdre de l'argent à la plupart des gens, et un signal
propre n'y change rien.

`${CLAUDE_SKILL_DIR}` désigne le dossier de ce skill (là où se trouve ce SKILL.md).
Répondez à l'utilisateur en français. Les outils Python affichent leurs messages en
anglais : expliquez-les en français, sans changer aucun chiffre. Dans les commandes, les
décimales s'écrivent avec un point (364.18).

```bash
python3 "${CLAUDE_SKILL_DIR}/entry.py" check TSLA                  # range d'ouverture de 15 minutes, bougies de 5 minutes
python3 "${CLAUDE_SKILL_DIR}/entry.py" check TSLA --write          # enregistre aussi trader/entry.json
python3 "${CLAUDE_SKILL_DIR}/entry.py" check TSLA --setup level --level 371.20
python3 "${CLAUDE_SKILL_DIR}/entry.py" check TSLA --interval 1m --min-volume-x 1.5
python3 "${CLAUDE_SKILL_DIR}/entry.py" watch TSLA --until 15:30    # une ligne par bougie close, s'arrête au déclenchement
python3 "${CLAUDE_SKILL_DIR}/entry.py" watchlist                   # chaque titre de trader/watchlist.json
```

Autres options : `--or-minutes N` (15 par défaut), `--json`, `--offline FILE` (un
JSON de graphique Yahoo enregistré, `.json` ou `.json.gz`, ou un dossier de
`<TICKER>.json`), `--now "2026-10-19 10:15"` (heure de New York) pour rejouer une
journée. `watch` avec `--now` ou `--offline` tourne sur une horloge simulée et
rejoue la journée bougie par bougie sans attendre.

## Ce qu'il lit et écrit

| fichier | contenu |
| --- | --- |
| `trader/watchlist.json` | les titres du scanner (`hits[].symbol`), pour `watchlist` |
| `trader/config.json` | `no_entries_before` (09:45) et `no_entries_after` (15:30), heure de New York. Facultatif |
| API de graphiques Yahoo | les bougies du jour, `range=1d&interval=5m` (ou `1m`) : gratuit, non officiel, peut être en retard |
| `trader/entry.json` | avec `check --write`, ou quand `watch` se déclenche : symbole, configuration, statut, heure, bougie, prix, niveau, range d'ouverture |

## La règle

- **Range d'ouverture (orb).** Le plus haut et le plus bas des 15 premières
  minutes : les bougies de cinq minutes de 9:30, 9:35 et 9:40, ou quinze bougies
  de 1 minute. Le niveau à battre est le haut du range.
- **Niveau (level).** Un prix que vous donnez, comme un plus haut de 20 jours
  trouvé par `/trader-scanner`.
- **Le déclencheur** est la première bougie terminée après le range qui CLÔTURE
  au-dessus du niveau. Une mèche au-dessus ne déclenche rien. Une clôture
  exactement au niveau n'est pas au-dessus.
- **L'heure** est celle de la clôture de cette bougie (celle de 10:10 clôture à
  10:15). Le prix est sa clôture, au cent près.
- **Seules les bougies closes comptent.** Une bougie est close quand l'horloge
  dépasse son début de 5 (ou 1) minutes et que Yahoo a rattrapé ce moment (il
  attend une minute au maximum). Le tick en direct de Yahoo, comme 10:49:45,
  n'est jamais une bougie.
- **Le volume, si vous voulez.** `--min-volume-x 1.5` exige aussi que le volume
  de la bougie de déclenchement soit de 1.5 fois la moyenne des bougies du range.
  La bougie de 9:30 contient l'enchère d'ouverture, donc 1.0 est déjà strict.
- **Limites horaires.** Pas d'entrée avant 9:45 ni après 15:30 (config). Un jour
  de clôture anticipée à 13:00, la limite avance avec la clôture, à 12:30.
- **Ce qu'il dit.** En attente (et la distance entre la dernière clôture et le
  niveau), déclenché, expiré, ou pas de données. Avant 9:30 : pas encore ouvert.
  Avant 9:45 : le range se forme encore. Week-ends et jours fériés du NYSE : le
  marché est fermé.

## Étapes

1. Demandez le symbole à l'utilisateur, ou lancez `entry.py watchlist` après
   `/trader-scanner`. Consultez d'abord `/trader-news` pour ce titre.
2. Lancez `entry.py check SYMBOL`. Donnez le statut à l'utilisateur en une ligne :
   en attente et à quelle distance, déclenché à quelle heure et quel prix, ou
   expiré.
3. Pour attendre le signal, Claude peut lancer `entry.py watch SYMBOL --until
   15:30` en arrière-plan, ou `entry.py check SYMBOL --write` avec `/loop` toutes
   les 5 minutes. `watch` se réveille juste après la clôture de chaque bougie,
   affiche une ligne par bougie, et sort avec 0 au déclenchement (il écrit
   `trader/entry.json`) ou 1 quand la configuration expire. Gardez l'ordinateur
   éveillé pendant la surveillance : un portable en veille la met en pause, et
   elle se rattrape, en retard, au réveil.
4. Au déclenchement, dites l'heure et le prix, et que rien n'a été placé. Si le
   déclenchement date de plus d'une bougie, dites-le aussi : une entrée tardive
   est un autre trade.
5. Passez la main à `/trader-exit` pour fixer le stop et l'objectif AVANT tout
   achat.

## Exemple : celui de la vidéo

TSLA, lundi 2026-10-19, bougies de 5 minutes. Le range d'ouverture va de 354.47 à
362.18. À 10:12, la bougie de 10:10 est encore ouverte, donc il attend :

```
WAITING  last close $361.68 (10:05 bar), $0.50 under the range high $362.18 (-0.14%).
The 10:10 bar is still forming ($364.18 so far, closes 10:15 AM); it does not count until it closes.
```

À 10:15, la bougie est close :

```
TSLA  Mon 2026-10-19 10:15 ET  opening-range breakout (15-minute range) on 5-minute bars (Yahoo, free, can lag)
Opening range 9:30-9:45: high $362.18, low $354.47 (3 of 3 bars).
TRIGGERED 10:15 AM at $364.18: the 10:10 bar (bar 8) closed above the range high $362.18 (+0.55%).
This is the moment to get in, if you take the trade. Nothing was placed.
Next: set the stop and target BEFORE you buy: /trader-exit (exit.py plan --from trader/entry.json).
```

Avec `--min-volume-x 1`, la bougie de 10:10 est trop maigre (0.60x le volume du
range) et le déclenchement passe à 10:35 à 365.75 (la bougie de 10:30, 7.98x).

## Règles

- Bougie par bougie, sur les bougies gratuites de Yahoo de 1 ou 5 minutes. Elles
  sont non officielles et peuvent être en retard. Dites-le quand une minute
  compte.
- Un signal est une information, pas un ordre ni une promesse. Rien ici ne promet
  des trades gagnants ou de l'argent.
- À l'achat seulement. La v2 ne prépare que des positions longues. Si
  l'utilisateur veut vendre à découvert, dites-le-lui.
- Un déclenchement par configuration et par jour : la première clôture au-dessus.
  Les suivantes ne le réinitialisent pas.
- N'annoncez jamais une entrée en avance parce qu'une bougie semble devoir
  clôturer au-dessus.

## Ce qu'il ne fait jamais

Il ne place jamais d'ordre, ne dimensionne jamais une position, ne fixe jamais le
stop (c'est le rôle de `/trader-exit`), ne déplace jamais le niveau après coup, et
ne compte jamais une bougie qui n'est pas close. Il ne lance jamais
`/trader-broker` depuis une surveillance en arrière-plan : personne n'est là pour
dire `yes`.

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
