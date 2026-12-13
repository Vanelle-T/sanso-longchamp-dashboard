"""Texte de « Lecture rapide » affiché sous les KPI (CLAUDE.md, section 7).

3 ou 4 phrases factuelles, construites uniquement à partir d'indicateurs déjà calculés :
niveau et percentile de la vol 20 j, régime, évolution sur un mois, comparaison au marché.
Jamais de recommandation d'achat ou de vente, jamais de prévision de prix.
Fonctions pures : aucun calcul financier, aucun Streamlit.
"""

import math

import pandas as pd

from src import config

FRENCH_MONTHS: list[str] = [
    "janvier", "février", "mars", "avril", "mai", "juin",
    "juillet", "août", "septembre", "octobre", "novembre", "décembre",
]

REGIME_EXPLANATIONS: dict[str, str] = {
    "Calme": "parmi les 25 % des niveaux les plus bas de son historique",
    "Normal": "dans la moitié centrale de son historique",
    "Élevé": "entre le 75e et le 90e percentile de son historique",
    "Extrême": "parmi les 10 % des niveaux les plus hauts de son historique",
}


def is_missing(value: float | None) -> bool:
    """Vrai si la valeur est absente (None ou NaN)."""
    return value is None or (isinstance(value, float) and math.isnan(value))


def format_number(value: float | None, decimals: int = 1) -> str:
    """Nombre au format français : virgule décimale, espace pour les milliers ; « n.d. » si absent."""
    if is_missing(value):
        return "n.d."
    text = f"{value:,.{decimals}f}"
    return text.replace(",", " ").replace(".", ",")


def format_month(date: pd.Timestamp) -> str:
    """Mois et année en français, ex. « octobre 2020 »."""
    return f"{FRENCH_MONTHS[date.month - 1]} {date.year}"


def describe_level(
    name: str, vol_20: float, percentile: float, history_start: pd.Timestamp
) -> str:
    """Phrase 1 : niveau de la vol 20 j et son rang dans l'historique."""
    return (
        f"La volatilité à 20 jours de {name} est de {format_number(vol_20)} %, "
        f"supérieure ou égale à celle de {format_number(percentile, 0)} % des séances "
        f"depuis {format_month(history_start)}."
    )


def describe_regime(regime: str | None) -> str | None:
    """Phrase 2 : régime actuel, avec ce qu'il signifie."""
    if regime is None:
        return None
    return f"Elle se situe en régime {regime.lower()}, {REGIME_EXPLANATIONS[regime]}."


def describe_trend(change_1m: float) -> str | None:
    """Phrase 3 : évolution de la vol 20 j sur un mois (21 séances)."""
    if is_missing(change_1m):
        return None
    points = format_number(abs(change_1m))
    if abs(change_1m) < config.STABLE_CHANGE_POINTS:
        return f"Elle est stable sur un mois (variation de {points} point)."
    verb = "augmenté" if change_1m > 0 else "baissé"
    return f"Elle a {verb} de {points} points en un mois."


def describe_market(
    ratio: float, market_share: float, benchmark: str = config.BENCHMARK_NAME
) -> str | None:
    """Phrase 4 : comparaison au marché (ratio de vol 60 j et part de variance expliquée)."""
    if is_missing(ratio) or is_missing(market_share):
        return None
    if ratio >= 1:
        level = f"Sur 60 jours, sa volatilité est {format_number(ratio, 2)} fois celle du {benchmark}"
    else:
        level = (
            f"Sur 60 jours, sa volatilité est inférieure à celle du {benchmark} "
            f"({format_number(ratio, 2)} fois)"
        )
    share = format_number(market_share, 0)
    if market_share < config.MARKET_SHARE_LOW:
        origin = (
            f"les mouvements du {benchmark} n'expliquent qu'environ {share} % de ses "
            "variations : l'agitation est surtout propre au titre"
        )
    elif market_share > config.MARKET_SHARE_HIGH:
        origin = (
            f"les mouvements du {benchmark} expliquent environ {share} % de ses variations : "
            "l'agitation vient surtout du marché"
        )
    else:
        origin = (
            f"les mouvements du {benchmark} expliquent environ {share} % de ses variations : "
            "l'agitation est partagée entre le marché et le titre"
        )
    return f"{level}, et {origin}."


def build_summary(
    name: str,
    vol_20: float,
    percentile: float,
    regime: str | None,
    change_1m: float,
    history_start: pd.Timestamp,
    ratio: float = float("nan"),
    market_share: float = float("nan"),
) -> str:
    """Assemble la lecture rapide (3 ou 4 phrases ; la comparaison au marché est omise
    si les données de l'indice manquent)."""
    sentences = [
        describe_level(name, vol_20, percentile, history_start),
        describe_regime(regime),
        describe_trend(change_1m),
        describe_market(ratio, market_share),
    ]
    return " ".join(sentence for sentence in sentences if sentence)
