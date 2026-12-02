# EGB Dashboard — Architecture, plan et journal

Mis à jour le 1er décembre 2026 (nuit).

## 1. Ce qui existe aujourd'hui

Un site public, hébergé gratuitement sur GitHub Pages : https://arthurmarc1102-droid.github.io/egb-dashboard/ . Les données sont mises à jour chaque jour ouvré par GitHub Actions, avec un historique depuis janvier 2015. L'ancien artefact Claude (instantané du 20/11/2026) n'est plus mis à jour.

**Autorisations.** Arthur indique (20/11/2026) avoir obtenu les autorisations écrites d'Euronext Paris (indices TEC) et de Deutsche Börse (Eurex). Ces accords n'ont pas été vus par Claude. La page écrit donc « selon le propriétaire du site » pour les futures et le TEC, et « à confirmer » pour les fichiers Eurex ajoutés le 01/12 (options, futures de taux courts). Leurs conditions exactes (mention à afficher, délai, périmètre) restent à reporter sur la page.

Au 1er décembre 2026, la page s'ouvre sur le **Brief** et range **18 écrans dans 5 espaces**, en anglais :

| Espace | Écrans | Contenu |
|---|---|---|
| Brief | Brief | Note du jour écrite par la page à partir des données, courbes au dernier fixing, plus forts mouvements, z-scores extrêmes, prochains événements, futures, dernières adjudications, titres |
| Markets | Monitor, Curves, Policy rates, Short rates, Inflation | Taux et spreads par pays (6 pays en quotidien), rendements benchmark de clôture (France, Finlande, États-Unis, Royaume-Uni, Japon), courbes zone euro de la BCE (AAA et tous émetteurs), €STR et taux BCE, décisions BCE dans les prix, courbe de swaps €STR calculée, swap spreads, bons du Trésor contre swaps, obligations allemandes indexées (taux réels, points morts) |
| Relative value | RV screen, Bonds, Builder, Analysis, PCA & carry, Backtest | Toutes les structures avec z-score et percentile (y compris futures, swaps, inflation, zone euro, autres marchés), obligations allemandes une par une contre la courbe Bundesbank (rich/cheap par ISIN, spread entre deux titres), structures sur mesure, régressions, ACP, carry et roll-down, rich/cheap, backtests |
| Futures & supply | Futures, Options, Auctions, Eurosystem | 10 futures Eurex (cours, paniers, base, repo implicite, CTD, taux implicites, roll), options (volatilité implicite, smile, risk reversal), adjudications, détentions de l'Eurosystème par pays (PSPP, PEPP) |
| News & sources | News & calendar, Sources & methods | Titres officiels (7 flux), calendrier, taux BCE ; statut de chaque source, méthodes, limites connues |

Filtres communs : pays, fenêtre de z-score (1, 3, 6, 12, 24 mois), période des graphiques (avec plage libre). Sur téléphone, les cinq espaces sont dans une barre fixe en bas de l'écran et les filtres se replient dans un bouton.

## 2. Architecture

```
index.html            interface + moteur de calcul (HTML, CSS, JavaScript, graphiques D3)
data/market.json      taux quotidiens par pays et maturité, 10 ans mensuel, €STR
data/futures.json     Eurex : 10 futures, paniers, base, CTD, taux implicites, roll
data/options.json     options sur futures : volatilités implicites, smile, historique
data/inflation.json   obligations allemandes indexées : taux réels, points morts, IPCH hors tabac
data/stir.json        futures de taux courts : décisions BCE, swaps €STR, swap spreads
data/bills.json       bons du Trésor belges et espagnols contre les swaps
data/eacurve.json     courbes zone euro de la BCE (AAA, tous émetteurs) ; taux zéro-coupon et à terme allemands
data/world.json       rendements benchmark de clôture : France, Finlande, États-Unis, Royaume-Uni, Japon (5 et 10 ans)
data/bonds.json       obligations allemandes une par une : rendement publié, rendement sur la courbe, écart, historique
data/eurosystem.json  détentions de l'Eurosystème par pays et par mois
data/auctions.json    résultats et calendrier des adjudications
data/news.json        titres et liens
data/events.json      calendrier, taux directeurs BCE
data/sources.json     statut de chaque source, méthodes, limites
data/raw/             archives (Eurex, Riksbank, fichiers BCE, paramètres et taux publiés de la Bundesbank, prix par titre) et journaux du dernier passage
vendor/               bibliothèque D3 servie par le site (le CDN ne sert plus que de secours)
```

Sources de la page dans `src/` : `index.html` (gabarit), `style.css`, `app.js` (moteur et écrans), `home.js` (Brief), `lab.js` (builder, ACP, carry, backtests), `options.js`, `inflation.js`, `stir.js`, `eurosystem.js`, `world.js`, `bonds.js`. `python3 build.py` les assemble en un seul `index.html`.

Pipeline dans `pipeline/` : `update.py` (cœur : taux, futures, actualités), un module par section optionnelle (`options.py`, `inflation.py`, `stir.py`, `bills.py`, `eurosystem.py`, `world.py`, `eacurve.py`, `bonds.py`), `auctions.py`, `sources.py`, et pour chaque module un contrôle indépendant `verify_*.py`. `probe.py` sert à tester un téléchargement sur GitHub avant d'utiliser une source.

**Sections optionnelles.** Chaque fichier optionnel est vérifié à part. Si un de ses contrôles échoue, seul ce fichier est retiré (le précédent est remis), l'écran correspondant disparaît ou garde les données de la veille, et le reste est publié. Un échec du cœur bloque toute la publication ; le retard d'un pays autre que l'Allemagne et la France ne la bloque plus (la date de sa dernière valeur est affichée sur ses lignes).

Trois choix à retenir :

