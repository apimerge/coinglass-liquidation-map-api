from __future__ import annotations

import argparse
from getpass import getpass
import json
import os
import sys
from pathlib import Path

from apify_client import ApifyClient


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = PROJECT_ROOT / ".env"
OUTPUT_FILE = PROJECT_ROOT / "result.json"
ACTOR_ID = "api_merge/coinglass-liquidation-map"
SUPPORTED_MODES = {"search_symbols", "liquidation_map"}
SUPPORTED_RANGES = {"1d", "7d", "30d", "90d", "180d", "365d"}


def load_env_file(path: Path) -> None:
    if not path.exists():
        return

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()

        if (value.startswith('"') and value.endswith('"')) or (
            value.startswith("'") and value.endswith("'")
        ):
            value = value[1:-1]

        os.environ.setdefault(key, value)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run the CoinGlass Liquidation Map Apify Actor and print the dataset result.",
    )
    parser.add_argument(
        "--mode",
        default=os.getenv("MODE", "liquidation_map"),
        choices=sorted(SUPPORTED_MODES),
    )
    parser.add_argument("--keyword", default=os.getenv("KEYWORD", "btc"))
    parser.add_argument("--symbol", default=os.getenv("SYMBOL", "Binance_BTCUSDT"))
    parser.add_argument(
        "--range",
        default=os.getenv("RANGE", "1d"),
        choices=sorted(SUPPORTED_RANGES),
    )
    return parser.parse_args()


def get_apify_token() -> str:
    token = os.getenv("APIFY_TOKEN", "").strip()
    if token and not token.startswith("apify_api_your_"):
        return token

    try:
        return getpass("Apify API token: ").strip()
    except (EOFError, KeyboardInterrupt):
        return ""


def build_run_input(args: argparse.Namespace) -> dict[str, object]:
    if args.mode == "search_symbols":
        return {
            "mode": "search_symbols",
            "keyword": args.keyword.strip(),
        }

    symbol = args.symbol.strip()
    if not symbol:
        raise ValueError("symbol is required for liquidation_map mode.")

    return {
        "mode": "liquidation_map",
        "symbol": symbol,
        "range": args.range,
    }


def get_run_value(run: object, api_key: str, attr_name: str | None = None) -> object:
    if isinstance(run, dict):
        return run.get(api_key) or (run.get(attr_name) if attr_name else None)

    if attr_name and hasattr(run, attr_name):
        return getattr(run, attr_name)

    if hasattr(run, api_key):
        return getattr(run, api_key)

    if hasattr(run, "model_dump"):
        data = run.model_dump(by_alias=True)
        return data.get(api_key) or (data.get(attr_name) if attr_name else None)

    return None


def main() -> int:
    load_env_file(ENV_FILE)
    args = parse_args()

    token = get_apify_token()
    if not token:
        print(
            "Missing Apify token. Paste it at the prompt or set APIFY_TOKEN in .env.",
            file=sys.stderr,
        )
        return 1

    try:
        run_input = build_run_input(args)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    print(f"Running {ACTOR_ID} with input:")
    print(json.dumps(run_input, indent=2))

    client = ApifyClient(token)
    run = client.actor(ACTOR_ID).call(run_input=run_input)

    status = get_run_value(run, "status")
    if status and status != "SUCCEEDED":
        print(f"Actor finished with status: {status}", file=sys.stderr)
        return 1

    dataset_id = get_run_value(run, "defaultDatasetId", "default_dataset_id")
    if not dataset_id:
        print("Actor run did not return a default dataset id.", file=sys.stderr)
        return 1

    items = list(client.dataset(str(dataset_id)).iterate_items())
    if not items:
        print("Actor finished, but the default dataset is empty.", file=sys.stderr)
        return 1

    result = items[0] if len(items) == 1 else items
    OUTPUT_FILE.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"\nSaved result to {OUTPUT_FILE.name}")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

