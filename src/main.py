"""DeFi Stablecoin & Solana Yields Monitor Apify Actor."""

from __future__ import annotations

import logging
import sys
from datetime import datetime, timezone
from typing import Any

import httpx

try:
    from apify import Actor
except ImportError:  # pragma: no cover
    Actor = None

DEFILLAMA_POOLS_URL = "https://yields.llama.fi/pools"
DEFAULT_CHAINS = ["Solana", "Base", "Arbitrum"]


def filter_and_normalize_pools(
    raw_pools: list[dict[str, Any]],
    *,
    chains: list[str] | None = None,
    stablecoin_only: bool = True,
    min_tvl_usd: float = 1_000_000.0,
    min_apy: float = 2.0,
    max_items: int = 50,
) -> list[dict[str, Any]]:
    """Filter raw DeFiLlama pool records and sort by APY descending."""
    chain_set = {str(c).strip().lower() for c in chains if str(c).strip()} if chains else set()
    fetched_at = datetime.now(timezone.utc).isoformat()
    matched: list[dict[str, Any]] = []

    for pool in raw_pools:
        if not isinstance(pool, dict):
            continue
        chain = str(pool.get("chain") or "")
        if chain_set and chain.lower() not in chain_set:
            continue
        is_stable = bool(pool.get("stablecoin"))
        if stablecoin_only and not is_stable:
            continue

        tvl = float(pool.get("tvlUsd") or 0.0)
        apy = float(pool.get("apy") or 0.0)
        if tvl < min_tvl_usd or apy < min_apy:
            continue

        pred = pool.get("predictions") or {}
        matched.append(
            {
                "pool_id": str(pool.get("pool") or ""),
                "chain": chain,
                "project": str(pool.get("project") or ""),
                "symbol": str(pool.get("symbol") or ""),
                "tvl_usd": round(tvl, 2),
                "apy": round(apy, 4),
                "apy_base": round(float(pool.get("apyBase") or 0.0), 4),
                "apy_reward": round(float(pool.get("apyReward") or 0.0), 4),
                "stablecoin": is_stable,
                "il_risk": str(pool.get("ilRisk") or "unknown"),
                "exposure": str(pool.get("exposure") or "unknown"),
                "predictions_class": str(pred.get("predictedClass") or "") if isinstance(pred, dict) else "",
                "fetched_at_utc": fetched_at,
            }
        )

    matched.sort(key=lambda item: (item["apy"], item["tvl_usd"]), reverse=True)
    return matched[: max(1, int(max_items))]


async def fetch_defi_yields(
    chains: list[str] | None = None,
    stablecoin_only: bool = True,
    min_tvl_usd: float = 1_000_000.0,
    min_apy: float = 2.0,
    max_items: int = 50,
    logger: logging.Logger | None = None,
    client: httpx.AsyncClient | None = None,
) -> list[dict[str, Any]]:
    """Fetch live yield pools from DeFiLlama and return filtered sorted records."""
    log = logger or logging.getLogger("DefiYieldsActor")
    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; DefiYieldsActor/1.0)",
        "Accept": "application/json",
    }
    owns_client = client is None
    http = client or httpx.AsyncClient(headers=headers, timeout=20.0)

    try:
        resp = await http.get(DEFILLAMA_POOLS_URL)
        if resp.status_code != 200:
            log.warning("DeFiLlama HTTP %s", resp.status_code)
            return []
        payload = resp.json()
        raw_pools = payload.get("data", []) if isinstance(payload, dict) else []
        if not isinstance(raw_pools, list):
            return []
        return filter_and_normalize_pools(
            raw_pools,
            chains=chains if chains is not None else DEFAULT_CHAINS,
            stablecoin_only=stablecoin_only,
            min_tvl_usd=min_tvl_usd,
            min_apy=min_apy,
            max_items=max_items,
        )
    except Exception as exc:
        log.warning("DeFiLlama fetch error: %s", exc)
        return []
    finally:
        if owns_client:
            await http.aclose()


async def main() -> None:
    """Actor entrypoint supporting Apify runtime and --dry-run local verification."""
    if Actor is None or "--dry-run" in sys.argv:
        logging.basicConfig(level=logging.INFO)
        pools = await fetch_defi_yields(
            chains=DEFAULT_CHAINS,
            stablecoin_only=True,
            min_tvl_usd=1_000_000,
            min_apy=2.0,
            max_items=10,
        )
        print(f"Dry-run fetched {len(pools)} filtered DeFi yield pools.")
        for p in pools[:5]:
            print(f"  - [{p['chain']}] {p['project']} {p['symbol']}: {p['apy']}% APY (TVL ${p['tvl_usd']:,.0f})")
        return

    async with Actor:
        inp = await Actor.get_input() or {}
        Actor.log.info("Starting DeFi Yields Monitor with input: %s", inp)
        raw_chains = inp.get("chains")
        chains = list(raw_chains) if isinstance(raw_chains, list) else DEFAULT_CHAINS
        pools = await fetch_defi_yields(
            chains=chains,
            stablecoin_only=bool(inp.get("stablecoinOnly", True)),
            min_tvl_usd=float(inp.get("minTvlUsd", 1_000_000)),
            min_apy=float(inp.get("minApy", 2.0)),
            max_items=int(inp.get("maxItems", 50)),
            logger=Actor.log,
        )
        if pools:
            await Actor.push_data(pools)
        Actor.log.info("Done! Pushed %d DeFi yield pools.", len(pools))