1. **Deux lieux de calcul.** Le navigateur calcule, à partir des taux quotidiens : spreads, pentes, butterflies, boxes, z-scores, percentiles, régressions, corrélations, ACP, backtests. Le script quotidien calcule ce qui demande des prix ou des paramètres : taux allemands à 4 décimales, taux implicites des futures, base et repo implicite, volatilités, swaps, points morts, courbes zone euro, écart de chaque obligation allemande à la courbe ; un second calcul indépendant les refait avant publication.
2. **Aucun appel de données à un site externe depuis la page** (elle ne charge ailleurs que les polices, sur Google Fonts ; D3 est servi par le site). Les en-têtes CORS n'ont pas pu être testés, et un artefact Claude ne peut pas appeler de site externe. Le script quotidien télécharge, la page lit des fichiers statiques.
3. **La page et les données sont séparées.** Mettre à jour le dashboard, c'est remplacer les fichiers `data/`. Supprimer `data/futures.json` fait disparaître l'onglet Futures. 

Format d'une série dans `market.json` :
```json
{"id": "DE_10Y", "group": "yield", "country": "DE", "tenor": 10, "unit": "pct",
 "decimals": 3, "source": "bbk_curve", "dates": ["2025-08-01", "..."], "values": [2.7184, "..."]}
```
Groupes : `yield` (quotidien, par pays et maturité), `yield_m` (10 ans mensuel par pays), `mm` (taux courts). La page construit seule toutes les structures que les séries chargées permettent : ajouter un pays ou une maturité ne demande aucun changement de code.

## 3. Formules

| Mesure | Définition |
|---|---|
| Spread | taux du pays moins taux allemand à la même maturité, en pb |
| Pente | taux long moins taux court, en pb |
| Butterfly | 2 × corps moins les deux ailes, en pb |
| Box | pente du pays moins pente allemande, en pb |
| Z-score | (dernier niveau − moyenne) / écart-type d'échantillon, sur la fenêtre choisie, dernier jour inclus ; exige 90 % de la fenêtre |
| Percentile | part de la fenêtre sous le dernier niveau |
| Régression | moindres carrés sur les variations quotidiennes en pb, sur les jours communs |
| Rendement approché | −duration modifiée × variation de taux + portage du taux ; duration d'une obligation au pair à coupon annuel ; ni roll-down ni convexité |
| Base brute | prix pied de coupon − facteur de conversion × cours du future |
| Repo implicite | taux r tel que (prix + coupon couru) × (1 + r × j1/360) = future × facteur + coupon couru à la livraison + coupon payé en route × (1 + r × j2/360) ; non affiché dans les 17 jours avant la livraison |
| Base nette | base brute − portage ; portage = revenu de coupon (exact/exact) − financement du prix coupon couru inclus au taux €STR à terme jusqu'à la livraison (futures datés BCE), pas à un taux de repo |
| CTD | obligation au repo implicite le plus élevé |
| Taux implicite d'un future | plus bas des taux à terme des obligations du panier au prix de facturation (cours × facteur) à la date de livraison |
| Roll | part de la position ouverte du mois suivant dans les deux mois ; écart de prix échéance proche moins suivante |
| Volatilité implicite | Black-76 sans actualisation (prime payée comme un future) ; forward par la parité call-put ; ATM, 25 delta, risk reversal, butterfly ; vol de taux = vol de prix × prix / DV01 |
| Point mort d'inflation | taux nominal de l'obligation comparable moins taux réel de l'indexée |
| Décision BCE dans les prix | niveau au jour le jour de la période de réserves qui suit la réunion moins celui de la période d'avant (futures datés BCE) |
| Swap €STR | chaîne des futures €STR 3 mois en facteurs d'actualisation, correction de convexité (Ho-Lee), taux au pair annuel ; sous un an, taux simple sur le chemin au jour le jour |
| Yield to swap, spread de bon | taux de l'obligation moins taux de swap de même maturité ramené en base obligataire (× 365/360) ; positif = l'obligation rapporte plus que le swap. Bon : taux du bon moins taux simple du swap |
| Portage (tableau carry) | (taux − financement) × horizon / duration restante à l'horizon ; financement = swap €STR de l'horizon en base obligataire |
| Courbes BCE | taux au pair à coupon annuel et taux à terme calculés à partir des 6 paramètres de Svensson publiés |
| Taux allemand au pair (4 décimales) | (1 − d(T)) / (d(1) + … + d(T)), d(t) = (1 + z(t))^−t, z = taux zéro-coupon de la courbe Bundesbank (6 paramètres, capitalisation annuelle) ; gardé si l'arrondi égale le chiffre publié |
| Taux à terme allemand | (d(s) / d(s + a))^(1/a) − 1 |
| Écart d'une obligation à la courbe | rendement publié − rendement du prix obtenu en actualisant ses flux sur la courbe du jour, en pb ; positif = bon marché |
| Jour de courbe écarté | au moins 8 obligations, et écart moyen au-delà de 3 pb ou écart quadratique au-delà de 7 pb |

Couleurs : rouge = taux plus haut, spread plus large, niveau bon marché (cheap) ; bleu = l'inverse (rich). Une couleur fixe par pays.

Contrôle fait le 19/11 : niveaux, variations, z-scores, percentiles, bêta et R² recalculés en Python indépendamment de la page, résultats identiques. Coupon couru et rendement des obligations allemandes recalculés à partir du prix : identiques à la source pour 12 titres sur 16 (les 4 autres ont un premier coupon long).

## 4. Comment les données de l'instantané ont été chargées

L'environnement de travail ne peut pas télécharger de fichiers sur les sites de données. Chaque série a donc été lue par un outil de lecture web, **deux fois, par deux agents indépendants avec un découpage différent**, puis comparée valeur par valeur. Seules les valeurs identiques dans les deux lectures sont gardées.

