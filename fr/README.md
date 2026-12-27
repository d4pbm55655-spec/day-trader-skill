# The Day Trader skill, en français

La version française des 11 skills de day trading de ce dépôt. Seuls les textes
`SKILL.md` sont traduits. Les noms des skills, les commandes, les chemins et les
outils Python sont ceux de la version anglaise, qui reste intacte à la racine.

Ce dossier `fr/` ne contient donc **pas** les scripts : l'installation copie
d'abord les dossiers d'origine, puis pose les textes français par-dessus.

## Installation

Il faut Python 3.8 ou plus récent. Rien à installer avec pip.

```bash
git clone https://github.com/d4pbm55655-spec/day-trader-skill.git
mkdir -p ~/.claude/skills
cp -r day-trader-skill/trader-* ~/.claude/skills/
cp -r day-trader-skill/fr/trader-* ~/.claude/skills/
```

L'ordre des deux `cp` compte : le second remplace chaque `SKILL.md` anglais par le
français. Ouvrez ensuite une nouvelle session Claude Code et tapez `/trader-scanner`.

- **Pour un seul projet** : remplacez `~/.claude/skills` par `.claude/skills` dans le
  dossier du projet.
- **Session cloud** : le dossier `~/.claude/skills` y est temporaire. Pour garder les
  skills, installez-les dans le `.claude/skills/` d'un dépôt et validez-les avec git.
- **Revenir à l'anglais** : relancez seulement le premier `cp`.
- **Mettre à jour** : `git -C day-trader-skill pull`, puis les deux `cp`.
- **Avec le plugin** (`/plugin install`) : il installe la version anglaise. Pour le
  français, utilisez les commandes ci-dessus.

Pour vérifier l'installation (aucun réseau, aucun ordre) :

```bash
python3 ~/.claude/skills/trader-alerts/alerts.py clock
```

Les outils de la SEC (dépôts de `/trader-news` et `/trader-analyst`) demandent de vous
identifier : mettez votre nom et votre e-mail dans `trader/config.json`
(`"sec_user_agent": "Your Name you@example.com"`) ou dans la variable d'environnement
`SEC_USER_AGENT`.

## Les onze skills

| commande | rôle | ce qu'il fait |
| --- | --- | --- |
| `/trader-scanner` | Scanner de graphiques | Cherche des configurations dans des milliers de graphiques. |
| `/trader-news` | Veille des nouvelles | Suit l'actualité de chaque action surveillée. |
| `/trader-entry` | Minuteur d'entrée | Surveille une configuration bougie par bougie et dit quand entrer. |
| `/trader-exit` | Planificateur de sortie | Fixe le stop et l'objectif avant l'entrée. |
| `/trader-timemachine` | Machine à remonter le temps | Rejoue le trade 10 000 fois avant de risquer un dollar. |
| `/trader-budget` | Gestionnaire de budget | Dimensionne la position selon votre budget et votre perte maximale. |
| `/trader-risk` | Gestionnaire de risque | Contrôle chaque trade selon vos limites et arrête ce qui les dépasse. |
| `/trader-broker` | Exécuteur d'ordres | Envoie les ordres approuvés au courtier, en simulation par défaut. |
| `/trader-alerts` | Alertes de prix | Sonne sur un prix, un stop ou l'ouverture. |
| `/trader-analyst` | Analyste des résultats | Lit les résultats publiés et résume ce qui a changé. |
| `/trader-pelosi` | Suivi Pelosi | Lit les déclarations de transactions du Congrès américain. |

L'ordre habituel d'un trade :

```
scanner -> news -> entry -> exit -> timemachine -> budget -> risk -> broker
```

## À savoir en français

- **Pour approuver un ordre, tapez `yes` tout seul, pas « oui ».** L'outil
  `ticket.py` ne reconnaît que l'anglais. Il ne comprend pas non plus un doute écrit
  en français : « yes mais attends » serait accepté comme un accord.
- **Les outils affichent leurs messages en anglais.** Claude vous les explique en
  français.
- **Les prix s'écrivent avec un point** dans les commandes : `364.18`, pas `364,18`.
- **Les heures sont celles de New York.**

## Avertissements

**Ce n'est pas un conseil financier.** La plupart des gens qui font du day trading
perdent de l'argent. Vous pouvez en perdre. En cas de besoin, parlez à un
professionnel agréé.

**Aucun ordre ne part sans votre accord.** Seul `/trader-broker` peut mener à un ordre,
après un PASS de `/trader-risk`, votre `yes` pour cet ordre précis et votre clic sur
"Allow once". Réglez l'outil d'ordre sur "Needs approval", jamais sur "Always allow".

**La simulation d'abord.** `"paper": true` est le réglage par défaut. Vos clés de
courtier ne vont jamais dans le chat.

**Un stop est un plan, pas une garantie**, et la Machine à remonter le temps est une
simulation, pas une prédiction. Les données gratuites de Yahoo sont non officielles et
peuvent être en retard.

**Les règles et impôts mentionnés sont ceux des États-Unis.** Rien ici n'est un conseil
fiscal.

Licence MIT, comme l'original de [Jake Schincariol](https://github.com/Jakeschincariol/day-trader-skill).
