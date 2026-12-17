"""Cucumber Master Hub: professional Streamlit monitoring dashboard."""
from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components
import yaml
from plotly.subplots import make_subplots

ROOT = Path(__file__).resolve().parent.parent
SETTINGS_PATH = ROOT / "configs" / "settings.yaml"
PROCESSED_DIR = ROOT / "data" / "processed"
ANGLES = ["left", "top", "right"]

C = {
    "bg": "#0b1210",
    "surface": "#111c18",
    "border": "#1f2e29",
    "text": "#e6f0ec",
    "muted": "#8fa39b",
    "accent": "#3ddc84",
    "blue": "#38bdf8",
    "violet": "#a78bfa",
    "amber": "#f5b942",
    "red": "#f2555a",
}
ANGLE_COLORS = {"top": C["accent"], "left": C["blue"], "right": C["violet"]}
ALERT_COLORS = {"critical": C["red"], "warning": C["amber"], "info": C["blue"], "success": C["accent"]}
PLOT_CONFIG = {"displaylogo": False, "modeBarButtonsToRemove": ["lasso2d", "select2d"]}

st.set_page_config(page_title="Cucumber Master Hub", page_icon="🥒", layout="wide")

st.markdown(
    f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
    html, body, [class*="css"], .stMarkdown, .stText {{ font-family: 'Inter', system-ui, sans-serif; }}
    .block-container {{ padding-top: 3rem; padding-bottom: 2rem; max-width: 1500px; }}
    #MainMenu, footer {{ visibility: hidden; }}
    [data-testid="stMetric"] {{
        background: {C['surface']}; border: 1px solid {C['border']};
        border-radius: 12px; padding: 14px 16px;
    }}
    [data-testid="stMetricLabel"] p {{
        color: {C['muted']}; font-size: .74rem; font-weight: 600;
        text-transform: uppercase; letter-spacing: .06em;
    }}
    [data-testid="stMetricLabel"] *, [data-testid="stMetricDelta"] * {{ white-space: normal !important; overflow: visible !important; text-overflow: clip !important; overflow-wrap: normal !important; word-break: keep-all !important; }}
    [data-testid="stMetricValue"] {{ font-size: 1.4rem; font-weight: 600; font-variant-numeric: tabular-nums; }}
    .hub-header {{ display: flex; flex-wrap: wrap; gap: 12px; justify-content: space-between; align-items: flex-end; margin-bottom: 1rem; }}
    .hub-title {{ font-size: 1.7rem; font-weight: 700; color: {C['text']}; margin: 0; line-height: 1.2; }}
    .hub-sub {{ color: {C['muted']}; font-size: .9rem; margin-top: 4px; }}
    .pills {{ display: flex; flex-wrap: wrap; gap: 8px; }}
    .pill {{
        display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px;
        border-radius: 999px; font-size: .75rem; font-weight: 500;
        border: 1px solid {C['border']}; background: {C['surface']}; color: {C['text']};
    }}
    .dot {{ width: 8px; height: 8px; border-radius: 50%; display: inline-block; }}
    .section-title {{ font-size: .8rem; font-weight: 600; color: {C['muted']}; text-transform: uppercase; letter-spacing: .06em; margin: .4rem 0 .6rem; }}
    .alert-card {{
        background: {C['surface']}; border: 1px solid {C['border']}; border-left: 3px solid;
        border-radius: 8px; padding: 10px 14px; margin-bottom: 8px;
    }}
    .alert-card b {{ display: block; font-size: .88rem; color: {C['text']}; }}
    .alert-card span {{ font-size: .8rem; color: {C['muted']}; }}
    .angle-stat {{ display: flex; justify-content: space-between; font-size: .82rem; color: {C['muted']}; padding: 2px 0; }}
    .angle-stat b {{ color: {C['text']}; font-weight: 600; }}
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------- data access
def resolve(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else ROOT / p


def mtime(path: Path) -> float:
    return path.stat().st_mtime if path.exists() else 0.0


@st.cache_data(show_spinner=False)
def load_settings(mtime_key: float) -> dict:
    with SETTINGS_PATH.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def _normalize(df: pd.DataFrame, source: str) -> pd.DataFrame:
    if df.empty:
        return df
    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
    df = df.dropna(subset=["timestamp"]).sort_values("timestamp")
    if "harvest_ready" in df:
        df["harvest_ready"] = df["harvest_ready"].astype(str).str.lower().eq("true")
    if "angle" in df:
        df["angle"] = df["angle"].where(df["angle"].isna(), df["angle"].astype(str))
    for col in ("temperature_c", "humidity_percent", "size_cm", "confidence", "days_to_harvest"):
        if col in df:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    df["source"] = source
    return df.reset_index(drop=True)


@st.cache_data(show_spinner=False, max_entries=2)
def load_local_data(path: str, mtime_key: float) -> pd.DataFrame:
    p = Path(path)
    if not p.exists():
        return pd.DataFrame()
    return _normalize(pd.read_csv(p), "Local")


@st.cache_resource(show_spinner=False)
def init_firebase(enabled: bool, key_path: str, db_url: str) -> tuple[bool, str]:
    if not enabled:
        return False, "Firebase is disabled in settings.yaml"
    key = resolve(key_path)
    if not key.exists():
        return False, f"Key file '{key_path}' not found"
    try:
        import firebase_admin
        from firebase_admin import credentials

        try:
            firebase_admin.get_app()
        except ValueError:
            firebase_admin.initialize_app(credentials.Certificate(str(key)), {"databaseURL": db_url})
        return True, "Connected"
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)


@st.cache_data(ttl=5, show_spinner=False)
def load_cloud_data(limit: int = 200) -> pd.DataFrame:
    try:
        from firebase_admin import db

        snapshot = db.reference("detections").order_by_key().limit_to_last(limit).get() or {}
    except Exception:  # noqa: BLE001
        return pd.DataFrame()
    rows = []
    for key, entry in snapshot.items():
        sensors = entry.get("sensors", {})
        base = {
            "timestamp": entry.get("timestamp", key),
            "temperature_c": sensors.get("temperature_c"),
            "humidity_percent": sensors.get("humidity_percent"),
        }
        details = entry.get("details") or []
        if details:
            for d in details:
                rows.append({
                    **base,
                    "angle": d.get("angle"),
                    "confidence": d.get("confidence"),
                    "size_cm": d.get("size_cm"),
                    "days_to_harvest": d.get("days_to_harvest"),
                    "harvest_ready": bool(d.get("harvest_ready")),
                })
        else:
            summary = entry.get("summary", {})
            rows.append({**base, "size_cm": summary.get("avg_size_cm") if summary.get("count") else None})
    return _normalize(pd.DataFrame(rows), "Cloud")


def summarize_runs(df: pd.DataFrame) -> pd.DataFrame:
    spec = {
        "temperature_c": ("temperature_c", "mean"),
        "humidity_percent": ("humidity_percent", "mean"),
        "size_cm": ("size_cm", "mean"),
        "max_size_cm": ("size_cm", "max"),
        "detections": ("size_cm", "count"),
    }
    if "days_to_harvest" in df:
        spec["days_to_harvest"] = ("days_to_harvest", "min")
    if "harvest_ready" in df:
        spec["ready_share"] = ("harvest_ready", "mean")
    if "confidence" in df:
        spec["confidence"] = ("confidence", "mean")
    return df.groupby("timestamp", as_index=False).agg(**spec)


# -------------------------------------------------------------- calculations
def growth_rate_cm_per_day(runs: pd.DataFrame) -> float | None:
    runs = runs.dropna(subset=["size_cm"])
    if len(runs) < 3:
        return None
    days = (runs["timestamp"] - runs["timestamp"].iloc[0]).dt.total_seconds() / 86400
    if days.iloc[-1] <= 0:
        return None
    slope, _ = np.polyfit(days, runs["size_cm"], 1)
    return float(slope)


def model_growth_rate(temp: float, humidity: float, pred_cfg: dict) -> float:
    if temp > 32:
        rate = pred_cfg["max_growth_cm_per_day"]
    elif temp < 25:
        rate = pred_cfg["min_growth_cm_per_day"]
    else:
        rate = pred_cfg["baseline_growth_cm_per_day"]
    return rate * 1.05 if humidity > 70 else rate


def in_band(series: pd.Series, band: tuple[float, float]) -> pd.Series:
    return series.between(band[0], band[1])


def humanize(delta: timedelta) -> str:
    secs = max(int(delta.total_seconds()), 0)
    if secs < 60:
        return f"{secs}s ago"
    if secs < 3600:
        return f"{secs // 60} min ago"
    if secs < 86400:
        return f"{secs // 3600} h ago"
    return f"{secs // 86400} d ago"


def build_alerts(latest: pd.Series, latest_rows: pd.DataFrame, dash: dict, now: pd.Timestamp) -> list[tuple[str, str, str]]:
    t, h = latest["temperature_c"], latest["humidity_percent"]
    t_lo, t_hi = dash["optimal_temp_c"]
    h_lo, h_hi = dash["optimal_humidity_percent"]
    alerts: list[tuple[str, str, str]] = []

    if t > 32:
        alerts.append(("critical", "Heat stress", f"{t:.1f}°C is above 32°C. Increase ventilation or shading."))
    elif t > t_hi:
        alerts.append(("warning", "Warm conditions", f"{t:.1f}°C is above the {t_hi}°C optimum."))
    elif t < t_lo:
        alerts.append(("warning", "Cool conditions", f"{t:.1f}°C is below {t_lo}°C; growth slows to about 1 cm/day."))

    if h > 85:
        alerts.append(("critical", "Fungal disease risk", f"Humidity {h:.0f}% favours downy mildew. Improve airflow."))
    elif h > h_hi:
        alerts.append(("warning", "High humidity", f"Humidity {h:.0f}% is above the {h_hi}% optimum."))
    elif h < h_lo:
        alerts.append(("warning", "Low humidity", f"Humidity {h:.0f}% is below {h_lo}%. Consider misting or irrigation."))

    if "confidence" in latest and pd.notna(latest.get("confidence")) and latest["confidence"] < dash["low_confidence_threshold"]:
        alerts.append(("info", "Low AI confidence", f"Average {latest['confidence']:.0%}. Check camera focus and lighting."))

    if "harvest_ready" in latest_rows and latest_rows["harvest_ready"].any():
        ready = ", ".join(latest_rows.loc[latest_rows["harvest_ready"], "angle"].astype(str))
        alerts.append(("success", "Harvest ready", f"Fruit at target size ({ready})."))
    elif "days_to_harvest" in latest and pd.notna(latest.get("days_to_harvest")) and latest["days_to_harvest"] <= 2:
        alerts.append(("info", "Harvest approaching", f"Estimated {int(latest['days_to_harvest'])} day(s) to harvest."))

    age = now - latest["timestamp"]
    if age > timedelta(minutes=dash["stale_after_minutes"]):
        alerts.append(("info", "No recent readings", f"Last reading {humanize(age)}. Check the pipeline and ESP32."))

    if not alerts:
        alerts.append(("success", "All systems nominal", "Climate and AI readings are within range."))
    return alerts


# ------------------------------------------------------------------ visuals
def style_fig(fig: go.Figure, height: int = 320, title: str | None = None) -> go.Figure:
    layout = dict(
        template="plotly_dark",
        height=height,
        margin=dict(l=8, r=8, t=44 if title else 12, b=40),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, system-ui, sans-serif", color=C["text"], size=12),
        legend=dict(orientation="h", y=-0.12, yanchor="top", x=0, xanchor="left", bgcolor="rgba(0,0,0,0)", title=None),
        hoverlabel=dict(bgcolor=C["surface"], bordercolor=C["border"]),
    )
    if title:
        layout["title"] = dict(text=title, font=dict(size=14, color=C["text"]), x=0, xanchor="left")
    fig.update_layout(**layout)
    fig.update_xaxes(gridcolor=C["border"], zeroline=False, linecolor=C["border"])
    fig.update_yaxes(gridcolor=C["border"], zeroline=False, linecolor=C["border"])
    return fig


def growth_chart(df: pd.DataFrame, runs: pd.DataFrame, target: float, eta: pd.Timestamp | None) -> go.Figure:
    fig = go.Figure()
    if "angle" in df and df["angle"].notna().any():
        for angle, part in df.groupby("angle"):
            fig.add_trace(go.Scatter(
                x=part["timestamp"], y=part["size_cm"], name=str(angle).capitalize(), mode="markers",
                marker=dict(size=7, color=ANGLE_COLORS.get(str(angle), C["muted"]), opacity=.75),
                hovertemplate="%{y:.1f} cm<extra>" + str(angle) + "</extra>",
            ))
    trend = runs["size_cm"].rolling(5, min_periods=1).mean()
    fig.add_trace(go.Scatter(
        x=runs["timestamp"], y=trend, name="Rolling avg", mode="lines",
        line=dict(color=C["amber"], width=2.5), hovertemplate="%{y:.1f} cm<extra>avg</extra>",
    ))
    if eta is not None:
        fig.add_trace(go.Scatter(
            x=[runs["timestamp"].iloc[-1], eta], y=[runs["size_cm"].iloc[-1], target], name="Forecast",
            mode="lines+markers", line=dict(color=C["accent"], dash="dot", width=2),
            marker=dict(size=[0, 10], symbol="star"), hovertemplate="%{x|%d %b}: %{y:.1f} cm<extra>forecast</extra>",
        ))
    fig.add_hline(y=target, line=dict(color=C["accent"], dash="dash", width=1),
                  annotation_text=f"Harvest target {target:g} cm", annotation_font_color=C["accent"])
    fig.update_yaxes(title="Fruit length (cm)")
    return style_fig(fig, 360, "Growth trend and harvest forecast")


def readiness_gauge(size: float, target: float) -> go.Figure:
    pct = min(size / target * 100, 100) if target else 0
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=pct,
        number=dict(suffix="%", font=dict(size=34, color=C["text"])),
        title=dict(text=f"Harvest readiness<br><span style='font-size:12px;color:{C['muted']}'>{size:.1f} of {target:g} cm</span>",
                   font=dict(size=14, color=C["text"])),
        gauge=dict(
            axis=dict(range=[0, 100], tickcolor=C["muted"], tickfont=dict(color=C["muted"], size=10)),
            bar=dict(color=C["accent"], thickness=.3),
            bgcolor="rgba(0,0,0,0)",
            borderwidth=0,
            steps=[dict(range=[0, 60], color="#14231e"), dict(range=[60, 90], color="#183128"), dict(range=[90, 100], color="#1c4031")],
            threshold=dict(line=dict(color=C["amber"], width=3), thickness=.8, value=100),
        ),
    ))
    return style_fig(fig, 250)


