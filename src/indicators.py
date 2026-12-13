"""Calcul des indicateurs de volatilité (CLAUDE.md, section 6).

Toutes les fonctions sont pures : elles reçoivent des Series/DataFrame pandas et
renvoient des Series/DataFrame, sans appel réseau ni Streamlit.

Conventions :
- les volatilités sont exprimées en % annualisé (facteur sqrt(252), puis x 100) ;
- les percentiles sont exprimés en % (de 0 à 100) ;
- le drawdown reste une fraction (C_t / max - 1), comme dans sa formule.
"""

import warnings
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from arch import arch_model

from src import config

ANN: float = config.ANNUALIZATION_FACTOR
TO_PERCENT: float = 100.0


# --- 1. Rendements ------------------------------------------------------------


def log_returns(close: pd.Series) -> pd.Series:
    """Rendement logarithmique r_t = ln(C_t / C_{t-1}) ; NaN le premier jour."""
    return np.log(close / close.shift(1)).rename("log_return")


# --- 2. Volatilité historique glissante --------------------------------------


def annualized_volatility(returns: pd.Series) -> float:
    """Volatilité annualisée (%) de toute une série : std(r, ddof=1) * sqrt(252) * 100."""
    return float(returns.dropna().std(ddof=1) * ANN * TO_PERCENT)


def rolling_volatility(returns: pd.Series, window: int) -> pd.Series:
    """vol_N_t = std(r_{t-N+1..t}, ddof=1) * sqrt(252), en %, avec N observations exigées."""
    vol = returns.rolling(window, min_periods=window).std(ddof=1) * ANN * TO_PERCENT
    return vol.rename(f"vol_{window}")


# --- 3. EWMA (RiskMetrics) ----------------------------------------------------


def ewma_volatility(
    returns: pd.Series,
    lam: float = config.EWMA_LAMBDA,
    init_period: int = config.EWMA_INIT_PERIOD,
) -> pd.Series:
    """Volatilité EWMA : sigma²_t = lam * sigma²_{t-1} + (1 - lam) * r²_{t-1}, en %.

    Récursion exacte de la section 6 (pas l'approximation pandas `ewm`) :
    - initialisation : sigma² = variance (ddof=1) des `init_period` premiers rendements,
      affectée au jour qui suit ces rendements (elle n'utilise que le passé) ;
    - ensuite, chaque jour t utilise sigma²_{t-1} et le rendement r_{t-1} de la veille.
    La valeur au jour t est donc une estimation connue à la clôture de t-1.
    """
    r = returns.dropna()
    result = pd.Series(np.nan, index=returns.index, name="ewma")
    if len(r) <= init_period:
        return result

    values = r.to_numpy()
    variance = np.full(len(values), np.nan)
    variance[init_period] = np.var(values[:init_period], ddof=1)
    for t in range(init_period + 1, len(values)):
        variance[t] = lam * variance[t - 1] + (1 - lam) * values[t - 1] ** 2

    result.loc[r.index] = np.sqrt(variance) * ANN * TO_PERCENT
    return result


# --- 4 et 5. Estimateurs utilisant plus haut / plus bas ----------------------


def parkinson_volatility(
    high: pd.Series, low: pd.Series, window: int = config.RANGE_VOL_WINDOW
) -> pd.Series:
    """Parkinson : sigma² = (1 / (4 ln 2)) * mean(ln(H/L)²) sur `window` jours, en %."""
    log_hl_sq = np.log(high / low) ** 2
    variance = log_hl_sq.rolling(window, min_periods=window).mean() / (4 * np.log(2))
    return (np.sqrt(variance) * ANN * TO_PERCENT).rename(f"parkinson_{window}")


def garman_klass_volatility(
    open_: pd.Series,
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    window: int = config.RANGE_VOL_WINDOW,
) -> pd.Series:
    """Garman-Klass : sigma² = mean(0.5 ln(H/L)² - (2 ln 2 - 1) ln(C/O)²), en %.

    Si la moyenne était négative (cas théorique), la racine donne NaN.
    """
    daily = 0.5 * np.log(high / low) ** 2 - (2 * np.log(2) - 1) * np.log(close / open_) ** 2
    variance = daily.rolling(window, min_periods=window).mean()
    return (np.sqrt(variance.where(variance >= 0)) * ANN * TO_PERCENT).rename(
        f"garman_klass_{window}"
    )


# --- 6. Percentiles historiques -----------------------------------------------


def last_valid(series: pd.Series) -> float:
    """Dernière valeur non NaN d'une série (NaN si la série est vide)."""
    clean = series.dropna()
    return float(clean.iloc[-1]) if not clean.empty else float("nan")


