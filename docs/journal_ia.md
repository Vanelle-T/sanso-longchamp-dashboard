# Journal d'usage de l'IA

## Étape 0 — Initialisation du projet (2026-12-12)

- **Demandé à l'IA** : lire le cahier des charges (CLAUDE.md), le résumer, initialiser le dépôt git, créer le `.gitignore`, la structure de dossiers (section 5) avec des fichiers vides, et `requirements.txt`.
- **Produit** : arborescence complète, `.gitignore` Python (exclut `.venv/` et `*.docx`), `requirements.txt` avec versions minimales, notebook vide valide, fichiers `.gitkeep` pour versionner `data/` et `docs/captures/` vides.
- **Vérifié** : `git status` confirme que le document Word des consignes n'est pas suivi ; arborescence comparée à la section 5.
- **Corrections** : aucune.

## Étape 1 — Configuration et chargement des données (2026-12-13)

- **Demandé à l'IA** : implémenter `src/config.py` et `src/data_loader.py` (sections 3, 4, 8), télécharger tout l'historique de ENR.DE, S92.DE et ^GDAXI, créer le cache CSV dans `data/`, écrire `tests/test_data_loader.py`.
- **Produit** :
  - `config.py` : tickers, DAX, fenêtres, λ EWMA, seuils et couleurs des régimes, `MIN_HISTORY_DAYS = 300`, TTL 12 h.
  - `data_loader.py` : `download_prices` (yfinance, `period="max"`, `auto_adjust=True`), `clean_prices` (MultiIndex, fuseau horaire, tri, doublons, clôtures manquantes), `load_cache` / `save_cache`, `load_prices` (téléchargement puis cache de secours, erreur `DataLoadError` au message clair si ticker invalide ou historique < 300 jours), `refresh_cache` (lancé à la main : `.venv\Scripts\python -m src.data_loader`).
  - Cache : `data/ENR.DE.csv`, `data/S92.DE.csv`, `data/_GDAXI.csv` (le « ^ » est remplacé par « _ » dans le nom de fichier).
  - 9 tests sans réseau (yfinance simulé par `monkeypatch`).
- **Vérifié** :
  - `pytest` : 9 tests passent, dont la bascule sur le cache quand le téléchargement est vide (exigence de la section 10).
  - Données réelles : ENR.DE du 2020-09-29 au 2026-12-11 (1 582 lignes), S92.DE du 2008-08-20 au 2026-12-11 (4 653 lignes), ^GDAXI du 1987-12-30 au 2026-12-11 (9 852 lignes). Aucune valeur manquante, aucun jour avec plus haut < plus bas.
  - Le début d'ENR.DE est cohérent avec l'introduction en Bourse de fin septembre 2020 (les données Yahoo commencent le 29/09).
- **Points relevés** :
  - S92.DE contenait 10 jours « figés » (ouverture = plus haut = plus bas = clôture, volume 0), par exemple le 25/12/2015 : jours fériés où Yahoo recopie le cours de la veille. Ils créent des rendements nuls qui font légèrement baisser la volatilité. **Corrigé** sur décision de l'utilisatrice (voir ci-dessous).
  - ^GDAXI : 1 490 jours avec plus haut = plus bas avant 1997, et un volume nul sur une grande partie de l'historique ancien. Seule la clôture est connue pour ces jours, mais elle varie : ce sont de vraies séances. On les conserve ; c'est sans effet, car on ne calcule sur le DAX que des volatilités close-to-close.
- **Correction : suppression des jours figés** :
  - Première idée : supprimer toutes les lignes où ouverture = plus haut = plus bas = clôture avec un volume nul. **Vérification avant d'appliquer** : cette règle aurait aussi supprimé 1 490 vraies séances du DAX, celles d'avant 1997.
  - Règle retenue dans `clean_prices` : on exige en plus que la clôture soit identique à celle de la veille. Résultat vérifié : 10 lignes supprimées pour S92.DE (4 653 → 4 643), 0 pour ENR.DE, 0 pour ^GDAXI (9 852 inchangé).
  - 2 tests ajoutés : un jour figé est supprimé ; un jour plat dont le cours varie (cas du DAX ancien) est conservé. `pytest` : 11 tests passent. Cache régénéré.
- **Choix de conception** : `load_prices` ne réécrit pas le cache à chaque chargement, pour que les CSV versionnés ne changent pas à chaque lancement de l'application. La mise à jour du cache se fait volontairement avec `refresh_cache`. Les tests se lancent avec `.venv\Scripts\python -m pytest`, qui rend le paquet `src` importable sans fichier de configuration supplémentaire.

