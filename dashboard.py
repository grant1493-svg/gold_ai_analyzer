# -*- coding: utf-8 -*-
"""
Gold (XAU/USD) AI Analysis Dashboard
Step B: Streamlit ダッシュボード
"""

import os
import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
from datetime import datetime
from gold_analyzer import get_gold_data, calc_indicators, analyze_with_claude
from notifier import send_line_notify, build_summary_message

# ─── ページ設定 ───────────────────────────────────────
st.set_page_config(
    page_title="🥇 Gold AI Analyzer",
    page_icon="🥇",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── カスタム CSS ─────────────────────────────────────
st.markdown("""
<style>
    .metric-card {
        background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
        border: 1px solid #f0a500;
        border-radius: 12px;
        padding: 16px;
        text-align: center;
    }
    .signal-buy   { color: #00d084; font-weight: bold; font-size: 1.3em; }
    .signal-sell  { color: #ff4b4b; font-weight: bold; font-size: 1.3em; }
    .signal-hold  { color: #f0a500; font-weight: bold; font-size: 1.3em; }
    .report-box {
        background: #0f1117;
        border-left: 4px solid #f0a500;
        padding: 20px;
        border-radius: 8px;
        white-space: pre-wrap;
    }
</style>
""", unsafe_allow_html=True)

# ─── サイドバー ───────────────────────────────────────
with st.sidebar:
    st.image("https://upload.wikimedia.org/wikipedia/commons/thumb/4/46/Bitcoin.svg/240px-Bitcoin.svg.png",
             width=60)   # ゴールドアイコン代替
    st.title("⚙️ 設定")
    api_key = st.text_input("Anthropic API Key", type="password",
                             value=os.getenv("ANTHROPIC_API_KEY", ""),
                             help=".envファイルで設定することも可能")
    if api_key:
        os.environ["ANTHROPIC_API_KEY"] = api_key

    st.divider()
    period = st.selectbox("データ期間", ["6mo", "1y", "2y"], index=2)
    interval = st.selectbox("足種", ["1d", "1wk"], index=0)

    st.divider()
    show_ema    = st.checkbox("EMA 50/200 表示", value=True)
    show_bb     = st.checkbox("ボリンジャーバンド表示", value=True)
    show_volume = st.checkbox("出来高表示", value=True)

    st.divider()
    line_token = st.text_input(
        "LINE Notify Token",
        type="password",
        value=os.getenv("LINE_TOKEN", ""),
        help="https://notify-bot.line.me/ja/ で取得"
    )
    if line_token:
        os.environ["LINE_TOKEN"] = line_token

    run_ai   = st.button("🤖 AI分析を実行", use_container_width=True, type="primary")
    send_line = st.button("📱 LINE通知を送る", use_container_width=True)


# ─── データ取得 & キャッシュ ──────────────────────────
@st.cache_data(ttl=300)   # 5分キャッシュ
def load_data(period, interval):
    df = get_gold_data(period=period, interval=interval)
    df = calc_indicators(df)
    return df


# ─── メインコンテンツ ─────────────────────────────────
st.title("🥇 Gold (XAU/USD) AI 分析ダッシュボード")
st.caption(f"最終更新: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

with st.spinner("📡 Gold データ取得中..."):
    try:
        df = load_data(period, interval)
    except Exception as e:
        st.error(f"データ取得失敗: {e}")
        st.stop()

latest = df.iloc[-1]
prev   = df.iloc[-2]
price_change     = latest["Close"] - prev["Close"]
price_change_pct = (price_change / prev["Close"]) * 100

# ─── KPI カード ──────────────────────────────────────
c1, c2, c3, c4, c5 = st.columns(5)

with c1:
    st.metric("💰 現在値", f"${latest['Close']:,.2f}",
              f"{price_change:+.2f} ({price_change_pct:+.2f}%)")

with c2:
    rsi = latest["RSI_14"]
    rsi_label = "買われ過ぎ ⚠️" if rsi > 70 else "売られ過ぎ ⚠️" if rsi < 30 else "中立"
    st.metric("📊 RSI(14)", f"{rsi:.1f}", rsi_label)

with c3:
    macd_diff = latest["MACD"] - latest["MACD_Signal"]
    st.metric("📈 MACD差分", f"{macd_diff:+.2f}",
              "上昇圧力↑" if macd_diff > 0 else "下落圧力↓")

with c4:
    bb_pos = ((latest["Close"] - latest["BB_Lower"]) /
              (latest["BB_Upper"] - latest["BB_Lower"])) * 100
    st.metric("🎯 BB位置", f"{bb_pos:.0f}%",
              "上端付近⚠️" if bb_pos > 80 else "下端付近⚠️" if bb_pos < 20 else "中央付近")

with c5:
    if pd.notna(latest["EMA_200"]):
        trend = "強気↑" if latest["EMA_50"] > latest["EMA_200"] else "弱気↓"
        diff_pct = ((latest["EMA_50"] - latest["EMA_200"]) / latest["EMA_200"]) * 100
        st.metric("📉 EMA50/200トレンド", trend, f"{diff_pct:+.1f}%")
    else:
        st.metric("📉 EMAトレンド", "データ不足", "")

st.divider()

# ─── メインチャート ───────────────────────────────────
rows = 3 if show_volume else 2
row_heights = [0.55, 0.25, 0.20] if show_volume else [0.65, 0.35]

fig = make_subplots(
    rows=rows, cols=1,
    shared_xaxes=True,
    vertical_spacing=0.04,
    row_heights=row_heights,
    subplot_titles=("Gold 価格チャート", "RSI & MACD",
                    "出来高") if show_volume else ("Gold 価格チャート", "RSI & MACD"),
)

# ローソク足
fig.add_trace(go.Candlestick(
    x=df.index, open=df["Open"], high=df["High"],
    low=df["Low"],  close=df["Close"],
    name="Gold",
    increasing_line_color="#00d084",
    decreasing_line_color="#ff4b4b",
), row=1, col=1)

# ボリンジャーバンド
if show_bb:
    fig.add_trace(go.Scatter(x=df.index, y=df["BB_Upper"], name="BB Upper",
                             line=dict(color="rgba(255,165,0,0.5)", dash="dot"), showlegend=True), row=1, col=1)
    fig.add_trace(go.Scatter(x=df.index, y=df["BB_Lower"], name="BB Lower",
                             fill="tonexty", fillcolor="rgba(255,165,0,0.05)",
                             line=dict(color="rgba(255,165,0,0.5)", dash="dot")), row=1, col=1)
    fig.add_trace(go.Scatter(x=df.index, y=df["BB_Mid"], name="BB Mid",
                             line=dict(color="rgba(255,165,0,0.3)", dash="dash")), row=1, col=1)

# EMA
if show_ema:
    fig.add_trace(go.Scatter(x=df.index, y=df["EMA_50"],  name="EMA 50",
                             line=dict(color="#00bfff", width=1.5)), row=1, col=1)
    if df["EMA_200"].notna().any():
        fig.add_trace(go.Scatter(x=df.index, y=df["EMA_200"], name="EMA 200",
                                 line=dict(color="#ff8c00", width=1.5)), row=1, col=1)

# RSI
fig.add_trace(go.Scatter(x=df.index, y=df["RSI_14"], name="RSI",
                         line=dict(color="#9b59b6", width=1.5)), row=2, col=1)
fig.add_hline(y=70, line_dash="dot", line_color="red",   row=2, col=1)
fig.add_hline(y=30, line_dash="dot", line_color="green", row=2, col=1)

# MACD（第2軸）
fig.add_trace(go.Scatter(x=df.index, y=df["MACD"],        name="MACD",
                         line=dict(color="#3498db")), row=2, col=1)
fig.add_trace(go.Scatter(x=df.index, y=df["MACD_Signal"], name="Signal",
                         line=dict(color="#e74c3c")), row=2, col=1)
colors = ["#00d084" if v >= 0 else "#ff4b4b" for v in df["MACD_Hist"]]
fig.add_trace(go.Bar(x=df.index, y=df["MACD_Hist"], name="Hist",
                     marker_color=colors, opacity=0.6), row=2, col=1)

# 出来高
if show_volume:
    vol_colors = ["#00d084" if df["Close"].iloc[i] >= df["Open"].iloc[i]
                  else "#ff4b4b" for i in range(len(df))]
    fig.add_trace(go.Bar(x=df.index, y=df["Volume"], name="Volume",
                         marker_color=vol_colors, opacity=0.7), row=3, col=1)

fig.update_layout(
    height=700,
    template="plotly_dark",
    paper_bgcolor="#0f1117",
    plot_bgcolor="#0f1117",
    xaxis_rangeslider_visible=False,
    legend=dict(orientation="h", y=1.02, x=0),
    margin=dict(l=50, r=30, t=80, b=30),
)
fig.update_yaxes(gridcolor="#1e1e2e")
fig.update_xaxes(gridcolor="#1e1e2e")

st.plotly_chart(fig, use_container_width=True)

# ─── 詳細指標テーブル ─────────────────────────────────
st.subheader("📋 最新テクニカル指標 詳細")
col_l, col_r = st.columns(2)

with col_l:
    st.markdown("**モメンタム指標**")
    st.dataframe(pd.DataFrame({
        "指標": ["RSI(14)", "MACD", "MACDシグナル", "MACDヒストグラム"],
        "値":   [f"{latest['RSI_14']:.2f}",
                 f"{latest['MACD']:.4f}",
                 f"{latest['MACD_Signal']:.4f}",
                 f"{latest['MACD_Hist']:+.4f}"],
    }), hide_index=True, use_container_width=True)

with col_r:
    st.markdown("**トレンド指標**")
    ema200_val = f"{latest['EMA_200']:.2f}" if pd.notna(latest["EMA_200"]) else "計算中"
    st.dataframe(pd.DataFrame({
        "指標": ["EMA 50", "EMA 200", "BB Upper", "BB Mid", "BB Lower"],
        "値":   [f"{latest['EMA_50']:.2f}", ema200_val,
                 f"{latest['BB_Upper']:.2f}", f"{latest['BB_Mid']:.2f}",
                 f"{latest['BB_Lower']:.2f}"],
    }), hide_index=True, use_container_width=True)

# ─── AI 分析レポート ──────────────────────────────────
st.divider()
st.subheader("🤖 Claude AI 分析レポート")

if "ai_report" not in st.session_state:
    st.session_state.ai_report = None

if run_ai:
    if not os.getenv("ANTHROPIC_API_KEY"):
        st.warning("⚠️ サイドバーで Anthropic API Key を入力してください。")
    else:
        with st.spinner("🧠 Claude が相場を分析中..."):
            report = analyze_with_claude(df)
            st.session_state.ai_report = report

if send_line:
    if not os.getenv("LINE_TOKEN"):
        st.warning("⚠️ サイドバーで LINE Notify Token を入力してください。")
    else:
        report_for_line = st.session_state.ai_report or ""
        line_msg = build_summary_message(df, report_for_line)
        with st.spinner("📱 LINE に通知を送信中..."):
            ok = send_line_notify(line_msg)
        if ok:
            st.success("✅ LINE に通知を送信しました！")
        else:
            st.error("❌ LINE 通知の送信に失敗しました。トークンを確認してください。")

if st.session_state.ai_report:
    st.markdown(
        f'<div class="report-box">{st.session_state.ai_report}</div>',
        unsafe_allow_html=True
    )
else:
    st.info("👆 サイドバーの「AI分析を実行」ボタンを押すと、Claude が相場を分析します。")

# ─── フッター ─────────────────────────────────────────
st.divider()
st.caption("⚠️ 本ツールは情報提供のみを目的としており、投資助言ではありません。"
           "すべての投資判断はご自身の責任のもとで行ってください。")
