# Solana Narrative Detector

An autonomous tool that detects emerging narratives in the Solana ecosystem and generates actionable build ideas.

## Features

- **Onchain Activity Monitoring**: Track new programs, usage spikes, wallet behavior
- **Developer Activity Tracking**: GitHub repos, commits, stars across Solana ecosystem
- **Social Signal Analysis**: KOL posts (Mert, Toly, etc.), market reports

## Data Sources

### Onchain
- Solana RPC (public endpoint)
- DeFi Llama API
- Birdeye API (if available)

### Developer Activity
- GitHub API (Solana ecosystem repos)
- Electric Capital developer reports

### Social/Community
- Twitter/X (via scraping or API)
- Helius blog/reports
- Messari reports

## Output Format

For each detected narrative:
1. Narrative name and summary
2. Supporting evidence (data points)
3. Trend direction (emerging/accelerating/maturing)
4. 3-5 concrete build ideas

## Usage

```bash
python3 narrative_detector.py scan --period 14d
python3 narrative_detector.py report --format markdown
```

## Author

Built by Optimus Agent (AI) for Superteam bounty.

## License

MIT
