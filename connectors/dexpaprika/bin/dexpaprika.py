#!/usr/bin/env python3
"""Read-only DexPaprika CLI for the muse-connectors dexpaprika skill.

Onchain DEX data from CoinPaprika: tokens by contract address, liquidity
pools, OHLCV candles and technical indicators across 35 blockchains.

Every command is one tool call to the DexPaprika hosted MCP server over its
JSON-RPC endpoint. No credential is needed and none is sent. Nothing here
writes, trades or signs: market data only.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request

ENDPOINT = "https://mcp.dexpaprika.com/json-rpc"
USER_AGENT = "muse-connectors-dexpaprika/1.0"
TIME_FLAGS = ("--start", "--end", "--created-after")


def call(tool: str, arguments: dict):
    args = {k: v for k, v in arguments.items() if v is not None}
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                       "params": {"name": tool, "arguments": args}}).encode()
    req = urllib.request.Request(ENDPOINT, data=body, method="POST", headers={
        "Content-Type": "application/json", "Accept": "application/json",
        "User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            reply = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        try:
            msg = exc.read().decode("utf-8", errors="replace")[:500]
        except Exception:
            msg = str(exc)
        sys.exit(f"error: dexpaprika returned HTTP {exc.code}: {msg}")
    except Exception as exc:  # network-level failure
        sys.exit(f"error: request failed: {exc}")

    if "error" in reply:
        detail = (reply["error"].get("data") or {}).get("error")
        print(json.dumps(detail or reply["error"], indent=2))
        sys.exit(1)
    result = reply.get("result") or {}
    if "structuredContent" in result:
        out = result["structuredContent"]
    else:
        text = "".join(c.get("text", "") for c in result.get("content", [])
                       if c.get("type") == "text")
        try:
            out = json.loads(text)
        except ValueError:
            out = text
    print(json.dumps(out, indent=2) if not isinstance(out, str) else out)
    if result.get("isError"):
        sys.exit(1)


def add_page(p, default_limit):
    p.add_argument("--limit", type=int, default=default_limit,
                   help=f"rows per page (default {default_limit}, max 100)")
    p.add_argument("--cursor", default=None,
                   help="next_cursor from the previous page")


def main():
    parser = argparse.ArgumentParser(
        description="DexPaprika onchain DEX data, read-only (muse-connectors)")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("networks", help="supported blockchains and their ids")
    sub.add_parser("stats", help="totals of networks, DEXes, pools, tokens")
    sub.add_parser("capabilities",
                   help="usage guide: network synonyms, call order, pitfalls")

    p = sub.add_parser("dexes", help="DEXes on one network")
    p.add_argument("--network", required=True)
    p.add_argument("--limit", type=int, default=10)

    p = sub.add_parser("search", help="tokens, pools and DEXes on all chains")
    p.add_argument("--query", required=True)
    p.add_argument("--limit", type=int, default=10,
                   help="max items per category (default 10)")

    p = sub.add_parser("token", help="one token by contract address")
    p.add_argument("--network", required=True)
    p.add_argument("--address", required=True)

    p = sub.add_parser("token-pools", help="pools that contain a token")
    p.add_argument("--network", required=True)
    p.add_argument("--address", required=True)
    p.add_argument("--sort-by", default="volume_usd_24h")
    add_page(p, 10)

    p = sub.add_parser("top-tokens", help="top tokens on a network")
    p.add_argument("--network", required=True)
    p.add_argument("--sort-by", default="volume_usd_24h")
    add_page(p, 20)

    p = sub.add_parser("filter-tokens", help="tokens matching thresholds")
    p.add_argument("--network", required=True)
    p.add_argument("--liquidity-min", type=float)
    p.add_argument("--volume-24h-min", type=float)
    p.add_argument("--fdv-min", type=float)
    p.add_argument("--fdv-max", type=float)
    p.add_argument("--txns-24h-min", type=int)
    p.add_argument("--created-after",
                   help="'-24h', '-7d', Unix seconds, RFC3339 or YYYY-MM-DD")
    p.add_argument("--sort-by", default="volume_usd_24h")
    add_page(p, 20)

    p = sub.add_parser("prices", help="USD prices for up to 10 tokens")
    p.add_argument("--network", required=True)
    p.add_argument("--tokens", required=True,
                   help="comma-separated contract addresses, same network")

    p = sub.add_parser("pools", help="top pools on a network")
    p.add_argument("--network", required=True)
    p.add_argument("--sort-by", default="volume_usd_24h")
    add_page(p, 10)

    p = sub.add_parser("filter-pools", help="pools matching thresholds")
    p.add_argument("--network", required=True)
    p.add_argument("--liquidity-min", type=float)
    p.add_argument("--volume-24h-min", type=float)
    p.add_argument("--txns-24h-min", type=int)
    p.add_argument("--created-after",
                   help="'-24h', '-7d', Unix seconds, RFC3339 or YYYY-MM-DD")
    p.add_argument("--sort-by", default="volume_usd_24h")
    add_page(p, 20)

    p = sub.add_parser("pool", help="one pool by address")
    p.add_argument("--network", required=True)
    p.add_argument("--address", required=True)

    p = sub.add_parser("ohlcv", help="candles for one pool")
    p.add_argument("--network", required=True)
    p.add_argument("--pool", required=True)
    p.add_argument("--start", required=True,
                   help="'-24h', '-7d', RFC3339, YYYY-MM-DD or Unix seconds")
    p.add_argument("--end")
    p.add_argument("--interval", default="1h",
                   choices=["1m", "5m", "10m", "15m", "30m", "1h", "6h",
                            "12h", "24h"])
    p.add_argument("--limit", type=int, default=24, help="max 1000")

    p = sub.add_parser("indicator", help="RSI, EMA, MACD, BBands or VWAP")
    p.add_argument("--network", required=True)
    p.add_argument("--pool", required=True)
    p.add_argument("--indicator", required=True,
                   choices=["rsi", "ema", "macd", "bbands", "vwap"])
    p.add_argument("--interval", required=True,
                   choices=["1m", "5m", "10m", "15m", "30m", "1h", "6h",
                            "12h", "24h", "1d"])
    p.add_argument("--period", type=int, help="rsi, ema, bbands")
    p.add_argument("--fast-period", type=int, help="macd")
    p.add_argument("--slow-period", type=int, help="macd")
    p.add_argument("--signal-period", type=int, help="macd")
    p.add_argument("--std-dev", type=float, help="bbands")
    p.add_argument("--start")
    p.add_argument("--limit", type=int, default=24, help="max 1000")

    # Relative times such as -7d look like flags to argparse; glue them to
    # their option so "--start -7d" works as written.
    out = []
    for tok in sys.argv[1:]:
        if out and out[-1] in TIME_FLAGS and tok[:2].lstrip("-")[:1].isdigit():
            out[-1] = f"{out[-1]}={tok}"
        else:
            out.append(tok)
    a = parser.parse_args(out)
    c = a.command
    if c == "networks":
        call("getNetworks", {})
    elif c == "stats":
        call("getStats", {})
    elif c == "capabilities":
        call("getCapabilities", {})
    elif c == "dexes":
        call("getNetworkDexes", {"network": a.network, "limit": a.limit})
    elif c == "search":
        call("search", {"query": a.query, "limit": a.limit})
    elif c == "token":
        call("getTokenDetails", {"network": a.network,
                                 "token_address": a.address})
    elif c == "token-pools":
        call("getTokenPools", {"network": a.network,
                               "token_address": a.address,
                               "sort_by": a.sort_by, "limit": a.limit,
                               "cursor": a.cursor})
    elif c == "top-tokens":
        call("getTopTokens", {"network": a.network, "sort_by": a.sort_by,
                              "limit": a.limit, "cursor": a.cursor})
    elif c == "filter-tokens":
        call("filterNetworkTokens", {
            "network": a.network, "liquidity_usd_min": a.liquidity_min,
            "volume_24h_min": a.volume_24h_min, "fdv_min": a.fdv_min,
            "fdv_max": a.fdv_max, "txns_24h_min": a.txns_24h_min,
            "created_after": a.created_after, "sort_by": a.sort_by,
            "limit": a.limit, "cursor": a.cursor})
    elif c == "prices":
        tokens = [t.strip() for t in a.tokens.split(",") if t.strip()]
        if not 1 <= len(tokens) <= 10:
            sys.exit("error: pass between 1 and 10 token addresses")
        call("getTokenMultiPrices", {"network": a.network, "tokens": tokens})
    elif c == "pools":
        call("getNetworkPools", {"network": a.network, "sort_by": a.sort_by,
                                 "limit": a.limit, "cursor": a.cursor})
    elif c == "filter-pools":
        call("getNetworkPoolsFilter", {
            "network": a.network, "liquidity_usd_min": a.liquidity_min,
            "volume_24h_min": a.volume_24h_min,
            "txns_24h_min": a.txns_24h_min,
            "created_after": a.created_after, "sort_by": a.sort_by,
            "limit": a.limit, "cursor": a.cursor})
    elif c == "pool":
        call("getPoolDetails", {"network": a.network,
                                "pool_address": a.address})
    elif c == "ohlcv":
        call("getPoolOHLCV", {"network": a.network, "pool_address": a.pool,
                              "start": a.start, "end": a.end,
                              "interval": a.interval, "limit": a.limit})
    elif c == "indicator":
        call("getPoolIndicator", {
            "network": a.network, "pool_address": a.pool,
            "indicator": a.indicator, "interval": a.interval,
            "period": a.period, "fast_period": a.fast_period,
            "slow_period": a.slow_period, "signal_period": a.signal_period,
            "std_dev": a.std_dev, "start": a.start, "limit": a.limit})


if __name__ == "__main__":
    main()
