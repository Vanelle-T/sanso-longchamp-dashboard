"""Dashboard Streamlit d'analyse de la volatilité d'un titre coté (CLAUDE.md, section 7).

Ce fichier ne fait que de la présentation : le chargement est dans src/data_loader.py,
les calculs dans src/indicators.py, les graphiques dans src/charts.py.

Règle clé : tous les calculs sont faits sur TOUT l'historique ; le sélecteur de période
ne fait que couper ce qui est affiché.

Lancement : .venv\\Scripts\\python -m streamlit run app.py
"""

from dataclasses import dataclass

import pandas as pd
import streamlit as st

from src import charts, config, data_loader, summary
from src import indicators as ind

OTHER_TICKER = "Autre ticker…"
PLOTLY_CONFIG = {"displaylogo": False, "locale": "fr"}


# --- Chargement et calculs (mis en cache) ------------------------------------------


@st.cache_data(ttl=config.CACHE_TTL_SECONDS, show_spinner="Chargement des cours…")
def load_prices(ticker: str) -> data_loader.LoadResult:
    """Cours d'un ticker (Yahoo Finance, ou cache CSV en secours), gardés 12 h en mémoire."""
    return data_loader.load_prices(ticker)


@dataclass
class Analysis:
    """Tous les indicateurs d'un titre, calculés sur tout son historique."""

    table: pd.DataFrame
    cone: pd.DataFrame
    levels: dict[str, float]
    vol_20: float
    vol_20_change: float
    percentile: float
    zscore: float
    regime: str | None
    history_start: pd.Timestamp


@st.cache_data(ttl=config.CACHE_TTL_SECONDS, show_spinner="Calcul des indicateurs…")
def analyse(prices: pd.DataFrame) -> Analysis:
    """Calcule les indicateurs sur tout l'historique (jamais sur la seule période affichée)."""
    table = ind.volatility_table(prices)
    table["Close"] = prices["Close"]
    percentile = ind.historical_percentile(table["vol_20"])
    return Analysis(
        table=table,
        cone=ind.volatility_cone(table["log_return"]),
        levels=ind.regime_levels(table["vol_20"]),
        vol_20=ind.last_valid(table["vol_20"]),
        vol_20_change=ind.change_over(table["vol_20"]),
        percentile=percentile,
        zscore=ind.zscore(table["vol_20"]),
        regime=ind.classify_regime(percentile),
        history_start=table["vol_20"].first_valid_index(),
    )


@st.cache_data(ttl=config.CACHE_TTL_SECONDS, show_spinner=False)
def compare_to_market(stock_close: pd.Series, index_close: pd.Series) -> pd.DataFrame:
    """Comparaison titre / DAX sur tout l'historique commun."""
    return ind.market_comparison(stock_close, index_close)


@st.cache_data(ttl=config.CACHE_TTL_SECONDS, show_spinner="Estimation du modèle GARCH…")
def fit_garch(returns: pd.Series) -> ind.GarchResult:
    """GARCH(1,1) estimé sur tout l'historique, gardé 12 h en mémoire."""
    return ind.garch_forecast(returns)


def load_benchmark() -> data_loader.LoadResult | None:
    """Cours du DAX, ou None s'ils sont indisponibles (l'onglet marché l'indiquera)."""
    try:
        return load_prices(config.BENCHMARK_TICKER)
    except data_loader.DataLoadError:
        return None


# --- Barre latérale ---------------------------------------------------------------


def sidebar_ticker() -> str:
    """Choix du titre : liste proposée ou saisie libre d'un ticker Yahoo Finance."""
    options = [*config.TICKERS, OTHER_TICKER]
    choice = st.sidebar.selectbox(
        "Titre",
        options,
        index=options.index(config.DEFAULT_TICKER),
        format_func=lambda t: t if t == OTHER_TICKER else f"{config.TICKERS[t]} ({t})",
    )
    if choice != OTHER_TICKER:
        return choice
    return st.sidebar.text_input(
        "Ticker Yahoo Finance",
        placeholder="ex. SIE.DE, AIR.PA, ASML.AS",
        help="Ticker tel qu'il apparaît sur finance.yahoo.com (suffixe de la place de cotation).",
    ).strip().upper()


