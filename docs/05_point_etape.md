# EGB Dashboard — Point d'étape et reprise

État au 1er décembre 2026, fin de soirée. Ce document remplace le point d'étape du 25 novembre.

Site : https://arthurmarc1102-droid.github.io/egb-dashboard/ — dépôt : `arthurmarc1102-droid/egb-dashboard` (public).

## 1. Ce qui est en ligne

18 écrans dans 5 espaces, en anglais. Mise à jour automatique chaque jour ouvré (vers 19 h 17 et 6 h 23 UTC) et à chaque envoi de code. Un passage dure 7 à 9 minutes.

| Espace | Écrans |
|---|---|
| Brief | note du jour écrite par la page, plus forts mouvements, z-scores extrêmes, futures, adjudications, titres |
| Markets | Monitor, Curves, Policy rates, Short rates, Inflation |
| Relative value | RV screen, **Bonds** (nouveau), Builder, Analysis, PCA & carry, Backtest |
| Futures & supply | Futures, Options, Auctions, Eurosystem |
| News & sources | News & calendar, Sources & methods |

## 2. Ce qui a été fait le 1er décembre

Journée : futures (10 contrats, taux implicites, roll), options (volatilité implicite, smile), inflation allemande, taux courts (décisions BCE, swaps €STR calculés), bons du Trésor, courbes zone euro de la BCE, autres marchés, Eurosystème. Détail dans le journal (`03_architecture_plan.md`).

Soirée et nuit :

1. **Relecture indépendante de tout le site** par un agent qui n'avait pas vu la construction. Aucune formule fausse. 7 points sérieux et 10 points moyens de présentation, tous corrigés sauf ce qui dépend d'Arthur (section 4). Tableau des corrections dans le journal.
2. **Base et portage au bon taux de financement** : base nette et repo implicite financés jusqu'à la livraison au taux €STR à terme (futures datés BCE), coupon réinvesti ; portage financé au swap €STR de l'horizon.
3. **Taux allemands à 4 décimales** au lieu de 2, recalculés à partir des paramètres de courbe publiés par la Bundesbank ; chaque valeur est gardée seulement si elle s'arrondit au chiffre publié (45 225 valeurs depuis 2015).
4. **France en clôture** (rendement benchmark, Riksbank) à côté du TEC : spread France–Allemagne clôture contre clôture, une seule source.
5. **Chaque spread prend la jambe allemande de la même heure** : mesuré, le Portugal est une clôture (corrélation 0,82 avec l'allemand de clôture, 0,49 avec la courbe de midi).
6. **Écran Bonds** : chaque obligation allemande (67 titres) contre la courbe Bundesbank du même jour. Écart moyen +0,05 pb, écart quadratique 2,8 pb : la méthode est juste sur toute la courbe. Historique de 250 jours, z-score, spread entre deux titres, CTD signalés. Les écarts sont aussi dans l'écran RV et les backtests.
7. **La courbe allemande jugée par ses propres obligations** : 13 jours sur 2 821 depuis 2015 où la courbe publiée est loin de ses obligations (dont les 27, 28 août et 1er septembre 2026 : 8,5 pb). Ces jours sont retirés des taux allemands. Le spread France–Allemagne lisait 9 pb de trop ces jours-là.
8. **Taux à terme allemands** (1y1y, 2y1y, 5y5y, 10y10y) et taux zéro-coupon, à partir des paramètres de la Bundesbank, à côté des mêmes taux de la courbe AAA de la BCE.
9. Une ligne « Bonds » dans le Brief : l'obligation allemande la plus chère, la moins chère, et la plus inhabituelle par rapport à son propre historique.
10. 8 valeurs néerlandaises aberrantes écartées par une règle écrite.

## 3. Vérifié / non vérifié

Vérifié à chaque passage (résultat dans `data/raw/verify.txt`) : 19 contrôles de données, 142 contrôles de la page dans un navigateur (1440 px et 390 px), 795 chiffres de la page comparés à un calcul Python indépendant, 0 écart.

Non vérifié, à savoir :

- Les autorisations d'Euronext (TEC) et de Deutsche Börse (Eurex) : Arthur indique les avoir, Claude ne les a pas vues. La page écrit « selon le propriétaire du site ».
- Options et futures de taux courts Eurex (ajoutés le 1er décembre) : la page écrit « à confirmer » pour leur autorisation.
- Les swaps sont calculés à partir des futures, pas cotés. Les volatilités implicites sont calculées, sans cotation gratuite pour comparer.
- Les taux sont des fixings de milieu de journée (sauf Portugal, Pays-Bas, France en clôture) : un mouvement de l'après-midi n'apparaît que le lendemain.
- Avant juin 2022, la courbe allemande est jugée sur moins d'obligations (12 un jour médian, prix pied de coupon seulement) ; les jours de 2015 à 2017 qui ont moins de 8 titres ne sont pas jugés.
- Résultats d'adjudication français : figés au 19 novembre (le site de l'AFT refuse les scripts ; la page le dit en tête du tableau).
- Pas de taux italien ou autrichien quotidien : cherché de nouveau à la BCE le 1er décembre (jeux `FM`, `IRS`, `YC`), rien.

## 4. Décisions à prendre (Arthur)

1. **Outil personnel ou vitrine publique ?** Le site est techniquement public. Pour le montrer à des desks, les points 2 à 4 comptent.
2. **Périmètre des autorisations Eurex** : couvrent-elles les options et les futures de taux courts ? Si oui, me le dire et je remets la mention ; sinon, demander l'extension ou retirer ces deux écrans.
3. **Données d'origine LSEG** redistribuées par la Banco de Portugal et la Riksbank (Portugal, Pays-Bas, France en clôture, Finlande, États-Unis, Royaume-Uni, Japon) : les garder dans une version publique ou non.
4. **Banca d'Italia** : envoyer la demande d'autorisation pour la courbe italienne quotidienne (statistiche@bancaditalia.it). C'est le manque le plus visible pour un desk EGB.
5. **Pied de page** « Built by Arthur Marc » : garder, ajouter LinkedIn, ou retirer.
6. **Clé FRED** gratuite : permettrait un contrôle quotidien des taux américains.
7. **AFT** : demander un accès ou un fichier pour les résultats d'adjudication français ; sinon je peux les relire à la main quand tu es là pour approuver la lecture de la page.

## 5. Pour reprendre le travail

- Sources de la page : `src/` ; `python3 build.py` produit `index.html`. Pipeline : `pipeline/update.py` et un module par section ; contrôles : `pipeline/verify*.py`, `pipeline/page_check.mjs`, `tests/`.
- La machine de travail de Claude n'atteint pas les sites de données : tout test de téléchargement passe par `pipeline/probe.py`, exécuté sur GitHub (`probe/report.md`).
- Un envoi de code déclenche un passage complet ; si un contrôle du cœur échoue, rien n'est publié ; si un fichier optionnel échoue, lui seul est retiré.
- Journal détaillé, formules, architecture : `03_architecture_plan.md`. Audit des sources et tests réels : `02_audit_sources.md`. Recoupements avec la presse et des sources officielles : `04_recoupements.md`.

## 6. Idées suivantes, par utilité

1. Courbe italienne quotidienne (dépend de l'autorisation de la Banca d'Italia).
2. Résultats d'adjudication français, concession avant adjudication (écart du titre à la courbe dans les jours qui précèdent : possible pour l'Allemagne avec l'écran Bonds).
3. Historique plus long des écarts obligation par obligation (250 jours aujourd'hui).
4. Obligations indexées françaises et italiennes : pas de prix gratuit.
