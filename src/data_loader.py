"""Chargement des cours : téléchargement Yahoo Finance, cache CSV de secours, nettoyage.

Logique (CLAUDE.md, sections 3 et 8) :
1. on tente de télécharger tout l'historique avec yfinance (prix ajustés) ;
2. si le téléchargement échoue ou renvoie un tableau vide, on lit le CSV de data/ ;
3. si aucune des deux sources ne donne au moins MIN_HISTORY_DAYS jours, on lève
   une erreur au message clair (que l'application affichera sans planter).

Ce module ne dépend pas de Streamlit : le cache de 12 h est posé dans app.py.
"""

import logging
import re
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import yfinance as yf

from src import config

logger = logging.getLogger(__name__)


class DataLoadError(Exception):
    """Données introuvables ou insuffisantes pour un ticker (message lisible)."""


@dataclass
class LoadResult:
    """Résultat d'un chargement : les cours et l'origine des données."""

    data: pd.DataFrame
    ticker: str
    from_cache: bool

    @property
    def first_date(self) -> pd.Timestamp:
        """Première date disponible."""
        return self.data.index[0]

    @property
    def last_date(self) -> pd.Timestamp:
        """Dernière date disponible (affichée comme « dernière mise à jour »)."""
        return self.data.index[-1]


def clean_prices(raw: pd.DataFrame) -> pd.DataFrame:
    """Met un tableau de cours au format standard du projet.

    - aplatit les colonnes MultiIndex renvoyées par certaines versions de yfinance ;
    - garde les colonnes Open, High, Low, Close, Volume ;
    - index de dates sans fuseau horaire, nommé « Date », trié, sans doublon ;
    - supprime les lignes sans clôture ;
    - supprime les jours « figés » (jours fériés recopiés par Yahoo).
    """
    if raw is None or raw.empty:
        return pd.DataFrame(columns=config.PRICE_COLUMNS)

    df = raw.copy()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = _flatten_columns(df.columns)

    if "Close" not in df.columns:
        return pd.DataFrame(columns=config.PRICE_COLUMNS)
    df = df[[col for col in config.PRICE_COLUMNS if col in df.columns]]

    df.index = pd.to_datetime(df.index)
    if df.index.tz is not None:
        df.index = df.index.tz_localize(None)
    df.index.name = "Date"

    df = df.apply(pd.to_numeric, errors="coerce")
    df = df.dropna(subset=["Close"])
    df = df.sort_index()
    df = df[~df.index.duplicated(keep="last")]
    return df[~_frozen_days_mask(df)]


def _frozen_days_mask(df: pd.DataFrame) -> pd.Series:
    """Repère les jours « figés » : jours fériés où Yahoo recopie le cours de la veille.

    Un jour est figé si ouverture = plus haut = plus bas = clôture, volume nul ET
    clôture identique à la veille. La dernière condition protège l'historique ancien
    du DAX (avant 1997), où seule la clôture est connue mais varie chaque jour.
    """
    required = {"Open", "High", "Low", "Close", "Volume"}
    if not required.issubset(df.columns):
        return pd.Series(False, index=df.index)
    close = df["Close"]
    flat_bar = (df["Open"] == close) & (df["High"] == close) & (df["Low"] == close)
    return flat_bar & (df["Volume"] == 0) & (close == close.shift(1))


def _flatten_columns(columns: pd.MultiIndex) -> pd.Index:
    """Garde le niveau du MultiIndex qui contient les noms de prix (Close, Open...)."""
    for level in range(columns.nlevels):
        values = columns.get_level_values(level)
        if "Close" in values:
            return pd.Index(values)
    return pd.Index(columns.get_level_values(0))


def download_prices(ticker: str) -> pd.DataFrame:
    """Télécharge tout l'historique ajusté d'un ticker ; tableau vide en cas d'échec."""
    try:
        raw = yf.download(
            ticker,
            period="max",
            interval="1d",
            auto_adjust=True,
            progress=False,
            threads=False,
        )
    except Exception as exc:  # yfinance peut lever des erreurs très variées
        logger.warning("Échec du téléchargement de %s : %s", ticker, exc)
        return pd.DataFrame(columns=config.PRICE_COLUMNS)
    return clean_prices(raw)


def cache_path(ticker: str, data_dir: Path = config.DATA_DIR) -> Path:
    """Chemin du CSV de cache ; les caractères spéciaux (ex. « ^ ») sont remplacés."""
    safe_name = re.sub(r"[^A-Za-z0-9.\-]", "_", ticker)
    return Path(data_dir) / f"{safe_name}.csv"


def save_cache(df: pd.DataFrame, ticker: str, data_dir: Path = config.DATA_DIR) -> Path:
    """Écrit les cours dans le CSV de cache et renvoie son chemin."""
    path = cache_path(ticker, data_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index_label="Date")
    return path


def load_cache(ticker: str, data_dir: Path = config.DATA_DIR) -> pd.DataFrame:
    """Lit le CSV de cache ; tableau vide s'il n'existe pas ou est illisible."""
    path = cache_path(ticker, data_dir)
    if not path.exists():
        return pd.DataFrame(columns=config.PRICE_COLUMNS)
    try:
        raw = pd.read_csv(path, index_col="Date", parse_dates=True)
    except (ValueError, pd.errors.ParserError, OSError) as exc:
        logger.warning("Cache illisible pour %s : %s", ticker, exc)
        return pd.DataFrame(columns=config.PRICE_COLUMNS)
    return clean_prices(raw)


def load_prices(
    ticker: str,
    data_dir: Path = config.DATA_DIR,
    min_rows: int = config.MIN_HISTORY_DAYS,
) -> LoadResult:
    """Charge les cours d'un ticker : Yahoo Finance d'abord, cache CSV en secours.

    Lève DataLoadError si aucune source ne fournit au moins `min_rows` jours.
    """
    ticker = ticker.strip().upper()
    if not ticker:
        raise DataLoadError("Aucun ticker saisi.")

    df = download_prices(ticker)
    from_cache = False
    if df.empty:
        df = load_cache(ticker, data_dir)
        from_cache = True

    if df.empty:
        raise DataLoadError(
            f"Aucune donnée trouvée pour « {ticker} ». Vérifiez le ticker "
            "(format Yahoo Finance, ex. ENR.DE) ou réessayez plus tard."
        )
    if len(df) < min_rows:
        raise DataLoadError(
            f"Historique trop court pour « {ticker} » : {len(df)} jours "
            f"disponibles, {min_rows} au minimum sont nécessaires."
        )
    return LoadResult(data=df, ticker=ticker, from_cache=from_cache)


def refresh_cache(
    tickers: list[str] = config.CACHED_TICKERS, data_dir: Path = config.DATA_DIR
) -> dict[str, Path]:
    """Télécharge les tickers et réécrit leurs CSV de secours (lancé à la main).

    Un ticker dont le téléchargement échoue garde son ancien cache.
    """
    written: dict[str, Path] = {}
    for ticker in tickers:
        df = download_prices(ticker)
        if df.empty:
            logger.warning("Cache non mis à jour pour %s (téléchargement vide).", ticker)
            continue
        written[ticker] = save_cache(df, ticker, data_dir)
    return written


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    for name, file in refresh_cache().items():
        print(f"{name} -> {file}")