## Étape 2 — Indicateurs (2026-12-13)

- **Demandé à l'IA** : implémenter `src/indicators.py` avec toutes les formules de la section 6 (sauf GARCH), écrire `tests/test_indicators.py` (section 10), donner les valeurs actuelles d'ENR.DE.
- **Produit** : fonctions pures pour le rendement log, la vol glissante, l'EWMA, Parkinson, Garman-Klass, le percentile (actuel et en expansion), le z-score, les régimes, le cône, la comparaison au DAX (ratio, bêta, corrélation), le drawdown et les jours extrêmes. Deux fonctions de synthèse (`volatility_table`, `market_comparison`) et `change_over` pour la variation sur 1 mois du KPI.
- **Vérifié** :
  - `pytest` : 39 tests passent (11 data loader + 28 indicateurs). Ils couvrent tous les tests de la section 10, plus un contrôle de chaque formule contre un calcul fait à la main dans le test : EWMA pas à pas, Parkinson et Garman-Klass avec une amplitude constante (résultat connu), percentile en expansion identique sur l'historique tronqué (preuve qu'il ne regarde pas vers le futur).
  - EWMA : la récursion exacte rejoint l'équivalent pandas cité dans CLAUDE.md après 1 000 jours. L'écart ne vient que de l'initialisation.
  - Cohérence avec les événements connus : les deux plus fortes baisses d'ENR.DE sont le 23/06/2023 (−37,3 %, avertissement sur Siemens Gamesa) et le 26/10/2023 (−35,5 %, demande de garanties publiques), ce qui correspond à la crise de 2023 citée dans le cahier des charges.
  - Valeurs ENR.DE au 11/12/2026 : vol 20 j 58,3 %, 60 j 58,7 %, 120 j 53,4 %, percentile 84,1 %, z-score 0,45, régime Élevé, ratio vs DAX 3,45, bêta 1,83.
- **Interprétations à valider (la section 6 ne les précise pas)** :
  - EWMA : la variance initiale (20 premiers rendements) est calculée avec ddof=1 et affectée au 21e jour, pour n'utiliser que le passé.
  - Régimes aux bornes exactes : 25 → Normal, 75 → Normal, 90 → Élevé (« Calme < 25 » et « Extrême > 90 » imposent ces choix aux extrémités ; 75 → Normal est un choix).
  - Comparaison marché : la jointure interne est faite sur les clôtures, avant le calcul des rendements, pour que les deux rendements d'un même jour couvrent la même période.
  - Le drawdown reste une fraction (formule `C_t / max − 1`) ; il sera converti en % à l'affichage.

## Étape 3 — Vérification manuelle dans un notebook (2026-12-13)

