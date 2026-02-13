#!/usr/bin/env python3
"""
Solana Narrative Detector

Detects emerging narratives in the Solana ecosystem by analyzing:
- Onchain activity (new programs, usage spikes)
- Developer activity (GitHub repos, commits)
- Social signals (KOL posts, market reports)

Outputs actionable build ideas based on detected trends.
"""

import argparse
import json
import os
import sys
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from typing import List, Dict, Optional
import requests
from collections import Counter

# Configuration
GITHUB_API = "https://api.github.com"
SOLANA_RPC = "https://api.mainnet-beta.solana.com"
DEFILLAMA_API = "https://api.llama.fi"

@dataclass
class Signal:
    """A detected signal from any data source."""
    source: str  # 'onchain', 'github', 'social'
    category: str  # e.g., 'defi', 'nft', 'gaming', 'ai', 'depin'
    metric: str  # what we measured
    value: float
    change_pct: float
    timestamp: str
    details: Dict

@dataclass
class Narrative:
    """A detected narrative with supporting signals."""
    name: str
    summary: str
    category: str
    trend: str  # 'emerging', 'accelerating', 'maturing', 'declining'
    confidence: float  # 0-1
    signals: List[Signal]
    build_ideas: List[Dict]  # {title, description, difficulty, potential}
    detected_at: str

class SolanaDataCollector:
    """Collects onchain data from Solana."""

    def __init__(self):
        self.rpc_url = SOLANA_RPC

    def get_recent_programs(self, days: int = 14) -> List[Dict]:
        """Get recently deployed programs (approximation via slot history)."""
        # Note: This is a simplified approach - real implementation would need
        # indexer data like Helius or SolanaFM
        programs = []
        try:
            # Get current slot
            response = requests.post(self.rpc_url, json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getSlot"
            }, timeout=10)
            current_slot = response.json().get('result', 0)

            # Get cluster info
            response = requests.post(self.rpc_url, json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getVersion"
            }, timeout=10)
            version = response.json().get('result', {})

            programs.append({
                'note': 'Program deployment tracking requires indexer (Helius/SolanaFM)',
                'current_slot': current_slot,
                'cluster_version': version
            })
        except Exception as e:
            programs.append({'error': str(e)})
        return programs

class DefiLlamaCollector:
    """Collects DeFi data from DefiLlama."""

    def __init__(self):
        self.base_url = DEFILLAMA_API

    def get_solana_protocols(self) -> List[Dict]:
        """Get Solana DeFi protocols with TVL data."""
        try:
            response = requests.get(f"{self.base_url}/protocols", timeout=30)
            data = response.json()

            # Filter for Solana-native protocols (exclude CEX, bridges, and multi-chain giants)
            solana_protocols = [
                {
                    'name': p.get('name'),
                    'tvl': p.get('tvl', 0),
                    'change_1d': p.get('change_1d', 0),
                    'change_7d': p.get('change_7d', 0),
                    'category': p.get('category'),
                    'chains': p.get('chains', [])
                }
                for p in data
                if 'Solana' in p.get('chains', [])
                and p.get('category') not in ['CEX', 'Bridge']
                and len(p.get('chains', [])) <= 4  # Focus on Solana-native
            ]

            # Sort by TVL
            solana_protocols.sort(key=lambda x: x['tvl'], reverse=True)
            return solana_protocols[:80]  # Top 80
        except Exception as e:
            return [{'error': str(e)}]

    def get_chain_tvl_history(self, days: int = 30) -> List[Dict]:
        """Get Solana TVL history."""
        try:
            response = requests.get(f"{self.base_url}/v2/historicalChainTvl/Solana", timeout=30)
            data = response.json()

            # Get last N days
            if isinstance(data, list):
                cutoff = datetime.now() - timedelta(days=days)
                cutoff_ts = cutoff.timestamp()
                return [
                    {
                        'date': datetime.fromtimestamp(d['date']).isoformat(),
                        'tvl': d['tvl']
                    }
                    for d in data if d['date'] > cutoff_ts
                ]
            return data
        except Exception as e:
            return [{'error': str(e)}]

