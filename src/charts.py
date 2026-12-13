"""Construction des figures Plotly du dashboard (CLAUDE.md, section 7).

Chaque fonction reçoit des données déjà calculées (par src/indicators.py) et renvoie
une figure. Aucun calcul financier ici : seulement de la mise en forme.

Style : fond blanc, une couleur principale (bleu), orange pour l'EWMA, gris pour le
DAX ; le rouge est réservé au régime « Extrême ». Palette vérifiée pour les
daltonismes courants (écart de couleur suffisant entre séries voisines).
"""

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from src import config

# --- Charte graphique -----------------------------------------------------------

INK = "#191919"
INK_SECONDARY = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
SURFACE = "#ffffff"
FONT = 'system-ui, -apple-system, "Segoe UI", sans-serif'

PRICE_COLOR = "#4d4d4d"
BENCHMARK_COLOR = "#8c8c8c"
# Fenêtres ordonnées de la plus courte (foncée) à la plus longue (claire).
VOL_COLORS: dict[str, str] = {
    "vol_20": "#1757ac",
    "vol_60": "#338ced",
    "vol_120": "#84b9f3",
    "ewma": "#f47230",
}
ESTIMATOR_COLORS: dict[str, str] = {
    "vol_20": "#1757ac",
    "ewma": "#f47230",
    "parkinson": "#00b894",
    "garman_klass": "#f2a600",
}
CONE_OUTER = "#cce3fd"
CONE_INNER = "#9dc8f7"
CONE_MEDIAN = "#1757ac"
HIST_COLOR = "#84b9f3"

SERIES_LABELS: dict[str, str] = {
    "vol_20": "Vol 20 j",
    "vol_60": "Vol 60 j",
    "vol_120": "Vol 120 j",
    "ewma": "EWMA (λ = 0,94)",
    "parkinson": "Parkinson 20 j",
    "garman_klass": "Garman-Klass 20 j",
}
LEVEL_LABELS: dict[str, str] = {
    "calme_max": "25e pct",
    "normal_max": "75e pct",
    "eleve_max": "90e pct",
}

DATE_HOVER = "%d/%m/%Y"
VOL_AXIS_TITLE = "Volatilité annualisée (%)"


# --- Mise en page commune --------------------------------------------------------


def _apply_layout(fig: go.Figure, title: str, height: int) -> go.Figure:
    """Applique le style sobre commun à toutes les figures."""
    fig.update_layout(
        title={
            "text": title,
            "x": 0.01,
            "xanchor": "left",
            "y": 0.98,
            "yref": "container",
            "yanchor": "top",
            "font": {"size": 16, "color": INK},
        },
        height=height,
        font={"family": FONT, "size": 12, "color": INK_SECONDARY},
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        margin={"l": 70, "r": 30, "t": 100, "b": 50},
        legend={
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.02,
            "xanchor": "left",
            "x": 0,
            "font": {"color": INK},
        },
        hoverlabel={"bgcolor": SURFACE, "font": {"family": FONT, "color": INK}},
        separators=", ",  # virgule décimale, espace pour les milliers
    )
    fig.update_xaxes(showgrid=False, linecolor=AXIS, ticks="outside", tickcolor=AXIS)
    fig.update_yaxes(gridcolor=GRID, linecolor=AXIS, zeroline=False)
    return fig


def _date_axes(fig: go.Figure) -> None:
    """Format des axes de dates : mois/année sur une courte période, année sinon."""
    fig.update_xaxes(
        tickformatstops=[
            {"dtickrange": [None, 31 * 86_400_000], "value": "%d/%m/%Y"},
            {"dtickrange": [31 * 86_400_000, 365 * 86_400_000], "value": "%m/%Y"},
            {"dtickrange": [365 * 86_400_000, None], "value": "%Y"},
        ],
        hoverformat=DATE_HOVER,
    )


def _line(
    x: pd.Index,
    y: pd.Series,
    name: str,
    color: str,
    width: float = 1.5,
    unit: str = " %",
    decimals: int = 1,
    **kwargs,
) -> go.Scatter:
    """Courbe simple avec une infobulle « valeur + nom »."""
    return go.Scatter(
        x=x,
        y=y,
        name=name,
        mode="lines",
        line={"color": color, "width": width},
        hovertemplate=f"%{{y:.{decimals}f}}{unit}<extra>{name}</extra>",
        **kwargs,
    )