| Donnée | Valeurs | Écarts entre les deux lectures |
|---|---|---|
| Courbe allemande, 9 maturités, 331 jours | 2 979 | 0 |
| €STR, 332 jours | 332 | 0 |
| Courbe française TEC, export, 10 maturités, 331 jours | 3 310 | 0 |
| Courbe française TEC, page du 18/11/2026, deux derniers jours | 20 | 0 |
| Taux espagnols 3, 5, 10, 15 ans, 34 jours | 136 | 0 |
| 10 ans mensuel, 8 pays, 36 mois | 288 | 0 sur les 84 points relus |
| Cours de compensation Eurex, 6 contrats | 18 | 0 |

Contrôle supplémentaire pour la France : 296 valeurs sur 33 jours comparées aux pages quotidiennes de la Banque de France, une publication distincte de l'export. Aucun écart. Les jours qui paraissaient anormaux (début octobre 2026, 9 mars 2026, fin décembre 2025) y figurent à l'identique : ils viennent de la publication, pas de la lecture. Ils sont gardés tels quels et décrits dans l'onglet Sources.

Ce chargement initial a été fait à la main, une fois. Depuis le 20/11/2026 tout passe par `pipeline/update.py` et ses modules (section 2) ; l'instantané relu deux fois est gardé dans `data/checks/` et chaque passage s'y compare.

## 5. Hébergement et mise à jour (en place depuis le 20/11/2026)

- Dépôt GitHub public `arthurmarc1102-droid/egb-dashboard`. GitHub Pages sert `index.html` et `data/`. Coût : zéro.
- GitHub Actions (`.github/workflows/update.yml`) lance le pipeline chaque jour ouvré vers 19 h 17 et 6 h 23 UTC, et à chaque envoi de code : téléchargement, contrôles des données, contrôle de la page dans un navigateur, comparaison avec les calculs Python indépendants, puis publication. Un passage dure 7 à 9 minutes.
- Le dépôt sert aussi d'archive. C'est nécessaire : Eurex ne sert qu'environ 44 séances, les flux d'actualités 10 à 20 éléments, les paniers livrables ne sont pas historisés.
- `.github/workflows/probe.yml` lance `pipeline/probe.py` : un test de téléchargement, dont le rapport est écrit dans `probe/report.md`. Toute nouvelle source passe par là avant d'être utilisée.

## 6. Où en est le plan en 3 versions