def historical_percentile(series: pd.Series, value: float | None = None) -> float:
    """Part (%) des valeurs historiques non NaN inférieures ou égales à `value`.

    Par défaut, `value` est la valeur actuelle (dernière valeur non NaN).
    """
    history = series.dropna()
    if history.empty:
        return float("nan")
    if value is None:
        value = float(history.iloc[-1])
    return float((history <= value).mean() * TO_PERCENT)


def expanding_percentile(
    series: pd.Series, min_periods: int = config.MIN_EXPANDING_PERIODS
) -> pd.Series:
    """Au jour t, percentile (%) de vol_t parmi vol_1..vol_t (sans regard vers le futur).

    Même définition que `historical_percentile` (valeurs <= vol_t), restreinte au passé.
    NaN tant que moins de `min_periods` valeurs sont disponibles.
    """
    history = series.dropna()
    ranks = history.expanding(min_periods=min_periods).rank(method="max", pct=True)
    return (ranks * TO_PERCENT).reindex(series.index).rename("percentile_expanding")


# --- 7. Z-score ---------------------------------------------------------------


def zscore(series: pd.Series) -> float:
    """(valeur actuelle - moyenne historique) / écart-type historique (ddof=1)."""
    history = series.dropna()
    if len(history) < 2:
        return float("nan")
    return float((history.iloc[-1] - history.mean()) / history.std(ddof=1))


# --- 8. Régimes ---------------------------------------------------------------


def classify_regime(percentile: float) -> str | None:
    """Régime associé à un percentile (%).

    Bornes (seuils de config.REGIME_THRESHOLDS) : Calme < 25 ; Normal de 25 à 75 inclus ;
    Élevé au-delà de 75 et jusqu'à 90 inclus ; Extrême > 90. None si NaN.
    """
    if pd.isna(percentile):
        return None
    thresholds = config.REGIME_THRESHOLDS
    calme, normal, eleve, extreme = config.REGIME_LABELS
    if percentile < thresholds["calme_max"]:
        return calme
    if percentile <= thresholds["normal_max"]:
        return normal
    if percentile <= thresholds["eleve_max"]:
        return eleve
    return extreme


def regime_levels(series: pd.Series) -> dict[str, float]:
    """Valeurs de vol correspondant aux seuils de régimes (25e, 75e, 90e percentiles).

    Sert à tracer les frontières des régimes sur l'histogramme. Calculées par
    `Series.quantile` (interpolation linéaire) sur tout l'historique non NaN.
    """
    history = series.dropna()
    return {
        name: float(history.quantile(threshold / TO_PERCENT))
        for name, threshold in config.REGIME_THRESHOLDS.items()
    }


def regime_series(percentiles: pd.Series) -> pd.Series:
    """Applique `classify_regime` à une série de percentiles (ex. en expansion)."""
    return percentiles.map(classify_regime).rename("regime")


# --- 9. Cône de volatilité ----------------------------------------------------


def volatility_cone(
    returns: pd.Series, windows: list[int] = config.CONE_WINDOWS
) -> pd.DataFrame:
    """Pour chaque fenêtre : min, 25e centile, médiane, 75e centile, max et valeur actuelle.

    Calculé sur tout l'historique de la vol glissante de la fenêtre (en %).
    """
    rows = []
    for window in windows:
        vol = rolling_volatility(returns, window).dropna()
        rows.append(
            {
                "window": window,
                "min": vol.min(),
                "q25": vol.quantile(0.25),
                "median": vol.median(),
                "q75": vol.quantile(0.75),
                "max": vol.max(),
                "current": last_valid(vol),
            }
        )
    return pd.DataFrame(rows).set_index("window")


# --- 10. Comparaison avec le marché --------------------------------------------


def align_closes(stock_close: pd.Series, index_close: pd.Series) -> pd.DataFrame:
    """Jointure interne des clôtures titre / indice : seules les dates communes restent.

    L'alignement est fait sur les prix, avant le calcul des rendements, pour que
    les deux rendements d'un même jour couvrent le même intervalle.
    """
    return pd.concat(
        [stock_close.rename("stock"), index_close.rename("index")], axis=1, join="inner"
    ).dropna()


def volatility_ratio(stock_vol: pd.Series, index_vol: pd.Series) -> pd.Series:
    """Ratio de volatilité = vol_titre / vol_indice (vol 60 j dans le dashboard)."""
    return (stock_vol / index_vol).rename("vol_ratio")


def rolling_beta(
    stock_returns: pd.Series,
    index_returns: pd.Series,
    window: int = config.BETA_WINDOW,
) -> pd.Series:
    """Bêta glissant = cov(r_titre, r_indice) / var(r_indice) sur `window` jours."""
    cov = stock_returns.rolling(window, min_periods=window).cov(index_returns)
    var = index_returns.rolling(window, min_periods=window).var()
    return (cov / var).rename(f"beta_{window}")


