---
name: trader-timemachine
description: >-
  Machine à remonter le temps. Rejoue les issues possibles d'un trade avant de
  risquer un dollar : 10 000 séances simulées plus chaque fois où la
  configuration s'est déclenchée. Prend le plan de trader-exit (entrée, stop,
  objectif), reconstruit le reste de la journée 10 000 fois à partir des bougies
  de 5 minutes de l'action sur 60 jours, et rejoue la même règle sur chaque
  séance passée. Affiche les chances d'atteindre d'abord l'objectif, le stop ou
  aucun des deux, le R moyen, l'historique et un verdict honnête. À utiliser
  quand l'utilisateur dit « lance la machine à remonter le temps », « rejoue ce
  trade », « quelles sont les chances », « simule ce trade », « monte carlo »,
  « backteste cette configuration », « est-ce pile ou face », ou après que
  /trader-exit a écrit un plan, avant /trader-budget.
argument-hint: "[chemin vers plan.json, ou TICKER]"
---

# trader-timemachine

La Machine à remonter le temps se place entre le plan et l'argent. trader-exit a
fixé l'entrée, le stop et l'objectif. Avant de dimensionner ou d'envoyer quoi que ce
soit, ce skill pose une question : si aujourd'hui se déroule comme les 60 derniers
jours de l'action, combien de fois ce plan touche-t-il d'abord l'objectif, d'abord le
stop, ou aucun des deux ? Il répond avec 10 000 répétitions et avec l'historique réel
de la même règle sur chaque séance passée. C'est une simulation construite sur les
bougies récentes de l'action, pas une prédiction. Le day trading fait perdre de
l'argent à la plupart des gens, et une belle simulation n'y change rien.

`${CLAUDE_SKILL_DIR}` désigne le dossier de ce skill (là où se trouve ce SKILL.md).
Répondez à l'utilisateur en français. Les outils Python affichent leurs messages en
anglais : expliquez-les en français, sans changer aucun chiffre. Dans les commandes, les
décimales s'écrivent avec un point (364.18).

```bash
python3 "${CLAUDE_SKILL_DIR}/timemachine.py" run                    # trader/plan.json, 10 000 répétitions, seed 19
python3 "${CLAUDE_SKILL_DIR}/timemachine.py" run --write            # enregistre aussi trader/timemachine.json
python3 "${CLAUDE_SKILL_DIR}/timemachine.py" run --until 15:55      # finir chaque répétition à votre heure limite
python3 "${CLAUDE_SKILL_DIR}/timemachine.py" run --json
python3 "${CLAUDE_SKILL_DIR}/timemachine.py" run --symbol TSLA --date 2026-10-19 \
    --entry 364.18 --stop 358.32 --target 370.04 --entry-time "10:15 AM"
python3 "${CLAUDE_SKILL_DIR}/timemachine.py" chart --from           # graphique en éventail ASCII de l'exécution enregistrée
```

Autres options : `--replays N`, `--seed N` (19 par défaut), `--window N` (2 bougies
par défaut), `--offline FILE` (un JSON de graphique Yahoo enregistré, `.json` ou
`.json.gz`), `--now "2026-10-19 10:15"` (heure de New York) pour fixer l'horloge.

## Ce qu'il lit et écrit

| fichier | contenu |
| --- | --- |
| `trader/plan.json` | le plan de trader-exit : symbol, date, entry, entry_time / entry_bar, stop, stop_rule, target, target_r, range d'ouverture |
| API de graphiques Yahoo | une requête : 60 jours de bougies de 5 minutes (`range=60d&interval=5m`), gratuite et non officielle, peut être en retard |
| `trader/timemachine.json` | avec `--write` : `{plan, mc, history}` plus le verdict. `mc` contient les chances, les percentiles, les bandes du graphique en éventail, 160 trajectoires d'exemple et un histogramme de la clôture en 24 classes |

## Comment ça marche