- **Demandé à l'IA** : créer `notebooks/verification_calculs.ipynb` qui recalcule à la main, avec des boucles simples et sans `pandas.rolling`, la vol 20 j, le percentile et le bêta 120 j d'ENR.DE au 11/12/2026, puis les compare à `src/indicators.py`. Ajouter un graphique de la vol 20 j et une décomposition de la vol 60 j entre part marché et part propre. Exécuter le notebook.
- **Décisions prises avec l'utilisatrice** :
  - Dépendances : `ipykernel`, `nbclient`, `nbformat` (pour exécuter le notebook) et `matplotlib` (GitHub n'affiche pas les graphiques Plotly dans un notebook, mais affiche une image matplotlib). Elles sont listées dans un nouveau fichier `requirements-dev.txt`, pour garder `requirements.txt` léger sur Streamlit Cloud.
  - Décomposition : la formule ne figurant pas dans la section 6, l'IA a proposé le modèle de marché standard (variance titre = (bêta × vol DAX)² + variance propre), avec un bêta calculé sur la même fenêtre de 60 jours pour que l'égalité soit exacte. Proposition validée avant d'écrire le code.
- **Produit** : notebook de 20 cellules, exécuté, sorties enregistrées (visibles sur GitHub). Les données sont coupées au 11/12/2026 pour que les résultats restent les mêmes après une mise à jour du cache.
- **Vérifié** :

  | Indicateur | À la main | `src/indicators.py` | Écart |
  |---|---|---|---|
  | Vol 20 j | 58,3181013475 % | 58,3181013475 % | 1,6e-13 |
  | Percentile | 84,0589 % (1 313 jours sur 1 562) | 84,0589 % | 0 |
  | Bêta 120 j | 1,8322771134 | 1,8322771134 | 2,4e-15 |

  - Décomposition 60 j : vol titre 58,69 %, vol DAX 17,01 %, bêta 60 j 1,834 → vol liée au marché 31,20 %, vol propre 49,70 %. La vol propre est contrôlée par une seconde méthode (volatilité directe des résidus jour par jour) : résultat identique. **Le marché explique 28 % de la variance, le titre lui-même 72 %.**
  - Graphique : les deux pics de 2023 sont visibles (172 % le 18/07/2023, 184 % le 21/11/2023).
  - Les 39 tests passent toujours.
- **Corrections et contrôles en cours d'étape** :
  - Le bêta 60 j (1,834) et le bêta 120 j (1,832) affichaient tous deux 1,83. Avant d'accepter le résultat, l'IA a vérifié que ce n'était pas un bug (une même série utilisée deux fois) en recalculant le bêta sur 90 j (1,91) et 250 j (1,86). C'est une coïncidence : l'affichage passe à 3 décimales et le notebook l'explique.
  - Graphiques relus visuellement : une étiquette chevauchait la courbe et une légende masquait le titre de l'axe. Les deux sont corrigés.
  - Les textes d'interprétation ont été écrits avant l'exécution, puis relus et ajustés selon les vrais résultats (ex. ratio « environ 3,4 » remplacé par la valeur exacte 3,45).
  - Ajout d'une explication sur la forme en « plateau » des pics : un krach unique reste 20 séances dans la fenêtre glissante, puis en sort d'un coup. C'est un effet de la méthode, que l'EWMA atténue.
- **Limite de la vérification** : le calcul « à la main » est écrit par la même IA que le code vérifié. Il est indépendant dans sa méthode (boucles explicites, aucune fonction du projet), mais une erreur de compréhension de la formule pourrait se retrouver des deux côtés. La garantie vient du fait que chaque étape de calcul suit littéralement la section 6 et peut être relue ligne à ligne.

## Étape 4 — Graphiques (2026-12-13)

- **Demandé à l'IA** : vérifier si `src/charts.py` et `src/summary.py` contenaient du code d'une demande interrompue, puis écrire une fonction Plotly par graphique de la section 7, sans calcul financier dedans, et vérifier visuellement une image de chaque graphique pour ENR.DE.
- **Constat initial** : `src/charts.py`, `src/summary.py` et `app.py` étaient vides (0 octet). Aucun travail interrompu.
- **Décision prise avec l'utilisatrice** : installation de `kaleido` (export des figures en PNG, avec le Chrome déjà installé), ajouté à `requirements-dev.txt`.
- **Produit** : 7 fonctions dans `src/charts.py` (`evolution_chart`, `volatility_cone_chart`, `volatility_histogram`, `estimators_chart`, `market_volatility_chart`, `volatility_ratio_chart`, `beta_correlation_chart`). Elles reçoivent des résultats déjà calculés et ne font que de la mise en forme. Pour respecter cette règle, le calcul des seuils de régimes à afficher sur l'histogramme a été placé dans `indicators.py` (`regime_levels`), avec un test.
- **Choix de style** :
  - fond blanc, une couleur principale (bleu), orange pour l'EWMA, gris pour le DAX, rouge réservé au régime extrême ;
  - vol 20/60/120 j en dégradé de bleu (du plus foncé au plus clair), la fenêtre principale plus épaisse ;
  - palettes contrôlées avec un outil qui mesure si deux couleurs voisines restent distinguables, y compris pour les daltonismes courants. Le premier bleu proposé a échoué au contrôle et a été remplacé ;
  - bêta et corrélation dans deux graphiques alignés plutôt qu'un graphique à double axe, qui pourrait suggérer un lien inventé entre deux échelles ;
  - virgule décimale française, dates au format jj/mm/aaaa dans les infobulles.
- **Vérifié** : chaque graphique a été exporté en PNG et relu visuellement. Défauts trouvés et corrigés : légende qui chevauchait le titre, fond des régimes trop vif (puis couleur « calme » trop pâle), étiquette « bêta = 1 » barrée par la courbe, titre d'axe du drawdown trop long, « de 1 » sans unité. `pytest` : 40 tests passent.
- **Constats sur les données, à expliquer dans le dashboard** :
  - Le fond des régimes ne commence qu'en octobre 2021, car le percentile en expansion exige 250 valeurs (pas de regard vers le futur).
  - Entre les deux chocs de 2023, le fond est « calme » alors que les vol 60 j et 120 j restent hautes : le régime ne dépend que de la vol 20 j, qui était alors basse.
  - Sur 1 an, les estimateurs Parkinson et Garman-Klass sont souvent 10 à 20 points sous la vol close-to-close : ils ignorent les écarts de cours entre la clôture et l'ouverture du lendemain.

## Étape 5 — Application Streamlit (2026-12-13)

- **Demandé à l'IA** : implémenter `app.py` selon la section 7 (barre latérale, titre, 4 KPI, 5 onglets), ajouter `.streamlit/config.toml`, écrire une phrase d'aide sous chaque graphique et les contenus imposés pour l'onglet Méthodologie, laisser un emplacement pour la « Lecture rapide », tester l'application avec un faux ticker et avec SMA Solar.
- **Produit** :
  - `app.py` : présentation uniquement. Chargement mis en cache 12 h (`st.cache_data`), calculs faits une fois sur tout l'historique, puis coupés à la période affichée. Erreur lisible si le ticker est invalide ou l'historique trop court ; avertissement si les données viennent du cache CSV ; onglet marché désactivé proprement si le DAX est indisponible.
  - KPI : vol 20 j avec variation sur 1 mois, percentile avec z-score, régime sur fond de sa couleur, ratio vs DAX.
  - Onglet Méthodologie : définitions, source et prix ajustés, jours fériés figés, cache mis à jour à la main, effet plateau et EWMA, limites de Parkinson / Garman-Klass, décomposition marché / titre, contradiction apparente z-score / percentile, limites.
  - `.streamlit/config.toml` : thème clair, bleu principal.
  - Petites retouches : unité de l'axe des cours déduite du suffixe du ticker (€ pour les places de la zone euro, rien sinon) ; titre sans doublon pour un ticker saisi librement.
- **Vérifié** :
  - Tests automatiques de l'interface (`streamlit.testing`, sans navigateur) : ENR.DE en Max puis 1 an, avec drawdown, faux ticker `XXXX`, SMA Solar, fenêtre 120 j. Aucune exception. `XXXX` affiche « Aucune donnée trouvée pour « XXXX ». Vérifiez le ticker… » sans planter.
  - **Le sélecteur de période ne change pas les KPI** (58,3 %, 84 %, z-score 0,45, ratio 3,45 identiques en Max et en 1 an) : preuve que les calculs restent faits sur tout l'historique.
  - Les valeurs des KPI d'ENR.DE sont les mêmes que celles vérifiées à la main dans le notebook (étape 3).
  - Application lancée pour de vrai, puis capture d'écran de chaque onglet (Chrome piloté par script) et relecture visuelle. 7 graphiques affichés, aucune erreur.
  - SMA Solar : vol 20 j 56,0 %, percentile 58 % (régime Normal), ratio vs DAX 3,71.
  - `pytest` : 40 tests passent.
- **Corrigé après relecture visuelle** : le tableau des événements affichait des points décimaux (« -37.3 % ») ; il utilise maintenant la virgule française (« -37,3 % »).
- **Non testé directement** : l'avertissement « données en cache » dans l'interface. La bascule sur le cache elle-même est couverte par les tests de `data_loader`.

## Étape 6 — Lecture rapide et lisibilité (2026-12-13)

- **Demandé à l'IA** : écrire `src/summary.py` (3 ou 4 phrases factuelles : niveau et percentile, régime, évolution sur un mois, comparaison au DAX), avec des tests ; le brancher sous les KPI ; vérifier le texte pour ENR.DE et S92.DE ; relire le dashboard comme un gérant pressé et appliquer les 5 améliorations de lisibilité les plus utiles. Le message contenait encore le texte modèle « [TES REMARQUES ICI] » : aucune remarque de l'utilisatrice n'a été reçue, l'IA l'a signalé au lieu d'en inventer.
- **Produit** :
  - `src/summary.py` : une fonction par phrase, sans calcul financier ni Streamlit. Seuils de formulation dans `config.py` (« stable » sous 2 points de variation ; agitation « surtout propre au titre » sous 40 % de variance expliquée par le DAX, « surtout liée au marché » au-delà de 60 %, « partagée » entre les deux).
  - `indicators.market_variance_share` : part de la variance du titre expliquée par le DAX sur 60 jours. C'est la décomposition validée à l'étape 3 (bêta sur la même fenêtre), qui se simplifie en corrélation². Un test la recoupe avec la formule détaillée (bêta × vol DAX)² / variance du titre.
  - `tests/test_summary.py` (nouveau fichier, hors de la liste de la section 5) : 16 tests, dont l'absence de tout mot de recommandation ou de prévision pour toutes les combinaisons de régime, de tendance et de part de marché.
- **Textes obtenus** :
  - ENR.DE : « La volatilité à 20 jours de Siemens Energy est de 58,3 %, supérieure ou égale à celle de 84 % des séances depuis octobre 2020. Elle se situe en régime élevé, entre le 75e et le 90e percentile de son historique. Elle a baissé de 19,7 points en un mois. Sur 60 jours, sa volatilité est 3,45 fois celle du DAX, et les mouvements du DAX n'expliquent qu'environ 28 % de ses variations : l'agitation est surtout propre au titre. »
  - S92.DE : 56,0 %, 58 % des séances depuis septembre 2008, régime normal, baisse de 14,8 points, 3,71 fois le DAX, 18 % expliqués par le DAX.
- **Vérifié** : chaque chiffre des deux textes a été recalculé indépendamment avec pandas, sans passer par les fonctions du projet (vol 20 j et sa valeur 21 séances plus tôt, percentile, ratio, corrélation² sur les 60 derniers rendements alignés, date de début). Tous concordent. Les 28 % d'ENR.DE sont identiques à la décomposition faite à la main dans le notebook (28,3 %).
- **Corrections pendant l'étape** :
  - Le texte écrivait « 3,4 fois » alors que le KPI affichait « 3,45 × » : aligné sur 2 décimales.
  - « Sur 60 jours, elle est 3,45 fois… » : « elle » renvoyait à la vol 20 j de la phrase précédente alors que le ratio porte sur 60 jours. Remplacé par « sa volatilité ».
- **5 améliorations de lisibilité appliquées** (relecture « gérant pressé ») :
  1. Date des données et source sous le titre (« Données au 11/12/2026… ») : on sait d'emblée de quand date le chiffre.
  2. Percentile affiché comme un rang (« 84e / 100 ») et non « 84 % », pour ne pas le confondre avec une volatilité en %.
  3. Carte du régime : seuil du régime suivant (« Extrême au-delà de 68 % ») : on voit la marge restante.
  4. Ratio vs DAX : la vol 60 j du DAX est affichée en dessous (17,0 %), pour donner l'échelle.
  5. Graphiques : fond des régimes limité au panneau des volatilités (le cours redevient lisible) ; cône recadré sur la zone utile, avec les maxima coupés indiqués en haut (« max 250 % ↑ »).
- **Vérifié après les améliorations** : 58 tests passent ; scénarios d'interface (ENR.DE Max / 1 an / drawdown, XXXX, SMA Solar, fenêtre 120 j) sans exception ; captures d'écran de l'application réelle relues.

## Étape 7 — Préparation du déploiement sur Streamlit Community Cloud (2026-12-13)

- **Demandé à l'IA** : vérifier que les CSV de `data/` sont suivis par git, que `requirements.txt` contient tout ce dont l'application a besoin (versions compatibles, rien qui ne serve qu'au développement), qu'aucun chemin ne dépend de Windows, que l'application fonctionne lancée depuis la racine du dépôt ; recommander une version de Python ; corriger sans commiter.
- **Constats** :
  - `data/ENR.DE.csv`, `data/S92.DE.csv` et `data/_GDAXI.csv` sont suivis par git ; `git check-ignore` confirme qu'aucun n'est ignoré.
  - Chemins : tous construits avec `pathlib` à partir de l'emplacement des fichiers (`Path(__file__)`), donc indépendants du dossier de lancement et du système. Le seul antislash du code est dans un commentaire.
  - `requirements.txt` posait trois problèmes : `pytest` (développement uniquement), `arch` (le GARCH bonus n'est pas implémenté) et des minimums trop bas (`streamlit>=1.35` alors que le code utilise des options plus récentes, comme `width="stretch"` sur un bouton et `delta_arrow` dans `st.metric` ; `pandas>=2.1` jamais testé).
  - numpy 2.5 (version testée) exige Python ≥ 3.12. Seul Python 3.12 est installé sur la machine : c'est la seule version réellement testée.
- **Corrections** :
  - `requirements.txt` : `streamlit>=1.68,<2`, `pandas>=3.1,<4`, `numpy>=2.0,<3`, `plotly>=7.2,<8`, `yfinance>=1.8,<2`. Les minimums sont les versions testées ; la borne haute protège d'une version majeure future qui casserait la compatibilité. numpy garde un minimum large (usage basique) pour ne pas bloquer l'installation sous Python 3.11.
  - `pytest` déplacé dans `requirements-dev.txt` ; `arch` noté en commentaire, à ajouter si l'étape GARCH est faite.
- **Vérifié dans un environnement vierge** (nouveau venv Python 3.12, `pip install -r requirements.txt` uniquement, comme le fera Streamlit Cloud) :
  - seules les 5 bibliothèques de l'application (et leurs dépendances) sont installées ;
  - scénarios d'interface sans exception, lancés depuis la racine du dépôt puis depuis un autre dossier ;
  - **panne de Yahoo Finance simulée** (requêtes réseau envoyées vers un proxy inexistant) : l'application bascule sur les CSV, affiche « Yahoo Finance est indisponible : affichage des données en cache, arrêtées au 11/12/2026 » et les mêmes KPI. Ce scénario, non testé à l'étape 5, est important sur Streamlit Cloud, où Yahoo bloque parfois les serveurs partagés ;
  - 58 tests passent dans cet environnement (pytest ajouté pour l'occasion) comme dans le `.venv` du projet.
- **Recommandation** : Python **3.12** sur Streamlit Cloud (version testée ; requise par numpy 2.5).
- **Limite** : Python 3.11 n'a pas pu être testé (non installé). Il devrait fonctionner avec une version de numpy antérieure, mais rien ne le garantit.

## Étape 8 — README (2026-12-13)

- **Demandé à l'IA** : rédiger le README selon la section 11, à la première personne, avec 4 captures de l'application ; plan soumis et validé avant la rédaction.
- **Correction trouvée en préparant le README** : en recomptant les tests (`pytest --collect-only`), l'IA a constaté que `tests/test_summary.py` contient 16 tests et non 18 comme écrit à l'étape 6 (total de 58 juste : 11 + 31 + 16). Entrée de l'étape 6 corrigée.
- **Produit** : `README.md` en 8 sections (structure de la section 11), rédigé à la première personne ; 4 captures dans `docs/captures/` (en-tête, Évolution, Situation actuelle, Comparaison marché), prises sur l'application lancée en local avec les données au 11/12/2026. Les captures ont été recadrées après relecture : barre latérale coupée sur l'en-tête, onglets trop longs (limités aux deux premiers graphiques), titre du graphique suivant visible en bas.
- **Vérifié** : chaque chiffre du README a été recontrôlé sur les données (vol, percentiles, médianes 41,5 % et 52,0 %, ratio, part du DAX, positions dans le cône) ; liens vers les 4 images valides ; exemples de la section « Utilisation de l'IA » tous repris du journal. Deux formulations inexactes corrigées avant remise : « habituée à plus d'agitation » remplacée par les médianes chiffrées, « identiques au centième de milliardième » (l'écart réel est de 10⁻¹³) remplacée par « à l'arrondi informatique près ».

## Étape 8 bis — Modèle GARCH(1,1) (2026-12-13, branche `feature/garch`)

- **Demandé à l'IA** : ajouter le GARCH(1,1) de la section 6, point 13 : `arch` dans `requirements.txt`, une fonction d'estimation (rendements × 100, loi de Student) renvoyant paramètres, persistance, demi-vie, vol de long terme et prévisions à 1, 5 et 20 jours, avec gestion des échecs ; un bloc dans l'onglet Situation actuelle (prévisions, repères, trajectoire, avertissement), mis en cache ; des tests ; un contrôle de bon sens sur ENR.DE et S92.DE ; la définition dans la Méthodologie.
- **Produit** :
  - `arch` était déjà installé dans le `.venv` (prévu par CLAUDE.md dès le départ) : ajouté à `requirements.txt` (`arch>=9.0,<10`), note retirée de `requirements-dev.txt`.
  - `indicators.garch_forecast` : moyenne constante, GARCH(1,1), loi de Student. Ne lève jamais d'exception : renvoie `ok=False` et un message si l'historique est trop court, si l'estimation échoue ou ne converge pas, ou si la persistance est ≥ 1 (pas de niveau de long terme). Calculs dérivés isolés dans `garch_statistics` (persistance, demi-vie = ln 0,5 / ln persistance, vol de long terme = √(ω / (1 − α − β) × 252)) et `average_vol_path`.
  - `charts.garch_forecast_chart` ; bloc `garch_block` dans `app.py`, estimation mise en cache 12 h (`st.cache_data`) ; ligne GARCH et point d'attention dans la Méthodologie.
  - 10 tests : sur une série simulée avec des paramètres connus (α = 0,08, β = 0,90), persistance < 1, paramètres retrouvés, vol de long terme positive et proche de la valeur théorique (25,1 %), prévision qui se rapproche du long terme à chaque horizon ; calculs dérivés vérifiés à la main ; échecs propres (historique trop court, rendements constants → « l'estimation n'a pas convergé »).
- **Choix à signaler (non précisé par la section 6)** : la « prévision à h jours » est la vol annualisée attendue **en moyenne sur les h prochaines séances** (moyenne des variances prévues), et non la vol du seul jour t+h. Elle est ainsi directement comparable à la vol glissante 20 j. Les deux coïncident à 1 jour. Moyenne du modèle : constante (non précisée non plus).
- **Contrôle de bon sens (données au 11/12/2026)** :

  | | Vol 20 j actuelle | Prochaine séance | 5 séances | 20 séances | Long terme | Persistance | Demi-vie |
  |---|---|---|---|---|---|---|---|
  | ENR.DE | 58,3 % | 44,1 % | 45,6 % | 47,3 % | 48,0 % | 0,76 | 2,5 séances |
  | S92.DE | 56,0 % | 51,4 % | 55,0 % | 60,7 % | 64,9 % | 0,86 | 4,6 séances |

  Pour les deux titres, l'écart entre la prévision et le long terme diminue à chaque horizon (ENR.DE : 3,9 → 2,4 → 0,8 → 0,3 → 0,1 point à 1, 5, 20, 60 et 120 séances). Les prévisions d'`arch` ont été recoupées avec la formule théorique du GARCH, variance(t+h) = long terme + persistance^(h−1) × (variance(t+1) − long terme) : écart maximal de 10⁻¹⁴.
- **Hypothèse de l'IA corrigée** : l'IA avait écrit dans la Méthodologie que les krachs isolés de 2023 expliquaient la faible persistance de Siemens Energy. Testée avant remise, l'hypothèse s'est révélée en grande partie fausse : sans les deux krachs, la persistance ne passe que de 0,76 à 0,83 ; sur les seules données depuis 2024, elle vaut 0,72. La phrase a été remplacée par une formulation générale exacte.
- **Vérifié** : 68 tests passent ; scénarios d'interface sans exception ; bloc relu à l'image dans l'application réelle ; installation dans un environnement vierge (`arch`, scipy, statsmodels installés sans erreur), scénarios et tests repassés.

## Étape 8 ter — Mise à jour du README pour le GARCH (2026-12-13, branche `feature/garch`)

- **Demandé à l'IA** : mettre à jour le README (retirer « GARCH non implémenté » des pistes ; ajouter le GARCH dans la description de l'onglet Situation actuelle, la méthodologie et les technologies ; ajouter l'exemple de l'explication erronée sur la persistance) ; ajouter une capture du bloc GARCH si utile ; vérifier la cohérence du README.
- **Produit** : capture `docs/captures/5_garch.png` (bloc complet : avertissement, prévisions, trajectoire), paragraphe de lecture des chiffres GARCH, ligne GARCH dans la méthodologie, `arch` dans les technologies, limite de la prévision GARCH, 4e exemple dans « Utilisation de l'IA », piste « GARCH » remplacée par l'automatisation du cache.
- **Vérifié** : plus aucune mention périmée (« 58 tests », « non implémenté », « Trois exemples ») ; nombre de tests (68) recompté avec `pytest --collect-only` ; 5 liens d'images valides ; chiffres du paragraphe GARCH identiques à l'application (44,1 %, 58,3 %, 48,0 %).
- **Corrigé à la relecture** : deux phrases attribuaient à l'utilisatrice des vérifications que l'IA avait faites d'elle-même (« j'ai fait tester… »). Remplacées par des tournures factuelles (« l'hypothèse a été testée… », « la règle a été testée… »).

## Étape 8 quater — Nettoyage de CLAUDE.md (2026-12-13, branche `feature/garch`)

- **Demandé à l'IA** : rendre `CLAUDE.md`, public dans le dépôt, lisible comme un cahier des charges professionnel destiné à l'IA ; retirer les consignes d'explication pédagogique ; garder les règles techniques ; mettre à jour les sections dépassées ; ne pas toucher aux formules de la section 6 ; ajouter dans le README une phrase présentant `CLAUDE.md`. Ajouter aussi la règle : jamais de mention « Generated with Claude Code » ni de ligne « Co-Authored-By: Claude ».
- **Produit** : section 0 réécrite (compte rendu de fin d'étape sur ce qui a été fait, vérifié et incertain ; Python 3.12 via `.venv\Scripts\python` ; vérification de l'état du projet par commande ; branche principale `main`, branches dédiées et Pull Requests, pas de commit sans demande ; règle sur les mentions d'attribution) ; sections 4, 5, 7 et 10 mises à jour (GARCH réalisé, `requirements-dev.txt`, `test_summary.py`, tests GARCH).
- **Vérifié** : section 6 identique octet pour octet à la version précédente (comparaison automatique) ; plus aucune mention de niveau en finance ni de consigne pédagogique ; 68 tests passent.

## Étape 9 — Revue finale (2026-12-13, branche `main`)

- **Demandé à l'IA** : une revue finale « comme un recruteur exigeant » : couverture des besoins de la section 2, README utilisable depuis zéro et à jour, `CLAUDE.md` professionnel et à jour, absence de code mort, de `print` de debug et de fichiers inutiles, clarté des noms et commentaires, pytest.
- **Vérifié** :
  - analyse statique (script `ast`) : aucun import inutilisé, aucune fonction jamais appelée, aucune fonction sans docstring ;
  - recherche de `print`, `TODO` et de formulations périmées ;
  - clone neuf du dépôt, installation et lancement exactement selon les commandes du README (Windows), 68 tests passés ; 6 scénarios d'interface sans exception ; notebook ré-exécuté sans erreur.
- **Problèmes trouvés et corrigés** :
  1. Constante `DEFAULT_TICKER` définie mais jamais utilisée : le titre par défaut dépendait de l'ordre du dictionnaire. Elle est maintenant utilisée pour la sélection initiale.
  2. `data/.gitkeep` et `docs/captures/.gitkeep` inutiles (dossiers non vides) : supprimés.
  3. Commentaires internes périmés dans `indicators.py` (« bonus », « validé à l'étape 3 ») : remplacés.
  4. `CLAUDE.md` : « Python 3.11 / 3.12 » contredisait la section 0 (3.12 seul testé) ; mot « (bonus) » retiré au point 13 de la section 6, formules inchangées.
  5. README : `CLAUDE.md` et `.streamlit/config.toml` manquaient dans la structure du code.
- **Conservé volontairement** : le `print` de `data_loader.py` est la sortie de la commande `python -m src.data_loader` (affichage des fichiers mis à jour), pas un reste de debug ; `annualized_volatility` n'est utilisée que par les tests, car elle sert de référence au test exigé « vol de rendements constants = 0 ».

## Limites de l'IA constatées

- **Affirmation fausse sur l'état du projet** : l'IA a annoncé que l'environnement `.venv` n'existait pas, alors qu'il existait. Sa recherche de fichiers excluait volontairement ce dossier, et elle en a tiré une conclusion sans vérifier. Corrigé par l'utilisatrice → toujours confirmer un constat par une commande ciblée (`pip list`).
- **Information périmée présentée comme actuelle** : à l'étape 7, l'IA a écrit que la branche courante était `master`, en se fiant à un instantané de l'état git pris au début de la session, sans relancer `git branch`. La branche était en réalité `main` : `git reflog` montre qu'elle a été renommée de `master` en `main` juste après le premier commit, et toutes les étapes ont été commitées sur `main`. Corrigé par l'utilisatrice → même erreur de fond que pour le `.venv` : tout fait sur l'état du projet doit être vérifié par une commande au moment où on l'affirme.
- **Règle de nettoyage trop large au premier jet** : pour supprimer les jours figés de SMA Solar, la première idée aurait aussi effacé 1 490 vraies séances du DAX. L'erreur a été évitée parce que la règle a été testée sur les trois titres avant d'être appliquée.
- **Formules absentes du cahier des charges** : quand une formule manque (initialisation EWMA, bornes exactes des régimes, décomposition du risque), l'IA doit faire un choix. Ces choix ont été signalés et, pour la décomposition, validés avant le codage ; ils restent des interprétations.
- **Textes écrits avant les résultats** : l'IA a rédigé des interprétations avant d'exécuter le notebook. Elles ont dû être relues et ajustées selon les vrais chiffres. Un commentaire produit par l'IA ne vaut qu'une fois confronté aux sorties réelles.
- **Auto-vérification** : quand l'IA écrit à la fois le code et sa vérification, une même erreur de compréhension peut se retrouver des deux côtés. Les vérifications les plus solides restent celles qui confrontent les résultats à des faits extérieurs (dates des krachs de 2023, résultats connus de cas synthétiques).
- **Graphiques non vérifiables sans rendu** : le code des graphiques était juste, mais les premiers rendus avaient cinq défauts de mise en page (chevauchements, couleurs). Ils n'étaient visibles qu'en regardant les images : un graphique produit par l'IA doit être affiché et relu, pas seulement exécuté.
- **Commandes mal construites** : une commande shell trop compliquée n'a rien modifié sans afficher d'erreur. Sans contrôle après coup, l'IA aurait pu croire la modification appliquée.