def rolling_correlation(
    stock_returns: pd.Series,
    index_returns: pd.Series,
    window: int = config.CORRELATION_WINDOW,
) -> pd.Series:
    """Corrélation glissante des rendements titre / indice sur `window` jours."""
    corr = stock_returns.rolling(window, min_periods=window).corr(index_returns)
    return corr.rename(f"corr_{window}")


def market_variance_share(
    stock_returns: pd.Series,
    index_returns: pd.Series,
    window: int = config.RATIO_WINDOW,
) -> pd.Series:
    """Part (%) de la variance du titre expliquée par l'indice, sur `window` jours.

    Modèle de marché (vérifié dans notebooks/verification_calculs.ipynb) : var_titre = (bêta x vol_indice)² + var_propre,
    avec un bêta calculé sur la même fenêtre. La part du marché vaut alors
    (bêta x vol_indice)² / var_titre, ce qui est exactement la corrélation au carré.
    """
    corr = stock_returns.rolling(window, min_periods=window).corr(index_returns)
    return (corr**2 * TO_PERCENT).rename(f"market_share_{window}")


def market_comparison(stock_close: pd.Series, index_close: pd.Series) -> pd.DataFrame:
    """Tableau de comparaison titre / indice sur les dates communes.

    Colonnes : vol 20 et 60 j du titre et de l'indice, ratio 60 j, bêta et corrélation 120 j,
    part de la variance du titre expliquée par l'indice sur 60 j.
    """
    closes = align_closes(stock_close, index_close)
    r_stock = log_returns(closes["stock"])
    r_index = log_returns(closes["index"])
    ratio_window = config.RATIO_WINDOW
    out = pd.DataFrame(index=closes.index)
    for window in (20, ratio_window):
        out[f"stock_vol_{window}"] = rolling_volatility(r_stock, window)
        out[f"index_vol_{window}"] = rolling_volatility(r_index, window)
    out["vol_ratio"] = volatility_ratio(
        out[f"stock_vol_{ratio_window}"], out[f"index_vol_{ratio_window}"]
    )
    out["beta"] = rolling_beta(r_stock, r_index)
    out["correlation"] = rolling_correlation(r_stock, r_index)
    out["market_share"] = market_variance_share(r_stock, r_index, ratio_window)
    return out


# --- 11. Drawdown ---------------------------------------------------------------


def drawdown(close: pd.Series) -> pd.Series:
    """Drawdown_t = C_t / max(C_1..C_t) - 1 (fraction, toujours <= 0)."""
    return (close / close.cummax() - 1).rename("drawdown")


def max_drawdown(close: pd.Series) -> float:
    """Drawdown maximal (valeur la plus négative) sur la série fournie (période affichée)."""
    return float(drawdown(close).min())


# --- 12. Jours extrêmes ---------------------------------------------------------


def extreme_days(close: pd.Series, n: int = config.N_EXTREME_DAYS) -> pd.DataFrame:
    """Les `n` jours aux plus grandes valeurs de |r_t|, du plus fort au plus faible.

    Colonnes : rendement simple en % (C_t / C_{t-1} - 1) et clôture C_t.
    """
    r = log_returns(close).dropna()
    top_dates = r.abs().nlargest(n).index
    return pd.DataFrame(
        {
            "simple_return_pct": (np.exp(r.loc[top_dates]) - 1) * TO_PERCENT,
            "close": close.loc[top_dates],
        }
    )


# --- 13. GARCH(1,1) ------------------------------------------------------------


@dataclass
class GarchResult:
    """Résultat de l'estimation GARCH(1,1). Si `ok` est faux, `message` explique pourquoi
    et les valeurs numériques sont NaN."""

    ok: bool
    message: str = ""
    omega: float = float("nan")
    alpha: float = float("nan")
    beta: float = float("nan")
    nu: float = float("nan")
    persistence: float = float("nan")
    half_life: float = float("nan")
    long_run_vol: float = float("nan")
    forecasts: dict[int, float] = field(default_factory=dict)
    path: pd.Series = field(default_factory=lambda: pd.Series(dtype=float))


def garch_statistics(omega: float, alpha: float, beta: float) -> dict[str, float]:
    """Grandeurs déduites des paramètres d'un GARCH(1,1) estimé sur des rendements x 100.

    - persistance = alpha + beta : part d'un choc de variance qui subsiste le lendemain ;
    - demi-vie (jours) = ln(0,5) / ln(persistance) : délai pour qu'un choc perde la moitié
      de son effet ;
    - variance de long terme (quotidienne, en %²) = omega / (1 - persistance), puis
      vol de long terme annualisée (%) = sqrt(variance x 252).
    Persistance >= 1 : pas de niveau de long terme (NaN) et demi-vie infinie.
    """
    persistence = alpha + beta
    if persistence >= 1:
        return {"persistence": persistence, "half_life": float("inf"),
                "long_run_vol": float("nan")}
    half_life = float("nan") if persistence <= 0 else np.log(0.5) / np.log(persistence)
    long_run_var = omega / (1 - persistence)
    return {
        "persistence": persistence,
        "half_life": float(half_life),
        "long_run_vol": float(np.sqrt(long_run_var * config.TRADING_DAYS_PER_YEAR)),
    }