def climate_chart(runs: pd.DataFrame, dash: dict) -> go.Figure:
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=.08,
                        subplot_titles=("Temperature (°C)", "Humidity (%)"))
    fig.add_trace(go.Scatter(x=runs["timestamp"], y=runs["temperature_c"], name="Temperature",
                             line=dict(color=C["red"], width=2, shape="spline"), fill="tozeroy",
                             fillcolor="rgba(242,85,90,.08)"), row=1, col=1)
    fig.add_trace(go.Scatter(x=runs["timestamp"], y=runs["humidity_percent"], name="Humidity",
                             line=dict(color=C["blue"], width=2, shape="spline"), fill="tozeroy",
                             fillcolor="rgba(56,189,248,.08)"), row=2, col=1)
    for row, band in ((1, dash["optimal_temp_c"]), (2, dash["optimal_humidity_percent"])):
        fig.add_hrect(y0=band[0], y1=band[1], row=row, col=1, fillcolor=C["accent"], opacity=.08, line_width=0,
                      annotation_text="optimal", annotation_position="top left", annotation_font_color=C["muted"])
    fig.update_yaxes(rangemode="tozero")
    fig.update_annotations(font=dict(size=12, color=C["muted"]))
    fig.update_layout(showlegend=False, hovermode="x unified")
    return style_fig(fig, 420, "Climate with optimal growing bands")


