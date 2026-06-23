from __future__ import annotations

from contextlib import asynccontextmanager
import os
from pathlib import Path
from typing import Any, Literal

from apify_client import ApifyClient
from fastapi import Depends, FastAPI, Header, HTTPException, Query, status
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = PROJECT_ROOT / ".env"
ACTOR_ID = "api_merge/coinglass-liquidation-map"

Mode = Literal["search_symbols", "liquidation_map"]
LiquidationRange = Literal["1d", "7d", "30d", "90d", "180d", "365d"]


class SymbolSearchRequest(BaseModel):
    keyword: str = Field(default="", examples=["btc"])


class LiquidationMapRequest(BaseModel):
    symbol: str = Field(default="Binance_BTCUSDT", min_length=1, examples=["Binance_BTCUSDT"])
    range: LiquidationRange = Field(default="1d", examples=["1d"])


class ActorRunRequest(BaseModel):
    mode: Mode = Field(default="liquidation_map")
    keyword: str = Field(default="")
    symbol: str = Field(default="Binance_BTCUSDT")
    range: LiquidationRange = Field(default="1d")


@asynccontextmanager
async def lifespan(_: FastAPI):
    load_env_file(ENV_FILE)
    yield


app = FastAPI(
    title="CoinGlass Liquidation Map API",
    description="A tiny REST API wrapper around the Apify CoinGlass Liquidation Map Actor.",
    version="1.0.0",
    lifespan=lifespan,
)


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


def is_real_token(token: str | None) -> bool:
    return bool(token and token.strip() and not token.strip().startswith("apify_api_your_"))


def get_bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None

    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer":
        return None

    return token.strip()


def get_apify_token(authorization: str | None = Header(default=None)) -> str:
    env_token = os.getenv("APIFY_TOKEN", "").strip()
    if is_real_token(env_token):
        return env_token

    header_token = get_bearer_token(authorization)
    if is_real_token(header_token):
        return header_token

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Set APIFY_TOKEN in .env or send Authorization: Bearer <APIFY_TOKEN>.",
    )


def build_liquidation_map_input(request: LiquidationMapRequest) -> dict[str, Any]:
    symbol = request.symbol.strip()
    if not symbol:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="symbol is required for liquidation_map mode.",
        )

    return {
        "mode": "liquidation_map",
        "symbol": symbol,
        "range": request.range,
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


def get_run_error_detail(
    client: ApifyClient,
    run: object,
    run_input: dict[str, Any],
) -> dict[str, Any]:
    dataset_id = get_run_value(run, "defaultDatasetId", "default_dataset_id")
    dataset_items: list[dict[str, Any]] = []

    if dataset_id:
        try:
            dataset_items = list(client.dataset(str(dataset_id)).iterate_items())
        except Exception:
            dataset_items = []

    detail: dict[str, Any] = {
        "message": "Actor run did not succeed.",
        "actor": ACTOR_ID,
        "runId": get_run_value(run, "id"),
        "status": get_run_value(run, "status"),
        "statusMessage": get_run_value(run, "statusMessage", "status_message"),
        "exitCode": get_run_value(run, "exitCode", "exit_code"),
        "datasetId": dataset_id,
        "input": run_input,
    }

    if dataset_items:
        detail["datasetItems"] = dataset_items

    return detail


def fetch_actor_result(token: str, run_input: dict[str, Any]) -> dict[str, Any]:
    client = ApifyClient(token)
    try:
        run = client.actor(ACTOR_ID).call(run_input=run_input)

        run_status = get_run_value(run, "status")
        if run_status and run_status != "SUCCEEDED":
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=get_run_error_detail(client, run, run_input),
            )

        dataset_id = get_run_value(run, "defaultDatasetId", "default_dataset_id")
        if not dataset_id:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Actor run did not return a default dataset id.",
            )

        items = list(client.dataset(str(dataset_id)).iterate_items())
        if not items:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Actor finished, but the default dataset is empty.",
            )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Apify request failed. Check your token, actor access, and input values.",
        ) from exc

    return {
        "success": True,
        "actor": ACTOR_ID,
        "runId": get_run_value(run, "id"),
        "datasetId": dataset_id,
        "input": run_input,
        "data": items[0] if len(items) == 1 else items,
    }


@app.get("/")
def root() -> dict[str, Any]:
    return {
        "name": "CoinGlass Liquidation Map API",
        "endpoints": {
            "health": "/health",
            "symbols": "/symbols?keyword=btc",
            "liquidationMap": "/liquidation-map?symbol=Binance_BTCUSDT&range=1d",
            "docs": "/docs",
        },
    }


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/symbols")
async def search_symbols(
    keyword: str = Query(default=""),
    token: str = Depends(get_apify_token),
) -> dict[str, Any]:
    run_input = {
        "mode": "search_symbols",
        "keyword": keyword.strip(),
    }
    return await run_in_threadpool(fetch_actor_result, token, run_input)


@app.get("/liquidation-map")
async def get_liquidation_map(
    symbol: str = Query(default="Binance_BTCUSDT", min_length=1),
    range: LiquidationRange = Query(default="1d"),
    token: str = Depends(get_apify_token),
) -> dict[str, Any]:
    request = LiquidationMapRequest(symbol=symbol, range=range)
    run_input = build_liquidation_map_input(request)
    return await run_in_threadpool(fetch_actor_result, token, run_input)


@app.post("/symbols")
async def post_symbols(
    request: SymbolSearchRequest,
    token: str = Depends(get_apify_token),
) -> dict[str, Any]:
    run_input = {
        "mode": "search_symbols",
        "keyword": request.keyword.strip(),
    }
    return await run_in_threadpool(fetch_actor_result, token, run_input)


@app.post("/liquidation-map")
async def post_liquidation_map(
    request: LiquidationMapRequest,
    token: str = Depends(get_apify_token),
) -> dict[str, Any]:
    run_input = build_liquidation_map_input(request)
    return await run_in_threadpool(fetch_actor_result, token, run_input)


@app.post("/run")
async def run_actor(
    request: ActorRunRequest,
    token: str = Depends(get_apify_token),
) -> dict[str, Any]:
    if request.mode == "search_symbols":
        run_input = {
            "mode": "search_symbols",
            "keyword": request.keyword.strip(),
        }
    else:
        run_input = build_liquidation_map_input(
            LiquidationMapRequest(symbol=request.symbol, range=request.range)
        )

    return await run_in_threadpool(fetch_actor_result, token, run_input)
