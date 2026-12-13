"""Tests du chargement des données (aucun appel réseau : yfinance est simulé)."""

import numpy as np
import pandas as pd
import pytest

from src import data_loader
from src.data_loader import DataLoadError, clean_prices, load_prices


def make_prices(n_rows: int = 400, start: str = "2021-01-01") -> pd.DataFrame:
    """Fabrique un tableau de cours synthétique au format du projet."""
    dates = pd.bdate_range(start, periods=n_rows, name="Date")
    close = 100 + np.arange(n_rows, dtype=float)
    return pd.DataFrame(
        {
            "Open": close - 0.5,
            "High": close + 1.0,
            "Low": close - 1.0,
            "Close": close,
            "Volume": 1000.0,
        },
        index=dates,
    )


@pytest.fixture
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Simule un yfinance qui renvoie un tableau vide."""
    monkeypatch.setattr(data_loader.yf, "download", lambda *a, **k: pd.DataFrame())


def test_bascule_sur_cache_si_telechargement_vide(no_network, tmp_path) -> None:
    cached = make_prices()
    data_loader.save_cache(cached, "ENR.DE", tmp_path)

    result = load_prices("ENR.DE", data_dir=tmp_path)

    assert result.from_cache is True
    assert len(result.data) == len(cached)
    pd.testing.assert_series_equal(
        result.data["Close"], cached["Close"], check_freq=False
    )


def test_bascule_sur_cache_si_telechargement_leve_une_erreur(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    def failing_download(*args, **kwargs):
        raise ConnectionError("réseau coupé")

    monkeypatch.setattr(data_loader.yf, "download", failing_download)
    data_loader.save_cache(make_prices(), "ENR.DE", tmp_path)

    assert load_prices("ENR.DE", data_dir=tmp_path).from_cache is True


def test_telechargement_reussi_n_utilise_pas_le_cache(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    monkeypatch.setattr(data_loader.yf, "download", lambda *a, **k: make_prices())

    result = load_prices("ENR.DE", data_dir=tmp_path)

    assert result.from_cache is False
    assert not data_loader.cache_path("ENR.DE", tmp_path).exists()


def test_erreur_claire_si_ni_telechargement_ni_cache(no_network, tmp_path) -> None:
    with pytest.raises(DataLoadError, match="Aucune donnée"):
        load_prices("INVALIDE.XX", data_dir=tmp_path)


def test_erreur_claire_si_historique_trop_court(no_network, tmp_path) -> None:
    data_loader.save_cache(make_prices(n_rows=100), "ENR.DE", tmp_path)

    with pytest.raises(DataLoadError, match="trop court"):
        load_prices("ENR.DE", data_dir=tmp_path)


def test_erreur_si_ticker_vide(tmp_path) -> None:
    with pytest.raises(DataLoadError):
        load_prices("   ", data_dir=tmp_path)


def test_nettoyage_multiindex_doublons_tri_et_clotures_manquantes() -> None:
    prices = make_prices(n_rows=5)
    prices.iloc[2, prices.columns.get_loc("Close")] = np.nan
    messy = pd.concat([prices.iloc[::-1], prices.iloc[[0]]])  # désordre + doublon
    messy.columns = pd.MultiIndex.from_product([messy.columns, ["ENR.DE"]])

    cleaned = clean_prices(messy)

    assert list(cleaned.columns) == ["Open", "High", "Low", "Close", "Volume"]
    assert cleaned.index.is_monotonic_increasing
    assert not cleaned.index.duplicated().any()
    assert cleaned["Close"].notna().all()
    assert len(cleaned) == 4


def test_nettoyage_supprime_le_fuseau_horaire() -> None:
    prices = make_prices(n_rows=5)
    prices.index = prices.index.tz_localize("Europe/Berlin")

    assert clean_prices(prices).index.tz is None


def test_nettoyage_supprime_les_jours_figes() -> None:
    prices = make_prices(n_rows=5)
    frozen_day = prices.index[2]
    previous_close = prices["Close"].iloc[1]
    prices.loc[frozen_day] = [previous_close] * 4 + [0.0]

    cleaned = clean_prices(prices)

    assert frozen_day not in cleaned.index
    assert len(cleaned) == 4


def test_nettoyage_garde_les_jours_plats_dont_le_cours_varie() -> None:
    """Cas du DAX ancien : seule la clôture est connue (O=H=L=C, volume nul)."""
    prices = make_prices(n_rows=5)
    for col in ["Open", "High", "Low"]:
        prices[col] = prices["Close"]
    prices["Volume"] = 0.0

    assert len(clean_prices(prices)) == 5


def test_nom_de_fichier_cache_sans_caractere_special(tmp_path) -> None:
    assert data_loader.cache_path("^GDAXI", tmp_path).name == "_GDAXI.csv"
