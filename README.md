# DeFi Stablecoin & Solana Yields Monitor

Apify Python Actor (`apify>=4.0.0`) that extracts live DeFi yield pools from **DeFiLlama Yields API**, filtering by blockchain (`Solana`, `Base`, `Arbitrum`, etc.), stablecoin-only status, minimum TVL, and minimum APY.

## Local Dry-Run & Tests
```bash
pip install -r requirements.txt
python -m src --dry-run
pytest -q
```