def _hline(fig: go.Figure, y: float, label: str, row: int | None = None) -> None:
    """Ligne horizontale de référence, fine et grise, avec une étiquette discrète."""
    position = {"row": row, "col": 1} if row else {}
    fig.add_hline(
        y=y,
        line={"color": INK_SECONDARY, "width": 1, "dash": "dot"},
        annotation_text=label,
        annotation_position="bottom right",
        annotation_font={"size": 11, "color": INK_SECONDARY},
        **position,
    )


# --- Onglet « Évolution » ----------------------------------------------------------


def _regime_runs(regime: pd.Series) -> list[tuple[pd.Timestamp, pd.Timestamp, str]]:
    """Découpe la série de régimes en plages continues (début, fin, régime).

    Chaque plage s'étend jusqu'au début de la suivante pour éviter les trous visuels.
    """
    clean = regime.dropna()
    if clean.empty:
        return []
    change = clean.ne(clean.shift()).cumsum()
    starts = [group.index[0] for _, group in clean.groupby(change)]
    labels = [group.iloc[0] for _, group in clean.groupby(change)]
    ends = starts[1:] + [clean.index[-1]]
    return list(zip(starts, ends, labels))


def _add_regime_bands(fig: go.Figure, regime: pd.Series, rows: list[int]) -> None:
    """Colore le fond selon le régime (sauf « Normal », laissé blanc) et ajoute la légende."""
    shapes = []
    for start, end, label in _regime_runs(regime):
        if label == "Normal":
            continue
        for row in rows:
            axis_suffix = "" if row == 1 else str(row)
            shapes.append(
                {
                    "type": "rect",
                    "xref": f"x{axis_suffix}",
                    "yref": f"y{axis_suffix} domain",
                    "x0": start,
                    "x1": end,
                    "y0": 0,
                    "y1": 1,
                    "fillcolor": config.REGIME_COLORS[label],
                    "line": {"width": 0},
                    "opacity": 0.45,
                    "layer": "below",
                }
            )
    fig.update_layout(shapes=list(fig.layout.shapes) + shapes)

    for label in config.REGIME_LABELS:
        if label == "Normal":
            continue
        fig.add_trace(
            go.Scatter(
                x=[None],
                y=[None],
                mode="markers",
                marker={
                    "symbol": "square",
                    "size": 12,
                    "color": config.REGIME_COLORS[label],
                    "opacity": 0.45,
                },
                name=f"Régime {label.lower()}",
                hoverinfo="skip",
            )
        )


def evolution_chart(
    data: pd.DataFrame,
    title: str,
    main_window: int = config.DEFAULT_VOL_WINDOW,
    show_drawdown: bool = False,
    price_unit: str = " €",
) -> go.Figure:
    """Cours (haut) et volatilités 20/60/120 j + EWMA (bas), axes X partagés.

    `data` (déjà restreint à la période affichée) doit contenir : Close, vol_20,
    vol_60, vol_120, ewma, regime, et drawdown si `show_drawdown` est vrai.
    La fenêtre `main_window` est tracée plus épaisse. Le fond indique le régime.
    """
    n_rows = 3 if show_drawdown else 2
    heights = [0.38, 0.42, 0.2] if show_drawdown else [0.45, 0.55]
    fig = make_subplots(
        rows=n_rows,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.06,
        row_heights=heights,
    )

    fig.add_trace(
        _line(data.index, data["Close"], "Cours", PRICE_COLOR, unit=price_unit, decimals=2),
        row=1,
        col=1,
    )
    for column in ["vol_20", "vol_60", "vol_120", "ewma"]:
        is_main = column == f"vol_{main_window}"
        fig.add_trace(
            _line(
                data.index,
                data[column],
                SERIES_LABELS[column],
                VOL_COLORS[column],
                width=2.2 if is_main else 1.2,
            ),
            row=2,
            col=1,
        )
    if show_drawdown:
        fig.add_trace(
            go.Scatter(
                x=data.index,
                y=data["drawdown"],
                name="Drawdown",
                mode="lines",
                line={"color": PRICE_COLOR, "width": 1},
                fill="tozeroy",
                fillcolor="rgba(77, 77, 77, 0.15)",
                hovertemplate="%{y:.1%}<extra>Drawdown</extra>",
            ),
            row=3,
            col=1,
        )
        fig.update_yaxes(tickformat=".0%", title_text="Drawdown", row=3, col=1)

    # Fond des régimes sous les seules courbes de volatilité : le cours reste lisible.
    _add_regime_bands(fig, data["regime"], rows=[2])
    _apply_layout(fig, title, height=720 if show_drawdown else 620)
    _date_axes(fig)
    fig.update_layout(hovermode="x unified")
    unit_label = f" ({price_unit.strip()})" if price_unit.strip() else ""
    fig.update_yaxes(title_text=f"Cours ajusté{unit_label}", row=1, col=1)
    fig.update_yaxes(title_text=VOL_AXIS_TITLE, ticksuffix=" %", row=2, col=1)
    return fig