def sidebar_settings() -> tuple[str, int]:
    """Période d'affichage et fenêtre principale."""
    period = st.sidebar.radio(
        "Période affichée",
        list(config.DISPLAY_PERIODS),
        index=len(config.DISPLAY_PERIODS) - 1,
        horizontal=True,
        help="Ne change que l'affichage : percentiles, régimes et cône restent calculés "
        "sur tout l'historique.",
    )
    window = st.sidebar.radio(
        "Fenêtre principale",
        config.VOL_WINDOWS,
        format_func=lambda w: f"{w} j",
        horizontal=True,
        help="Courbe mise en avant dans l'onglet Évolution.",
    )
    return period, window


def sidebar_footer(result: data_loader.LoadResult) -> None:
    """Bouton de rafraîchissement, date des données et source."""
    st.sidebar.divider()
    if st.sidebar.button("Rafraîchir les données", width="stretch"):
        st.cache_data.clear()
        st.rerun()
    origin = "cache local (data/)" if result.from_cache else "Yahoo Finance"
    st.sidebar.caption(
        f"Dernière séance : **{result.last_date:%d/%m/%Y}**  \n"
        f"Historique depuis le {result.first_date:%d/%m/%Y}  \n"
        f"Données chargées depuis : {origin}  \n"
        f"Source : {config.DATA_SOURCE}"
    )


# --- Outils d'affichage --------------------------------------------------------------


def display_start(last_date: pd.Timestamp, period: str) -> pd.Timestamp | None:
    """Date de début de la période affichée (None = tout l'historique)."""
    years = config.DISPLAY_PERIODS[period]
    return None if years is None else last_date - pd.DateOffset(years=years)


def restrict(data: pd.DataFrame | pd.Series, start: pd.Timestamp | None):
    """Coupe des données déjà calculées à la période affichée."""
    return data if start is None else data.loc[start:]


def price_unit(ticker: str) -> str:
    """Unité de l'axe des cours : « € » pour les places de la zone euro, sinon rien."""
    return " €" if ticker.endswith(config.EURO_SUFFIXES) else ""


fmt = summary.format_number  # nombres au format français


def show_chart(fig, caption: str) -> None:
    """Affiche une figure Plotly avec sa phrase d'aide."""
    st.plotly_chart(fig, theme=None, config=PLOTLY_CONFIG)
    st.caption(caption)


# --- En-tête -----------------------------------------------------------------------


def regime_card(regime: str | None, levels: dict[str, float]) -> None:
    """KPI du régime, sur fond de sa couleur (rouge réservé à « Extrême »), avec le seuil
    qui le sépare du régime suivant."""
    label = regime or "n.d."
    color = config.REGIME_COLORS.get(regime, "#f2f2f2")
    next_step = {
        "Calme": f"Normal au-delà de {fmt(levels['calme_max'], 0)} %",
        "Normal": f"Élevé au-delà de {fmt(levels['normal_max'], 0)} %",
        "Élevé": f"Extrême au-delà de {fmt(levels['eleve_max'], 0)} %",
        "Extrême": f"seuil extrême : {fmt(levels['eleve_max'], 0)} %",
    }.get(regime, "")
    st.markdown(
        f"""
        <div style="font-size:0.875rem;color:#555;margin-bottom:0.25rem;">Régime actuel</div>
        <div style="display:inline-block;padding:0.15rem 0.75rem;border-radius:6px;
                    background:{color};color:#191919;font-size:1.9rem;line-height:1.4;">
            {label}
        </div>
        <div style="font-size:0.8rem;color:#666;margin-top:0.25rem;">
            vol 20 j · {next_step}
        </div>
        """,
        unsafe_allow_html=True,
    )


