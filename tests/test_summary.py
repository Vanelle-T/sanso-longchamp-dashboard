"""Tests du texte de « Lecture rapide »."""

import re

import pandas as pd
import pytest

from src import summary

START = pd.Timestamp("2020-10-27")
FORBIDDEN = ["achet", "vend", "recommand", "conseil", "prévoi", "prévision", "va monter",
             "va baisser", "objectif de cours"]


def make_summary(**overrides) -> str:
    """Lecture rapide avec des valeurs par défaut proches d'ENR.DE au 11/12/2026."""
    values = {
        "name": "Siemens Energy",
        "vol_20": 58.318,
        "percentile": 84.06,
        "regime": "Élevé",
        "change_1m": -19.68,
        "history_start": START,
        "ratio": 3.449,
        "market_share": 28.3,
    }
    values.update(overrides)
    return summary.build_summary(**values)


def count_sentences(text: str) -> int:
    """Nombre de phrases (terminées par un point suivi d'un espace ou de la fin)."""
    return len(re.findall(r"\.(?:\s|$)", text))


def test_texte_complet_en_4_phrases_avec_les_bons_chiffres() -> None:
    text = make_summary()

    assert count_sentences(text) == 4
    assert "58,3 %" in text
    assert "84 % des séances depuis octobre 2020" in text
    assert "régime élevé" in text
    assert "baissé de 19,7 points en un mois" in text
    assert "3,45 fois celle du DAX" in text
    assert "28 %" in text
    assert "surtout propre au titre" in text


def test_trois_phrases_si_le_dax_est_indisponible() -> None:
    text = make_summary(ratio=float("nan"), market_share=float("nan"))

    assert count_sentences(text) == 3
    assert "DAX" not in text


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        (9.04, "augmenté de 9,0 points"),
        (-19.68, "baissé de 19,7 points"),
        (1.3, "stable sur un mois (variation de 1,3 point)"),
        (-0.4, "stable sur un mois (variation de 0,4 point)"),
    ],
)
def test_evolution_sur_un_mois(change: float, expected: str) -> None:
    assert expected in make_summary(change_1m=change)


@pytest.mark.parametrize(
    ("share", "expected"),
    [
        (28.3, "surtout propre au titre"),
        (50.0, "partagée entre le marché et le titre"),
        (75.0, "vient surtout du marché"),
    ],
)
def test_origine_de_l_agitation(share: float, expected: str) -> None:
    assert expected in make_summary(market_share=share)


def test_ratio_inferieur_a_1() -> None:
    assert "inférieure à celle du DAX (0,80 fois)" in make_summary(ratio=0.8)


@pytest.mark.parametrize("regime", ["Calme", "Normal", "Élevé", "Extrême"])
def test_chaque_regime_est_decrit(regime: str) -> None:
    assert f"régime {regime.lower()}" in make_summary(regime=regime)


def test_aucune_recommandation_ni_prevision() -> None:
    for regime in ["Calme", "Normal", "Élevé", "Extrême"]:
        for change in [-10.0, 0.0, 10.0]:
            for share in [10.0, 50.0, 90.0]:
                text = make_summary(regime=regime, change_1m=change, market_share=share).lower()
                assert not any(word in text for word in FORBIDDEN), text


def test_format_francais() -> None:
    assert summary.format_number(1234.567, 2) == "1 234,57"
    assert summary.format_number(float("nan")) == "n.d."
    assert summary.format_month(pd.Timestamp("2008-08-20")) == "août 2008"
