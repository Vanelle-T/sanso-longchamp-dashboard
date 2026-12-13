# CLAUDE.md — Dashboard d'analyse de volatilité (test technique Sanso Longchamp AM)

Ce fichier est le cahier des charges du projet. Lis-le entièrement avant chaque étape et respecte-le.

## 0. Règles de travail (à respecter en priorité)

- Travaille **étape par étape** : ne fais que l'étape demandée, puis arrête-toi et rends compte de ce qui a été fait, de ce qui a été vérifié et des points d'incertitude. Ne crée pas de fichiers hors de la structure définie ci-dessous sans le signaler.
- Environnement : **Windows**, PowerShell, Python 3.12 (testé), environnement virtuel `.venv`. Lance Python et pytest avec `.venv\Scripts\python` et donne les commandes au format Windows.
- **Vérifie l'état du projet par une commande** (branche git, environnement, fichiers) avant de l'affirmer.
- Git : la branche principale est `main` ; chaque évolution se fait sur une branche dédiée et passe par une Pull Request. Ne commite et ne pousse que sur demande explicite.
- Demande avant d'installer une dépendance qui n'est pas listée en section 4.
- Après toute modification de `src/`, lance `pytest` et corrige jusqu'à ce que tout passe.
- Code : fonctions courtes, type hints, docstrings en français, noms explicites. Les fonctions de `src/indicators.py` sont **pures** (entrée DataFrame/Series → sortie DataFrame/Series, aucun appel réseau, aucun Streamlit).
- **N'invente jamais une formule** : utilise exactement celles de la section 6. Si tu as un doute, dis-le.
- À la fin de chaque étape, ajoute une entrée dans `docs/journal_ia.md` (voir section 9).
- **N'ajoute jamais de mention « Generated with Claude Code » ni de ligne « Co-Authored-By: Claude »**, ni dans les messages de commit, ni dans les descriptions de Pull Request, ni dans les fichiers du projet.

## 1. Contexte et problématique

L'équipe de gestion actions de Sanso Longchamp AM veut un outil simple pour analyser la volatilité d'un titre coté. L'utilisateur final est un **gérant de portefeuille** : expert en finance, pressé, il veut une réponse claire en quelques secondes.

Le dashboard doit permettre de comprendre rapidement **deux choses** :

1. **Comment le niveau de volatilité du titre a évolué** dans le temps.
2. **Si la situation actuelle paraît particulière** par rapport à son historique.

Restitution attendue : (1) une application qu'on peut lancer et tester, (2) un code consultable, (3) une démarche facile à comprendre.

## 2. Correspondance besoin → fonctionnalités (fil rouge du projet)

| Besoin du gérant | Réponse dans le dashboard |
|---|---|
| Voir l'évolution de la volatilité | Courbes de volatilité glissante 20 / 60 / 120 j annualisée + EWMA, alignées sous le cours, avec les régimes en fond coloré |
| Savoir si la situation actuelle est particulière | KPI : volatilité 20 j actuelle, **percentile historique**, z-score, régime ; cône de volatilité ; histogramme avec marqueur « aujourd'hui » ; texte de « lecture rapide » |
| Distinguer risque propre au titre / risque de marché | Comparaison avec le DAX : volatilités superposées, ratio de volatilité, bêta glissant |
| Relier les pics à des événements | Tableau des 10 plus fortes variations journalières (date, rendement) |
| Comprendre la démarche | Onglet « Méthodologie » + README |

Toute fonctionnalité ajoutée doit servir l'une de ces lignes. Pas de fonctionnalités gadgets.

## 3. Choix de cadrage (justifiés dans le README)

- **Titre par défaut** : Siemens Energy (`ENR.DE`, Xetra). Historique riche en épisodes de volatilité (introduction en Bourse en septembre 2020, crise Siemens Gamesa en 2023, forte remontée ensuite).
- **Autres titres proposés** : SMA Solar Technology (`S92.DE`), plus un champ libre pour saisir un autre ticker Yahoo Finance européen.
- **Indice de référence** : DAX (`^GDAXI`).
- **Période** : tout l'historique disponible est téléchargé. Le sélecteur de période (1 an, 3 ans, 5 ans, Max) ne change **que l'affichage**. Les percentiles, z-scores, régimes et le cône sont **toujours calculés sur tout l'historique** (sinon la comparaison « par rapport à son historique » n'a pas de sens).
- **Source de données** : Yahoo Finance via `yfinance` (gratuit, sans clé). Limite connue : bibliothèque non officielle, peut échouer ; d'où un cache CSV de secours versionné dans `data/`.
- **Prix ajustés** (`auto_adjust=True`) pour neutraliser dividendes et divisions d'actions.
- Volatilité **réalisée** uniquement (la volatilité implicite nécessite des données d'options non disponibles gratuitement : à mentionner comme piste d'amélioration).

