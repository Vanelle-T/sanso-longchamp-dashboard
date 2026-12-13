"""Paramètres centralisés du projet : tickers, fenêtres, seuils et constantes.

Tout ce qui pourrait être modifié (titre par défaut, seuils de régimes...) est
regroupé ici pour ne pas être dispersé dans le code.
"""

from pathlib import Path

import numpy as np

# --- Titres et indice de référence (CLAUDE.md, section 3) -------------------

DEFAULT_TICKER: str = "ENR.DE"

# Titres proposés dans la liste déroulante : ticker Yahoo Finance -> nom affiché.
TICKERS: dict[str, str] = {
    "ENR.DE": "Siemens Energy",
    "S92.DE": "SMA Solar Technology",
}

# Suffixes Yahoo Finance des places cotant en euros (pour l'unité de l'axe des cours).
EURO_SUFFIXES: tuple[str, ...] = (
    ".DE", ".F", ".PA", ".AS", ".BR", ".MI", ".MC", ".LS", ".HE", ".VI", ".IR",
)

BENCHMARK_TICKER: str = "^GDAXI"
BENCHMARK_NAME: str = "DAX"

# Tickers dont un cache CSV de secours est versionné dans data/.
CACHED_TICKERS: list[str] = [*TICKERS, BENCHMARK_TICKER]

# --- Données ----------------------------------------------------------------

PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
DATA_DIR: Path = PROJECT_ROOT / "data"

DATA_SOURCE: str = "Yahoo Finance (yfinance), prix ajustés"
PRICE_COLUMNS: list[str] = ["Open", "High", "Low", "Close", "Volume"]

# Historique minimal pour que les statistiques aient un sens (section 8).
MIN_HISTORY_DAYS: int = 300

# Durée de vie du cache Streamlit (section 8) : 12 heures.
CACHE_TTL_SECONDS: int = 12 * 60 * 60

# Périodes d'affichage : libellé -> nombre d'années (None = tout l'historique).
# Elles ne changent QUE l'affichage, jamais les calculs (section 3).
DISPLAY_PERIODS: dict[str, int | None] = {
    "1 an": 1,
    "3 ans": 3,
    "5 ans": 5,
    "Max": None,
}

# --- Indicateurs (section 6) ------------------------------------------------

TRADING_DAYS_PER_YEAR: int = 252
ANNUALIZATION_FACTOR: float = float(np.sqrt(TRADING_DAYS_PER_YEAR))

VOL_WINDOWS: list[int] = [20, 60, 120]
DEFAULT_VOL_WINDOW: int = 20
RANGE_VOL_WINDOW: int = 20  # Parkinson et Garman-Klass
CONE_WINDOWS: list[int] = [10, 20, 60, 120, 250]

EWMA_LAMBDA: float = 0.94
EWMA_INIT_PERIOD: int = 20

MIN_EXPANDING_PERIODS: int = 250  # percentiles en expansion

BETA_WINDOW: int = 120
CORRELATION_WINDOW: int = 120
RATIO_WINDOW: int = 60

N_EXTREME_DAYS: int = 10

# GARCH(1,1) (section 6, point 13).
GARCH_HORIZONS: list[int] = [1, 5, 20]
GARCH_PATH_HORIZON: int = 120  # longueur de la trajectoire affichée (jours de Bourse)
GARCH_MIN_OBS: int = 250  # nombre minimal de rendements pour estimer le modèle

# --- Lecture rapide (summary.py) ---------------------------------------------

# En dessous de cet écart (en points de vol) sur un mois, la vol est dite « stable ».
STABLE_CHANGE_POINTS: float = 2.0
# Part de la variance expliquée par l'indice : en dessous du premier seuil, l'agitation est
# « surtout propre au titre » ; au-dessus du second, « surtout liée au marché » ; entre les deux,
# « partagée ».
MARKET_SHARE_LOW: float = 40.0
MARKET_SHARE_HIGH: float = 60.0

# --- Régimes de volatilité (section 6, point 8) -----------------------------

# Bornes en percentile historique de la vol 20 j.
REGIME_THRESHOLDS: dict[str, float] = {
    "calme_max": 25.0,
    "normal_max": 75.0,
    "eleve_max": 90.0,
}
REGIME_LABELS: list[str] = ["Calme", "Normal", "Élevé", "Extrême"]

# Couleurs : une couleur principale, rouge réservé au régime extrême (section 7).
REGIME_COLORS: dict[str, str] = {
    "Calme": "#9dc8f7",
    "Normal": "#f2f2f2",
    "Élevé": "#f6d9a8",
    "Extrême": "#e8a3a3",
}
