"""Tests des indicateurs (CLAUDE.md, sections 6 et 10)."""

import numpy as np
import pandas as pd
import pytest

from src import indicators as ind

ANN = np.sqrt(252)


def series(values, start: str = "2020-01-01") -> pd.Series:
    """Série indexée par jours ouvrés."""
    values = np.asarray(values, dtype=float)
    return pd.Series(values, index=pd.bdate_range(start, periods=len(values)))


def gaussian_returns(n: int = 5000, sd: float = 0.01, seed: int = 42) -> pd.Series:
    """Rendements gaussiens synthétiques reproductibles."""
    return series(np.random.default_rng(seed).normal(0.0, sd, n))


# --- Tests imposés par la section 10 -----------------------------------------


def test_vol_de_rendements_constants_est_nulle() -> None:
    returns = series(np.full(300, 0.002))

    assert ind.annualized_volatility(returns) == pytest.approx(0.0, abs=1e-10)
    assert ind.rolling_volatility(returns, 20).dropna().abs().max() < 1e-10


def test_vol_de_rendements_gaussiens_sd_1pct_vaut_environ_15_9pct() -> None:
    # 0,01 * sqrt(252) * 100 = 15,87 %
    assert ind.annualized_volatility(gaussian_returns()) == pytest.approx(15.87, abs=0.5)


@pytest.mark.parametrize("window", [20, 60, 120])
def test_vol_glissante_nan_avant_n_observations(window: int) -> None:
    vol = ind.rolling_volatility(gaussian_returns(n=300), window)

    assert vol.iloc[: window - 1].isna().all()
    assert vol.iloc[window - 1 :].notna().all()


def test_percentile_valeur_max_vaut_100_et_valeur_min_proche_de_0() -> None:
    values = series(np.arange(1, 1001))

    assert ind.historical_percentile(values, values.max()) == 100.0
    assert ind.historical_percentile(values, values.min()) == pytest.approx(0.0, abs=0.2)


@pytest.mark.parametrize(
    ("percentile", "expected"),
    [
        (0.0, "Calme"),
        (24.99, "Calme"),
        (25.0, "Normal"),
        (75.0, "Normal"),
        (75.01, "Élevé"),
        (90.0, "Élevé"),
        (90.01, "Extrême"),
        (100.0, "Extrême"),
    ],
)
def test_regimes_aux_seuils(percentile: float, expected: str) -> None:
    assert ind.classify_regime(percentile) == expected


def test_niveaux_de_vol_des_seuils_de_regimes() -> None:
    levels = ind.regime_levels(series(np.arange(0, 101)))

    assert levels == {"calme_max": 25.0, "normal_max": 75.0, "eleve_max": 90.0}


def test_regime_nan_renvoie_none() -> None:
    assert ind.classify_regime(float("nan")) is None


def test_beta_contre_soi_meme_vaut_1_et_contre_2x_soi_meme_vaut_2() -> None:
    r = gaussian_returns(n=300)

    assert ind.rolling_beta(r, r, 120).dropna().to_numpy() == pytest.approx(1.0)
    assert ind.rolling_beta(2 * r, r, 120).dropna().to_numpy() == pytest.approx(2.0)


def test_drawdown_negatif_ou_nul_et_nul_au_plus_haut() -> None:
    close = series(100 * np.exp(gaussian_returns(n=500).cumsum()))
    dd = ind.drawdown(close)

    assert (dd <= 0).all()
    assert dd.loc[close.idxmax()] == 0.0
    assert dd.iloc[0] == 0.0


# --- Vérifications complémentaires des formules --------------------------------


def test_rendement_log() -> None:
    r = ind.log_returns(series([100.0, 110.0, 99.0]))

    assert np.isnan(r.iloc[0])
    assert r.iloc[1] == pytest.approx(np.log(1.1))
    assert r.iloc[2] == pytest.approx(np.log(0.9))


def test_ewma_suit_la_recursion_a_la_main() -> None:
    r = gaussian_returns(n=30)
    lam = 0.94
    vol = ind.ewma_volatility(r, lam=lam, init_period=20)

    init_var = r.iloc[:20].var(ddof=1)
    next_var = lam * init_var + (1 - lam) * r.iloc[20] ** 2

    assert vol.iloc[:20].isna().all()
    assert vol.iloc[20] == pytest.approx(np.sqrt(init_var) * ANN * 100)
    assert vol.iloc[21] == pytest.approx(np.sqrt(next_var) * ANN * 100)


