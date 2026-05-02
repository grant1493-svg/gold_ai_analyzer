# 🥇 Gold AI Analyzer

Yahoo Finance から Gold (XAU/USD) データを取得し、テクニカル指標を計算した上で Claude AI が相場分析レポートを生成するツールです。Streamlit ダッシュボードで可視化し、LINE Notify でスマホに通知することができます。

---

## システムアーキテクチャ

```
┌─────────────────────────────────────────────────────────────┐
│                       外部データソース                        │
│   Yahoo Finance (yfinance)       LINE Notify API            │
│        GC=F / GLD                  notify-api.line.me        │
└────────────┬────────────────────────────┬────────────────────┘
             │ 価格データ (OHLCV)          │ 通知送信
             ▼                            │
┌────────────────────────┐    ┌───────────┴──────────────────┐
│    gold_analyzer.py    │    │        notifier.py            │
│  ─────────────────     │    │  ──────────────────────────   │
│  get_gold_data()       │    │  send_line_notify()           │
│  calc_indicators()     │    │  build_summary_message()      │
│  analyze_with_claude() │    └──────────────────────────────┘
│  print_summary()       │               ▲
└──────┬─────────────────┘               │
       │                                 │
       │ テクニカル指標付き DataFrame      │ 通知
       ▼                                 │
┌──────────────────────────────────────┐ │
│           dashboard.py               │ │
│  ──────────────────────────────────  │─┘
│  Streamlit Web UI                    │
│  ├─ サイドバー: API Key / 期間選択    │
│  ├─ KPI カード (価格・RSI・MACD等)    │
│  ├─ Plotly チャート (ローソク足 etc.) │
│  ├─ テクニカル指標テーブル            │
│  └─ AI 分析レポート表示              │
└──────────────────┬───────────────────┘
                   │
                   ▼
         ┌─────────────────┐
         │  Anthropic API  │
         │  claude-opus-4-6│
         │  adaptive think │
         │  + streaming    │
         └─────────────────┘
```

---

## ファイル構成

```
gold_ai_analyzer/
├── .env               # 環境変数（gitignore 対象）
├── .env.example       # 環境変数テンプレート
├── gold_analyzer.py   # Step A: コアロジック
├── dashboard.py       # Step B: Streamlit ダッシュボード
├── notifier.py        # Step C: LINE Notify 通知モジュール
└── README.md          # Step D: このファイル
```

---

## セットアップ

### 1. 必要パッケージのインストール

```bash
pip install yfinance pandas ta anthropic streamlit plotly python-dotenv requests
```

### 2. 環境変数の設定

`.env.example` を `.env` にコピーして編集：

```bash
cp .env.example .env
```

```ini
# .env
ANTHROPIC_API_KEY=sk-ant-xxxxxxxx   # Anthropic コンソールで取得
LINE_TOKEN=xxxxxxxxxxxxxxxxxxxxxxxx  # LINE Notify で取得（任意）
```

**Anthropic API Key の取得:**
→ https://console.anthropic.com/

**LINE Notify Token の取得:**
1. https://notify-bot.line.me/ja/ にアクセス
2. 「マイページ」→「トークンを発行する」
3. 通知を送りたいトークルームを選択してトークン取得

---

## 使い方

### ターミナルで実行（CUI モード）

```bash
# テクニカルサマリー + AI分析レポートを表示
python -X utf8 gold_analyzer.py

# AI分析 + LINE 通知も送る
python -X utf8 gold_analyzer.py --line

# AI分析をスキップして LINE 通知のみ（高速）
python -X utf8 gold_analyzer.py --no-ai --line
```

### Streamlit ダッシュボード（GUI モード）

```bash
streamlit run dashboard.py
```

ブラウザで `http://localhost:8501` が自動で開きます。

### LINE 通知テスト単体

```bash
python -X utf8 notifier.py
```

---

## 主要コンポーネント詳細

### `gold_analyzer.py`