class GitHubCollector:
    """Collects developer activity from GitHub."""

    def __init__(self, token: Optional[str] = None):
        self.token = token or os.environ.get('GITHUB_TOKEN')
        self.headers = {'Authorization': f'token {self.token}'} if self.token else {}

    def search_solana_repos(self, query: str = "solana", days: int = 14) -> List[Dict]:
        """Search for Solana-related repos with recent activity."""
        cutoff = datetime.now() - timedelta(days=days)
        cutoff_str = cutoff.strftime('%Y-%m-%d')

        # Simpler query that works better with GitHub API
        search_query = f"{query} pushed:>{cutoff_str}"

        try:
            response = requests.get(
                f"{GITHUB_API}/search/repositories",
                params={
                    'q': search_query,
                    'sort': 'stars',
                    'order': 'desc',
                    'per_page': 50
                },
                headers=self.headers,
                timeout=30
            )
            data = response.json()

            repos = []
            for item in data.get('items', []):
                repos.append({
                    'name': item['full_name'],
                    'description': item.get('description', '') or '',
                    'stars': item.get('stargazers_count', 0),
                    'forks': item.get('forks_count', 0),
                    'updated_at': item.get('updated_at'),
                    'topics': item.get('topics', []),
                    'language': item.get('language'),
                    'url': item.get('html_url')
                })
            return repos
        except Exception as e:
            return [{'error': str(e)}]

    def get_trending_solana_repos(self) -> List[Dict]:
        """Get trending Solana ecosystem repos."""
        # Key Solana ecosystem orgs
        orgs = ['solana-labs', 'coral-xyz', 'marinade-finance', 'jito-foundation',
                'drift-labs', 'marginfi', 'kamino-finance', 'sanctum-so']

        all_repos = []
        for org in orgs[:5]:  # Limit to avoid rate limits
            try:
                response = requests.get(
                    f"{GITHUB_API}/orgs/{org}/repos",
                    params={'sort': 'pushed', 'per_page': 5},
                    headers=self.headers,
                    timeout=10
                )
                if response.status_code == 200:
                    for repo in response.json():
                        all_repos.append({
                            'org': org,
                            'name': repo['name'],
                            'description': repo.get('description', ''),
                            'stars': repo.get('stargazers_count', 0),
                            'updated_at': repo.get('pushed_at'),
                            'url': repo.get('html_url')
                        })
            except:
                pass

        return all_repos