### v1 — courbes, spreads, z-scores, adjudications : fait
- 7 pays en quotidien depuis 2015 : Allemagne (15 maturités, 4 décimales recalculées à partir des paramètres de la Bundesbank), France (TEC, 10 maturités, et rendement benchmark de clôture à 5 et 10 ans), Italie (BTP benchmark de la Banca d'Italia à 3, 5, 10 et 30 ans, fichier mensuel, depuis le 02/12/2026), Espagne, Belgique (1 à 30 ans), Portugal (2 à 10 ans), Pays-Bas (5 et 10 ans). Autriche : moyenne mensuelle seulement.
- Chaque spread utilise la jambe allemande prise à la même heure que le pays : courbe Bundesbank (midi) pour la France, l'Italie, l'Espagne et la Belgique ; clôture pour le Portugal (5 et 10 ans) et les Pays-Bas.
- Adjudications : Allemagne, Espagne, Italie automatiques ; France figée au 19/11 (site de l'AFT fermé aux scripts).
- Manque : les derniers jours italiens (la Banca d'Italia publie une fois par mois : les futures BTP les couvrent), l'Autriche (aucune série quotidienne par maturité), l'historique des adjudications françaises.

### v2 — futures et options : fait
- 10 futures Eurex : Schatz, Bobl, Bund, Buxl, OAT, BTP court, moyen et long, Bono, obligations UE. Base, repo implicite et CTD pour les contrats allemands (seuls à avoir un prix par obligation gratuit). Taux implicites et spreads pour tous ; roll.
- Options sur les 6 futures principaux : volatilité à la monnaie, smile, risk reversal et butterfly 25 delta, historique.
- Manque : prix par obligation pour les paniers français, italiens et espagnols (aucune source gratuite réutilisable) ; future OAT moyen terme (page de statistiques introuvable) ; un taux de repo (le financement est au taux €STR à terme tiré des futures datés BCE, pas à un repo).

### v3 — analyse avancée : fait pour l'essentiel
- Carry et roll-down, ACP, backtests, rich/cheap de la courbe : faits le 21/11. Rich/cheap titre par titre pour l'Allemagne (écran Bonds) : fait le 01/12.
- Inflation : obligations allemandes indexées (taux réels, points morts). Manque : OATi, OAT€i, BTP€i (pas de prix gratuit).
- Taux courts : décisions BCE dans les prix, swaps €STR calculés (1 mois à 5 ans), swap spreads, bons belges et espagnols contre swaps. Les fixings Euribor ne sont pas affichés (licence EMMI). Pas de swaps cotés.
- Ajouts hors plan : courbes zone euro de la BCE, taux à terme allemands, rendements de clôture (France, Finlande, États-Unis, Royaume-Uni, Japon), détentions de l'Eurosystème, contrôle quotidien de la courbe allemande par ses obligations.

## 7. Décisions à prendre (Arthur)

1. **Outil personnel ou vitrine publique.** Le site est public aujourd'hui. Pour une vitrine montrée à des desks, les points 2 à 4 comptent.
2. **Autorisations Euronext et Eurex** : Arthur indique les avoir ; Claude ne les a pas vues. Reporter sur la page leurs conditions exactes (mention, délai, périmètre : les options et les futures de taux courts sont-ils couverts ?).
3. **Séries d'origine LSEG** (Portugal, Pays-Bas, France en clôture, Finlande, États-Unis, Royaume-Uni, Japon), redistribuées par la Banco de Portugal et la Riksbank : les garder ou non dans une version publique.
4. **Banca d'Italia** : la courbe est chargée depuis le 02/12/2026 sur la base de ses conditions pour les statistiques (source citée, chiffres inchangés). Reste à confirmer, par un courriel à statistiche@bancaditalia.it, que des élaborations sur des prix MTS en font partie.
5. **Nom affiché** : le pied de page indique « Built by Arthur Marc » avec un lien vers le dépôt. À confirmer (ajouter LinkedIn, ou retirer).
6. **Clé FRED** (gratuite) : si Arthur en crée une, le contrôle des taux américains contre la Fed devient quotidien.
7. **AFT** : demander un accès ou un fichier pour les résultats d'adjudication français.

## 8. Journal

**19/11/2026**
- Cadrage : 45 questions, réponses orales, résumé validé. Cahier des charges enregistré dans le projet.
- Audit des sources par 6 agents en parallèle (voir « Audit des sources »).
- Constat : l'environnement Claude ne peut ni télécharger sur les sites de données, ni les appeler depuis un artefact. Décision : page statique + fichiers JSON, pipeline à faire tourner sur GitHub Actions.
- Page construite et testée (ordinateur et téléphone) d'abord avec des données de test, jamais publiées.
- Données réelles chargées par double lecture indépendante ; aucun écart.
- Constat de l'audit : Allemagne et Espagne ont une source quotidienne officielle republiable ; la France en a une (TEC) réservée à l'usage personnel ; rien de vérifié pour l'Italie ; Eurex réservé à l'usage personnel.
- Décision d'Arthur : charger la courbe française pour un usage personnel. L'artefact devient une version privée, marquée comme telle.
- Onglet Futures construit avec base, repo implicite et CTD pour les contrats allemands, marqué privé.
- Artefact publié en privé (11 h 20 UTC), puis mis à jour avec la France.
- Rapports des deux agents de lecture des indices TEC (vers 11 h 40 UTC) : fichiers identiques, mais plusieurs jours atypiques signalés. Contrôle sur les pages quotidiennes de la Banque de France : 296 valeurs, 0 écart ; les jours atypiques sont dans la publication. Effet mesuré sur les z-scores : 0,13 au plus.
- France portée au 18/11/2026 à partir de la page du jour (deux lectures), l'export s'arrêtant au 17/11. Allemagne et France sont maintenant à la même date. Spread 10 ans France–Allemagne au 18/11 : 142,6 pb.
- Conditions d'utilisation des indices TEC relues sur la page du 18/11/2026 ; adresse de contact Euronext trouvée. Notes ajoutées dans l'onglet Sources. Artefact republié (11 h 51 UTC).

**20/11/2026**
- Arthur : « j'ai toutes les autorisations ». Option `--authorised` ajoutée aux scripts ; mentions « version privée » retirées de la page, de l'onglet Futures et des sources ; mentions d'autorisation ajoutées. Artefact republié (16 h 43 UTC).
- GitHub toujours non connecté à Claude : pas encore de mise à jour quotidienne ni de dépôt.
- Dépôt GitHub public créé : `arthurmarc1102-droid/egb-dashboard`. Page, données, scripts et docs poussés ; GitHub Pages activé (branche `main`, racine). Lien public : https://arthurmarc1102-droid.github.io/egb-dashboard/ (page testée dans Chrome, données chargées).
- Reste : scripts de téléchargement quotidien (`pipeline/`) et GitHub Actions. Le dépôt ne contient pas les lectures brutes (`staging/`), seulement les fichiers JSON publiés.
- Pipeline quotidien en place (`pipeline/update.py`, GitHub Actions, en semaine vers 19 h 17 et 6 h 23 UTC). Premier vrai test de téléchargement : les 13 sources répondent (HTTP 200) depuis GitHub.
- Historique chargé depuis janvier 2015 : Allemagne 3 018 jours, France 3 042, Espagne environ 3 000 (15 ans : 2 449), €STR depuis octobre 2019, 10 ans mensuel 8 pays depuis 2015.
- Contrôle contre l'instantané lu deux fois du 19/11 : 6 723 valeurs communes, 0 écart. Cours Eurex du 18/11 archivés : 12 sur 12 identiques à la lecture du 19/11.
- Une valeur écartée comme erreur de publication : Espagne 5 ans le 08/07/2016 (1,75 % entre 0,23 et 0,24). Règle : saut isolé de 75 pb ou plus dans les deux sens. Chaque cas est listé dans `data/raw/update_log.txt`.
- Eurex : archive quotidienne dans `data/raw/eurex_settle.csv` (37 séances récupérées, du 30/09 au 19/11/2026) ; paniers et CTD recalculés chaque jour.
- Pas encore automatisés : adjudications, calendrier.
- Adjudications automatisées : Allemagne (classeurs Finanzagentur, 1 044 adjudications depuis 2015, calendrier), Espagne (pages du Tesoro, calendrier), Italie (60 PDF de résultats du MEF). France : le site de l'AFT bloque les scripts (protection anti-robots, HTTP 403), non contourné ; résultats du 19/11 gardés, dates par la règle AFT. Conditions de réutilisation du MEF non trouvées (page 404).
- Calendrier automatisé : réunions BCE (17 à venir), taux directeurs BCE (12 changements), publications Eurostat (indicateurs euro, 75 jours).
- Contrôles : 61 chiffres d'adjudication et les taux BCE comparés à la lecture du 19/11, 0 écart. Écran RV recalculé en Python sur les 4 fenêtres : 268 lignes, 0 écart. Futures : 47 obligations, facteurs de conversion, base brute et CTD, 0 écart.
- Chaque passage est vérifié avant publication (`pipeline/verify.py`, `pipeline/page_check.mjs` dans un navigateur sans écran, ordinateur et téléphone). Si un contrôle échoue, les données ne sont pas publiées, GitHub envoie un e-mail et les journaux sont dans `data/raw/`.

**21/11/2026**
- Plus de maturités : Allemagne 1 à 10 ans chaque année, puis 12, 15, 20, 25 et 30 ans (15 maturités) ; France TEC 25 ans ajouté (10 maturités).
- Nouveaux onglets : Builder (structure pondérée quelconque, jusqu'à 8 jambes, poids bêta, sauvegarde dans le navigateur, lien de partage ; tableau de bord des structures ; workbench jusqu'à 8 séries en niveau, variation ou z-score), PCA & carry (ACP sur fenêtre au choix, trajectoires des facteurs, rich/cheap à 3 facteurs, fly neutre aux 2 premiers facteurs, carry et roll-down 1M à 1Y, trades de courbe et de spread, courbe Nelson-Siegel ajustée et résidus), Backtest (z-score, retour à la moyenne ou tendance, achat/vente, seuils, stop, durée max, coûts, exécution à la clôture suivante, dates ; P&L, trades, grille de sensibilité, scan de toutes les structures).
- Plage de dates libre (Custom), fenêtre z 2 ans, export CSV sur tous les graphiques et tableaux.
- Vérifications : 204 chiffres de la page (4 backtests dont une structure perso, ACP DE 1 an et FR 2 ans, Nelson-Siegel, carry et roll-down) recalculés par une implémentation Python indépendante (numpy) : 0 écart. Contrôle navigateur étendu aux interactions (construire, sauvegarder, retrouver dans l'écran RV, backtester, scanner, télécharger un CSV, plage 2022, workbench). Les deux tournent à chaque mise à jour.

**25/11/2026 — refonte de l'interface (brief 04)**
- Navigation : 13 écrans rangés dans 5 espaces (Brief, Markets, Relative value, Futures & supply, News & sources). Les anciennes adresses (`#rv`, `#builder/s=…`) marchent toujours ; une adresse sans écran ouvre le Brief. Renommés : Blotter → News & calendar, Sources → Sources & methods.
- Brief : note du jour écrite par la page à chaque chargement, avec des règles fixes listées dans Sources & methods : mouvement du jour (bull ou bear, steepening ou flattening, twist, parallèle), spreads à l'Allemagne avec z-score, 5s30s et fly, niveau le plus tendu, future Bund et CTD, prochain événement. Chaque mot dépend d'un chiffre chargé. Si la courbe d'un pays est en retard sur la date de la page, la phrase le dit (« Data to 20 Nov »). Quand le 2 ans et le 10 ans n'ont pas bougé, la phrase donne les faits sans qualifier toute la courbe.
- Courbes au dernier fixing : chaque point du graphique est à la verticale de sa colonne dans le tableau (niveaux et variations sur 1 jour, 1 semaine, 1 mois, depuis le début de l'année).
- Plus forts mouvements : variation du jour divisée par l'écart-type des variations quotidiennes sur la fenêtre ; une ligne par famille (pays et type de structure).
- Identité : fond sombre unique, interface en encre neutre, couleur réservée aux données (rouge = taux plus haut, spread plus large, niveau moins cher ; bleu = l'inverse ; une couleur par pays). Deux voix : Newsreader (serif) pour le seul titre de la note, IBM Plex Sans Condensed pour les données.
- Téléphone : espaces dans une barre fixe en bas, filtres repliés dans un bouton (avec la légende des couleurs), panneaux bord à bord, tableau des sources en fiches, étiquettes de maturité allégées sur les graphiques étroits.
- États : écran d'erreur avec remise à zéro des réglages, message si les données ne se chargent pas, états vides explicites, focus clavier visible, lien d'évitement, animations coupées si le système le demande.
- Partage : balises Open Graph, icône, image `preview.png` (le Brief en 1200 × 630).
- Vérifications avant l'envoi : `pipeline/check_home.py` réécrit le Brief en Python, sans reprendre le code de la page ; comparaison mot pour mot (351 éléments avec le réglage par défaut, 0 écart ; 4 autres réglages de pays et de fenêtre, 0 écart). Contrôle navigateur réécrit pour la nouvelle navigation : 13 écrans à 1440 px et 390 px, aucun débordement horizontal, alignement graphique / tableau, builder, backtest, CSV, plage libre, bouton retour. Largeurs de 360 à 1200 px testées en local avec les vraies polices : aucun débordement. États testés : un seul pays, pays sans données quotidiennes, anciens réglages enregistrés, réglages cassés, fichier de données absent, navigation au clavier.

**26/11/2026 — trois pays de plus**
- Belgique : taux quotidiens des OLO de 1 à 30 ans (Banque nationale de Belgique, depuis 2015).
- Portugal : 2 à 10 ans (Banco de Portugal ; données d'origine LSEG, fichier rafraîchi une fois par semaine).
- Pays-Bas : 5 et 10 ans (Riksbank ; données d'origine LSEG). Le spread néerlandais est calculé contre le rendement allemand de la même source.
- Cherché sans succès : Autriche, Italie, Irlande, Finlande, Grèce en quotidien officiel par maturité. La Banca d'Italia demande une autorisation écrite.

**01/12/2026 — « fais tout ce qu'il reste à faire »**

Matin et après-midi :
- Futures : historique de la base (CTD, base brute, base nette, repo implicite) à chaque date archivée depuis le 30/09 ; taux implicites des futures et spreads entre futures, d'où la seule série italienne quotidienne du site ; DV01 du future.
- Options sur futures (Schatz, Bobl, Bund, Buxl, OAT, BTP) : volatilité implicite Black-76, smile par prix d'exercice et par delta, risk reversal et butterfly 25 delta, volatilité de taux en pb, historique. Archive de 44 séances. Second calcul indépendant : 617 volatilités à 0,0005 point près.
- Inflation : trois obligations allemandes indexées (2030, 2033, 2046), taux réels, points morts, ratio d'indexation, IPCH hors tabac (Eurostat).
- Autriche : le service de données de l'OeNB répond, mais ne donne qu'une moyenne lissée toutes maturités. Non chargée, raison écrite dans Sources.
- Taux courts : futures datés BCE (décisions dans les prix), futures €STR 3 mois (courbe de swaps 1 à 5 ans avec correction de convexité), futures Euribor (écart Euribor–€STR), swap spreads par pays. Conditions EMMI relues : les fixings Euribor ne sont pas affichés.

Soir (après « continue à fond, le plus complet possible, des sources, recoupe sur internet ») :
- Futures : 4 contrats de plus (BTP court, BTP moyen, Bono, obligations UE), soit 10. Coupons notionnels vérifiés par le calcul des facteurs de conversion (écart 0,0003 au plus). Un contrat de moins de 10 000 lots de position ouverte est affiché sur l'écran Futures seulement, avec une étiquette. Prix du Schatz et du BTP court à 3 décimales (pas de 0,005). Nouveau tableau du roll : part de la position ouverte déjà dans le mois suivant, écart de prix entre les deux mois.
- Eurosystème : détentions PSPP et PEPP par pays, variation mensuelle, baisse depuis le pic, maturité moyenne (deux fichiers BCE, 19 pays, depuis mars 2015). Sommes vérifiées, seconde lecture des fichiers.
- Actualités : 7 flux officiels au lieu de 3 (BCE presse, statistiques et blog, Bundesbank, Banco de España, Agence belge de la dette, Fed). 20 autres flux testés : absents, fermés aux scripts ou sans intérêt ici.
- Courbes zone euro de la BCE (AAA et tous émetteurs) : taux au pair à coupon annuel et taux à terme calculés à partir des paramètres de Svensson. La convention de la BCE (capitalisation continue, taux au pair en flux continu) a été trouvée en testant 5 conventions contre ses chiffres publiés ; écart 0,0000 pb.
- Autres marchés : Finlande 10 ans, États-Unis, Royaume-Uni, Japon 5 et 10 ans (Riksbank, données LSEG), spread à l'Allemagne sur la même source. Écart mesuré chaque jour contre la Bank of England et le ministère des Finances japonais.
- Taux de swap sous un an (1, 3, 6, 9 mois) et bons du Trésor belges et espagnols contre ces swaps.
- Recoupements avec la presse (clôtures des 18, 26 et 30 novembre, 1er décembre) : voir `docs/04_recoupements.md`. Deux enseignements écrits sur la page : les spreads du site sont environ 5 pb plus serrés que ceux de la presse (jambe allemande au pair, pas le Bund benchmark) ; les fixings de midi manquent les mouvements de l'après-midi.
- Sources testées et écartées : Trésor américain (introuvable par script), Fed (téléchargement vide), FRED (lecture par programme interdite sans clé), banques centrales de Finlande, d'Irlande, de Grèce (pages introuvables ou fermées), prix des bons allemands (clés non listables), future OAT moyen terme (identifiant introuvable).
- Relecture indépendante de tout le site par un agent : voir la suite du journal.
- État en fin de journée : 17 écrans, 0 contrôle en échec, 791 chiffres de la page identiques au calcul Python indépendant.

**01/12/2026, nuit — relecture indépendante et corrections**

Un agent qui n'avait pas vu la construction a relu tout le site (données, formules, page à 1440 et 390 px). Aucune formule fausse : tous les chiffres qu'il a recalculés tombent juste. Il a relevé 7 points sérieux de présentation et 10 points moyens. Ce qui a été corrigé :

| Constat | Correction |
|---|---|
| F1. Repo implicite et base nette : bruit entre un prix d'obligation de midi et un cours de compensation de 17 h 15, affiché sans avertissement, absurde près de la livraison | Repo implicite retiré du Brief ; masqué dans les 17 derniers jours avant livraison ; la page donne l'écart-type quotidien de la base nette et dit d'où il vient |
| F2. Financement au taux €STR du jour au lieu du taux à terme | Base : financement jusqu'à la livraison au chemin du taux au jour le jour dans les prix des futures datés BCE (déc. 2,446 %, mars 2,656 %), coupon réinvesti, revenu de coupon en exact/exact. Portage : financement au taux de swap €STR de l'horizon (1 mois à 1 an), ramené en base obligataire (× 365/360), duration restante à l'horizon |
| F3. Spreads qui mélangent des heures différentes | Mesuré sur 500 jours (corrélation des variations quotidiennes avec la courbe Bundesbank de midi / avec le rendement allemand de clôture de la Riksbank) : France 0,78 / 0,33, Belgique 0,71 / 0,58, Espagne 0,57 / 0,32, Portugal 0,49 / 0,82, Pays-Bas 0,46 / 0,96. Le Portugal est donc une clôture : son spread à 5 et 10 ans utilise désormais l'allemand de clôture. Une box prend ses deux jambes allemandes à la même source. La France est ajoutée en clôture (ci-dessous) |
| F4. Backtests : « sans anticipation » trop fort, scan qui classe des artefacts, mauvais points néerlandais | Formulation retirée ; avertissement quand la structure mélange deux fixings ou une source publiée en retard (Espagne 2 jours, Portugal 1 semaine) ; étiquette « two fixings » dans le scan ; 8 valeurs néerlandaises aberrantes écartées par une règle écrite (écart au rendement allemand de la même source qui saute de 12 pb ou plus pendant un ou deux jours puis revient), listées dans le journal du passage |
| F5. Tableau des sources plus large que son panneau | Remplacé par une liste ; les paires de panneaux trop étroites passent en pleine largeur entre 1181 et 1380 px ; nouveau contrôle : aucun tableau ne dépasse son panneau de plus de 200 px à 1440 px (la police de secours en ajoute jusqu'à 118) |
| F6. Textes périmés | Méthodes réécrites (ce qui est calculé par la page, ce qui l'est par le script) ; Italie : la source des adjudications est le Trésor (MEF), pas la Banca d'Italia ; note sur l'inversion 2 ans / 3 ans supprimée (978 jours, ce n'est pas une anomalie) ; décimales du TEC corrigées (3 jusqu'au 03/08/2020, 2 jusqu'au 24/07/2026, 3 depuis) ; chiffres d'octobre retirés du pied du tableau des futures |
| F7. Autorisations affirmées au-delà de ce qui a été dit | « Selon le propriétaire du site (20/11/2026) » pour les futures et le TEC ; options et futures de taux courts : « à confirmer » ; données d'origine LSEG : « affichées sur cette base, retirées sur demande » |
| M1. Swap spread : base de calcul et signe | Taux de swap × 365/360 avant la différence ; renommé « yield to swap » ; le signe est expliqué |
| M2. Papillons allemands sur une courbe arrondie au point de base | Taux allemands recalculés à 4 décimales à partir des paramètres de Svensson publiés par la Bundesbank (voir ci-dessous) |
| M3. Données anciennes présentées comme du jour | Date de la dernière valeur sur chaque ligne en retard (tableaux, échelle des courbes, spreads des autres marchés) |
| M5. En-tête « NaN » du backtest sur un historique trop court | Message clair, aucun chiffre |
| M6. Résultats d'adjudications français figés sous « Latest results » | Avertissement en tête du tableau, date du dernier résultat par émetteur, tableau à hauteur fixe |
| M7. D3 chargé depuis un CDN sans secours | D3 servi par le site (`vendor/`), le CDN en secours |
| M8. Une source secondaire en retard bloquait toute la publication | Retard d'un pays autre que l'Allemagne et la France : avertissement, le reste est publié |
| M9, M10, C1 | Libellés (tableau mensuel, long/short, onglet « Policy rates », années sur les axes), « Download tested » au lieu de « Verified », date de relecture de la liste au lieu de la date du passage |

**Taux allemands en pleine précision.** La Bundesbank publie ses taux au pair à 2 décimales, et les 6 paramètres de sa courbe chaque jour (série `BBSIS`, poste `ZST`, B0 à B3, T1, T2). Test du 01/12/2026 sur GitHub : le taux au pair d'une obligation à coupon annuel, calculé avec des taux zéro-coupon capitalisés annuellement, redonne les 1 055 valeurs publiées testées (211 jours, 1, 2, 5, 10, 30 ans) après arrondi ; en capitalisation continue, aucune. Le site garde donc la valeur recalculée (4 décimales en mémoire, 3 affichées) quand elle s'arrondit au chiffre publié, sinon le chiffre publié. Les deux archives (`data/raw/bbk_svensson.csv`, `data/raw/bbk_par_published.csv`) permettent au contrôle de tout refaire par une seconde méthode.

**France en clôture.** La Riksbank redistribue aussi le rendement benchmark français à 5 et 10 ans (origine LSEG). Ajouté à côté du TEC : le spread France–Allemagne y a ses deux jambes à la clôture et à la même source (136,0 pb le 30/11/2026, contre 134,1 pb pour TEC moins courbe Bundesbank et 139,1 pb dans la presse). Écart moyen au TEC 10 sur 250 jours : −0,3 pb, 20 pb au plus un jour donné (question d'heure).

**Obligations allemandes une par une (nouvel écran « Bonds »).** C'est le « rich/cheap par rapport à la courbe ajustée » du cahier des charges, au niveau du titre. Deux publications de la Bundesbank du même jour et de la même heure : le prix, le prix coupon couru inclus et le rendement de chaque titre (par ISIN), et les paramètres de sa courbe. Les flux du titre sont actualisés aux taux zéro-coupon de la courbe ; le rendement de ce prix est le rendement ajusté ; l'écart = rendement publié moins rendement ajusté, en pb (positif : le titre est bon marché). Liste des titres : résultats d'adjudication depuis 2015 et paniers Eurex, soit 67 lignes non échues le 01/12/2026.
- Premier coupon long : un titre allemand récent saute sa première date de coupon. Les conditions d'émission ne sont pas lues ; la première période est déduite du coupon couru publié, et retenue seulement si le rendement recalculé égale le rendement publié à 0,3 pb près. Test sur 25 titres et 47 jours : écart de 0,01 pb le 30/11, 0,2 pb au pire, 1 titre-jour écarté. Sans cette lecture, un Schatz émis en novembre sortait à 124 pb de la courbe.
- Résultat du test : écart quadratique moyen de 2,6 pb à la courbe ; le jumeau vert à 2 pb plus cher que son conventionnel ; le zéro-coupon août 2052 à −6,4 pb.
- Écran : nuage des écarts par maturité, tableau titre par titre (variation 1 jour et 1 semaine, z-score sur l'historique, CTD signalés), historique du titre choisi, spread entre deux titres. Les paniers de l'écran Futures affichent l'écart à la courbe de chaque titre livrable.
- Contrôle : second calcul indépendant (échéancier construit depuis la date de début d'intérêts, facteurs d'actualisation en exponentielle, rendements par Newton) ; 197 chiffres recalculés à 0,005 pb près sur l'échantillon. Fichier isolé : s'il échoue, lui seul est retiré.
- Non vérifié avant la première exécution sur GitHub : le téléchargement des 67 titres (seuls 25 avaient un échantillon local).

**La courbe allemande jugée par ses propres obligations.** L'écran Bonds a fait apparaître un défaut que rien d'autre ne montrait : les 27 et 28 août et le 1er septembre 2026, la courbe publiée est à 8,5 pb de ses obligations en moyenne (67 titres), contre 0,1 pb un jour normal. Ces jours-là le spread France–Allemagne du site lisait 9 pb de trop et le papillon allemand 2-5-10 ans 12 pb de moins. Mesure refaite sur GitHub pour chaque jour depuis juin 2022 (66 543 titres-jours, 130 obligations, 11 minutes) : moyenne à 0,12 pb un jour médian et sous 2,5 pb 99 jours sur 100 ; écart quadratique à 3,2 pb un jour médian.
- Règle : un jour où les obligations sont à plus de 3 pb de la courbe en moyenne, ou à plus de 7 pb en écart quadratique, avec au moins 8 titres, n'est pas utilisé (ni dans les taux allemands, ni dans l'écran Bonds). Rien n'est mis à la place. 10 jours sur 1 148 : 05/10/2022, 08–10/11/2022, 06/04/2023, 31/05/2023, 12/08/2024, 27–28/08 et 01/09/2026.
- Le fichier `data/raw/bbk_curve_fit.csv` garde le jugement de chaque jour ; chaque passage le complète. Le dernier jour n'est jugé qu'une fois les prix des obligations en ligne.
- Avant juin 2022 la Bundesbank ne publie pas le prix coupon couru inclus par titre. Second test sur GitHub avec le seul prix pied de coupon et l'échéancier régulier (23 713 titres-jours, 12 titres un jour médian) : 1 673 jours jugés de janvier 2015 à mai 2022, 3 jours de plus écartés (13/07/2018, 27/01/2020, 25/08/2020). Un jour avec moins de 8 titres n'est pas jugé (surtout 2015–2017). Au total 13 jours sur 2 821.
- Piège rencontré : l'interface de la Bundesbank renvoie une série sans observations quand une des séries demandées n'a pas de valeur sur la période ; le lecteur du script le prenait pour une erreur. Corrigé.
- La note du 27 août (« 2 ans au-dessus du 3 ans »), supprimée dans la journée parce que cette inversion existe 978 jours, était donc bien le signe d'une anomalie, mais pour une autre raison.

**Taux à terme allemands.** Avec les mêmes paramètres : taux zéro-coupon et taux à terme 1y1y, 2y1y, 5y5y, 10y10y de la courbe Bundesbank (écran Curves), à côté des mêmes taux de la courbe AAA de la BCE. Le 01/12/2026 : 1y1y 3,169 %, 5y5y 3,618 %, 10y10y 3,998 % ; le zéro-coupon 10 ans recalculé (3,357 %) s'arrondit au 3,36 % que publie la Bundesbank. Second calcul dans le contrôle (160 chiffres à 0,005 pb près).

**Brief.** Nouvelle ligne « Bonds » : l'obligation allemande la plus chère, la moins chère et la plus inhabituelle par rapport à son historique. La version Python indépendante écrit la même phrase ; 795 éléments comparés, 0 écart.

**BCE, rendements quotidiens par pays.** Cherchés dans le jeu de données `FM` (toutes combinaisons de pays, fréquence, fournisseur) : rien de public. Pas de taux italien ou autrichien quotidien à la BCE.

**Non fait, et pourquoi.** Résultats d'adjudications français : la lecture de la page AFT demande une approbation qui n'a pas été donnée pendant la session.

**État en fin de nuit (passage de 22 h 49 UTC).** 18 écrans. 19 contrôles de données et 142 contrôles de la page au vert, 795 chiffres de la page identiques au calcul Python indépendant, aucun avertissement.



**02/12/2026 — « pourquoi l'Italie, on n'a pas de truc ? »**

- La table BMK0200 de la Banca d'Italia (BTP benchmark 3, 5, 10, 30 ans, quotidien depuis 1988) avait été écartée le 25/11 sur la foi des conditions générales du site. La page propre aux statistiques (conditions du SEBC) permet l'usage gratuit, commercial ou non, avec la source citée et le contenu inchangé ; elle exclut les données de tiers. Les rendements sont des élaborations de la banque sur des prix MTS : chargés sur cette base, retirés sur demande (interrupteur `ITALY`).
- Téléchargement par le service d'export de la banque (zip contenant un CSV ; la forme SDMX est refusée). Tests 12 et 13 sur GitHub. Fichier mensuel : produit le 11/11, valeurs jusqu'au 30/10.
- Contrôles ajoutés à `verify.py` : valeurs égales au fichier archivé ; moyennes mensuelles publiées = moyenne des quotidiens (1 689 mois-maturités, 0,0000065 point au plus) ; Eurostat Maastricht à 0,55 pb près (142 mois) ; adjudications du Trésor de 2026 à 3 pb près 24 fois sur 28.
- Heure mesurée : en séance (corrélation 0,74 avec la courbe Bundesbank, 0,55 avec la clôture) : jambe allemande = courbe Bundesbank.
- Trouvaille : depuis le 7 octobre 2026, le 10 ans de la banque est 13 à 16 pb au-dessus du 10 ans de la presse (BTP 4 % 10/2036). Elle a changé d'obligation de référence sans dire laquelle ; le BTP Green 10/2038 émis le 29/09 correspondrait (non vérifié). Écrit sur la page.
- Page : l'Italie a ses courbes, spreads, pentes, papillons et boîtes, avec la date de la dernière valeur partout où elle est plus ancienne que la page (y compris la légende de la courbe du jour et la liste des z-scores). La ligne Italie de la note du jour garde l'écart des futures quand il est plus récent. Backtests : la source est signalée comme publiée en retard.