| 関数 | 役割 |
|------|------|
| `get_gold_data(period, interval)` | Yahoo Finance から Gold 先物 (GC=F) を取得。失敗時は GLD にフォールバック |
| `calc_indicators(df)` | RSI(14)・MACD・BB(20)・EMA50/200 を計算して DataFrame に追加 |
| `analyze_with_claude(df)` | 最新指標を Prompt に組み込み Claude Opus 4.6 で分析レポートを生成 |
| `print_summary(df)` | ターミナル用テキストサマリー表示 |

### `notifier.py`

| 関数 | 役割 |
|------|------|
| `send_line_notify(message, token)` | LINE Notify API に POST してメッセージを送信 |
| `build_summary_message(df, report)` | Gold データと AI レポートを 1000 文字以内の LINE 通知用テキストに整形 |

### `dashboard.py`

Streamlit アプリ。ページレイアウトは以下：

```
┌─────────────┬──────────────────────────────────────────┐
│  サイドバー  │  メインエリア                             │
│             │  タイトル・最終更新時刻                    │
│ API Key     │  ┌──────┬──────┬──────┬──────┬──────┐   │
│ LINE Token  │  │ 現在値│ RSI │MACD差│ BB位置│EMAトレ│   │
│ 期間選択    │  └──────┴──────┴──────┴──────┴──────┘   │
│ 足種選択    │                                           │
│ 表示トグル  │  ┌──────────────────────────────────┐    │
│             │  │ Plotly チャート                   │    │
│ AI分析ボタン│  │ ① ローソク足 + BB + EMA          │    │
│ LINE送信    │  │ ② RSI + MACD                    │    │
│             │  │ ③ 出来高                         │    │
│             │  └──────────────────────────────────┘   │
│             │  テクニカル指標テーブル                   │
│             │  AI 分析レポート                          │
└─────────────┴──────────────────────────────────────────┘
```

---

## テクニカル指標の見方

| 指標 | 説明 | シグナル |
|------|------|----------|
| **RSI(14)** | 相対力指数 (0〜100) | >70: 買われ過ぎ / <30: 売られ過ぎ |
| **MACD** | 移動平均収束拡散 (12/26/9) | ヒストグラム > 0: 上昇圧力 |
| **Bollinger Bands** | 20日移動平均 ± 2σ | 上端付近: 過熱感 / 下端付近: 売られ過ぎ |
| **EMA 50/200** | 指数移動平均 | 50 > 200: ゴールデンクロス (強気) |

---

## Claude AI 分析の仕組み

```python
# claude-opus-4-6 + adaptive thinking + streaming
with client.messages.stream(
    model="claude-opus-4-6",
    max_tokens=1500,
    thinking={"type": "adaptive"},   # 自動で思考深度を調整
    messages=[{"role": "user", "content": prompt}],
) as stream:
    report = stream.get_final_message()
```

- **Adaptive Thinking**: Claude が自動で思考深度を決定（コスト最適化）
- **Streaming**: タイムアウト防止・レスポンス即時表示
- **プロンプト**: トレンド・サポレジ・売買シグナル・リスク・1週間見通しの5項目を依頼

---

## よくあるエラーと対処

| エラー | 原因 | 対処 |
|--------|------|------|
| `UnicodeEncodeError: cp932` | Windows のターミナルが絵文字非対応 | `python -X utf8` で実行 |
| `IndexError: single positional indexer is out-of-bounds` | データ期間が短く EMA200 が全て NaN | `period="2y"` を使用（デフォルト） |
| `⚠️ GC=F 取得失敗` | Yahoo Finance の一時的な制限 | GLD にフォールバックするので通常は問題なし |
| `❌ LINE Notify エラー: 401` | LINE Token が無効 | https://notify-bot.line.me/ でトークン再発行 |

---

## 免責事項

> ⚠️ 本ツールは情報提供のみを目的としており、投資助言ではありません。すべての投資判断はご自身の責任のもとで行ってください。過去のテクニカル指標は将来の価格を保証するものではありません。
