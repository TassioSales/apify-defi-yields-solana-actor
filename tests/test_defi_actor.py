"""Unit and schema tests for DeFi Stablecoin & Solana Yields Monitor Actor."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from src.main import fetch_defi_yields, filter_and_normalize_pools

ROOT = Path(__file__).resolve().parents[1]


def test_actor_schemas_are_valid_json() -> None:
    actor_cfg = json.loads((ROOT / ".actor" / "actor.json").read_text(encoding="utf-8"))
    out_cfg = json.loads((ROOT / ".actor" / "output_schema.json").read_text(encoding="utf-8"))
    inp_cfg = json.loads((ROOT / ".actor" / "input_schema.json").read_text(encoding="utf-8"))
    ds_cfg = json.loads((ROOT / ".actor" / "dataset_schema.json").read_text(encoding="utf-8"))

    assert actor_cfg["actorSpecification"] == 1
    assert out_cfg["actorOutputSchemaVersion"] == 1
    assert inp_cfg["schemaVersion"] == 1
    assert "overview" in ds_cfg["views"]


def test_filter_and_normalize_pools_filters_and_sorts() -> None:
    sample = [
        {"pool": "p1", "chain": "Solana", "project": "kamino", "symbol": "USDC", "tvlUsd": 5_000_000, "apy": 6.5, "apyBase": 4.0, "apyReward": 2.5, "stablecoin": True, "ilRisk": "no"},
        {"pool": "p2", "chain": "Solana", "project": "jupiter", "symbol": "SOL", "tvlUsd": 9_000_000, "apy": 12.0, "stablecoin": False},
        {"pool": "p3", "chain": "Base", "project": "aave-v3", "symbol": "USDC", "tvlUsd": 10_000_000, "apy": 8.2, "stablecoin": True},
        {"pool": "p4", "chain": "Ethereum", "project": "lido", "symbol": "USDC", "tvlUsd": 50_000_000, "apy": 9.0, "stablecoin": True},
        {"pool": "p5", "chain": "Arbitrum", "project": "radiant", "symbol": "USDT", "tvlUsd": 200_000, "apy": 15.0, "stablecoin": True},
    ]
    out = filter_and_normalize_pools(
        sample, chains=["Solana", "Base", "Arbitrum"], stablecoin_only=True, min_tvl_usd=1_000_000, min_apy=2.0, max_items=10
    )
    assert [p["pool_id"] for p in out] == ["p3", "p1"]
    assert out[0]["apy"] == 8.2


@pytest.mark.asyncio
async def test_fetch_defi_yields_handles_http_error() -> None:
    transport = httpx.MockTransport(lambda _req: httpx.Response(500, text="error"))
    async with httpx.AsyncClient(transport=transport) as client:
        rows = await fetch_defi_yields(client=client)
    assert rows == []
