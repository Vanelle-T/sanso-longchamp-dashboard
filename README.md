# Dashboard d'analyse de volatilité — Sanso Longchamp AM

Outil d'aide à la lecture de la volatilité d'une action cotée, réalisé dans le cadre du test technique de Sanso Longchamp AM.

**[Ouvrir l'application en ligne](https://sanso-longchamp-dashboard.streamlit.app/)** · [Code source sur GitHub](https://github.com/Vanelle-T/sanso-longchamp-dashboard)

> Sur l'offre gratuite de Streamlit, l'application se met en veille quand elle n'est pas utilisée : au premier accès, elle redémarre en 30 secondes environ.

![En-tête du dashboard : KPI et lecture rapide pour Siemens Energy](docs/captures/1_entete_kpi.png)

*Les chiffres cités dans ce README datent du **11/12/2026**. L'application en ligne télécharge des données à jour : ses chiffres peuvent donc différer de ceux présentés ici.*

## 1. Objectif

Un gérant de portefeuille veut savoir en quelques secondes **comment la volatilité d'un titre a évolué** et **si la situation actuelle est inhabituelle par rapport à son historique**. Le dashboard répond à ces deux questions pour Siemens Energy (par défaut), SMA Solar ou tout autre ticker Yahoo Finance européen, en le comparant au DAX.

## 2. Ce que montre le dashboard

| Besoin du gérant | Réponse dans le dashboard |
|---|---|
| Voir l'évolution de la volatilité | Volatilités glissantes 20 / 60 / 120 jours et EWMA sous le cours, régimes (calme, normal, élevé, extrême) en fond coloré |
| Savoir si la situation actuelle est particulière | 4 KPI (vol 20 j, percentile historique, régime, ratio vs DAX), cône de volatilité, histogramme avec la position d'aujourd'hui, lecture rapide en 4 phrases, prévision GARCH à 1, 5 et 20 séances |
| Distinguer risque propre au titre et risque de marché | Volatilités du titre et du DAX superposées, ratio de volatilité, bêta et corrélation glissants, part du risque expliquée par le DAX |
| Relier les pics à des événements | Tableau des 10 plus fortes variations journalières |
| Comprendre la démarche | Onglet « Méthodologie » et ce README |

### Pourquoi comparer à l'historique : un exemple

| Au 11/12/2026 | Vol 20 j | Percentile historique | Régime |
|---|---|---|---|
| Siemens Energy | 58 % | 84e | Élevé |
| SMA Solar | 56 % | 58e | Normal |

Les deux titres ont presque **le même niveau de volatilité**, mais **pas la même conclusion** : 58 % est haut pour Siemens Energy, dont la volatilité médiane depuis 2020 est de 41 %, et banal pour SMA Solar, dont la médiane depuis 2008 est de 52 %. Un niveau seul ne dit rien ; c'est sa place dans l'historique du titre qui indique si la situation est particulière.

| Évolution | Situation actuelle | Comparaison au marché |
|---|---|---|
| ![Onglet Évolution](docs/captures/2_evolution.png) | ![Onglet Situation actuelle : cône et histogramme](docs/captures/3_situation_actuelle.png) | ![Onglet Comparaison marché](docs/captures/4_comparaison_marche.png) |
| Cours et volatilités, régimes en fond. Les pics de 2023 correspondent à la crise de la filiale éolienne Siemens Gamesa. | Cône : la vol actuelle (losanges) au-dessus de la zone habituelle pour 20 et 60 jours. Histogramme : aujourd'hui face à tous les jours passés. En bas de l'onglet, une prévision GARCH (ci-dessous). | Siemens Energy est environ 3,5 fois plus volatil que le DAX, et le DAX n'explique que 28 % de ses variations. |

**Prévision GARCH (onglet Situation actuelle).** Le modèle prévoit l'ampleur des variations à venir, pas leur sens. Pour Siemens Energy, il attend une volatilité de 44 % sur la prochaine séance, inférieure à la vol 20 j actuelle (58 %) parce que les derniers jours ont été plus calmes, puis un retour progressif vers son niveau de long terme (48 %).

![Bloc de prévision GARCH : prévisions à 1, 5 et 20 séances, repères et trajectoire](docs/captures/5_garch.png)

## 3. Choix et justifications

- **Siemens Energy (`ENR.DE`) par défaut** : historique riche en épisodes de volatilité (introduction en Bourse en 2020, crise Siemens Gamesa en 2023, forte remontée ensuite). **SMA Solar (`S92.DE`)** en second titre, plus un champ libre pour tout ticker Yahoo Finance européen.
- **DAX comme référence** : indice de la place de cotation des deux titres.
- **Yahoo Finance via `yfinance`** : gratuit et sans clé. Comme cette source n'est pas officielle et peut échouer, j'ai versionné un **cache CSV de secours** dans `data/` ; l'application l'utilise automatiquement et le signale.
- **Prix ajustés** des dividendes et des divisions d'actions, pour qu'un détachement de dividende n'apparaisse pas comme une baisse.
- **Calculs sur tout l'historique** : le sélecteur de période (1 an, 3 ans, 5 ans, Max) ne change que l'affichage. Sinon, « par rapport à son historique » n'aurait pas de sens.
- **Régimes fondés sur le percentile plutôt que sur le z-score** : quelques pics extrêmes (jusqu'à 184 % en 2023) gonflent la moyenne et l'écart-type, ce qui écrase le z-score (0,45 pour Siemens Energy alors que sa vol dépasse 84 % de son historique). Le percentile n'est pas sensible à ces valeurs extrêmes.
- **Technologies** : Python, pandas et numpy pour les calculs, `arch` pour le modèle GARCH, Plotly pour les graphiques interactifs, Streamlit pour l'application, déployée sur Streamlit Community Cloud. Tests avec pytest.

## 4. Lancer le projet en local

Prérequis : Python 3.12 (version testée).

**Windows (PowerShell)**

```powershell
git clone https://github.com/Vanelle-T/sanso-longchamp-dashboard.git
cd sanso-longchamp-dashboard
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m streamlit run app.py
```

**macOS / Linux**

```bash
git clone https://github.com/Vanelle-T/sanso-longchamp-dashboard.git
cd sanso-longchamp-dashboard
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py
```

L'application s'ouvre sur http://localhost:8501.

**Tests et notebook de vérification** : `requirements-dev.txt` ajoute pytest et les outils du notebook.

```powershell
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest
```

(sous macOS / Linux, remplacer `.venv\Scripts\python` par `.venv/bin/python`). Lancer pytest avec `python -m` rend le dossier `src/` importable sans configuration supplémentaire.

**Mettre à jour le cache CSV** : il n'est pas mis à jour automatiquement, pour que les fichiers versionnés ne changent pas à chaque lancement. Pour le rafraîchir :

```powershell
.venv\Scripts\python -m src.data_loader
git add data/*.csv
git commit -m "Mise à jour du cache de données"
```

## 5. Structure du code

```
.
├── app.py                  # Application Streamlit : présentation uniquement
├── src/
│   ├── config.py           # Tickers, fenêtres, seuils des régimes, couleurs
│   ├── data_loader.py      # Téléchargement yfinance, nettoyage, cache CSV de secours
│   ├── indicators.py       # Tous les calculs, GARCH compris (fonctions pures, sans réseau ni Streamlit)
│   ├── charts.py           # Figures Plotly (mise en forme, aucun calcul financier)
│   └── summary.py          # Texte de la « Lecture rapide »
├── tests/                  # 68 tests (données, indicateurs, GARCH, lecture rapide)
├── data/                   # Cache CSV : ENR.DE, S92.DE, DAX (_GDAXI)
├── notebooks/
│   └── verification_calculs.ipynb   # Recalcul à la main des indicateurs
├── docs/
│   ├── journal_ia.md       # Journal d'utilisation de l'IA
│   └── captures/           # Captures d'écran du README
├── .streamlit/config.toml  # Thème de l'application
├── requirements.txt        # Dépendances de l'application
├── requirements-dev.txt    # Dépendances de développement (tests, notebook)
└── CLAUDE.md               # Cahier des charges rédigé pour encadrer l'IA
```

Le code suit une chaîne simple : **chargement → calculs → graphiques → présentation**. Chaque couche ne dépend que de la précédente, ce qui permet de tester les calculs sans lancer l'application.

## 6. Méthodologie

Toutes les volatilités sont des volatilités **réalisées**, annualisées (× √252) et exprimées en %.

| Indicateur | Définition |
|---|---|
| Rendement | Logarithmique : ln(clôture du jour / clôture de la veille) |
| Vol glissante 20 / 60 / 120 j | Écart-type des rendements des N dernières séances × √252 |
| EWMA (λ = 0,94) | Variance mise à jour chaque jour (94 % de la veille + 6 % du dernier rendement²), méthode RiskMetrics |
| Parkinson, Garman-Klass (20 j) | Estimateurs utilisant aussi plus haut, plus bas et ouverture de chaque séance |
| Percentile | Part des séances passées où la vol 20 j était inférieure ou égale à aujourd'hui |
| Régime | Calme < 25e percentile ≤ Normal ≤ 75e < Élevé ≤ 90e < Extrême |
| Cône | Min, quartiles, médiane, max et valeur actuelle de la vol pour 10, 20, 60, 120 et 250 jours |
| Ratio vs DAX | Vol 60 j du titre / vol 60 j du DAX |
| Bêta, corrélation (120 j) | Sensibilité et force du lien entre les rendements du titre et ceux du DAX |
| Part du risque liée au DAX | (bêta × vol DAX)² / variance du titre sur 60 jours, c'est-à-dire la corrélation au carré |
| GARCH(1,1) | Variance du jour = ω + α × (choc de la veille)² + β × (variance de la veille), estimée sur tout l'historique (loi de Student). Persistance α + β, demi-vie d'un choc, vol de long terme √(ω / (1 − α − β) × 252). Prévision à h séances = vol attendue en moyenne sur ces h séances |

Deux précautions pour éviter les biais :
- **Pas de regard vers le futur** : le fond coloré des régimes compare chaque jour à son seul passé (à partir de 250 jours d'historique).
- **Nettoyage des données** : les jours fériés « figés », où Yahoo recopie le cours de la veille, sont supprimés, car ils feraient baisser la volatilité à tort.

Le détail (effet « plateau » de la vol glissante, limites de Parkinson et Garman-Klass, etc.) est dans l'onglet **Méthodologie** de l'application.

## 7. Utilisation de l'IA

J'ai développé ce projet avec **Claude Code**, qui a écrit le code étape par étape, à partir d'un cahier des charges que j'ai rédigé (formules exactes, structure, tests attendus). À chaque étape, j'ai contrôlé le résultat avant de passer à la suivante.

Ce cahier des charges est le fichier [`CLAUDE.md`](CLAUDE.md), à la racine du dépôt : je l'ai rédigé pour encadrer l'IA (règles de travail, structure du code, formules exactes à appliquer sans les réinterpréter, tests minimum attendus), et Claude Code le relit avant chaque étape.

**Ce que j'ai contrôlé**
- **Calculs** : un notebook ([`notebooks/verification_calculs.ipynb`](notebooks/verification_calculs.ipynb)) recalcule à la main, avec de simples boucles, la vol 20 j, le percentile et le bêta de Siemens Energy, puis les compare au code. Les prévisions GARCH ont été recoupées avec la formule théorique du modèle (écart de 10⁻¹⁴), et le modèle retrouve les paramètres d'une série simulée.
- **Tests** : 68 tests automatiques, dont tous ceux exigés par le cahier des charges (vol nulle pour des rendements constants, bêta d'une série contre elle-même = 1, bascule sur le cache si Yahoo ne répond pas, etc.).
- **Graphiques** : chacun relu à l'image. Cinq défauts ont été corrigés ainsi : une légende sur le titre, un fond de couleur trop vif, une étiquette barrée par une courbe, un titre d'axe trop long, une unité manquante.
- **Déploiement** : application testée dans un environnement Python vierge, y compris avec une panne de Yahoo Finance simulée.

**Quatre exemples tirés du journal**
1. **Une règle trop large repérée à temps.** Pour supprimer les jours fériés figés de SMA Solar, la première règle proposée aurait aussi effacé 1 490 vraies séances du DAX d'avant 1997, où seule la clôture est connue. La règle a été testée sur les trois titres avant d'être appliquée, ce qui a révélé le problème ; la règle retenue ne supprime que les 10 jours fériés de SMA Solar.
2. **Des calculs identiques à l'arrondi informatique près.** Recalculés à la main dans le notebook, la vol 20 j (58,3181 %), le percentile (84,06 %) et le bêta 120 j (1,8323) sont identiques au code, à 10⁻¹³ près. Un bêta 60 j presque égal au bêta 120 j (1,834 contre 1,832) aurait pu cacher un bug : il a été recalculé sur d'autres fenêtres pour confirmer que c'était une coïncidence.
3. **Une explication plausible mais fausse, vérifiée puis corrigée.** Pour expliquer la faible persistance du GARCH de Siemens Energy (0,76 : un choc perd la moitié de son effet en 2,5 séances), l'IA a d'abord écrit que les krachs isolés de 2023 en étaient la cause. L'hypothèse a été testée avant d'être publiée : sans ces deux krachs, la persistance ne passe que de 0,76 à 0,83, et sur les seules données depuis 2024, elle vaut 0,72. L'explication était donc en grande partie fausse ; elle a été remplacée par une formulation générale exacte.
4. **Une leçon sur les limites de l'IA.** À deux reprises, l'IA a affirmé un fait faux sur mon environnement sans l'avoir vérifié : que mon environnement virtuel `.venv` n'existait pas, puis que ma branche git s'appelait `master` (elle s'appelait `main`). J'en retiens qu'une affirmation de l'IA sur l'état du projet doit être vérifiée : je contrôle moi-même par une commande avant de m'y fier.

Le détail de chaque étape (demande, production, vérifications, corrections) est dans le [journal d'utilisation de l'IA](docs/journal_ia.md).

## 8. Limites et pistes d'amélioration

**Limites**
- **Volatilité réalisée uniquement** : elle décrit le passé. La volatilité implicite, qui reflète les anticipations du marché, demanderait des données d'options non disponibles gratuitement.
- **Source non officielle** : `yfinance` peut échouer ou renvoyer des données incomplètes ; le cache CSV limite ce risque mais doit être mis à jour à la main.
- **Données journalières** : les mouvements à l'intérieur d'une séance ne sont connus qu'à travers ouverture, plus haut, plus bas et clôture.
- **Prévision GARCH** : elle suppose que le comportement passé de la volatilité se prolonge et ne prévoit ni les annonces, ni les chocs. Sur ces deux titres, les chocs se dissipent en quelques séances : au-delà de quelques semaines, la prévision n'apporte guère plus que le niveau de long terme.
- **Python 3.11 non testé** : seul Python 3.12 a été vérifié.

**Pistes d'amélioration**
- Ajouter la **volatilité implicite** à partir d'une source de données d'options.
- Utiliser des **données intraday** pour des estimations plus fines.
- Mettre en place des **alertes** (par exemple, passage en régime extrême).
- Permettre la **comparaison de plusieurs titres** côte à côte.
- Passer à une **source de données payante** et plus fiable (Bloomberg, Refinitiv).
- **Automatiser la mise à jour du cache** (par exemple, une tâche planifiée qui rafraîchit les CSV chaque semaine).
