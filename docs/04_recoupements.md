# EGB Dashboard — Recoupements avec des sources extérieures

Mis à jour le 2 décembre 2026 (Italie).

But : vérifier que les chiffres du site sont ceux que le marché a vus, en les comparant à des sources que le site n'utilise pas (presse, autres banques centrales, sites tiers). Ces sources servent à contrôler, pas à alimenter le site. Chaque ligne dit ce qui a été comparé, l'écart, et son explication quand il y en a une.

## 1. Contrôles refaits à chaque mise à jour (automatiques)

| Chiffre du site | Comparé à | Résultat au 1er décembre 2026 |
|---|---|---|
| Rendements allemands (calcul du site à partir du prix) | Rendement publié par la Bundesbank, obligation par obligation | à 0,8 pb près sur 1 026 points (paniers) ; à 0,29 pb près au pire sur 16 000 titres-jours une fois le premier coupon long lu dans le coupon couru (écran Bonds) |
| Taux au pair allemands recalculés à 4 décimales (paramètres de la Bundesbank) | Taux au pair publiés à 2 décimales | 45 180 valeurs depuis 2015, toutes à 0,5 pb près du chiffre publié ; 13 valeurs exactement à mi-chemin gardent le chiffre publié |
| Courbe allemande du jour | Les obligations allemandes du même jour (même éditeur, même heure) | moyenne +0,05 pb et écart quadratique 2,8 pb sur 67 titres le 01/12 ; 13 jours sur 2 821 depuis 2015 hors limites, retirés |
| Rendement benchmark français de clôture (Riksbank, données LSEG) | Indice TEC (11 h) | 10 ans : −0,3 pb en moyenne, 20,4 pb au plus sur 250 jours (écart d'heure) |
| Taux à terme allemands | Second calcul à partir de l'archive des paramètres | 160 chiffres à 0,005 pb près ; le 10 ans zéro-coupon recalculé (3,357 %) s'arrondit au 3,36 % publié par la Bundesbank le 01/12 |
| Courbes zone euro BCE (taux calculés à partir des 6 paramètres) | Taux spot, forward et au pair publiés par la BCE, 5 derniers jours | 120 taux, écart 0,0000 pb |
| Taux au pair AAA 10 ans (BCE) | Taux au pair allemand 10 ans (Bundesbank) | +2,6 pb en moyenne sur 250 jours (la courbe AAA contient plus que l'Allemagne) |
| Royaume-Uni 5 et 10 ans (Riksbank, données LSEG) | Taux au pair de la Bank of England | 10 ans : +2,7 pb en moyenne, 19,2 pb au plus sur 250 jours |
| Japon 5 et 10 ans (Riksbank, données LSEG) | Taux à maturité constante du ministère des Finances japonais | 10 ans : −1,0 pb en moyenne, 8,7 pb au plus sur 250 jours |
| Allemagne 5 et 10 ans (Riksbank) dans deux téléchargements séparés | l'un contre l'autre | identiques sur 1 000 jours |
| €STR (BCE) | copie de la Bundesbank | identiques |
| Futures datés BCE (sans position ouverte) | futures €STR 3 mois (négociés) | 0,14 pb au plus |
| Détentions de l'Eurosystème : somme des mois | cumul publié par la BCE ; pays contre total | à 12 M€ près (arrondis) |
| Rendements italiens (Banca d'Italia, BMK0200) | Moyennes mensuelles publiées par la banque (BMK0100) ; taux Maastricht d'Eurostat ; taux d'adjudication du Trésor | moyennes égales à 0,0000065 point près (1 689 mois-maturités) ; Eurostat à 0,55 pb près (142 mois) ; adjudications 2026 à 3 pb près 24 fois sur 28 |
| Volatilités implicites, swaps, spreads de bons, taux implicites des futures, roll | second calcul indépendant, autre méthode numérique | voir `data/raw/verify.txt` |

## 2. Contrôles faits à la main

### Presse, clôture du 30 novembre 2026

| Chiffre | Presse | Site | Écart et explication |
|---|---|---|---|
| Bund 10 ans | 3,25 % (ANSA, 18 h 25) ; 3,26 % (ideal-investisseur.fr) | 3,255 % (rendement benchmark, Riksbank) | 0 pb |
| Bund 10 ans | idem | 3,31 % (taux au pair 10 ans, Bundesbank) | +6 pb : courbe ajustée à 10,0 ans, et non l'obligation benchmark |
| OAT 10 ans | 4,65 % (ideal-investisseur.fr, source citée : Banque de France) | 4,651 % (TEC 10) | 0 pb |
| Écart OAT–Bund 10 ans | 139,1 pb | 134,1 pb | −5 pb : la jambe allemande du site est le taux au pair Bundesbank (3,31 %), la presse prend le Bund benchmark (3,26 %) |
| BTP 10 ans | 4,26 % (ANSA) | 4,165 % (taux implicite du future BTP, obligation de 8,6 ans à la livraison) | −9,5 pb : obligation plus courte, taux à terme |
| Écart BTP–Bund | 100,7 pb (ANSA) | 94,5 pb (futures BTP et Bund) | −6 pb, même cause |

### Presse, clôture du 26 novembre 2026 (ANSA)

Italie 4,32 %, Allemagne 3,25 %, France 4,72 %, écart BTP–Bund 107 pb. Site : Allemagne 3,258 % (benchmark Riksbank), France 4,745 % (TEC 10, fixing de midi), future BTP 4,233 %, écart des futures 101,5 pb. Mêmes écarts que le 30 novembre.

### Presse, clôture du 18 novembre 2026 (ANSA, via Soldionline)

Italie 4,42 %, Allemagne 3,36 %, France 4,86 %, écart BTP–Bund 105,8 pb. Site : future BTP 4,34 %, écart des futures 100,4 pb, taux au pair allemand 3,41 %, TEC 10 4,836 %.

### Presse, clôture du 1er décembre 2026 (Reuters, via Boursorama)

Bund 10 ans +7 pb à 3,3251 %, 2 ans à 3,1575 %. Site (Bundesbank, fixing de midi) : 10 ans au pair 3,33 % (+2 pb), 2 ans 3,09 % (+2 pb). La hausse de l'après-midi n'est pas dans le fixing de midi : elle apparaîtra dans le chiffre du lendemain. C'est la limite connue des fixings officiels.

### États-Unis (Federal Reserve, H.15), novembre 2026

Rendement 10 ans Riksbank contre le taux à maturité constante de la Fed : +0,9 pb en moyenne, 3,3 pb au plus sur 18 jours ; corrélation des variations quotidiennes 0,96. Contrôle fait une fois : le site de la Fed de Saint-Louis interdit la lecture par programme sans son interface et une clé, et aucun fichier officiel américain n'a répondu aux tests.

### Euribor et taux BCE (fichier quotidien de la Banco de España), 27 novembre 2026

Le fichier de la Banco de España donne aussi les fixings Euribor (non affichés sur le site, licence EMMI) et les taux de la BCE. Ils servent ici de contrôle.

| Chiffre | Fichier Banco de España | Site | Lecture |
|---|---|---|---|
| €STR | 2,44 % | 2,443 % (BCE) | identique |
| Facilité de dépôt, opérations principales, prêt marginal | 2,50 %, 2,65 %, 2,90 % | 2,50 %, 2,65 %, 2,90 % | identiques |
| Euribor 3 mois moins swap €STR 3 mois calculé | 2,79 % − 2,63 % = 16 pb | écart des futures Euribor et €STR du même trimestre : 19 à 21 pb | cohérent (les futures portent sur des trimestres à venir) |
| Euribor 12 mois moins swap €STR 12 mois calculé | 3,34 % − 2,89 % = 45 pb | — | ordre de grandeur plausible, non recoupé ailleurs |

### Les trois jours d'août et septembre 2026

Les 27 et 28 août et le 1er septembre 2026, la courbe publiée par la Bundesbank est à 8,5 pb de ses propres obligations en moyenne (67 titres), contre 0,1 pb un jour normal. Trois indices concordants, tous tirés de données déjà chargées :

| Indice | 26/08 | 27/08 | 28/08 | 31/08 |
|---|---|---|---|---|
| Taux au pair 10 ans de la courbe | 3,224 % | 3,179 % | 3,199 % | 3,331 % |
| Rendement benchmark de clôture (Riksbank) | 3,238 % | 3,251 % | 3,282 % | 3,321 % |
| Spread France–Allemagne 10 ans du site | 80,6 pb | 88,9 pb | 89,1 pb | 78,3 pb |
| Papillon allemand 2-5-10 ans | −22,5 pb | −34,6 pb | −34,2 pb | −20,0 pb |

La courbe baisse quand l'obligation benchmark monte, et tout revient le jour suivant : c'est la courbe de ces jours-là qui est fausse, pas le marché. Ces jours sont retirés des taux allemands.

### Italie, octobre 2026 (presse ANSA via Soldionline, adjudications du Trésor)

| Date | Presse, BTP 10 ans | Adjudication du BTP 4 % 10/2036 | Banca d'Italia, 10 ans | Spread presse | Spread du site |
|---|---|---|---|---|---|
| 29 sept. | — | 4,58 % | 4,593 % | — | — |
| 26 oct. | 4,48 % | — | 4,637 % | 112 pb | 123,7 pb |
| 29 oct. | 4,49 % | 4,49 % | 4,631 % | 114 pb | 124,2 pb |
| 30 oct. | 4,51 % | — | 4,643 % | 118 pb (Teleborsa 116,8) | 126,8 pb |

Jusqu'au 6 octobre, la Banca d'Italia et la presse parlent du même titre. Depuis le 7 octobre, la banque prend une autre obligation comme 10 ans, 13 à 16 pb plus haut. Il reste environ −4 pb dus à la jambe allemande (taux au pair Bundesbank contre Bund benchmark). Les 3 et 5 ans de la banque sont à 1 ou 2 pb des adjudications d'octobre (3 ans le 13/10 : 3,702 % contre 3,69 % ; 5 ans le 29/10 : 4,036 % contre 4,02 %).

## 3. Ce que ces recoupements apprennent

1. **Les spreads du site sont environ 5 pb plus serrés que ceux de la presse.** La jambe allemande est le taux au pair à 10,0 ans de la courbe Bundesbank, qui était 5 à 6 pb au-dessus du Bund benchmark fin novembre 2026. Les deux sont justes ; ce n'est pas la même mesure. C'est écrit dans Sources & methods.
2. **Les taux implicites des futures sont 8 à 10 pb sous le 10 ans benchmark** pour l'Italie : l'obligation la moins chère à livrer a 8,6 ans, et c'est un taux à terme. Les variations, elles, se suivent.
3. **Les fixings de midi manquent les mouvements de l'après-midi** (1er décembre : +2 pb au fixing, +7 pb à la clôture). Les futures Eurex (17 h 15) et les rendements Riksbank (clôture) n'ont pas ce défaut.
4. Les rendements redistribués par la Riksbank (données LSEG) sont à quelques points de base des séries officielles britannique, japonaise et américaine.
5. **Une courbe publiée peut être fausse un jour donné.** La comparer aux obligations sur lesquelles elle est estimée le montre sans source extérieure : 13 jours sur 2 821 depuis 2015. Sans ce contrôle, trois jours d'août 2026 donnaient un spread France–Allemagne faux de 9 pb et des z-scores faussés pendant des mois.
7. **Un « benchmark » dépend de qui le choisit.** Le 10 ans italien de la Banca d'Italia n'est pas, depuis le 7 octobre 2026, le titre que cite la presse : 13 à 16 pb d'écart. Les comparaisons avec les adjudications du Trésor le détectent à chaque mise à jour.
6. **Chaque source a son heure.** Mesuré par la corrélation des variations quotidiennes : le Portugal et les Pays-Bas sont des clôtures, la France (TEC), la Belgique et l'Italie (Banca d'Italia) sont proches de midi, l'Espagne est une moyenne de la journée. Un spread doit prendre la jambe allemande de la même heure.

## 4. Pas encore recoupé

- Volatilités implicites des options : aucune source gratuite de volatilités cotées trouvée. Seul contrôle : un second calcul et la parité call-put.
- Swaps contre €STR : calculés à partir des futures ; aucune cotation gratuite pour comparer.
- Rendements portugais et néerlandais (données LSEG redistribuées par des banques centrales) : pas de série officielle quotidienne indépendante trouvée.