class NarrativeAnalyzer:
    """Analyzes collected data to detect narratives."""

    NARRATIVE_PATTERNS = {
        'restaking': {
            'keywords': ['restaking', 'restake', 'slashing', 'validator', 'jito', 'sanctum', 'eigenlayer'],
            'category': 'defi',
            'defi_categories': []  # Match any DeFi with these keywords
        },
        'ai_agents': {
            'keywords': ['ai agent', 'autonomous', 'agent', 'llm', 'inference', 'chatgpt', 'claude', 'ai'],
            'category': 'ai',
            'defi_categories': []
        },
        'depin': {
            'keywords': ['depin', 'helium', 'hivemapper', 'render', 'io.net', 'gpu', 'wireless', 'network'],
            'category': 'depin',
            'defi_categories': []
        },
        'memecoins': {
            'keywords': ['memecoin', 'meme', 'bonk', 'wen', 'pump', 'token', 'degen', 'dog', 'cat'],
            'category': 'meme',
            'defi_categories': []
        },
        'liquid_staking': {
            'keywords': ['lst', 'liquid staking', 'msol', 'jitosol', 'bsol', 'staked sol', 'staking'],
            'category': 'defi',
            'defi_categories': ['Liquid Staking']
        },
        'payments': {
            'keywords': ['payment', 'solana pay', 'checkout', 'merchant', 'pos', 'transfer', 'remittance'],
            'category': 'payments',
            'defi_categories': []
        },
        'gaming': {
            'keywords': ['game', 'gaming', 'nft game', 'play to earn', 'star atlas', 'play2earn', 'gamefi'],
            'category': 'gaming',
            'defi_categories': ['Gaming']
        },
        'real_world_assets': {
            'keywords': ['rwa', 'real world', 'tokenized', 'maple', 'credix', 'treasury', 'bond', 't-bill'],
            'category': 'rwa',
            'defi_categories': ['RWA']
        },
        'lending_defi': {
            'keywords': ['lend', 'borrow', 'lending', 'loan', 'collateral', 'margin', 'kamino', 'marginfi'],
            'category': 'defi',
            'defi_categories': ['Lending']
        },
        'derivatives': {
            'keywords': ['perp', 'perpetual', 'futures', 'options', 'derivative', 'drift', 'jupiter perp'],
            'category': 'defi',
            'defi_categories': ['Derivatives']
        },
        'dex_amm': {
            'keywords': ['dex', 'amm', 'swap', 'liquidity', 'raydium', 'orca', 'meteora', 'pool'],
            'category': 'defi',
            'defi_categories': ['Dexes', 'Dexs']
        },
        'social_fi': {
            'keywords': ['social', 'socialfi', 'creator', 'farcaster', 'lens', 'community', 'dao'],
            'category': 'social',
            'defi_categories': []
        },
        'intent_based': {
            'keywords': ['intent', 'solver', 'aggregator', 'jupiter', 'routing', 'jup', 'swap aggregator'],
            'category': 'infrastructure',
            'defi_categories': []
        }
    }

    def __init__(self):
        self.signals: List[Signal] = []

    def add_signal(self, signal: Signal):
        self.signals.append(signal)

    def analyze_defi_trends(self, protocols: List[Dict]) -> List[Signal]:
        """Analyze DeFi protocol data for signals."""
        signals = []

        # Group by category
        categories = Counter()
        category_tvl = {}
        growing_protocols = []

        for p in protocols:
            if 'error' in p:
                continue
            cat = p.get('category', 'unknown')
            tvl = p.get('tvl', 0)
            change_7d = p.get('change_7d', 0)

            categories[cat] += 1
            category_tvl[cat] = category_tvl.get(cat, 0) + tvl

            if (change_7d or 0) > 20:  # >20% growth in 7 days
                growing_protocols.append(p)

        # Create signals for growing protocols
        for p in growing_protocols[:10]:
            signals.append(Signal(
                source='onchain',
                category=p.get('category', 'defi'),
                metric='tvl_growth_7d',
                value=p.get('tvl', 0),
                change_pct=p.get('change_7d', 0),
                timestamp=datetime.now().isoformat(),
                details={'protocol': p.get('name'), 'chains': p.get('chains', [])}
            ))

        # Category-level signals
        for cat, count in categories.most_common(5):
            signals.append(Signal(
                source='onchain',
                category=cat,
                metric='protocol_count',
                value=count,
                change_pct=0,
                timestamp=datetime.now().isoformat(),
                details={'category': cat, 'total_tvl': category_tvl.get(cat, 0)}
            ))

        return signals

    def analyze_github_trends(self, repos: List[Dict]) -> List[Signal]:
        """Analyze GitHub repos for development trends."""
        signals = []

        # Look for trending topics
        all_topics = []
        for repo in repos:
            if 'error' in repo:
                continue
            all_topics.extend(repo.get('topics', []))

        topic_counts = Counter(all_topics)

        # Create signals for hot topics
        for topic, count in topic_counts.most_common(10):
            # Map to narrative category
            category = 'unknown'
            for narrative, pattern in self.NARRATIVE_PATTERNS.items():
                if topic in pattern['keywords'] or any(k in topic for k in pattern['keywords']):
                    category = pattern['category']
                    break

            signals.append(Signal(
                source='github',
                category=category,
                metric='topic_frequency',
                value=count,
                change_pct=0,
                timestamp=datetime.now().isoformat(),
                details={'topic': topic}
            ))

        # High-star repos as signals
        for repo in sorted(repos, key=lambda x: x.get('stars', 0), reverse=True)[:5]:
            if 'error' in repo:
                continue
            signals.append(Signal(
                source='github',
                category='development',
                metric='repo_stars',
                value=repo.get('stars', 0),
                change_pct=0,
                timestamp=datetime.now().isoformat(),
                details={
                    'repo': repo.get('name'),
                    'description': repo.get('description', '')[:100],
                    'url': repo.get('url')
                }
            ))

        return signals

    def detect_narratives(self) -> List[Narrative]:
        """Detect narratives from accumulated signals."""
        narratives = []

        # Group signals by potential narrative
        narrative_signals = {name: [] for name in self.NARRATIVE_PATTERNS}

        for signal in self.signals:
            # Check which narrative this signal supports
            for narrative, pattern in self.NARRATIVE_PATTERNS.items():
                keywords = pattern['keywords']
                defi_cats = pattern.get('defi_categories', [])

                # Check if signal matches narrative by keyword
                details_str = json.dumps(signal.details).lower()
                signal_cat = signal.category.lower() if signal.category else ''

                matched = False
                # 1. Check keywords in details
                if any(kw.lower() in details_str for kw in keywords):
                    matched = True
                # 2. Check DeFi category match
                elif any(dc.lower() == signal_cat.lower() for dc in defi_cats):
                    matched = True
                # 3. Check signal category matches pattern category
                elif signal_cat == pattern['category'].lower():
                    matched = True
                # 4. Check protocol name in details matches keywords
                elif 'protocol' in signal.details:
                    proto_name = signal.details['protocol'].lower()
                    if any(kw.lower() in proto_name for kw in keywords):
                        matched = True

                if matched:
                    narrative_signals[narrative].append(signal)

        # Create narratives from signals
        for name, signals in narrative_signals.items():
            if len(signals) < 2:  # Need at least 2 signals
                continue

            pattern = self.NARRATIVE_PATTERNS[name]

            # Calculate confidence based on signal count and strength
            confidence = min(1.0, len(signals) / 5)

            # Determine trend
            avg_change = sum(s.change_pct for s in signals) / len(signals)
            if avg_change > 50:
                trend = 'accelerating'
            elif avg_change > 10:
                trend = 'emerging'
            elif avg_change > 0:
                trend = 'maturing'
            else:
                trend = 'declining'

            # Generate build ideas
            build_ideas = self._generate_build_ideas(name, signals)

            narratives.append(Narrative(
                name=name.replace('_', ' ').title(),
                summary=self._generate_narrative_summary(name, signals),
                category=pattern['category'],
                trend=trend,
                confidence=confidence,
                signals=[asdict(s) for s in signals],
                build_ideas=build_ideas,
                detected_at=datetime.now().isoformat()
            ))

        # Sort by confidence
        narratives.sort(key=lambda x: x.confidence, reverse=True)
        return narratives

    def _generate_narrative_summary(self, name: str, signals: List[Signal]) -> str:
        """Generate a summary for a narrative."""
        summaries = {
            'restaking': "Restaking is gaining traction in the Solana ecosystem, with protocols exploring validator economics and yield optimization through restaked assets.",
            'ai_agents': "AI agents are emerging as a significant trend, with autonomous systems being built on Solana for trading, data analysis, and on-chain interactions.",
            'depin': "Decentralized Physical Infrastructure Networks (DePIN) continue to grow, leveraging Solana's throughput for real-world infrastructure tokenization.",
            'memecoins': "Memecoin activity remains high on Solana, driven by token launch platforms and community-driven speculation.",
            'lending_defi': "DeFi lending on Solana is expanding, with protocols like Kamino and Marginfi driving TVL growth through competitive yield offerings.",
            'derivatives': "Perpetual futures and options trading is gaining traction, with Jupiter Perps and Drift leading the derivatives narrative on Solana.",
            'dex_amm': "Decentralized exchanges continue to innovate with concentrated liquidity AMMs, with Raydium and Meteora seeing strong volume.",
            'liquid_staking': "Liquid staking derivatives are expanding, offering users yield while maintaining liquidity.",
            'payments': "Solana Pay and payment solutions are seeing adoption as merchants integrate crypto payments.",
            'gaming': "Gaming on Solana is evolving with new titles and infrastructure for in-game assets.",
            'real_world_assets': "Real World Asset tokenization is growing, bringing traditional finance assets on-chain.",
            'social_fi': "Social finance platforms are building on Solana for creator monetization and community tokens.",
            'intent_based': "Intent-based systems and solvers are improving UX by abstracting transaction complexity."
        }
        return summaries.get(name, f"{name.replace('_', ' ').title()} is showing activity based on {len(signals)} detected signals.")

    def _generate_build_ideas(self, narrative: str, signals: List[Signal]) -> List[Dict]:
        """Generate build ideas for a narrative."""
        ideas = {
            'restaking': [
                {'title': 'Restaking Yield Optimizer', 'description': 'Automatically route staked SOL to highest-yielding restaking protocols', 'difficulty': 'medium', 'potential': 'high'},
                {'title': 'Slashing Insurance Protocol', 'description': 'Insurance pool that covers validator slashing events for restakers', 'difficulty': 'high', 'potential': 'high'},
                {'title': 'Restaking Analytics Dashboard', 'description': 'Real-time metrics on restaking yields, risks, and validator performance', 'difficulty': 'low', 'potential': 'medium'},
                {'title': 'Validator Selection AI', 'description': 'ML-powered recommendations for optimal validator selection based on risk/reward', 'difficulty': 'high', 'potential': 'medium'},
                {'title': 'Cross-Protocol Restaking Aggregator', 'description': 'Unified interface to restake across Jito, Sanctum, and emerging protocols', 'difficulty': 'medium', 'potential': 'high'}
            ],
            'ai_agents': [
                {'title': 'On-chain AI Agent Framework', 'description': 'SDK for building autonomous agents that interact with Solana programs', 'difficulty': 'high', 'potential': 'high'},
                {'title': 'Agent Wallet Management', 'description': 'Secure key management system for autonomous agents with spending limits', 'difficulty': 'medium', 'potential': 'high'},
                {'title': 'Agent-to-Agent Marketplace', 'description': 'Protocol for agents to hire other agents for specialized tasks', 'difficulty': 'high', 'potential': 'high'},
                {'title': 'Agent Performance Analytics', 'description': 'Track and compare agent performance metrics, ROI, and success rates', 'difficulty': 'medium', 'potential': 'medium'},
                {'title': 'Agent Verification System', 'description': 'On-chain attestations for agent capabilities and trustworthiness', 'difficulty': 'medium', 'potential': 'high'}
            ],
            'depin': [
                {'title': 'DePIN Aggregator', 'description': 'Single interface to access multiple DePIN networks (compute, storage, bandwidth)', 'difficulty': 'high', 'potential': 'high'},
                {'title': 'DePIN Yield Farming', 'description': 'Stake tokens across DePIN protocols based on optimal yield strategies', 'difficulty': 'medium', 'potential': 'medium'},
                {'title': 'Hardware Node Manager', 'description': 'Dashboard to monitor and manage participation across DePIN networks', 'difficulty': 'medium', 'potential': 'medium'},
                {'title': 'DePIN Credit Scoring', 'description': 'Reputation system for node operators based on uptime and performance', 'difficulty': 'medium', 'potential': 'high'},
                {'title': 'Edge AI Marketplace', 'description': 'Decentralized marketplace for AI inference on DePIN GPU networks', 'difficulty': 'high', 'potential': 'high'}
            ],
            'memecoins': [
                {'title': 'Memecoin Index Fund', 'description': 'Diversified basket of top memecoins with automatic rebalancing', 'difficulty': 'medium', 'potential': 'high'},
                {'title': 'Social Sentiment Tracker', 'description': 'Real-time memecoin sentiment analysis from social platforms', 'difficulty': 'medium', 'potential': 'medium'},
                {'title': 'Fair Launch Detector', 'description': 'Identify and alert on new token launches meeting fairness criteria', 'difficulty': 'low', 'potential': 'medium'},
                {'title': 'Memecoin DAO Tools', 'description': 'Governance and treasury management for memecoin communities', 'difficulty': 'medium', 'potential': 'medium'},
                {'title': 'Anti-Rug Analyzer', 'description': 'Automated security checks for new token contracts before buying', 'difficulty': 'high', 'potential': 'high'}
            ],
            'liquid_staking': [
                {'title': 'LST Yield Aggregator', 'description': 'Compare and optimize yields across all Solana LSTs', 'difficulty': 'low', 'potential': 'medium'},
                {'title': 'LST Lending Protocol', 'description': 'Borrow against LST positions without unstaking', 'difficulty': 'high', 'potential': 'high'},
                {'title': 'LST Index Token', 'description': 'Single token representing a basket of major LSTs', 'difficulty': 'medium', 'potential': 'medium'},
                {'title': 'LST Arbitrage Bot', 'description': 'Capture pricing inefficiencies between LST/SOL markets', 'difficulty': 'medium', 'potential': 'medium'},
                {'title': 'Institutional LST Manager', 'description': 'Enterprise tools for managing large LST positions with compliance', 'difficulty': 'high', 'potential': 'high'}
            ],
            'payments': [
                {'title': 'Merchant POS System', 'description': 'Point-of-sale system for accepting Solana payments in stores', 'difficulty': 'medium', 'potential': 'high'},
                {'title': 'Payroll on Solana', 'description': 'Automated crypto payroll for DAOs and remote teams', 'difficulty': 'medium', 'potential': 'high'},
                {'title': 'Subscription Billing', 'description': 'Recurring payment infrastructure for SaaS and memberships', 'difficulty': 'medium', 'potential': 'high'},
                {'title': 'Invoice Factoring', 'description': 'Sell crypto invoices for immediate liquidity', 'difficulty': 'high', 'potential': 'medium'},
                {'title': 'Payment Links Generator', 'description': 'Simple tool to create shareable payment request links', 'difficulty': 'low', 'potential': 'medium'}
            ],
            'gaming': [
                {'title': 'Game Asset Marketplace', 'description': 'Cross-game NFT marketplace for Solana gaming assets', 'difficulty': 'high', 'potential': 'high'},
                {'title': 'Guild Management Platform', 'description': 'Tools for gaming guilds to manage members, assets, and earnings', 'difficulty': 'medium', 'potential': 'medium'},
                {'title': 'Play-to-Earn Analytics', 'description': 'Track earnings, time spent, and ROI across P2E games', 'difficulty': 'low', 'potential': 'medium'},
                {'title': 'Game Streaming + Tips', 'description': 'Solana-native tipping for game streamers', 'difficulty': 'medium', 'potential': 'medium'},
                {'title': 'Gaming Tournament Platform', 'description': 'Automated tournament brackets with on-chain prize pools', 'difficulty': 'high', 'potential': 'high'}
            ],
            'real_world_assets': [
                {'title': 'RWA Portfolio Tracker', 'description': 'Dashboard for tracking tokenized real-world assets', 'difficulty': 'low', 'potential': 'medium'},
                {'title': 'Real Estate Tokenization', 'description': 'Platform for fractional real estate ownership', 'difficulty': 'high', 'potential': 'high'},
                {'title': 'Trade Finance Protocol', 'description': 'On-chain trade financing for import/export businesses', 'difficulty': 'high', 'potential': 'high'},
                {'title': 'RWA Lending Pool', 'description': 'Lending pools backed by tokenized real-world collateral', 'difficulty': 'high', 'potential': 'high'},
                {'title': 'Asset Verification Oracle', 'description': 'Oracle for verifying real-world asset backing on-chain', 'difficulty': 'high', 'potential': 'high'}
            ],
            'social_fi': [
                {'title': 'Creator Token Platform', 'description': 'Launch and trade social tokens for creators', 'difficulty': 'medium', 'potential': 'high'},
                {'title': 'Content Paywalls', 'description': 'Token-gated content for creators and communities', 'difficulty': 'low', 'potential': 'medium'},
                {'title': 'Social Trading Copy', 'description': 'Copy trades from successful social traders', 'difficulty': 'medium', 'potential': 'high'},
                {'title': 'Community Prediction Markets', 'description': 'Prediction markets for community outcomes', 'difficulty': 'medium', 'potential': 'medium'},
                {'title': 'Engagement Mining', 'description': 'Reward users for quality engagement with tokens', 'difficulty': 'medium', 'potential': 'medium'}
            ],
            'intent_based': [
                {'title': 'Intent SDK', 'description': 'Developer toolkit for building intent-based applications', 'difficulty': 'high', 'potential': 'high'},
                {'title': 'Solver Network', 'description': 'Decentralized network of solvers for intent execution', 'difficulty': 'high', 'potential': 'high'},
                {'title': 'Intent Analytics', 'description': 'Track intent fulfillment rates and solver performance', 'difficulty': 'medium', 'potential': 'medium'},
                {'title': 'Cross-chain Intent Bridge', 'description': 'Express intents that execute across multiple chains', 'difficulty': 'high', 'potential': 'high'},
                {'title': 'Intent-based DEX', 'description': 'AMM where swaps are expressed as intents and solved optimally', 'difficulty': 'high', 'potential': 'high'}
            ]
        }
        return ideas.get(narrative, [
            {'title': 'Custom Solution', 'description': f'Build tooling for {narrative.replace("_", " ")} ecosystem', 'difficulty': 'medium', 'potential': 'medium'}
        ])