# --- Onglet « Situation actuelle » ------------------------------------------------


def volatility_cone_chart(cone: pd.DataFrame, title: str) -> go.Figure:
    """Cône de volatilité : plages historiques par fenêtre et point « aujourd'hui ».

    `cone` : index = fenêtres (jours), colonnes min, q25, median, q75, max, current.
    """
    x = [f"{window} j" for window in cone.index]
    fig = go.Figure()

    def band(upper: str, lower: str, name: str, color: str) -> None:
        fig.add_trace(go.Scatter(x=x, y=cone[upper], mode="lines", line={"width": 0},
                                 showlegend=False, hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=x, y=cone[lower], mode="lines", line={"width": 0},
                                 fill="tonexty", fillcolor=color, name=name, hoverinfo="skip"))

    band("max", "min", "Plage historique (min – max)", CONE_OUTER)
    band("q75", "q25", "Moitié centrale (25e – 75e percentile)", CONE_INNER)

    hover_rows = (
        "Max : %{customdata[0]:.1f} %<br>75e pct : %{customdata[1]:.1f} %<br>"
        "Médiane : %{y:.1f} %<br>25e pct : %{customdata[2]:.1f} %<br>"
        "Min : %{customdata[3]:.1f} %"
    )
    fig.add_trace(
        go.Scatter(
            x=x,
            y=cone["median"],
            name="Médiane historique",
            mode="lines",
            line={"color": CONE_MEDIAN, "width": 2},
            customdata=cone[["max", "q75", "q25", "min"]].to_numpy(),
            hovertemplate=hover_rows + "<extra>Fenêtre %{x}</extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=x,
            y=cone["current"],
            name="Aujourd'hui",
            mode="lines+markers+text",
            line={"color": INK, "width": 1.5},
            marker={"color": INK, "size": 9, "symbol": "diamond"},
            text=[f"{value:.0f} %" for value in cone["current"]],
            textposition="top center",
            textfont={"color": INK, "size": 11},
            hovertemplate="Aujourd'hui : %{y:.1f} %<extra>Fenêtre %{x}</extra>",
        )
    )
    _apply_layout(fig, title, height=480)
    fig.update_xaxes(title_text="Fenêtre de calcul")
    fig.update_yaxes(title_text=VOL_AXIS_TITLE, ticksuffix=" %", rangemode="tozero")
    _zoom_cone(fig, cone, x)
    return fig


def _zoom_cone(fig: go.Figure, cone: pd.DataFrame, x: list[str]) -> None:
    """Recadre le cône sur la zone utile quand quelques maxima extrêmes l'écrasent.

    Le haut de l'axe est fixé à 1,6 fois le plus haut des 75e percentiles et des valeurs
    actuelles ; chaque maximum coupé est indiqué en haut du graphique, pour ne rien cacher.
    """
    top = 1.6 * max(cone["q75"].max(), cone["current"].max())
    if cone["max"].max() <= top:
        return
    fig.update_yaxes(range=[0, top])
    for label, value in zip(x, cone["max"]):
        if value > top:
            fig.add_annotation(
                x=label,
                y=top,
                text=f"max {value:.0f} % ↑",
                showarrow=False,
                yanchor="top",
                font={"size": 10, "color": INK_SECONDARY},
            )