def render_alerts(alerts: list[tuple[str, str, str]]) -> None:
    html = "".join(
        f'<div class="alert-card" style="border-left-color:{ALERT_COLORS[level]}"><b>{title}</b><span>{body}</span></div>'
        for level, title, body in alerts
    )
    st.markdown(html, unsafe_allow_html=True)


def pill(label: str, color: str) -> str:
    return f'<span class="pill"><span class="dot" style="background:{color}"></span>{label}</span>'


def fmt_delta(curr, prev, unit: str = "", digits: int = 1) -> str | None:
    if prev is None or pd.isna(prev) or pd.isna(curr):
        return None
    return f"{curr - prev:+.{digits}f}{unit}"


# ------------------------------------------------------------------- layout
cfg = load_settings(mtime(SETTINGS_PATH))
dash_cfg = {
    "refresh_interval_sec": 10,
    "optimal_temp_c": [24, 30],
    "optimal_humidity_percent": [60, 80],
    "low_confidence_threshold": 0.6,
    "stale_after_minutes": 60,
    **cfg.get("dashboard", {}),
}
pred_cfg = cfg["prediction"]
cfg_angles = [str(a) for a in cfg.get("capture", {}).get("angles", ANGLES)]
angles = [a for a in ANGLES if a in cfg_angles] + [a for a in cfg_angles if a not in ANGLES]
target_cm = float(pred_cfg["ideal_harvest_cm"])
log_path = resolve(cfg["cloud"]["log_file"])
cloud_ok, cloud_msg = init_firebase(
    bool(cfg["cloud"].get("firebase_enabled")),
    cfg["cloud"].get("firebase_service_account_key", ""),
    cfg["cloud"].get("firebase_db_url", ""),
)