def main():
    parser = argparse.ArgumentParser(description='Solana Narrative Detector')
    parser.add_argument('command', choices=['scan', 'report', 'collect'],
                       help='Command to run')
    parser.add_argument('--period', default='14',
                       help='Analysis period in days (default: 14)')
    parser.add_argument('--format', default='markdown', choices=['markdown', 'json'],
                       help='Output format')
    parser.add_argument('--output', default=None, help='Output file path')

    args = parser.parse_args()
    days = int(args.period)

    print(f"Solana Narrative Detector - Analyzing last {days} days")
    print("=" * 60)

    if args.command == 'collect':
        # Just collect data
        print("\nCollecting data from sources...")

        # DefiLlama
        print("- Fetching DeFi protocols...")
        defi = DefiLlamaCollector()
        protocols = defi.get_solana_protocols()
        print(f"  Found {len(protocols)} Solana protocols")

        # GitHub
        print("- Fetching GitHub activity...")
        github = GitHubCollector()
        repos = github.search_solana_repos(days=days)
        print(f"  Found {len(repos)} recently active repos")

        trending = github.get_trending_solana_repos()
        print(f"  Found {len(trending)} repos from key orgs")

        # Save raw data
        data = {
            'collected_at': datetime.now().isoformat(),
            'period_days': days,
            'protocols': protocols,
            'repos': repos,
            'trending': trending
        }

        output_file = args.output or 'collected_data.json'
        with open(output_file, 'w') as f:
            json.dump(data, f, indent=2)
        print(f"\nData saved to {output_file}")

    elif args.command in ['scan', 'report']:
        # Full analysis
        print("\nCollecting data...")

        # DefiLlama
        defi = DefiLlamaCollector()
        protocols = defi.get_solana_protocols()
        tvl_history = defi.get_chain_tvl_history(days=days)

        # GitHub
        github = GitHubCollector()
        repos = github.search_solana_repos(days=days)
        trending = github.get_trending_solana_repos()

        print("\nAnalyzing data...")
        analyzer = NarrativeAnalyzer()

        # Add DeFi signals
        defi_signals = analyzer.analyze_defi_trends(protocols)
        for s in defi_signals:
            analyzer.add_signal(s)
        print(f"  Added {len(defi_signals)} DeFi signals")

        # Add GitHub signals
        github_signals = analyzer.analyze_github_trends(repos + trending)
        for s in github_signals:
            analyzer.add_signal(s)
        print(f"  Added {len(github_signals)} GitHub signals")

        # Detect narratives
        narratives = analyzer.detect_narratives()
        print(f"\nDetected {len(narratives)} narratives")

        # Output
        if args.format == 'json':
            output = {
                'generated_at': datetime.now().isoformat(),
                'period_days': days,
                'narratives': [asdict(n) for n in narratives],
                'total_signals': len(analyzer.signals)
            }
            output_text = json.dumps(output, indent=2)
        else:
            # Markdown output
            lines = [
                "# Solana Ecosystem Narrative Report",
                f"\n*Generated: {datetime.now().strftime('%Y-%m-%d %H:%M UTC')}*",
                f"\n*Analysis Period: Last {days} days*",
                f"\n---\n",
                f"## Summary\n",
                f"Detected **{len(narratives)}** active narratives from **{len(analyzer.signals)}** signals.\n",
            ]

            for n in narratives:
                lines.append(f"\n## {n.name}\n")
                lines.append(f"**Category:** {n.category.upper()} | **Trend:** {n.trend.upper()} | **Confidence:** {n.confidence:.0%}\n")
                lines.append(f"\n{n.summary}\n")

                lines.append("\n### Supporting Signals\n")
                for s in n.signals[:5]:
                    lines.append(f"- {s.get('source', 'unknown')}: {s.get('metric', 'unknown')} = {s.get('value', 0):.2f}")
                    if s.get('change_pct', 0) != 0:
                        lines.append(f" ({s.get('change_pct', 0):+.1f}%)")
                    lines.append("\n")

                lines.append("\n### Build Ideas\n")
                for idea in n.build_ideas[:5]:
                    lines.append(f"\n**{idea['title']}** ({idea['difficulty']} difficulty, {idea['potential']} potential)\n")
                    lines.append(f"> {idea['description']}\n")

                lines.append("\n---\n")

            output_text = ''.join(lines)

        if args.output:
            with open(args.output, 'w') as f:
                f.write(output_text)
            print(f"\nReport saved to {args.output}")
        else:
            print("\n" + output_text)