def header(
    name: str,
    ticker: str,
    analysis: Analysis,
    market: pd.DataFrame | None,
    result: data_loader.LoadResult,
) -> None:
    """Titre et date des données, 4 KPI, lecture rapide."""
    st.title(ticker if name == ticker else f"{name} ({ticker})")
    origin = "cache local" if result.from_cache else "Yahoo Finance"
    st.caption(
        f"Données au **{result.last_date:%d/%m/%Y}** (dernière séance) · source : {origin} · "
        f"indicateurs calculés sur tout l'historique, depuis le {result.first_date:%d/%m/%Y}"
    )

    has_market = market is not None and not market.dropna(how="all").empty
    ratio = ind.last_valid(market["vol_ratio"]) if has_market else float("nan")
    index_vol = ind.last_valid(market["index_vol_60"]) if has_market else float("nan")
    market_share = ind.last_valid(market["market_share"]) if has_market else float("nan")

    col1, col2, col3, col4 = st.columns(4)
    col1.metric(
        "Vol 20 j actuelle",
        f"{fmt(analysis.vol_20)} %",
        delta=f"{fmt(analysis.vol_20_change)} pts sur 1 mois",
        delta_color="off",
        help="Écart-type des rendements des 20 dernières séances, annualisé.",
    )
    col2.metric(
        "Percentile historique",
        f"{fmt(analysis.percentile, 0)}e / 100",
        delta=f"z-score {fmt(analysis.zscore, 2)}",
        delta_color="off",
        delta_arrow="off",
        help="Rang de la vol 20 j actuelle dans tout l'historique : 84e signifie qu'elle est "
        "supérieure ou égale à 84 % des séances passées.",
    )
    with col3:
        regime_card(analysis.regime, analysis.levels)
    col4.metric(
        f"Ratio vs {config.BENCHMARK_NAME}",
        f"{fmt(ratio, 2)} ×",
        delta=f"vol 60 j du {config.BENCHMARK_NAME} : {fmt(index_vol)} %",
        delta_color="off",
        delta_arrow="off",
        help=f"Vol 60 j du titre / vol 60 j du {config.BENCHMARK_NAME}. "
        "Au-dessus de 1 : le titre est plus agité que le marché.",
    )

    text = summary.build_summary(
        name=name,
        vol_20=analysis.vol_20,
        percentile=analysis.percentile,
        regime=analysis.regime,
        change_1m=analysis.vol_20_change,
        history_start=analysis.history_start,
        ratio=ratio,
        market_share=market_share,
    )
    with st.container(border=True):
        st.markdown(f"**Lecture rapide** — {text}")


# --- Onglets -----------------------------------------------------------------------


def tab_evolution(analysis: Analysis, start, main_window: int, unit: str, name: str) -> None:
    """Cours et volatilités dans le temps, régimes en fond."""
    data = restrict(analysis.table, start).copy()
    show_dd = st.checkbox("Afficher le drawdown (baisse depuis le plus haut de la période)")
    if show_dd:
        data["drawdown"] = ind.drawdown(data["Close"])
    fig = charts.evolution_chart(
        data, f"{name} : cours et volatilité", main_window, show_dd, unit
    )
    caption = (
        "En haut le cours, en bas la volatilité annualisée sur 20, 60 et 120 jours et "
        "l'EWMA, qui réagit plus vite. Le fond du graphique du bas indique le régime : bleu calme, beige élevé, "
        "rouge extrême, blanc normal. Le régime dépend **uniquement de la vol 20 j** : un fond "
        "« calme » peut donc coexister avec des vol 60/120 j encore hautes, qui gardent la "
        "trace d'un choc plus ancien. Le fond ne commence qu'après 250 jours d'historique, car "
        "chaque jour est classé en le comparant à son seul passé."
    )
    if show_dd:
        caption += (
            f" Drawdown maximal sur la période : **{fmt(ind.max_drawdown(data['Close']) * 100)} %**."
        )
    show_chart(fig, caption)