1. **Le réservoir.** Il ne garde que les séances COMPLÈTES avant la date du plan :
   les 78 bougies de cinq minutes, de 9:30 à 16:00 heure de New York. Les demi-journées,
   les séances à trous et aujourd'hui sont exclus. Chaque bougie devient quatre
   rapports avec la précédente : ouverture, plus haut, plus bas et clôture divisés par
   la clôture précédente.
2. **Une répétition.** Départ au prix d'entrée. Pour chaque bougie restante de la
   journée, il tire au hasard une bougie passée de la même heure (plus ou moins 2
   bougies) et la met à l'échelle du prix actuel. Bougie par bougie, il vérifie
   d'abord le stop, puis l'objectif. Une bougie qui touche les deux compte comme un
   stop.
3. **10 000 répétitions** donnent quatre chances. Objectif d'abord (target first).
   Stop d'abord (stop first). Aucun des deux (neither) : le trade était encore ouvert
   à `--until` (par défaut 16:00, la clôture, ou 13:00 un jour de clôture anticipée du
   NYSE). Vert (green) : objectif d'abord, ou au-dessus de l'entrée à `--until`. R
   vaut +1 à un objectif 1R, -1 au stop, et sinon la distance à l'entrée à `--until`
   divisée par le risque. Un gap au travers du stop compte quand même -1R ici. Une
   vraie exécution peut être pire.
4. **L'historique.** La règle même du plan (même range d'ouverture, même règle de
   stop, même R d'objectif) est rejouée sur chacune de ces séances passées. C'est ce
   qui s'est réellement passé, pas une simulation.
5. **Le verdict** est une ligne tirée des chiffres. Il ne regarde que les répétitions
   qui touchent un côté, et demande combien de fois l'objectif est venu d'abord. Un
   objectif plus grand a besoin de gagner moins souvent pour être à l'équilibre : 1
   fois sur (1 + R). C'est 50 % à 1R, 33 % à 2R, 25 % à 3R. À moins de 5 points de
   l'équilibre : "Close to a coin flip" (proche du pile ou face) à 1R, "Close to
   break-even" (proche de l'équilibre) à tout autre R. De 5 à 15 points : "Leans
   toward the target" (penche vers l'objectif) ou "Leans toward the stop" (penche vers
   le stop). 15 ou plus : "Strongly toward" (nettement vers) l'un des deux. Ainsi, un
   plan 2R avec objectif d'abord à 24.1 % et stop d'abord à 50.5 % est proche de
   l'équilibre (il lui faut 33 % des 74.6 % qui ont touché un côté, et il a eu 32 %),
   pas perdant.
6. **Sous le verdict**, quand cela s'applique : une ligne quand plus de 40 % des
   répétitions ne touchent aucun des deux (c'est le prix à `--until` qui les décide),
   et le R moyen quand son signe va contre la tendance. Il ne peut aller dans l'autre
   sens qu'à cause des répétitions qui n'ont touché aucun des deux.

**La graine (seed).** Les tirages viennent de `random.Random(seed)` de Python, graine
19 par défaut. Même plan, mêmes données, même graine : les mêmes chiffres, sur
n'importe quelle machine. Donnez la graine avec chaque résultat pour que l'utilisateur
puisse le reproduire.

**Bougies de 5 minutes seulement.** Yahoo garde 60 jours de bougies de 5 minutes mais
seulement environ 7 jours de bougies de 1 minute, trop peu de séances pour un réservoir
correct. Il refuse, en une ligne claire, quand il y a moins de 20 séances complètes,
quand la bougie d'entrée n'est pas dans les données (mauvaise date, pas encore close,
jour futur), ou quand le plan n'a pas de sens (un stop au-dessus de l'entrée d'un
achat, une entrée hors de la grille de 5 minutes). Une bougie en cours n'est jamais
utilisée.

## Étapes

1. Vérifiez que `trader/plan.json` est bien le plan du jour de `/trader-exit`. S'il n'y
   en a pas, lancez d'abord ce skill, ou passez le plan en options.