def volatility_histogram(
    vol: pd.Series,
    current: float,
    current_percentile: float,
    levels: dict[str, float],
    title: str,
) -> go.Figure:
    """Distribution historique de la vol 20 j, avec la valeur actuelle et les seuils de régimes.

    `levels` : valeurs de vol des seuils (sortie de indicators.regime_levels).
    """
    fig = go.Figure(
        go.Histogram(
            x=vol.dropna(),
            nbinsx=60,
            marker={"color": HIST_COLOR, "line": {"color": SURFACE, "width": 1}},
            name="Jours",
            hovertemplate="Vol de %{x} : %{y} jours<extra></extra>",
            showlegend=False,
        )
    )
    for key, value in levels.items():
        fig.add_vline(
            x=value,
            line={"color": INK_SECONDARY, "width": 1, "dash": "dot"},
            annotation_text=f"{LEVEL_LABELS[key]}<br>{value:.0f} %",
            annotation_position="top",
            annotation_font={"size": 10, "color": INK_SECONDARY},
        )
    fig.add_vline(x=current, line={"color": INK, "width": 2.5})
    fig.add_annotation(
        x=current,
        y=0.72,
        yref="paper",
        text=f"<b>Aujourd'hui : {current:.0f} %</b><br>plus haut que {current_percentile:.0f} %<br>des jours",
        showarrow=False,
        xanchor="left",
        xshift=6,
        align="left",
        bgcolor="rgba(255, 255, 255, 0.85)",
        font={"size": 12, "color": INK},
    )
    _apply_layout(fig, title, height=440)
    fig.update_layout(bargap=0, margin={"t": 100})
    fig.update_xaxes(title_text="Volatilité 20 jours annualisée (%)", ticksuffix=" %")
    fig.update_yaxes(title_text="Nombre de jours")
    return fig


def estimators_chart(data: pd.DataFrame, title: str) -> go.Figure:
    """Compare quatre estimateurs de la volatilité sur la période affichée.

    `data` : colonnes vol_20 (close-to-close), ewma, parkinson, garman_klass.
    """
    fig = go.Figure()
    for column, color in ESTIMATOR_COLORS.items():
        fig.add_trace(_line(data.index, data[column], SERIES_LABELS[column], color))
    _apply_layout(fig, title, height=440)
    _date_axes(fig)
    fig.update_layout(hovermode="x unified")
    fig.update_yaxes(title_text=VOL_AXIS_TITLE, ticksuffix=" %", rangemode="tozero")
    return fig


# --- Onglet « Comparaison marché » ------------------------------------------------


def market_volatility_chart(
    data: pd.DataFrame,
    title: str,
    stock_name: str,
    window: int = config.RATIO_WINDOW,
    benchmark_name: str = config.BENCHMARK_NAME,
) -> go.Figure:
    """Vol du titre et vol de l'indice superposées (même fenêtre, dates communes).

    `data` : sortie de indicators.market_comparison (colonnes stock_vol_N, index_vol_N).
    """
    fig = go.Figure()
    fig.add_trace(_line(data.index, data[f"stock_vol_{window}"], stock_name,
                        VOL_COLORS["vol_20"], width=2))
    fig.add_trace(_line(data.index, data[f"index_vol_{window}"], benchmark_name,
                        BENCHMARK_COLOR, width=1.5))
    _apply_layout(fig, title, height=420)
    _date_axes(fig)
    fig.update_layout(hovermode="x unified")
    fig.update_yaxes(title_text=f"Volatilité {window} j annualisée (%)", ticksuffix=" %",
                     rangemode="tozero")
    return fig


def volatility_ratio_chart(
    data: pd.DataFrame, title: str, benchmark_name: str = config.BENCHMARK_NAME
) -> go.Figure:
    """Ratio vol titre / vol indice (60 j), avec la référence 1 (même volatilité).

    `data` : sortie de indicators.market_comparison (colonne vol_ratio).
    """
    fig = go.Figure(
        _line(data.index, data["vol_ratio"], "Ratio", VOL_COLORS["vol_20"], width=1.8,
              unit="", decimals=2, showlegend=False)
    )
    _hline(fig, 1.0, f"1 = même volatilité que le {benchmark_name}")
    _apply_layout(fig, title, height=380)
    _date_axes(fig)
    fig.update_layout(hovermode="x unified")
    fig.update_yaxes(title_text=f"Vol titre / vol {benchmark_name}", rangemode="tozero")
    return fig