def tab_current(analysis: Analysis, start, name: str) -> None:
    """La situation actuelle comparée à tout l'historique."""
    show_chart(
        charts.volatility_cone_chart(
            analysis.cone, "Cône de volatilité : aujourd'hui face à l'historique"
        ),
        "Pour chaque durée de calcul, la zone claire va du minimum au maximum historique, la "
        "zone foncée contient la moitié centrale des jours, la ligne bleue est la médiane. "
        "Un losange au-dessus de la zone foncée signale une volatilité inhabituellement haute "
        "pour cette durée. Les maxima hors cadre sont indiqués en haut du graphique. "
        "Calculé sur tout l'historique, quelle que soit la période affichée.",
    )
    show_chart(
        charts.volatility_histogram(
            analysis.table["vol_20"],
            analysis.vol_20,
            analysis.percentile,
            analysis.levels,
            f"{name} : distribution de la volatilité 20 jours sur tout l'historique",
        ),
        "Chaque barre compte les jours passés à un niveau de volatilité. Le trait noir marque "
        "aujourd'hui ; les pointillés, les frontières des régimes (25e, 75e, 90e percentiles). "
        "Plus le trait est à droite, plus la situation actuelle est rare.",
    )
    show_chart(
        charts.estimators_chart(
            restrict(analysis.table, start), "Quatre façons de mesurer la volatilité"
        ),
        "Close-to-close (vol 20 j) et EWMA utilisent les clôtures ; Parkinson et Garman-Klass "
        "utilisent aussi les plus hauts, plus bas et ouvertures. Si les courbes concordent, le "
        "signal est solide. Parkinson et Garman-Klass ignorent les écarts entre la clôture et "
        "l'ouverture du lendemain : quand ils sont nettement plus bas, la volatilité vient "
        "surtout de sauts de cours entre deux séances (annonces hors séance, par exemple).",
    )
    garch_block(analysis, name)


def garch_block(analysis: Analysis, name: str) -> None:
    """Prévision de volatilité du modèle GARCH(1,1), avec ses repères et ses limites."""
    st.subheader("Prévision de volatilité : modèle GARCH(1,1)")
    st.warning(
        "**Estimation de modèle, pas une certitude ; ne prévoit pas la direction du prix.** "
        "Le modèle indique seulement l'ampleur des variations à laquelle s'attendre si le "
        "comportement passé du titre se prolonge."
    )
    garch = fit_garch(analysis.table["log_return"])
    if not garch.ok:
        st.info(f"Prévision GARCH indisponible pour ce titre : {garch.message}.")
        return

    cols = st.columns(5)
    for col, horizon in zip(cols, config.GARCH_HORIZONS):
        label = "Prochaine séance" if horizon == 1 else f"Sur {horizon} séances"
        col.metric(
            label,
            f"{fmt(garch.forecasts[horizon])} %",
            help="Volatilité annualisée attendue en moyenne sur cet horizon.",
        )
    cols[3].metric("Vol 20 j actuelle", f"{fmt(analysis.vol_20)} %")
    cols[4].metric(
        "Long terme du modèle",
        f"{fmt(garch.long_run_vol)} %",
        help="Niveau vers lequel la prévision revient quand l'horizon s'allonge.",
    )
    show_chart(
        charts.garch_forecast_chart(
            garch.path,
            garch.forecasts,
            analysis.vol_20,
            garch.long_run_vol,
            f"{name} : volatilité attendue selon l'horizon",
        ),
        "Pour chaque horizon, la courbe donne la volatilité attendue en moyenne sur les "
        "séances à venir. Elle part du niveau récent et revient progressivement vers le "
        f"niveau de long terme du modèle. Persistance (alpha + beta) : "
        f"{fmt(garch.persistence, 2)} ; un choc perd la moitié de son effet en "
        f"{fmt(garch.half_life)} séances environ. Paramètres estimés sur tout l'historique : "
        f"omega = {fmt(garch.omega, 3)}, alpha = {fmt(garch.alpha, 3)}, "
        f"beta = {fmt(garch.beta, 3)}, loi de Student à {fmt(garch.nu)} degrés de liberté.",
    )