def test_ewma_rejoint_l_equivalent_pandas_apres_l_initialisation() -> None:
    r = gaussian_returns(n=1500)
    exact = ind.ewma_volatility(r)
    pandas_var = r.pow(2).ewm(alpha=1 - 0.94, adjust=False).mean().shift(1)
    pandas_vol = np.sqrt(pandas_var) * ANN * 100

    # L'effet de l'initialisation décroît en 0,94^n : négligeable après 1 000 jours.
    assert exact.iloc[1000:].to_numpy() == pytest.approx(pandas_vol.iloc[1000:].to_numpy())


def test_parkinson_avec_amplitude_constante() -> None:
    ratio = 1.02
    low = series(np.full(40, 100.0))
    vol = ind.parkinson_volatility(low * ratio, low, window=20)

    expected = np.sqrt(np.log(ratio) ** 2 / (4 * np.log(2))) * ANN * 100
    assert vol.iloc[:19].isna().all()
    assert vol.iloc[19:].to_numpy() == pytest.approx(expected)


def test_garman_klass_avec_cloture_egale_ouverture() -> None:
    ratio = 1.02
    low = series(np.full(40, 100.0))
    open_close = low * 1.01
    vol = ind.garman_klass_volatility(open_close, low * ratio, low, open_close, window=20)

    expected = np.sqrt(0.5 * np.log(ratio) ** 2) * ANN * 100
    assert vol.iloc[19:].to_numpy() == pytest.approx(expected)


def test_percentile_en_expansion_sans_regard_vers_le_futur() -> None:
    values = gaussian_returns(n=600).abs()
    pct = ind.expanding_percentile(values, min_periods=250)
    pct_truncated = ind.expanding_percentile(values.iloc[:400], min_periods=250)

    assert pct.iloc[:249].isna().all()
    assert pct.iloc[249:].notna().all()
    pd.testing.assert_series_equal(pct.iloc[:400], pct_truncated)
    # Au jour t, même définition que le percentile historique calculé sur le passé.
    t = 450
    assert pct.iloc[t] == pytest.approx(ind.historical_percentile(values.iloc[: t + 1]))


def test_zscore() -> None:
    values = series([1.0, 2.0, 3.0, 4.0, 10.0])
    expected = (10.0 - values.mean()) / values.std(ddof=1)

    assert ind.zscore(values) == pytest.approx(expected)


def test_cone_de_volatilite_ordonne() -> None:
    cone = ind.volatility_cone(gaussian_returns(n=1000))

    assert list(cone.index) == [10, 20, 60, 120, 250]
    assert list(cone.columns) == ["min", "q25", "median", "q75", "max", "current"]
    assert (cone["min"] <= cone["q25"]).all()
    assert (cone["q25"] <= cone["median"]).all()
    assert (cone["median"] <= cone["q75"]).all()
    assert (cone["q75"] <= cone["max"]).all()
    assert cone["current"].between(cone["min"], cone["max"]).all()


def test_comparaison_marche_jointure_interne_et_ratio() -> None:
    close = series(100 * np.exp(gaussian_returns(n=400).cumsum()))
    index_close = close.iloc[10:]  # l'indice commence plus tard
    comparison = ind.market_comparison(2 * close, index_close)

    assert comparison.index.equals(index_close.index)
    # Même série (à un facteur près) : ratio 1, bêta 1, corrélation 1.
    for col in ["vol_ratio", "beta", "correlation"]:
        assert comparison[col].dropna().to_numpy() == pytest.approx(1.0)


def test_part_du_marche_egale_la_decomposition_de_variance() -> None:
    rng = np.random.default_rng(7)
    r_index = series(rng.normal(0, 0.01, 200))
    r_stock = series(1.5 * r_index.to_numpy() + rng.normal(0, 0.02, 200))
    window = 60

    share = ind.market_variance_share(r_stock, r_index, window)

    # Formule détaillée sur la dernière fenêtre : (bêta x vol indice)² / variance du titre.
    s, m = r_stock.iloc[-window:], r_index.iloc[-window:]
    beta = s.cov(m) / m.var()
    expected = (beta**2 * m.var()) / s.var() * 100
    assert share.iloc[-1] == pytest.approx(expected)
    assert share.iloc[: window - 1].isna().all()


def test_part_du_marche_vaut_100_si_le_titre_suit_exactement_l_indice() -> None:
    r = gaussian_returns(n=100)

    assert ind.market_variance_share(2 * r, r, 60).dropna().to_numpy() == pytest.approx(100.0)