def average_vol_path(daily_variances: np.ndarray) -> pd.Series:
    """Vol annualisée (%) attendue en moyenne sur les h prochains jours, pour h = 1..H.

    `daily_variances` : variances quotidiennes prévues (en %², rendements x 100) pour
    les jours t+1..t+H. Vol sur h jours = sqrt(moyenne des h premières variances x 252),
    directement comparable à une vol glissante sur h jours.
    """
    horizons = np.arange(1, len(daily_variances) + 1)
    mean_var = np.cumsum(daily_variances) / horizons
    return pd.Series(
        np.sqrt(mean_var * config.TRADING_DAYS_PER_YEAR), index=horizons, name="garch_vol"
    )


def garch_forecast(
    returns: pd.Series,
    horizons: list[int] = config.GARCH_HORIZONS,
    path_horizon: int = config.GARCH_PATH_HORIZON,
) -> GarchResult:
    """Estime un GARCH(1,1) à loi de Student sur les rendements (x 100) et prévoit la vol.

    Moyenne constante, estimation par maximum de vraisemblance (bibliothèque `arch`).
    La prévision à h jours est la vol annualisée attendue en moyenne sur les h prochains
    jours (voir `average_vol_path`). Ne lève jamais d'exception : en cas d'échec
    (données insuffisantes, erreur, non-convergence, persistance >= 1), renvoie
    `GarchResult(ok=False, message=...)`.
    """
    clean = returns.dropna() * TO_PERCENT
    if len(clean) < config.GARCH_MIN_OBS:
        return GarchResult(ok=False, message=(
            f"historique trop court ({len(clean)} rendements, {config.GARCH_MIN_OBS} requis)"))
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            model = arch_model(clean, mean="Constant", vol="GARCH", p=1, q=1, dist="t")
            fit = model.fit(disp="off")
            variances = fit.forecast(
                horizon=max(path_horizon, *horizons), reindex=False
            ).variance.iloc[-1].to_numpy()
    except Exception as exc:  # arch / scipy peuvent lever des erreurs variées
        return GarchResult(ok=False, message=f"l'estimation a échoué ({type(exc).__name__})")

    if fit.convergence_flag != 0:
        return GarchResult(ok=False, message="l'estimation n'a pas convergé")
    params = fit.params
    omega, alpha, beta = params["omega"], params["alpha[1]"], params["beta[1]"]
    stats = garch_statistics(omega, alpha, beta)
    if not np.isfinite(stats["long_run_vol"]) or not np.all(np.isfinite(variances)):
        return GarchResult(ok=False, message=(
            f"modèle non stationnaire (alpha + beta = {stats['persistence']:.3f} ≥ 1) : "
            "pas de niveau de long terme"))

    path = average_vol_path(variances)
    return GarchResult(
        ok=True,
        omega=float(omega),
        alpha=float(alpha),
        beta=float(beta),
        nu=float(params["nu"]),
        persistence=stats["persistence"],
        half_life=stats["half_life"],
        long_run_vol=stats["long_run_vol"],
        forecasts={h: float(path.loc[h]) for h in horizons},
        path=path.iloc[:path_horizon],
    )


# --- Synthèse -------------------------------------------------------------------


def change_over(series: pd.Series, periods: int = 21) -> float:
    """Variation (en points) entre la dernière valeur et celle d'il y a `periods` jours."""
    clean = series.dropna()
    if len(clean) <= periods:
        return float("nan")
    return float(clean.iloc[-1] - clean.iloc[-1 - periods])


def volatility_table(prices: pd.DataFrame) -> pd.DataFrame:
    """Toutes les séries de volatilité d'un titre, sur tout son historique.

    Colonnes : rendement log, vol 20/60/120 j, EWMA, Parkinson, Garman-Klass,
    percentile en expansion de la vol 20 j et régime correspondant.
    """
    r = log_returns(prices["Close"])
    out = pd.DataFrame({"log_return": r})
    for window in config.VOL_WINDOWS:
        out[f"vol_{window}"] = rolling_volatility(r, window)
    out["ewma"] = ewma_volatility(r)
    out["parkinson"] = parkinson_volatility(prices["High"], prices["Low"])
    out["garman_klass"] = garman_klass_volatility(
        prices["Open"], prices["High"], prices["Low"], prices["Close"]
    )
    out["percentile_expanding"] = expanding_percentile(out["vol_20"])
    out["regime"] = regime_series(out["percentile_expanding"])
    return out
