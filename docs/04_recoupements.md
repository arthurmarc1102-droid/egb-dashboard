# EGB Dashboard — Recoupements avec des sources extérieures

Mis à jour le 1er décembre 2026.

But : vérifier que les chiffres du site sont ceux que le marché a vus, en les comparant à des sources que le site n'utilise pas (presse, autres banques centrales, sites tiers). Ces sources servent à contrôler, pas à alimenter le site. Chaque ligne dit ce qui a été comparé, l'écart, et son explication quand il y en a une.

## 1. Contrôles refaits à chaque mise à jour (automatiques)

| Chiffre du site | Comparé à | Résultat au 1er décembre 2026 |
|---|---|---|
| Rendements allemands (calcul du site à partir du prix) | Rendement publié par la Bundesbank, obligation par obligation | à 0,8 pb près sur 1 026 points |
| Courbes zone euro BCE (taux calculés à partir des 6 paramètres) | Taux spot, forward et au pair publiés par la BCE, 5 derniers jours | 120 taux, écart 0,0000 pb |
| Taux au pair AAA 10 ans (BCE) | Taux au pair allemand 10 ans (Bundesbank) | +2,6 pb en moyenne sur 250 jours (la courbe AAA contient plus que l'Allemagne) |
| Royaume-Uni 5 et 10 ans (Riksbank, données LSEG) | Taux au pair de la Bank of England | 10 ans : +2,7 pb en moyenne, 19,2 pb au plus sur 250 jours |
| Japon 5 et 10 ans (Riksbank, données LSEG) | Taux à maturité constante du ministère des Finances japonais | 10 ans : −1,0 pb en moyenne, 8,7 pb au plus sur 250 jours |
| Allemagne 5 et 10 ans (Riksbank) dans deux téléchargements séparés | l'un contre l'autre | identiques sur 1 000 jours |
| €STR (BCE) | copie de la Bundesbank | identiques |
| Futures datés BCE (sans position ouverte) | futures €STR 3 mois (négociés) | 0,14 pb au plus |
| Détentions de l'Eurosystème : somme des mois | cumul publié par la BCE ; pays contre total | à 12 M€ près (arrondis) |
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

## 3. Ce que ces recoupements apprennent

1. **Les spreads du site sont environ 5 pb plus serrés que ceux de la presse.** La jambe allemande est le taux au pair à 10,0 ans de la courbe Bundesbank, qui était 5 à 6 pb au-dessus du Bund benchmark fin novembre 2026. Les deux sont justes ; ce n'est pas la même mesure. C'est écrit dans Sources & methods.
2. **Les taux implicites des futures sont 8 à 10 pb sous le 10 ans benchmark** pour l'Italie : l'obligation la moins chère à livrer a 8,6 ans, et c'est un taux à terme. Les variations, elles, se suivent.
3. **Les fixings de midi manquent les mouvements de l'après-midi** (1er décembre : +2 pb au fixing, +7 pb à la clôture). Les futures Eurex (17 h 15) et les rendements Riksbank (clôture) n'ont pas ce défaut.
4. Les rendements redistribués par la Riksbank (données LSEG) sont à quelques points de base des séries officielles britannique, japonaise et américaine.

## 4. Pas encore recoupé

- Volatilités implicites des options : aucune source gratuite de volatilités cotées trouvée. Seul contrôle : un second calcul et la parité call-put.
- Swaps contre €STR : calculés à partir des futures ; aucune cotation gratuite pour comparer.
- Rendements portugais et néerlandais (données LSEG redistribuées par des banques centrales) : pas de série officielle quotidienne indépendante trouvée.