def tab_market(market: pd.DataFrame | None, start, name: str) -> None:
    """Risque propre au titre ou risque de marché ?"""
    bench = config.BENCHMARK_NAME
    if market is None or market.dropna(how="all").empty:
        st.warning(f"Les données du {bench} sont indisponibles : comparaison impossible.")
        return
    data = restrict(market, start)
    window = st.radio(
        "Fenêtre", [20, config.RATIO_WINDOW], index=1, format_func=lambda w: f"{w} j",
        horizontal=True,
    )
    show_chart(
        charts.market_volatility_chart(
            data, f"Volatilité {window} jours : {name} face au {bench}", name, window
        ),
        f"Si les deux courbes montent ensemble, l'agitation vient du marché. Si seule celle "
        f"du titre monte, elle lui est propre. Calculé sur les seules dates où le titre et le "
        f"{bench} cotent tous les deux.",
    )
    show_chart(
        charts.volatility_ratio_chart(
            data, f"Combien de fois {name} est plus volatil que le {bench} (60 j)"
        ),
        f"Un ratio de 2 signifie une volatilité deux fois plus forte que celle du {bench}. "
        "Une hausse du ratio signale une agitation propre au titre.",
    )
    show_chart(
        charts.beta_correlation_chart(data, "Lien avec le marché : bêta et corrélation sur 120 jours"),
        f"Bêta : de combien le titre bouge, en moyenne, quand le {bench} bouge de 1 %. "
        "Corrélation : à quel point les deux évoluent ensemble (1 = parfaitement, 0 = aucun "
        "lien). Un bêta élevé avec une corrélation moyenne indique un titre qui amplifie le "
        "marché, mais qui bouge aussi beaucoup pour ses propres raisons.",
    )


def tab_events(analysis: Analysis, start) -> None:
    """Les plus fortes variations journalières de la période affichée."""
    close = analysis.table["Close"]
    if start is not None:
        # Garder la veille du premier jour affiché, pour calculer son rendement.
        first = max(close.index.searchsorted(start) - 1, 0)
        close = close.iloc[first:]
    extremes = ind.extreme_days(close)
    # Mise en forme à la française (virgule décimale), le tableau reste dans l'ordre d'ampleur.
    table = pd.DataFrame(
        {
            "Date": extremes.index.strftime("%d/%m/%Y"),
            "Variation du jour": [
                f"{'+' if v > 0 else ''}{fmt(v)} %" for v in extremes["simple_return_pct"]
            ],
            "Clôture ajustée": [fmt(v, 2) for v in extremes["close"]],
        }
    )
    st.subheader(f"Les {config.N_EXTREME_DAYS} plus fortes variations journalières")
    st.dataframe(table, hide_index=True)
    st.caption(
        "Classées par ampleur, hausses et baisses confondues, sur la période affichée. "
        "Rechercher ces dates dans l'actualité permet de relier les pics de volatilité à "
        "leurs causes (résultats, annonces, crise de marché). La clôture est ajustée des "
        "dividendes et divisions : elle peut différer du cours affiché à l'époque."
    )