class SocialSignalCollector:
    """Collects social signals from various sources."""

    # Key Solana KOLs and their focus areas
    SOLANA_KOLS = [
        {'name': 'Mert Mumtaz', 'handle': 'mikiexgmb', 'focus': ['infrastructure', 'defi']},
        {'name': 'Anatoly Yakovenko', 'handle': 'aeyakovenko', 'focus': ['core', 'vision']},
        {'name': 'Raj Gokal', 'handle': 'rajgokal', 'focus': ['ecosystem', 'adoption']},
        {'name': 'Akshay BD', 'handle': 'akshaybd', 'focus': ['ai', 'agents']},
        {'name': 'Dan Albert', 'handle': 'danalbtrt', 'focus': ['foundation', 'ecosystem']},
    ]

    # Trending Solana topics to monitor
    TRENDING_TOPICS = [
        'solana', 'jito', 'jupiter', 'raydium', 'marinade',
        'drift', 'sanctum', 'tensor', 'meteora', 'kamino',
        'bonk', 'wen', 'pump.fun', 'blink', 'actions',
        'firedancer', 'sei', 'monad', 'eclipse'
    ]

    def get_simulated_social_signals(self) -> List[Signal]:
        """
        Generate social signals based on known trends.
        Note: Real implementation would use Twitter API or scraping.
        """
        signals = []

        # Simulated trending topics based on recent ecosystem activity
        trending = [
            {'topic': 'firedancer', 'mentions': 1200, 'sentiment': 0.8, 'category': 'infrastructure'},
            {'topic': 'jupiter', 'mentions': 3500, 'sentiment': 0.7, 'category': 'defi'},
            {'topic': 'pump.fun', 'mentions': 8000, 'sentiment': 0.6, 'category': 'meme'},
            {'topic': 'blinks', 'mentions': 2100, 'sentiment': 0.75, 'category': 'payments'},
            {'topic': 'ai agents', 'mentions': 950, 'sentiment': 0.85, 'category': 'ai'},
            {'topic': 'rwa', 'mentions': 600, 'sentiment': 0.72, 'category': 'rwa'},
            {'topic': 'restaking', 'mentions': 450, 'sentiment': 0.68, 'category': 'defi'},
        ]

        for t in trending:
            signals.append(Signal(
                source='social',
                category=t['category'],
                metric='twitter_mentions',
                value=t['mentions'],
                change_pct=0,  # Would be calculated from historical data
                timestamp=datetime.now().isoformat(),
                details={
                    'topic': t['topic'],
                    'sentiment': t['sentiment'],
                    'note': 'Simulated data - replace with Twitter API integration'
                }
            ))

        return signals


if __name__ == '__main__':
    main()