def beta_correlation_chart(
    data: pd.DataFrame, title: str, benchmark_name: str = config.BENCHMARK_NAME
) -> go.Figure:
    """Bêta (haut) et corrélation (bas) glissants sur 120 j, dans deux graphiques alignés.

    Deux échelles différentes : deux graphiques plutôt qu'un double axe.
    `data` : sortie de indicators.market_comparison (colonnes beta, correlation).
    """
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.12,
        subplot_titles=[
            f"Bêta 120 j : amplitude des mouvements du titre quand le {benchmark_name} bouge de 1 %",
            f"Corrélation 120 j : à quel point le titre suit le {benchmark_name} (de -1 à 1)",
        ],
    )
    fig.add_trace(_line(data.index, data["beta"], "Bêta", VOL_COLORS["vol_20"], width=1.8,
                        unit="", decimals=2, showlegend=False), row=1, col=1)
    fig.add_trace(_line(data.index, data["correlation"], "Corrélation", VOL_COLORS["vol_20"],
                        width=1.8, unit="", decimals=2, showlegend=False), row=2, col=1)
    _hline(fig, 1.0, "bêta = 1 : bouge comme le marché", row=1)
    _hline(fig, 0.0, "0 : aucun lien", row=2)
    _apply_layout(fig, title, height=560)
    _date_axes(fig)
    fig.update_layout(hovermode="x unified")
    fig.update_yaxes(title_text="Bêta", row=1, col=1)
    fig.update_yaxes(title_text="Corrélation", range=[-1, 1], row=2, col=1)
    fig.update_annotations(font={"size": 12, "color": INK_SECONDARY})
    return fig


# --- Prévision GARCH ----------------------------------------------------------------


def garch_forecast_chart(
    path: pd.Series,
    forecasts: dict[int, float],
    current_vol: float,
    long_run_vol: float,
    title: str,
) -> go.Figure:
    """Trajectoire de la vol prévue par le GARCH selon l'horizon, avec ses deux repères.

    `path` : vol annualisée attendue en moyenne sur les h prochains jours (index = h).
    `forecasts` : horizons mis en avant (1, 5, 20 j). Repères : vol 20 j actuelle et
    vol de long terme du modèle.
    """
    fig = go.Figure(
        _line(path.index, path, "Prévision GARCH", VOL_COLORS["vol_20"], width=2,
              showlegend=False)
    )
    fig.update_traces(hovertemplate="Sur %{x} j : %{y:.1f} %<extra>Prévision GARCH</extra>")
    fig.add_trace(
        go.Scatter(
            x=list(forecasts),
            y=list(forecasts.values()),
            mode="markers+text",
            marker={"color": VOL_COLORS["vol_20"], "size": 9},
            text=[f"{h} j : {v:.0f} %" for h, v in forecasts.items()],
            textposition="bottom right",
            textfont={"color": INK, "size": 11},
            hoverinfo="skip",
            showlegend=False,
        )
    )
    fig.add_hline(
        y=current_vol,
        line={"color": INK, "width": 1.2, "dash": "dot"},
        annotation_text=f"Vol 20 j actuelle : {current_vol:.0f} %",
        annotation_position="top right",
        annotation_font={"size": 11, "color": INK},
    )
    _hline(fig, long_run_vol, f"Long terme du modèle : {long_run_vol:.0f} %")
    _apply_layout(fig, title, height=380)
    fig.update_layout(hovermode="x")
    low = min(path.min(), current_vol, long_run_vol)
    high = max(path.max(), current_vol, long_run_vol)
    margin = 0.15 * (high - low) + 2
    fig.update_yaxes(title_text=VOL_AXIS_TITLE, ticksuffix=" %",
                     range=[max(low - margin, 0), high + margin])
    fig.update_xaxes(title_text="Horizon (jours de Bourse)", range=[0, path.index.max() + 2])
    return fig