with st.sidebar:
    st.markdown("### Control panel")
    data_mode = st.radio("Data source", ["Local log", "Live cloud"], horizontal=True,
                         help="Live cloud reads Firebase and falls back to the local log if it is unavailable.")
    window = st.selectbox("Time window", ["All data", "Last 24 hours", "Last 7 days", "Last 30 days"])
    angle_filter = st.multiselect("Camera angles", angles, default=angles)
    st.divider()
    auto_refresh = st.toggle("Auto refresh", value=True)
    refresh_rate = st.slider("Refresh interval (s)", 5, 60, int(dash_cfg["refresh_interval_sec"]), disabled=not auto_refresh)
    st.divider()
    st.caption("Firebase: " + ("SDK initialized" if cloud_ok else cloud_msg))
    if st.button("Reconnect cloud", use_container_width=True):
        init_firebase.clear()
        load_cloud_data.clear()
        st.rerun()

WINDOWS = {"Last 24 hours": timedelta(days=1), "Last 7 days": timedelta(days=7), "Last 30 days": timedelta(days=30)}


@st.fragment(run_every=refresh_rate if auto_refresh else None)
def live_dashboard() -> None:
    using_cloud = data_mode == "Live cloud" and cloud_ok
    df = load_cloud_data() if using_cloud else pd.DataFrame()
    if df.empty:
        using_cloud = False
        df = load_local_data(str(log_path), mtime(log_path))
    source_label = "Firebase" if using_cloud else "Local log"
    if using_cloud:
        cloud_pill = pill("Cloud live", C["accent"])
    elif cloud_ok:
        cloud_pill = pill("Cloud: no data" if data_mode == "Live cloud" else "Cloud ready", C["amber"] if data_mode == "Live cloud" else C["muted"])
    else:
        cloud_pill = pill("Cloud offline", C["red"])

    st.markdown(
        f"""<div class="hub-header"><div>
        <p class="hub-title">Cucumber Master Hub</p>
        <div class="hub-sub">AI growth monitoring · {cfg['project']['name']}</div></div>
        <div class="pills">
        {pill("Hardware mode" if cfg['project']['mode'] == 'hardware' else "Simulation mode", C['accent'] if cfg['project']['mode'] == 'hardware' else C['muted'])}
        {cloud_pill}
        {pill("Source: " + source_label, C['blue'])}
        {pill("Auto refresh " + (f"{refresh_rate}s" if auto_refresh else "off"), C['amber'] if auto_refresh else C['muted'])}
        </div></div>""",
        unsafe_allow_html=True,
    )
    if data_mode == "Live cloud" and not using_cloud:
        st.info("Cloud data is unavailable, so the local log is shown.", icon="☁️")

    if df.empty:
        st.warning("No readings yet. Run the pipeline (`python -m src.main`) to generate data.")
        return

    if window in WINDOWS:
        df = df[df["timestamp"] >= df["timestamp"].max() - WINDOWS[window]]
    if "angle" in df and df["angle"].notna().any():
        df = df[df["angle"].isin(angle_filter) | df["angle"].isna()]
    if df.empty:
        st.warning("No readings match the selected filters.")
        return

    runs = summarize_runs(df)
    latest = runs.iloc[-1]
    prev = runs.iloc[-2] if len(runs) > 1 else None
    latest_rows = df[df["timestamp"] == latest["timestamp"]]
    now = pd.Timestamp.now()

    days_left = latest.get("days_to_harvest")
    eta = latest["timestamp"] + pd.Timedelta(days=float(days_left)) if pd.notna(days_left) else None
    trend_rate = growth_rate_cm_per_day(runs)
    model_rate = model_growth_rate(latest["temperature_c"], latest["humidity_percent"], pred_cfg)
    comfort = (in_band(runs["temperature_c"], dash_cfg["optimal_temp_c"])
               & in_band(runs["humidity_percent"], dash_cfg["optimal_humidity_percent"])).mean()

    k = st.columns(6)
    k[0].metric("Temperature", f"{latest['temperature_c']:.1f} °C",
                fmt_delta(latest["temperature_c"], prev["temperature_c"] if prev is not None else None, " °C"), delta_color="off")
    k[1].metric("Humidity", f"{latest['humidity_percent']:.0f} %",
                fmt_delta(latest["humidity_percent"], prev["humidity_percent"] if prev is not None else None, " %", 0), delta_color="off")
    k[2].metric("Avg fruit size", f"{latest['size_cm']:.1f} cm",
                fmt_delta(latest["size_cm"], prev["size_cm"] if prev is not None else None, " cm"))
    k[3].metric("Days to harvest", f"{int(days_left)}" if pd.notna(days_left) else "—",
                f"ETA {eta:%d %b}" if eta is not None else None, delta_color="off")
    k[4].metric("Climate comfort", f"{comfort:.0%}", help="Share of readings inside both optimal bands")
    if "confidence" in latest and pd.notna(latest.get("confidence")):
        k[5].metric("AI confidence", f"{latest['confidence']:.0%}",
                    fmt_delta(latest["confidence"] * 100, prev["confidence"] * 100 if prev is not None else None, " pt", 0))
    else:
        k[5].metric("Detections", f"{int(latest['detections'])}")
    st.caption(f"Last reading {latest['timestamp']:%d %b %Y, %H:%M:%S} ({humanize(now - latest['timestamp'])}) · "
               f"{len(runs)} runs · {len(df)} detections")

    t_overview, t_vision, t_analytics, t_cloud, t_history = st.tabs(
        ["Overview", "AI vision", "Analytics", "ThingSpeak cloud", "History"])

    with t_overview:
        left, right = st.columns([2.2, 1])
        with left:
            st.plotly_chart(growth_chart(df, runs, target_cm, eta), use_container_width=True, config=PLOT_CONFIG, key="growth")
        with right:
            st.plotly_chart(readiness_gauge(latest["size_cm"], target_cm), use_container_width=True, config=PLOT_CONFIG, key="gauge")
            st.markdown('<div class="section-title">Smart alerts</div>', unsafe_allow_html=True)
            render_alerts(build_alerts(latest, latest_rows, dash_cfg, now))
        st.plotly_chart(climate_chart(runs, dash_cfg), use_container_width=True, config=PLOT_CONFIG, key="climate")
        g = st.columns(3)
        g[0].metric("Measured growth trend", f"{trend_rate:+.2f} cm/day" if trend_rate is not None else "—",
                    help="Linear fit of average fruit size over the selected window")
        g[1].metric("Model growth rate", f"{model_rate:.2f} cm/day", help="Rate used by the harvest predictor at current climate")
        g[2].metric("Harvest-ready detections", f"{latest.get('ready_share', 0):.0%}" if "ready_share" in latest else "—")

    with t_vision:
        cols = st.columns(len(angles) or 1)
        for col, angle in zip(cols, angles):
            with col:
                img = PROCESSED_DIR / f"latest_{angle}.jpg"
                st.markdown(f'<div class="section-title">{angle} camera</div>', unsafe_allow_html=True)
                if img.exists():
                    st.image(str(img), use_container_width=True)
                    st.caption(f"Captured {humanize(now - pd.Timestamp.fromtimestamp(img.stat().st_mtime))}")
                else:
                    st.info("No image yet.")
                row = latest_rows[latest_rows["angle"] == angle] if "angle" in latest_rows else pd.DataFrame()
                if not row.empty:
                    r = row.iloc[0]
                    stats = [("Size", f"{r['size_cm']:.1f} cm")]
                    if "confidence" in r:
                        stats.append(("Confidence", f"{r['confidence']:.0%}"))
                    if "days_to_harvest" in r:
                        stats.append(("Status", "Ready" if r.get("harvest_ready") else f"{int(r['days_to_harvest'])} day{'s' if int(r['days_to_harvest']) != 1 else ''} left"))
                    st.markdown("".join(f'<div class="angle-stat">{a}<b>{b}</b></div>' for a, b in stats), unsafe_allow_html=True)

    with t_analytics:
        a1, a2 = st.columns(2)
        with a1:
            if "angle" in df and df["angle"].notna().any():
                fig = px.box(df, x="angle", y="size_cm", color="angle", points="all", color_discrete_map=ANGLE_COLORS,
                             category_orders={"angle": ANGLES}, labels={"size_cm": "Size (cm)", "angle": "Angle"})
                fig.update_layout(showlegend=False)
                st.plotly_chart(style_fig(fig, 340, "Size distribution by camera angle"), use_container_width=True, config=PLOT_CONFIG, key="box")
        with a2:
            valid = runs.dropna(subset=["temperature_c", "size_cm"])
            fig = px.scatter(valid, x="temperature_c", y="size_cm", color="humidity_percent", color_continuous_scale="Tealgrn",
                             labels={"temperature_c": "Temperature (°C)", "size_cm": "Avg size (cm)", "humidity_percent": "RH %"})
            title = "Temperature vs fruit size"
            if len(valid) > 2 and valid["temperature_c"].nunique() > 1:
                m, b = np.polyfit(valid["temperature_c"], valid["size_cm"], 1)
                xs = np.linspace(valid["temperature_c"].min(), valid["temperature_c"].max(), 20)
                fig.add_trace(go.Scatter(x=xs, y=m * xs + b, mode="lines", line=dict(color=C["amber"], dash="dash"),
                                         name="Trend", showlegend=False))
                title += f" (r = {valid['temperature_c'].corr(valid['size_cm']):.2f})"
            st.plotly_chart(style_fig(fig, 340, title), use_container_width=True, config=PLOT_CONFIG, key="scatter")
        if "confidence" in df and "angle" in df:
            conf = df.groupby("angle", as_index=False)["confidence"].mean()
            fig = px.bar(conf, x="angle", y="confidence", color="angle", color_discrete_map=ANGLE_COLORS, text_auto=".0%",
                         category_orders={"angle": ANGLES}, labels={"confidence": "Avg confidence", "angle": "Angle"})
            fig.update_layout(showlegend=False)
            fig.update_yaxes(tickformat=".0%", range=[0, 1])
            st.plotly_chart(style_fig(fig, 280, "AI detection confidence by angle"), use_container_width=True, config=PLOT_CONFIG, key="conf")
        st.markdown('<div class="section-title">Daily summary</div>', unsafe_allow_html=True)
        daily = (runs.assign(date=runs["timestamp"].dt.date).groupby("date")
                 .agg(runs=("timestamp", "count"), avg_temp_c=("temperature_c", "mean"), avg_humidity=("humidity_percent", "mean"),
                      avg_size_cm=("size_cm", "mean"), max_size_cm=("max_size_cm", "max"))
                 .sort_index(ascending=False).round(2))
        st.dataframe(daily, use_container_width=True)

    with t_cloud:
        chan_id = dash_cfg.get("thingspeak_channel_id")
        if not chan_id:
            st.info("Set `dashboard.thingspeak_channel_id` in settings.yaml to embed ThingSpeak charts.")
        else:
            st.markdown(f"Live charts from [ThingSpeak channel {chan_id}](https://thingspeak.com/channels/{chan_id}), updating every 15 s.")
            charts = [(1, "Temperature", "d62020"), (2, "Humidity", "3498db"), (3, "Cucumber size (cm)", "2ecc71"),
                      (4, "Days to harvest", "e67e22"), (5, "AI detection count", "f1c40f")]
            cols = st.columns(2)
            for i, (field, label, color) in enumerate(charts):
                with cols[i % 2]:
                    st.markdown(f'<div class="section-title">{label}</div>', unsafe_allow_html=True)
                    components.iframe(
                        f"https://thingspeak.com/channels/{chan_id}/charts/{field}?bgcolor=%23ffffff&color=%23{color}"
                        "&dynamic=true&results=30&type=line&update=15", height=260)

    with t_history:
        table = df.sort_values("timestamp", ascending=False)
        st.dataframe(
            table,
            use_container_width=True,
            hide_index=True,
            column_config={
                "timestamp": st.column_config.DatetimeColumn("Time", format="DD MMM YYYY, HH:mm:ss"),
                "temperature_c": st.column_config.NumberColumn("Temp (°C)", format="%.1f"),
                "humidity_percent": st.column_config.NumberColumn("Humidity (%)", format="%.1f"),
                "angle": "Angle",
                "confidence": st.column_config.ProgressColumn("Confidence", min_value=0, max_value=1, format="%.2f"),
                "size_cm": st.column_config.NumberColumn("Size (cm)", format="%.2f"),
                "days_to_harvest": st.column_config.NumberColumn("Days left"),
                "harvest_ready": st.column_config.CheckboxColumn("Ready"),
                "source": "Source",
            },
        )
        st.download_button("Download filtered CSV", table.to_csv(index=False).encode("utf-8"),
                           file_name="cucumber_growth_export.csv", mime="text/csv")


live_dashboard()
