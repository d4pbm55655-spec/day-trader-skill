---
name: trader-pelosi
description: >-
  Suivi Pelosi. Surveille les transactions en bourse que les membres du Congrès
  américain doivent déclarer selon le STOCK Act : lit les déclarations
  publiques (Periodic Transaction Reports, PTR) du greffe de la Chambre dès
  leur mise en ligne, alerte une fois par nouveau dépôt et transforme chaque
  PDF en lignes claires (qui, détenteur, action, ticker, achat ou vente, strike
  et échéance d'option, date, fourchette de montant, délai de déclaration).
  Signale les transactions sur des actions que vous détenez. Le Sénat passe par
  une procédure manuelle décrite ici. À utiliser quand l'utilisateur dit
  « qu'achète Pelosi », « suis Nancy Pelosi », « transactions du Congrès »,
  « trades des politiciens », « un élu a-t-il acheté X », « alerte-moi quand
  Pelosi déclare », ou « lance le skill Pelosi ».
argument-hint: "[nom de l'élu] [--read]"
---

# trader-pelosi

Les membres du Congrès doivent déclarer leurs transactions, celles de leur
conjoint et celles de leurs enfants à charge. Le greffe de la Chambre (House
Clerk) publie chaque déclaration en PDF et les liste toutes dans un fichier
d'index par année. Ce skill lit cet index, remarque l'arrivée d'une nouvelle
déclaration et la lit pour vous.

Il est rapide. Il n'est pas en avance. Un PTR est dû dans les 30 jours après
que l'élu a appris la transaction, et jamais plus de 45 jours après celle-ci :
quand tout le monde peut le lire, la transaction date de plusieurs jours ou
semaines. Il n'y a ici aucune information privilégiée, seulement des documents
publics lus vite. Dites-le à chaque fois.

`${CLAUDE_SKILL_DIR}` désigne le dossier de ce skill (là où se trouve ce SKILL.md).
Répondez à l'utilisateur en français. Les outils Python affichent leurs messages en
anglais : expliquez-les en français, sans changer aucun chiffre. Dans les commandes, les
décimales s'écrivent avec un point (364.18).

Outil dans ce dossier (Python, bibliothèque standard ; `pdftotext` de poppler
est facultatif, pour lire les PDF sur place) :

```bash
python3 "${CLAUDE_SKILL_DIR}/ptr.py" --help
```

## Ce qu'il lit et écrit

- Lit `https://disclosures-clerk.house.gov/public_disc/financial-pdfs/<YEAR>FD.zip`
  (un `<Member>` par dépôt : nom, circonscription, FilingType, FilingDate,
  DocID) et chaque PTR à `.../public_disc/ptr-pdfs/<YEAR>/<DocID>.pdf`.
- Écrit `trader/state/pelosi.json` (les DocID déjà montrés, pour que chaque PTR
  n'alerte qu'une fois) et garde les PDF téléchargés dans
  `trader/state/ptr-pdfs/`.
- Lit `trader/portfolio.json` (s'il existe) pour signaler les transactions sur
  ce que vous détenez.

## Les règles

- **Citer la déclaration, pas un site de suivi.** Chaque ligne vient du PDF du
  PTR sur le site du greffe, avec son DocID et son lien. Les sites tiers
  conviennent pour parcourir mais peuvent se tromper (Capitol Trades affichait
  les dates des transactions de Pelosi un jour plus tôt que ses PTR). Le PTR
  l'emporte.
- **Les montants sont des fourchettes.** "$1,000,001 - $5,000,000", jamais
  « 3 millions de dollars ».
- **Le détenteur compte.** SP est le conjoint, JT un compte joint, DC un enfant
  à charge, vide l'élu. Les transactions 2026 de Pelosi sont toutes SP : Paul
  Pelosi.
- **Dire le délai.** Chaque ligne montre combien de jours séparent la
  transaction de la déclaration ; au-delà de 45, elle est signalée en retard.
- **Une option est une option.** Un call acheté avec un strike et une échéance
  n'est pas un achat d'actions. L'outil lit les contrats, le strike et
  l'échéance dans la description et marque les exercices.

## Étape 1 : ce qui a été déposé

```bash
python3 "${CLAUDE_SKILL_DIR}/ptr.py" index --member pelosi
python3 "${CLAUDE_SKILL_DIR}/ptr.py" index --since 2026-10-01        # tous les élus
python3 "${CLAUDE_SKILL_DIR}/ptr.py" index --member "Josh Gottheimer" --year 2025
```

`--member` accepte un nom de famille, "First Last" ou "Last, First", et peut se
répéter. `--type ''` liste tous les types de dépôt (les rapports annuels sont
de type O).

## Étape 2 : surveiller les nouveaux

```bash
python3 "${CLAUDE_SKILL_DIR}/ptr.py" new --member pelosi --read
```

Montre seulement les PTR absents du passage précédent (le premier montre les 45
derniers jours), les télécharge et les lit avec `--read`, et les note dans le
fichier d'état. Le code de sortie 1 veut dire rien de nouveau. En janvier, il
vérifie aussi l'index de l'année précédente. Le greffe reconstruit l'index
environ une fois par jour (la copie lue le 2026-10-13 était horodatée à 09:00 ce
matin-là) : vérifier toutes les heures en semaine suffit largement, avec
`/loop 1h` ou une tâche planifiée.

## Étape 3 : lire une déclaration

```bash
python3 "${CLAUDE_SKILL_DIR}/ptr.py" fetch 20035143
python3 "${CLAUDE_SKILL_DIR}/ptr.py" parse ptr.txt --filed 2026-08-21 --json
```

`fetch` enregistre le PDF et, si `pdftotext` est installé, affiche les lignes.
Sinon, ouvrez le PDF enregistré et lisez-le directement : vous savez lire les
PDF. `parse` transforme le texte de `pdftotext -layout` en lignes. Comparez le
nombre de lignes au PDF quand une déclaration fait plusieurs pages.

## Exemple : une vraie alerte

```
NEW Periodic Transaction Report: Hon. Nancy Pelosi (CA11) filed 2026-08-21, doc 20035143
  - spouse purchase, Bloom Energy Corporation Class A Common Stock (BE): 100 call
    options, $100 strike, expires 2027-06-17, $1,000,001 - $5,000,000, traded
    2026-07-24, disclosed 28 days later
```

Le même PTR montre aussi 10 000 et 5 000 actions BE, un second bloc de 100
calls BE le 28/07, des actions Intel et 50 calls Intel (strike 50 $, échéance
17/06/27), et une société immobilière privée (LLC) sans ticker. Ses autres PTR
de 2026 : 20033725 (23/01), 20034836 (23/06, calls Intel et Uber) et 20035553
(02/10, une LLC immobilière). Puis : « C'est une déclaration publique déposée
28 jours après la transaction. Elle dit ce que Paul Pelosi a acheté en juillet,
pas ce que quelqu'un achètera ensuite. »

Si l'utilisateur veut agir dessus, il prend le chemin long : une déclaration
date de plusieurs semaines, c'est donc une raison de regarder un graphique, pas
une configuration. `/trader-scanner` et `/trader-entry` décident s'il y a un
trade aujourd'hui ; ensuite des actions seulement (la config a
`allow_options: false`), dimensionnées par `/trader-budget`, contrôlées par
`/trader-risk`, placées par `/trader-broker` seulement après son « oui ».

## Le Sénat : la procédure manuelle

Les déclarations du Sénat sont sur `https://efdsearch.senate.gov`. Avant la
recherche, le site demande de cocher une case acceptant les limites légales
d'utilisation des déclarations. C'est à la personne d'accepter cet accord, donc
ce skill ne coche rien et ne l'automatise pas. La procédure :

1. L'utilisateur ouvre `https://efdsearch.senate.gov/search/` dans son
   navigateur et accepte lui-même l'accord.
2. Il choisit le type "Periodic Transactions", tape le nom du sénateur, règle
   la période et lance la recherche.
3. Il ouvre la déclaration : les dépôts électroniques montrent un tableau de
   transactions, les dépôts papier sont des images scannées.
4. Il colle le tableau (ou une capture, ou la page enregistrée) dans le chat, et
   vous le mettez en forme comme les lignes de la Chambre, avec le lien de la
   déclaration et la même réserve des 45 jours.

## Ce qu'il ne fait jamais

- Il ne dit et ne laisse jamais entendre qu'un élu a des informations
  privilégiées, ni que copier un politicien bat le marché. Aucune promesse de
  rendement.
- Il ne présente jamais une fourchette comme un montant exact, ni la date d'un
  site de suivi comme la date de la transaction.
- Il ne place jamais d'ordre et ne copie jamais de transactions sur options.
- Il n'automatise jamais l'accord du Sénat ni aucune connexion.

## Sécurité

- Outil pédagogique, pas un conseil financier. Rien dans ce pack ne recommande
  d'acheter ou de vendre quoi que ce soit.
- Paper trading (simulation) par défaut (`"paper": true` dans
  `trader/config.json`).
- Rien ne place d'ordre sauf `/trader-broker`, et seulement après que
  `/trader-risk` a validé l'ordre ET que l'utilisateur a tapé un « oui » explicite
  pour cet ordre dans le chat, ET que l'outil du courtier est réglé sur "Needs
  approval" dans Claude (Customize > Connectors > tool permissions) pour que la
  carte "Allow once / Deny" de Claude apparaisse aussi. Jamais "Always allow"
  sur un outil d'ordre.
- Pas d'options, de marge, de vente à découvert ni de levier, sauf si la config
  le permet et que l'utilisateur le confirme.
- Les transactions du Congrès sont des déclarations PUBLIQUES déposées jusqu'à
  45 jours après la transaction (STOCK Act). Ce skill les lit vite ; il n'a
  aucune information privilégiée, et il le dit.