METHODOLOGY = f"""
### Données
- **Source** : Yahoo Finance, via la bibliothèque `yfinance` (gratuite, sans clé).
  Tout l'historique disponible est téléchargé. Indice de référence : **DAX** (`^GDAXI`).
- **Prix ajustés** des dividendes et des divisions d'actions : un détachement de dividende
  n'apparaît pas comme une baisse du cours.
- **Nettoyage** : tri par date, suppression des doublons et des jours sans clôture.
  Les **jours fériés « figés »** sont supprimés : Yahoo y recopie le cours de la veille
  (ouverture = plus haut = plus bas = clôture, volume nul). Ces faux jours sans variation
  feraient baisser la volatilité à tort.
- **Cache de secours** : si Yahoo Finance ne répond pas, l'application lit une copie CSV
  versionnée dans `data/` et le signale. Ce cache est **mis à jour manuellement**
  (`python -m src.data_loader`) : il peut donc être en retard sur le marché.
- **Période** : le sélecteur ne change que l'affichage. Percentiles, z-score, régimes et
  cône sont **toujours calculés sur tout l'historique**, sinon la comparaison « par rapport
  à son historique » n'aurait pas de sens.

### Indicateurs
Toutes les volatilités sont annualisées (× √252) et exprimées en %.

| Indicateur | Définition |
|---|---|
| Rendement | Rendement logarithmique : ln(clôture du jour / clôture de la veille). |
| Vol glissante 20 / 60 / 120 j | Écart-type des rendements des N dernières séances × √252. |
| EWMA (λ = 0,94) | Variance mise à jour chaque jour : 94 % de la veille + 6 % du dernier rendement au carré. Les jours anciens pèsent de moins en moins (méthode RiskMetrics). |
| Parkinson (20 j) | Volatilité estimée à partir de l'écart plus haut / plus bas de chaque séance. |
| Garman-Klass (20 j) | Utilise ouverture, plus haut, plus bas et clôture de chaque séance. |
| Percentile | Part des jours de l'historique où la vol 20 j était inférieure ou égale à aujourd'hui. |
| Z-score | Écart entre la vol 20 j actuelle et sa moyenne historique, en nombre d'écarts-types. |
| Régime | Calme (< 25e percentile), Normal (25e – 75e), Élevé (75e – 90e), Extrême (> 90e), sur la vol 20 j. Pour le fond des graphiques, chaque jour n'est comparé qu'à son passé (dès 250 jours d'historique). |
| Cône | Pour 10, 20, 60, 120 et 250 jours : min, 25e percentile, médiane, 75e percentile, max et valeur actuelle de la vol glissante. |
| Ratio vs {config.BENCHMARK_NAME} | Vol 60 j du titre / vol 60 j du {config.BENCHMARK_NAME}. |
| Bêta (120 j) | Covariance(titre, {config.BENCHMARK_NAME}) / variance({config.BENCHMARK_NAME}) : sensibilité du titre aux mouvements du marché. |
| Corrélation (120 j) | Force du lien entre les rendements du titre et du {config.BENCHMARK_NAME}, de -1 à 1. |
| Drawdown | Baisse du cours depuis son plus haut atteint sur la période affichée. |
| GARCH(1,1) | Modèle de la variance du jour : ω + α × (choc de la veille)² + β × (variance de la veille). Estimé sur tout l'historique (rendements × 100, loi de Student). **Persistance** α + β : part d'un choc qui subsiste le lendemain ; **demi-vie** : nombre de séances pour qu'un choc perde la moitié de son effet ; **long terme** : niveau vers lequel la volatilité revient, √(ω / (1 − α − β) × 252). La prévision à h séances est la volatilité annualisée attendue en moyenne sur ces h séances. |

### Points d'attention pour la lecture
- **Effet « plateau » de la vol glissante** : une seule journée extrême reste dans la fenêtre
  de 20 jours pendant exactement 20 séances, puis en sort d'un coup. La vol 20 j fait alors
  un plateau suivi d'une chute brutale, qui ne correspond à aucun événement de marché.
  L'EWMA, qui fait décroître progressivement le poids des jours anciens, n'a pas ce défaut :
  c'est pourquoi elle est affichée à côté.
- **Parkinson et Garman-Klass** ne voient que ce qui se passe pendant la séance. Ils ignorent
  l'écart entre la clôture et l'ouverture du lendemain (annonce publiée le soir, par exemple)
  et sont alors plus bas que la vol close-to-close.
- **Risque de marché et risque propre au titre** : la variance du titre se décompose en
  (bêta × vol du {config.BENCHMARK_NAME})², la part qui suit le marché, plus une variance
  propre au titre. Exemple vérifié dans `notebooks/verification_calculs.ipynb` : au 11/12/2026,
  le marché n'expliquait que 28 % de la variance 60 j de Siemens Energy, malgré un bêta de 1,83.
  Un bêta élevé ne signifie donc pas que le risque vient surtout du marché. Cette part
  (égale à la corrélation au carré sur 60 jours) est reprise dans la lecture rapide :
  sous 40 %, l'agitation est dite « surtout propre au titre » ; au-dessus de 60 %,
  « surtout liée au marché » ; entre les deux, « partagée ».
- **Lecture rapide** : texte généré automatiquement à partir des indicateurs ci-dessus,
  sans aucune prévision ni recommandation. La vol 20 j est dite « stable » si elle a varié
  de moins de 2 points en un mois.
- **GARCH : un modèle, pas une certitude.** Il suppose que le comportement passé de la
  volatilité se prolonge ; il ne prévoit ni les annonces, ni les chocs, ni la direction du prix.
  Quand la persistance estimée est faible, la prévision revient en quelques séances vers le
  niveau de long terme : au-delà de quelques semaines, elle n'apporte alors guère plus que ce
  niveau moyen.
- **Z-score et percentile** peuvent sembler se contredire : quelques pics extrêmes gonflent la
  moyenne et l'écart-type, ce qui abaisse le z-score. Les régimes reposent sur le percentile,
  qui n'est pas sensible à ces valeurs extrêmes.

### Limites
- **Volatilité réalisée uniquement** : elle décrit le passé. La volatilité implicite, qui reflète
  les anticipations du marché, demanderait des données d'options non disponibles gratuitement.
- **Source non officielle** : `yfinance` n'est pas une API officielle de Yahoo et peut échouer
  ou renvoyer des données incomplètes. Une source payante (Bloomberg, Refinitiv) serait plus fiable.
- **Données journalières** : les mouvements à l'intérieur de la journée ne sont pas tous captés
  (seuls ouverture, plus haut, plus bas et clôture sont connus).
- Ces indicateurs décrivent une situation ; ils ne constituent ni une prévision de prix, ni une
  recommandation d'investissement.
"""


