# Shiplog

eBay輸出者「やま」の note・X・LinkedIn 発信を収集し、Supabase に蓄積し、MCP と Streamlit から活用するためのツールです。

## 構成

- `scraper.py`: note / X / LinkedIn から指標を取得するスクレイピングモジュール
- `db.py`: Supabase テーブルへの読み書き
- `mcp_server.py`: `stdio` トランスポートで動作する MCP サーバー
- `dashboard.py`: Streamlit ダッシュボード
- `config.py`: `.env` ベースの設定読込

## セットアップ

1. Python 3.11 以上を用意します。
2. 依存関係をインストールします。

```bash
pip install -r requirements.txt
```

3. `.env` を作成し、必要な環境変数を設定します。

```env
SUPABASE_URL=
SUPABASE_KEY=
X_USERNAME=
X_PASSWORD=
LINKEDIN_USERNAME=
LINKEDIN_PASSWORD=
NOTE_USERNAME=
NOTE_BASE_URL=
X_ANALYTICS_URL=https://analytics.twitter.com/
LINKEDIN_ANALYTICS_URL=https://www.linkedin.com/analytics/
HEADLESS_BROWSER=true
```

## Supabase 追加設定

`performance` の upsert を成立させるため、以下のユニーク制約を追加してください。

```sql
create unique index if not exists performance_content_id_measured_date_idx
  on performance (content_id, measured_date);
```

## 使い方

### note の取得と保存

```python
from scraper import ShiplogScraper

scraper = ShiplogScraper()
rows = scraper.sync_note_performance("https://note.com/example")
print(rows)
```

### MCP サーバー起動

```bash
python mcp_server.py
```

### Streamlit ダッシュボード起動

```bash
streamlit run dashboard.py
```

## 実装メモ

- note 側の公開 HTML はアカウントごとに DOM 差分があるため、セレクタは調整前提です。
- X / LinkedIn の解析画面は頻繁に UI 変更が入るため、Selenium セレクタの保守が必要です。
- 各プラットフォームの利用規約と robots 方針を確認したうえで運用してください。