def test_jours_extremes() -> None:
    close = series([100.0, 101.0, 80.0, 81.0, 120.0, 121.0])
    extremes = ind.extreme_days(close, n=2)

    assert list(extremes.index) == [close.index[4], close.index[2]]
    assert extremes["simple_return_pct"].to_numpy() == pytest.approx(
        [(120 / 81 - 1) * 100, (80 / 101 - 1) * 100]
    )
    assert extremes["close"].to_numpy() == pytest.approx([120.0, 80.0])


def test_variation_sur_un_mois() -> None:
    values = series(np.arange(30))

    assert ind.change_over(values, periods=21) == 21.0


# --- GARCH(1,1) -------------------------------------------------------------------


def simulate_garch(
    n: int = 3000, omega: float = 0.05, alpha: float = 0.08, beta: float = 0.90, seed: int = 1
) -> pd.Series:
    """Rendements quotidiens (en fraction) simulés par un GARCH(1,1) aux paramètres connus.

    Les paramètres s'entendent pour des rendements x 100 (variance en %²).
    """
    rng = np.random.default_rng(seed)
    variance = omega / (1 - alpha - beta)
    shock = 0.0
    values = []
    for _ in range(n):
        variance = omega + alpha * shock**2 + beta * variance
        shock = np.sqrt(variance) * rng.standard_normal()
        values.append(shock / 100)
    return series(values)


@pytest.fixture(scope="module")
def garch_fit() -> ind.GarchResult:
    """Estimation unique sur la série simulée, partagée par les tests."""
    return ind.garch_forecast(simulate_garch())


def test_garch_persistance_inferieure_a_1(garch_fit: ind.GarchResult) -> None:
    assert garch_fit.ok, garch_fit.message
    assert 0 < garch_fit.persistence < 1


def test_garch_retrouve_les_parametres_simules(garch_fit: ind.GarchResult) -> None:
    assert garch_fit.alpha == pytest.approx(0.08, abs=0.04)
    assert garch_fit.beta == pytest.approx(0.90, abs=0.05)
    assert garch_fit.persistence == pytest.approx(0.98, abs=0.02)


def test_garch_vol_de_long_terme_positive(garch_fit: ind.GarchResult) -> None:
    assert garch_fit.long_run_vol > 0
    # Valeur théorique : sqrt(0,05 / (1 - 0,98) x 252) = 25,1 % (tolérance large : estimation).
    assert garch_fit.long_run_vol == pytest.approx(25.1, rel=0.3)


def test_garch_prevision_converge_vers_le_long_terme() -> None:
    result = ind.garch_forecast(simulate_garch(), path_horizon=2000)
    distance = (result.path - result.long_run_vol).abs()

    assert (distance.diff().dropna() <= 1e-9).all()  # se rapproche à chaque horizon
    assert distance.iloc[-1] < 0.05 * result.long_run_vol
    assert distance.iloc[-1] < distance.iloc[0]


def test_garch_horizons_demandes(garch_fit: ind.GarchResult) -> None:
    assert list(garch_fit.forecasts) == [1, 5, 20]
    assert garch_fit.forecasts[1] == pytest.approx(garch_fit.path.loc[1])


def test_garch_statistiques_a_la_main() -> None:
    stats = ind.garch_statistics(omega=0.1, alpha=0.2, beta=0.3)

    assert stats["persistence"] == pytest.approx(0.5)
    assert stats["half_life"] == pytest.approx(1.0)  # 0,5¹ = 0,5 : moitié du choc en 1 jour
    assert stats["long_run_vol"] == pytest.approx(np.sqrt(0.1 / 0.5 * 252))


def test_garch_non_stationnaire_sans_long_terme() -> None:
    stats = ind.garch_statistics(omega=0.1, alpha=0.3, beta=0.7)

    assert np.isnan(stats["long_run_vol"])
    assert stats["half_life"] == float("inf")


def test_vol_moyenne_sur_l_horizon() -> None:
    path = ind.average_vol_path(np.array([1.0, 3.0]))

    assert path.loc[1] == pytest.approx(np.sqrt(1.0 * 252))
    assert path.loc[2] == pytest.approx(np.sqrt(2.0 * 252))


def test_garch_echoue_proprement_si_historique_trop_court() -> None:
    result = ind.garch_forecast(gaussian_returns(n=100))

    assert not result.ok
    assert "trop court" in result.message
    assert np.isnan(result.long_run_vol)


def test_garch_echoue_proprement_sur_rendements_constants() -> None:
    result = ind.garch_forecast(series(np.zeros(500)))

    assert not result.ok
    assert result.message
