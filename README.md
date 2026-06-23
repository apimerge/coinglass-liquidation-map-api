# CoinGlass Liquidation Map API

Run a tiny REST API for CoinGlass futures liquidation map data, powered by the Apify Actor:

https://apify.com/api_merge/coinglass-liquidation-map

This project is for developers who want simple endpoints like:

```text
GET /symbols?keyword=btc
GET /liquidation-map?symbol=Binance_BTCUSDT&range=1d
```

Use it to search supported futures instruments and fetch liquidation map data as clean JSON.

## Run the API

Install dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Start FastAPI:

```bash
uvicorn app.main:app --reload
```

Open the interactive docs:

```text
http://127.0.0.1:8000/docs
```

## Search symbols

Find the exact CoinGlass futures symbol first:

```bash
curl "http://127.0.0.1:8000/symbols?keyword=btc" \
  -H "Authorization: Bearer apify_api_your_token_here"
```

Response shape:

```json
{
  "success": true,
  "actor": "api_merge/coinglass-liquidation-map",
  "runId": "abc123",
  "datasetId": "def456",
  "input": {
    "mode": "search_symbols",
    "keyword": "btc"
  },
  "data": {
    "success": true,
    "message": "Futures symbols fetched successfully.",
    "mode": "search_symbols",
    "keyword": "btc",
    "data": [
      {
        "base_asset": "BTC",
        "quote_asset": "USDT",
        "exchange": "Binance",
        "symbol": "Binance_BTCUSDT"
      }
    ]
  }
}
```

## Fetch liquidation map

Use a `symbol` returned by `/symbols`:

```bash
curl "http://127.0.0.1:8000/liquidation-map?symbol=Binance_BTCUSDT&range=1d" \
  -H "Authorization: Bearer apify_api_your_token_here"
```

Response shape:

```json
{
  "success": true,
  "actor": "api_merge/coinglass-liquidation-map",
  "runId": "abc123",
  "datasetId": "def456",
  "input": {
    "mode": "liquidation_map",
    "symbol": "Binance_BTCUSDT",
    "range": "1d"
  },
  "data": {
    "success": true,
    "message": "Liquidation map data fetched successfully.",
    "mode": "liquidation_map",
    "symbol": "Binance_BTCUSDT",
    "range": "1d",
    "data": {
      "48935": [
        [
          48935,
          1579370.77,
          25,
          null
        ]
      ]
    }
  }
}
```

## Optional: use .env

If you do not want to send the token in every request:

```bash
cp .env.example .env
```

Edit `.env`:

```env
APIFY_TOKEN=apify_api_your_real_token_here
KEYWORD=btc
SYMBOL=Binance_BTCUSDT
RANGE=1d
```

Then call the API without the `Authorization` header:

```bash
curl "http://127.0.0.1:8000/liquidation-map?symbol=Binance_ETHUSDT&range=7d"
```

Keep `.env` private. It is ignored by Git.

## POST examples

Search symbols:

```bash
curl -X POST "http://127.0.0.1:8000/symbols" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer apify_api_your_token_here" \
  -d '{"keyword":"btc"}'
```

Fetch liquidation map:

```bash
curl -X POST "http://127.0.0.1:8000/liquidation-map" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer apify_api_your_token_here" \
  -d '{"symbol":"Binance_BTCUSDT","range":"1d"}'
```

## Error response

If the Apify Actor finishes with a non-success status, the API returns run details and any dataset error items that were available.

```json
{
  "detail": {
    "message": "Actor run did not succeed.",
    "actor": "api_merge/coinglass-liquidation-map",
    "runId": "abc123",
    "status": "FAILED",
    "statusMessage": "CoinGlass did not return usable data right now.",
    "exitCode": 91,
    "datasetId": "def456",
    "input": {
      "mode": "liquidation_map",
      "symbol": "Binance_BTCUSDT",
      "range": "1d"
    },
    "datasetItems": []
  }
}
```

## Input

| Field | Required | Example | Description |
| --- | --- | --- | --- |
| `keyword` | No | `btc` | Search keyword for `/symbols`. Leave empty to return the default futures symbol list. |
| `symbol` | Yes | `Binance_BTCUSDT` | Symbol value returned by `/symbols`. |
| `range` | Yes | `1d` | Liquidation map range. |

Supported ranges:

```text
1d, 7d, 30d, 90d, 180d, 365d
```

## Python script

You can also run the Actor directly from a Python script.

Search symbols:

```bash
python examples/run_liquidation_map.py --mode search_symbols --keyword btc
```

Fetch liquidation map:

```bash
python examples/run_liquidation_map.py --mode liquidation_map --symbol Binance_BTCUSDT --range 1d
```

The script asks for your Apify token in a hidden prompt, starts the Actor, prints the dataset result, and saves it to `result.json`.

## Get an Apify token

1. Open Apify Console.
2. Go to **API & Integrations**.
3. Copy or create an API token.
4. Use it in the `Authorization` header, paste it into the script prompt, or save it in `.env` as `APIFY_TOKEN`.

## What you can build

- Futures liquidation dashboards
- Liquidation level monitoring tools
- Trading research notebooks
- Symbol discovery workflows
- Scheduled liquidation map snapshots through Apify

## Deployment note

If you deploy this API publicly with your own `APIFY_TOKEN` in `.env`, protect the service with your own auth, rate limits, or billing. Otherwise, public users can consume your Apify account.

## Official Apify Actor

Use the hosted Actor here:

https://apify.com/api_merge/coinglass-liquidation-map

## Files

```text
.
├── .env.example
├── README.md
├── requirements.txt
├── app
│   ├── __init__.py
│   └── main.py
└── examples
    ├── fastapi.md
    ├── python.md
    └── run_liquidation_map.py
```
