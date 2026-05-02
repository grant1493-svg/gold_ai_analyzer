# -*- coding: utf-8 -*-
"""
LINE Notify 通知モジュール
Gold AI Analyzer - Step C

LINE Notify API を使ってスマホに分析結果を送信する。
事前に https://notify-bot.line.me/ja/ でトークンを取得してください。
"""

import os
import requests
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

LINE_NOTIFY_URL = "https://notify-api.line.me/api/notify"


def send_line_notify(message: str, token: str | None = None) -> bool:
    """
    LINE Notify API でメッセージを送信する。

    Parameters
    ----------
    message : str  送信するテキスト（最大 1000 文字）
    token   : str  LINE Notify トークン。省略時は環境変数 LINE_TOKEN を使用。

    Returns
    -------
    bool  送信成功なら True
    """
    token = token or os.getenv("LINE_TOKEN")
    if not token:
        print("⚠️  LINE_TOKEN が設定されていません。.envファイルを確認してください。")
        return False

    # 1000 文字を超える場合は切り詰め
    if len(message) > 1000:
        message = message[:997] + "..."

    headers = {"Authorization": f"Bearer {token}"}
    data    = {"message": message}

    try:
        resp = requests.post(LINE_NOTIFY_URL, headers=headers, data=data, timeout=10)
        if resp.status_code == 200:
            print("✅ LINE 通知を送信しました。")
            return True
        else:
            print(f"❌ LINE Notify エラー: {resp.status_code} {resp.text}")
            return False
    except requests.RequestException as e:
        print(f"❌ LINE 通知送信失敗: {e}")
        return False


def build_summary_message(df, report: str) -> str:
    """
    Gold 分析結果を LINE 通知用の短いメッセージに整形する。

    Parameters
    ----------
    df     : pd.DataFrame  テクニカル指標付き価格データ
    report : str           Claude AI 分析レポート（長文）

    Returns
    -------
    str  LINE Notify 用メッセージ（最大 1000 文字）
    """
    import pandas as pd

    latest = df.iloc[-1]
    prev   = df.iloc[-2]

    price_change     = latest["Close"] - prev["Close"]
    price_change_pct = (price_change / prev["Close"]) * 100

    # RSI ラベル
    rsi = latest["RSI_14"]
    rsi_label = "買われ過ぎ⚠️" if rsi > 70 else "売られ過ぎ⚠️" if rsi < 30 else "中立"

    # MACD 判定
    macd_diff = latest["MACD"] - latest["MACD_Signal"]
    macd_label = "上昇圧力↑" if macd_diff > 0 else "下落圧力↓"

    # EMA トレンド
    ema200_ok = pd.notna(latest["EMA_200"])
    if ema200_ok:
        trend = "強気↑" if latest["EMA_50"] > latest["EMA_200"] else "弱気↓"
    else:
        trend = "判定中"

    # AI レポートの先頭 300 文字を抜粋
    report_excerpt = report.strip()[:300] + ("..." if len(report) > 300 else "")

    msg = (
        f"\n🥇 Gold AI 分析レポート\n"
        f"{datetime.now().strftime('%Y/%m/%d %H:%M')}\n"
        f"━━━━━━━━━━━━━━\n"
        f"💰 現在値  : ${latest['Close']:,.2f}\n"
        f"📊 前日比  : {price_change:+.2f} ({price_change_pct:+.2f}%)\n"
        f"━━━━━━━━━━━━━━\n"
        f"📈 RSI(14) : {rsi:.1f} [{rsi_label}]\n"
        f"📉 MACD    : {macd_diff:+.4f} [{macd_label}]\n"
        f"🔀 トレンド : {trend}\n"
        f"━━━━━━━━━━━━━━\n"
        f"🤖 AI分析抜粋:\n{report_excerpt}\n"
    )
    return msg


# ─── テスト送信（直接実行時） ─────────────────────────
if __name__ == "__main__":
    import sys, io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

    print("LINE Notify テスト送信を開始します...")
    test_msg = (
        f"\n🥇 Gold AI Analyzer テスト通知\n"
        f"{datetime.now().strftime('%Y/%m/%d %H:%M')}\n"
        "この通知が届いていれば LINE 連携は成功です！✅"
    )
    result = send_line_notify(test_msg)
    if result:
        print("テスト通知を送信しました。LINEを確認してください。")
    else:
        print("送信に失敗しました。LINE_TOKEN を確認してください。")