## 4. Stack technique

- Python 3.11 / 3.12
- `yfinance`, `pandas`, `numpy` : récupération et calculs
- `plotly` : graphiques interactifs
- `streamlit` : application web
- `arch` : modèle GARCH(1,1)
- `pytest` : tests
- Déploiement : Streamlit Community Cloud (depuis le dépôt GitHub)

`requirements.txt` avec versions minimales (`>=`) et borne haute à la prochaine version majeure, testé dans un environnement vierge. Les outils de développement (pytest, notebook, export d'images) sont dans `requirements-dev.txt`.

## 5. Structure du dépôt

```
.
├── app.py                  # Application Streamlit (présentation uniquement)
├── src/
│   ├── __init__.py
│   ├── config.py           # Tickers, fenêtres, seuils de régimes, constantes
│   ├── data_loader.py      # Téléchargement yfinance + cache CSV + nettoyage
│   ├── indicators.py       # Tous les calculs, GARCH compris (fonctions pures)
│   ├── charts.py           # Fonctions qui construisent les figures Plotly
│   └── summary.py          # Génère le texte de « lecture rapide »
├── tests/
│   ├── test_indicators.py
│   ├── test_data_loader.py
│   └── test_summary.py
├── data/                   # Cache CSV (ENR.DE, S92.DE, ^GDAXI)
├── notebooks/
│   └── verification_calculs.ipynb   # Vérification manuelle des indicateurs
├── docs/
│   ├── journal_ia.md       # Usage de l'IA, vérifications, limites
│   └── captures/           # Captures d'écran pour le README
├── .streamlit/config.toml  # Thème sobre
├── requirements.txt
├── requirements-dev.txt
├── .gitignore
└── README.md
```

## 6. Indicateurs — formules exactes

Notations : `C` clôture, `O` ouverture, `H` plus haut, `L` plus bas (prix ajustés), `t` = jour. Facteur d'annualisation : `ANN = sqrt(252)`. Volatilités exprimées en **% annualisé**.

1. **Rendement logarithmique** : `r_t = ln(C_t / C_{t-1})`.
2. **Volatilité historique glissante** (fenêtres 20, 60, 120) : `vol_N_t = std(r_{t-N+1..t}, ddof=1) * ANN`. Exiger `N` observations (`min_periods=N`).
3. **EWMA (RiskMetrics, λ = 0,94)** : `σ²_t = λ σ²_{t-1} + (1-λ) r²_{t-1}` ; vol = `sqrt(σ²_t) * ANN`. Initialisation : variance des 20 premiers rendements. (Équivalent pandas acceptable : `r.pow(2).ewm(alpha=1-λ, adjust=False).mean()` décalé d'un jour — documenter le choix.)
4. **Parkinson** (fenêtre 20) : `σ² = (1 / (4 ln 2)) * mean( ln(H/L)² )` ; vol = `sqrt(σ²) * ANN`.
5. **Garman-Klass** (fenêtre 20) : `σ² = mean( 0.5 * ln(H/L)² − (2 ln 2 − 1) * ln(C/O)² )` ; vol = `sqrt(σ²) * ANN`.
6. **Percentile historique** de la valeur actuelle : part des valeurs historiques (non NaN, tout l'historique) **inférieures ou égales** à la valeur actuelle, en %. Fournir aussi la série de percentiles en expansion (sans regard vers le futur) pour colorer l'historique : au jour t, percentile de `vol_t` parmi `vol_1..vol_t`, avec au moins 250 valeurs.
7. **Z-score** : `(vol_actuelle − moyenne_historique) / écart-type_historique` sur la vol 20 j.
8. **Régimes** (sur la vol 20 j, selon les percentiles) — seuils dans `config.py` :
   - Calme : < 25e percentile
   - Normal : 25e – 75e
   - Élevé : 75e – 90e
   - Extrême : > 90e
   Pour le fond coloré historique, utiliser les percentiles en expansion (point 6) afin d'éviter le biais de regard vers le futur.
9. **Cône de volatilité** : pour les fenêtres [10, 20, 60, 120, 250], calculer sur tout l'historique min, 25e percentile, médiane, 75e percentile, max de la vol glissante, et la valeur actuelle.
10. **Comparaison marché** (dates alignées par jointure interne titre/DAX) :
    - Vol 20 j et 60 j du DAX (même formule).
    - **Ratio de volatilité** = vol_titre_60 / vol_DAX_60.
    - **Bêta glissant 120 j** = `cov(r_titre, r_DAX) / var(r_DAX)` sur 120 jours.
    - **Corrélation glissante 120 j**.
11. **Drawdown** : `C_t / max(C_1..C_t) − 1` ; drawdown maximal sur la période affichée.
12. **Jours extrêmes** : 10 plus grandes valeurs de `|r_t|` (date, rendement simple en %, `C_t`).
13. **GARCH(1,1)** (bonus) : avec `arch`, rendements ×100, loi normale ou Student, prévision de la volatilité annualisée à 1, 5 et 20 jours. Afficher clairement « estimation de modèle, pas une certitude ».

## 7. Dashboard — disposition

**Barre latérale** : choix du titre (liste + champ libre), période d'affichage, fenêtre principale (20/60/120), bouton « Rafraîchir les données », date de dernière mise à jour, source.

**En-tête** :
- Titre : nom de l'entreprise + ticker.
- 4 KPI (`st.metric`) : Vol 20 j actuelle (avec variation sur 1 mois), Percentile historique, Régime (avec couleur), Ratio vs DAX.
- **Encadré « Lecture rapide »** (généré par `summary.py`, 3 à 4 phrases factuelles), par exemple : « La volatilité à 20 jours de Siemens Energy est de 38 %, plus élevée que 82 % des jours depuis 2020 (régime élevé). Elle a augmenté de 9 points en un mois. Elle est 2,1 fois supérieure à celle du DAX : l'agitation est surtout propre au titre. » Aucune recommandation d'achat ou de vente, aucune prédiction de prix.

**Onglets** :
1. **Évolution** : cours (haut) + volatilités 20/60/120 j et EWMA (bas), axes X partagés, régimes en fond coloré, drawdown en option.
2. **Situation actuelle** : cône de volatilité avec point « aujourd'hui » ; histogramme de la vol 20 j avec ligne verticale « aujourd'hui » ; comparaison des estimateurs (close-to-close, EWMA, Parkinson, Garman-Klass) ; prévision GARCH à 1, 5 et 20 jours (comparée à la vol 20 j et à la vol de long terme du modèle, avec sa trajectoire et l'avertissement « estimation de modèle, pas une certitude ; ne prévoit pas la direction du prix »), estimation mise en cache.
3. **Comparaison marché** : vol titre vs vol DAX, ratio, bêta et corrélation glissants.
4. **Événements** : tableau des jours extrêmes.
5. **Méthodologie** : définitions courtes de chaque indicateur, source, période, limites.

**Style** : sobre et professionnel (fond clair, une couleur principale, rouge réservé au régime extrême), titres d'axes avec unités (%), infobulles lisibles, pas d'emojis. Chaque graphique a un titre qui dit ce qu'il montre et une phrase d'aide (`st.caption`) sur comment le lire.

## 8. Robustesse

- `st.cache_data` (TTL 12 h) sur le chargement des données.
- Si `yfinance` échoue ou renvoie un DataFrame vide : charger le CSV de `data/` et afficher un avertissement discret avec la date des données.
- Ticker invalide ou historique < 300 jours : message d'erreur clair, pas de plantage.
- Nettoyage : supprimer les lignes sans clôture, trier par date, supprimer les doublons, gérer les colonnes MultiIndex renvoyées par certaines versions de `yfinance`.

## 9. Journal d'usage de l'IA (`docs/journal_ia.md`)

Pour chaque étape : ce qui a été demandé à l'IA, ce qu'elle a produit, **ce qui a été vérifié et comment** (calcul manuel dans le notebook, test, comparaison à une source), erreurs ou approximations corrigées. Terminer par une section « Limites de l'IA constatées ». L'entreprise accorde de l'importance à la maîtrise de l'outil et à la connaissance de ses limites.

## 10. Tests minimum (`tests/`)

- Vol annualisée d'une série de rendements constants = 0.
- Vol d'une série synthétique de rendements gaussiens d'écart-type quotidien 0,01 ≈ 15,9 % (tolérance raisonnable).
- La vol glissante renvoie NaN avant N observations.
- Percentile : valeur maximale → 100 ; valeur minimale → proche de 0.
- Régimes : bonnes catégories aux seuils.
- Bêta d'une série contre elle-même = 1 ; contre 2× elle-même = 2.
- Drawdown toujours ≤ 0 et = 0 au plus haut.
- GARCH : persistance < 1, vol de long terme positive, prévision qui converge vers la vol de long terme quand l'horizon augmente ; échec géré proprement (historique trop court, non-convergence).
- Data loader : bascule sur le cache si le téléchargement renvoie un DataFrame vide (mock).

## 11. README (structure imposée)

1. Titre + capture d'écran + lien vers l'application en ligne
2. Objectif (la problématique en 2 phrases)
3. Ce que montre le dashboard (le tableau de la section 2)
4. Choix et justifications (titre, source, période, indicateurs, technos)
5. Lancer le projet en local (commandes Windows et macOS/Linux)
6. Structure du code
7. Méthodologie (formules résumées)
8. Utilisation de l'IA (résumé + lien vers `docs/journal_ia.md`)
9. Limites et pistes d'amélioration (volatilité implicite, données intraday, alertes, autres titres, source payante plus fiable)
