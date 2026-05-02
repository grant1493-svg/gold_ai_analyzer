"""
Gold (XAU/USD) AI Analysis Tool
Step A+C: コアロジック - データ取得・テクニカル指標・Claude AI分析・LINE通知
"""

import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

import os
import yfinance as yf
import pandas as pd
import ta
import anthropic
from datetime import datetime
from dotenv import load_dotenv
from notifier import send_line_notify, build_summary_message

load_dotenv()


# ─────────────────────────────────────────
# 1. Gold 価格データ取得
# ─────────────────────────────────────────
def get_gold_data(period: str = "3mo", interval: str = "1d") -> pd.DataFrame:
    """
    Yahoo Finance から Gold 先物 (GC=F) を取得する。
    GC=F が取れない場合は SPDR Gold ETF (GLD) にフォールバック。
    """
    for ticker in ["GC=F", "GLD"]:
        try:
            df = yf.download(ticker, period=period, interval=interval,
                             auto_adjust=True, progress=False)
            if df is not None and len(df) > 20:
                df.columns = [c[0] if isinstance(c, tuple) else c
                              for c in df.columns]
                df = df[["Open", "High", "Low", "Close", "Volume"]].copy()
                df.dropna(inplace=True)
                print(f"✅ データ取得成功: {ticker}  ({len(df)} 行)")
                return df
        except Exception as e:
            print(f"⚠️  {ticker} 取得失敗: {e}")
    raise RuntimeError("Gold データを取得できませんでした。")


# ─────────────────────────────────────────
# 2. テクニカル指標を計算
# ─────────────────────────────────────────
def calc_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """RSI / MACD / Bollinger Bands / EMA を追加して返す。"""
    close = df["Close"]

    # RSI
    df["RSI_14"] = ta.momentum.RSIIndicator(close, window=14).rsi()

    # MACD
    macd_obj = ta.trend.MACD(close, window_slow=26, window_fast=12, window_sign=9)
    df["MACD"]        = macd_obj.macd()
    df["MACD_Signal"] = macd_obj.macd_signal()
    df["MACD_Hist"]   = macd_obj.macd_diff()

    # Bollinger Bands
    bb = ta.volatility.BollingerBands(close, window=20, window_dev=2)
    df["BB_Upper"] = bb.bollinger_hband()
    df["BB_Mid"]   = bb.bollinger_mavg()
    df["BB_Lower"] = bb.bollinger_lband()

    # EMA
    df["EMA_50"]  = ta.trend.EMAIndicator(close, window=50).ema_indicator()
    df["EMA_200"] = ta.trend.EMAIndicator(close, window=200).ema_indicator()

    return df