# --- Programme principal -----------------------------------------------------------


def main() -> None:
    """Assemble la page."""
    st.set_page_config(page_title="Analyse de volatilité", layout="wide")
    st.sidebar.title("Analyse de volatilité")

    ticker = sidebar_ticker()
    period, main_window = sidebar_settings()
    if not ticker:
        st.info("Saisissez un ticker Yahoo Finance dans la barre latérale.")
        st.stop()

    try:
        result = load_prices(ticker)
    except data_loader.DataLoadError as error:
        st.error(str(error))
        st.stop()
    sidebar_footer(result)

    if result.from_cache:
        st.warning(
            f"Yahoo Finance est indisponible : affichage des données en cache, "
            f"arrêtées au {result.last_date:%d/%m/%Y}."
        )

    name = config.TICKERS.get(ticker, ticker)
    analysis = analyse(result.data)
    benchmark = load_benchmark()
    market = (
        compare_to_market(result.data["Close"], benchmark.data["Close"]) if benchmark else None
    )
    start = display_start(result.last_date, period)

    header(name, ticker, analysis, market, result)
    tabs = st.tabs(
        ["Évolution", "Situation actuelle", "Comparaison marché", "Événements", "Méthodologie"]
    )
    with tabs[0]:
        tab_evolution(analysis, start, main_window, price_unit(ticker), name)
    with tabs[1]:
        tab_current(analysis, start, name)
    with tabs[2]:
        tab_market(market, start, name)
    with tabs[3]:
        tab_events(analysis, start)
    with tabs[4]:
        st.markdown(METHODOLOGY)


main()
