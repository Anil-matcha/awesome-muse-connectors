---
name: "dexpaprika"
description: "Read-only onchain DEX data from DexPaprika: token prices by contract address, liquidity pools, OHLCV candles and RSI/EMA/MACD/Bollinger/VWAP across 35 blockchains. No key needed. Trigger phrases: token price, contract address, liquidity pool, DEX, memecoin, new pools, crypto chart, RSI, dexpaprika."
metadata: { "includeInPrompt": true }
tagline: "Onchain DEX data for 35 blockchains: token prices by contract address, pools, OHLCV candles and indicators. Read-only, no API key."
catalog_auth: "none, public API"
catalog_hosts: ["mcp.dexpaprika.com"]
---

# DexPaprika

## Purpose
Read live onchain market data from DexPaprika, CoinPaprika's DEX data API, with no key and no account. Look up any token by contract address, find the pools it trades in, rank or filter tokens and pools on a chain, pull candles for a pool, and get technical indicators computed server side. Reach for this when the user asks about a token's price or liquidity, a new or trending pool, where a token trades, or a chart or signal for a trading pair. This connector cannot trade, swap, sign or touch a wallet.

## Tooling
All commands go through `bin/dexpaprika.py`. No auth, no environment flags. Network ids come from `networks` (`ethereum`, `solana`, `base`, `bsc`, ...); addresses are contract addresses on that network.

```bash
bin/dexpaprika.py networks                                   # supported chains and their ids
bin/dexpaprika.py stats                                      # totals: chains, DEXes, pools, tokens
bin/dexpaprika.py capabilities                               # usage guide: network synonyms, call order, pitfalls
bin/dexpaprika.py dexes --network solana                     # DEXes on one chain
bin/dexpaprika.py search --query bonk                        # tokens, pools, DEXes on every chain
bin/dexpaprika.py token --network solana --address DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263
bin/dexpaprika.py token-pools --network solana --address DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263
bin/dexpaprika.py top-tokens --network base --sort-by price_change_percentage_24h --limit 10
bin/dexpaprika.py filter-tokens --network base --fdv-min 10000000 --created-after -7d
bin/dexpaprika.py prices --network base --tokens 0x4200000000000000000000000000000000000006,0xcbb7c0000ab88b473b1f5afd9ef808440eed33bf
bin/dexpaprika.py pools --network solana --sort-by txns_24h
bin/dexpaprika.py filter-pools --network solana --liquidity-min 100000 --created-after -24h
bin/dexpaprika.py pool --network solana --address Czfq3xZZDmsdGdUyrNLtRhGc47cXcZtLG4crryfu44zE
bin/dexpaprika.py ohlcv --network solana --pool Czfq3xZZDmsdGdUyrNLtRhGc47cXcZtLG4crryfu44zE --start -7d --interval 6h
bin/dexpaprika.py indicator --network solana --pool Czfq3xZZDmsdGdUyrNLtRhGc47cXcZtLG4crryfu44zE --indicator rsi --interval 1h
```

- `--sort-by` takes `volume_usd_24h` (default), `volume_usd_7d`, `volume_usd_30d`, `liquidity_usd`, `txns_24h`, `created_at`, `price_change_percentage_24h`; tokens also take `fdv_usd`.
- List commands return `results` with `has_next_page` and `next_cursor`; pass `--cursor` to get the next page. `--limit` is at most 100.
- Times (`--start`, `--end`, `--created-after`) take a relative offset such as `-24h` or `-7d`, RFC3339, `YYYY-MM-DD` or Unix seconds.
- `indicator` takes `--period` (rsi, ema, bbands), `--fast-period`, `--slow-period`, `--signal-period` (macd) and `--std-dev` (bbands). Send only the ones for the chosen indicator.
- `prices` takes 1 to 10 addresses on one network; unknown ones come back in `missing_tokens`.

## Auth
- Provider id: none. The DexPaprika hosted server is public and keyless.
- This connector never touches the credential helper and never handles a secret. There is nothing to collect and nothing to store.
- Allowed hosts: `mcp.dexpaprika.com` (the JSON-RPC endpoint `/json-rpc` of the DexPaprika hosted MCP server)
- Status check: `bin/dexpaprika.py stats` (a successful response proves reachability)

## Operating Rules
1. **Read-only by design.** No trading, swapping, transfers or wallet access ship in this connector. Prices are market data, not quotes to execute against.
2. **Network first.** Every token and pool command needs the network id. If the user gives only a name or symbol, run `search` and confirm which chain they mean when it returns more than one match.
3. **Symbols are not unique.** Many tokens share a symbol. Identify a token by network and contract address before quoting its price.
4. **Errors are JSON with a code and a suggestion.** `DP404_NOT_FOUND` means the address is not known on that network; `DP400_*` names the bad argument; on `DP429_RATE_LIMITED` wait `retry_after_seconds` and retry once.
5. **Out of scope.** Token-level candles and indicators across all pools, and a pool's individual swaps, need a paid DexPaprika plan and are not in this connector. Use `ohlcv` or `indicator` on the token's most liquid pool (from `token-pools`) instead. Plans: https://dexpaprika.com/api/pricing; keys: https://console.dexpaprika.com; docs: https://docs.dexpaprika.com
6. Keep request volume modest and reuse results rather than polling.

## Files
- SKILL.md
- bin/dexpaprika.py

## Maturity
🧪 Draft: every command live-tested against mcp.dexpaprika.com on 2026-11-30 from a terminal; not yet installed on a Muse.