# ─────────────────────────────────────────
# 3. Claude API でAI分析レポートを生成
# ─────────────────────────────────────────
def analyze_with_claude(df: pd.DataFrame) -> str:
    """最新データを Claude Opus に渡して分析レポートを生成する。"""
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        return "⚠️  ANTHROPIC_API_KEY が設定されていません。.envファイルを確認してください。"

    latest = df.iloc[-1]
    prev   = df.iloc[-2]

    price_change    = latest["Close"] - prev["Close"]
    price_change_pct = (price_change / prev["Close"]) * 100

    # ゴールデン/デッドクロス判定
    cross_signal = ""
    if prev["EMA_50"] < prev["EMA_200"] and latest["EMA_50"] >= latest["EMA_200"]:
        cross_signal = "🌟 ゴールデンクロス発生（EMA50がEMA200を上抜け）"
    elif prev["EMA_50"] > prev["EMA_200"] and latest["EMA_50"] <= latest["EMA_200"]:
        cross_signal = "☠️  デッドクロス発生（EMA50がEMA200を下抜け）"

    prompt = f"""
あなたはプロのゴールド（XAU/USD）トレーダーかつテクニカルアナリストです。
以下の最新テクニカル指標データを元に、詳細な相場分析レポートを日本語で作成してください。

【最新データ（{datetime.now().strftime('%Y年%m月%d日')}）】
- 現在値: ${latest['Close']:.2f}
- 前日比: {price_change:+.2f} ({price_change_pct:+.2f}%)
- 出来高: {int(latest['Volume']):,}
{cross_signal}

【テクニカル指標】
- RSI(14): {latest['RSI_14']:.2f}
- MACD: {latest['MACD']:.4f} / シグナル: {latest['MACD_Signal']:.4f} / ヒストグラム: {latest['MACD_Hist']:.4f}
- ボリンジャーバンド: 上={latest['BB_Upper']:.2f} / 中={latest['BB_Mid']:.2f} / 下={latest['BB_Lower']:.2f}
- EMA50: {latest['EMA_50']:.2f}
- EMA200: {latest['EMA_200']:.2f}

【分析してほしい項目】
1. 📊 現在のトレンド方向（強気/弱気/中立）とその根拠
2. 🎯 主要サポート・レジスタンスレベル（具体的な価格帯）
3. 🔔 売買シグナル（強い買い/買い/中立/売り/強い売り）
4. ⚠️  リスク要因と注意点
5. 📅 今後1週間の価格見通し（具体的な価格レンジ）

簡潔かつ具体的に、トレーダーが即座に活用できる実践的な分析をお願いします。
""".strip()

    client = anthropic.Anthropic(api_key=api_key)

    try:
        with client.messages.stream(
            model="claude-opus-4-6",
            max_tokens=1500,
            thinking={"type": "adaptive"},
            messages=[{"role": "user", "content": prompt}],
        ) as stream:
            report = stream.get_final_message()

        # テキストブロックだけを結合
        text_parts = [b.text for b in report.content if b.type == "text"]
        return "\n".join(text_parts)

    except Exception as e:
        return f"❌ Claude API エラー: {e}"


# ─────────────────────────────────────────
# 4. サマリーを表示
# ─────────────────────────────────────────
def print_summary(df: pd.DataFrame) -> None:
    """ターミナル用テキストサマリーを表示する。"""
    latest = df.iloc[-1]
    print("\n" + "="*60)
    print(f"🥇  Gold (XAU/USD) テクニカル分析サマリー")
    print(f"    {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("="*60)
    print(f"  現在値       : ${latest['Close']:.2f}")
    print(f"  RSI(14)      : {latest['RSI_14']:.2f}",
          " 【買われ過ぎ⚠️】" if latest['RSI_14'] > 70 else
          " 【売られ過ぎ⚠️】" if latest['RSI_14'] < 30 else "")
    print(f"  MACD         : {latest['MACD']:.4f}  Signal: {latest['MACD_Signal']:.4f}")
    print(f"  BB Upper/Lower: {latest['BB_Upper']:.2f} / {latest['BB_Lower']:.2f}")
    print(f"  EMA50/200    : {latest['EMA_50']:.2f} / {latest['EMA_200']:.2f}",
          " 【強気トレンド↑】" if latest['EMA_50'] > latest['EMA_200'] else
          " 【弱気トレンド↓】")
    print("="*60)


# ─────────────────────────────────────────
# メイン実行
# ─────────────────────────────────────────
if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Gold AI Analyzer")
    parser.add_argument("--line", action="store_true", help="LINE Notify で結果を送信する")
    parser.add_argument("--no-ai",  action="store_true", help="Claude AI 分析をスキップする")
    args = parser.parse_args()

    print("📡  Gold データ取得中...")
    df = get_gold_data(period="2y")   # EMA200計算のため2年分取得

    print("📐  テクニカル指標を計算中...")
    df = calc_indicators(df)

    print_summary(df)

    report = ""
    if not args.no_ai:
        print("\n[AI]  Claude AI 分析中（ストリーミング）...\n")
        report = analyze_with_claude(df)
        print(report)
        print("\n✅  分析完了！")

    if args.line:
        if not report:
            # AI なしの場合はシンプルなサマリーを送信
            latest = df.iloc[-1]
            prev   = df.iloc[-2]
            price_change     = latest["Close"] - prev["Close"]
            price_change_pct = (price_change / prev["Close"]) * 100
            report = (
                f"現在値: ${latest['Close']:,.2f}  "
                f"({price_change:+.2f} / {price_change_pct:+.2f}%)"
            )
        print("\n📱  LINE 通知送信中...")
        line_msg = build_summary_message(df, report)
        send_line_notify(line_msg)