2. Lancez `timemachine.py run --write`. Ajoutez `--until 15:55` quand le plan a une
   heure limite, pour que « aucun des deux » veuille dire encore ouvert au moment où
   vous sortiriez.
3. Dites à l'utilisateur, dans cet ordre : les quatre chances, la médiane et
   l'intervalle de 5 à 95 du prix à la clôture, le R moyen, la ligne d'historique, puis
   la ligne de verdict et toute ligne en dessous exactement comme affichées, suivies de
   leur traduction fidèle. Donnez la graine.
4. Si le verdict est un pile ou face ou proche de l'équilibre, dites-le clairement. Ne
   l'embellissez pas. Si l'historique et les répétitions se contredisent, dites-le
   aussi.
5. Dites une fois que ceci repose sur les 60 derniers jours et n'est pas une
   prédiction. Des résultats, une nouvelle ou une suspension peuvent provoquer ce que
   ces 60 jours n'ont jamais montré. Consultez `/trader-news` pour l'action avant de
   continuer.
6. Si l'utilisateur veut toujours le trade, passez la main à `/trader-budget` pour le
   dimensionner.

## Exemple : celui de la vidéo

TSLA, lundi 2026-10-19. Le range d'ouverture de 15 minutes va de 354.47 à 362.18. La
bougie de 10:10 clôture au-dessus : entrée 364.18 à 10:15 (bougie 8), stop 358.32 (le
milieu du range, arrondi vers le bas), objectif 370.04 (1R, risque de 5.86 par action).

```
10,000 replays of the rest of the session, 10:15 AM to 4:00 PM (69 five-minute bars), seed 19.
  target first   29.4 %
  stop first     25.5 %
  neither        45.1 %   still open at 4:00 PM
  green          51.7 %   target first, or above the entry at 4:00 PM
  Price at 4:00 PM: median 364.36, 90 % of replays between 355.54 and 373.54.
  Average R: +0.034
History: the same rule on each of those 59 real sessions fired 33 times:
13 target, 15 stop, 5 neither. Average R -0.062.
Close to a coin flip: target first 29.4 % vs stop first 25.5 %.
45.1 % of the replays hit neither by 4:00 PM; the price at 4:00 PM decides those.
```

À 1R, l'objectif doit venir d'abord dans la moitié des répétitions qui touchent un côté.
Il l'a fait dans 53.6 %. Les répétitions sont proches du pile ou face, et l'historique
réel est légèrement pire que l'équilibre. C'est la réponse honnête pour cette
configuration, et c'est ce que l'utilisateur doit entendre avant que `/trader-budget`
calcule 8 actions.

## Règles

- Chaque chiffre vient de l'exécution. N'arrondissez jamais un pile ou face en avantage.
- La ligne de verdict et celles en dessous sont affichées par l'outil. Citez-les telles
  quelles, puis traduisez-les sans les adoucir ni les réinterpréter. Ne jugez jamais un
  plan 2R ou 3R sur la seule comparaison objectif d'abord contre stop d'abord : le
  verdict tient déjà compte du R de l'objectif.
- Des chances simulées ne sont ni des prédictions ni des promesses. Dites-le une fois,
  clairement.
- Les données gratuites de Yahoo sont non officielles et peuvent être en retard. Les
  bougies sont de 5 minutes, vérifiées bougie par bougie, jamais tick par tick et jamais
  en temps réel.
- Donnez toujours la graine, pour que toute exécution puisse être reproduite.
- Un plan par exécution. Une entrée, un stop, un objectif ou une date modifiés donnent
  une nouvelle exécution.

## Ce qu'il ne fait jamais

Il ne place jamais d'ordre, ne dimensionne jamais une position, ne change jamais le plan
et ne dit jamais qu'un résultat est certain. Il n'affiche jamais de gain ou perte ni de
profit. Il n'utilise jamais une bougie qui n'est pas encore close et ne mélange jamais
les bougies du jour au réservoir.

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
