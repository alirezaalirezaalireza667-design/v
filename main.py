import asyncio
import aiohttp
import os
import time
import random
from collections import defaultdict
from urllib.parse import urlparse

# Import our custom modules
from scrapers import (
    V2NodesScraper, 
    V2NodesSubscriptionScraper, 
    GitHubRawScraper, 
    TelegramScraper,
    OpenProxyListScraper,
)
from tester import test_links_ping
from utils import (
    get_link_fingerprint, 
    categorize_links, 
    format_and_replace_remark, 
    save_links_to_file
)

# --- CONFIGURATION ---

# Public GitHub raw file URLs
GITHUB_RAW_URLS = [
    "https://raw.githubusercontent.com/V2RAYCONFIGSPOOL/V2RAY_SUB/main/v2ray_configs.txt",
    "https://raw.githubusercontent.com/mahdibland/V2RayAggregator/master/sub/sub_merge.txt",
    "https://raw.githubusercontent.com/SamanGho/v2ray_collector/refs/heads/main/base64_150.txt"
]
# Private GitHub URLs (requires token)
PRIVATE_GITHUB_URLS = [
    # "https://raw.githubusercontent.com/your-user/your-private-repo/main/links.txt" # Example
]
# GitHub token for private repos, read from environment variables for security
GITHUB_TOKEN = os.getenv('V2RAY_TOKEN')


TELEGRAM_CHANNEL_URLS = [
    "https://t.me/s/DirectVPN", "https://t.me/s/FreeV2rays", "https://t.me/s/v2ray_outlineir",
    "https://t.me/s/VlessConfig", "https://t.me/s/ConfigsHUB", "https://t.me/s/PrivateVPNs",
]

# Reliability scores for different sources
SOURCE_WEIGHTS = {
    "https://t.me/s/ConfigsHubPlus": 1.6,
    "https://t.me/s/v2ray_configs_pool": 1.5,
    "https://raw.githubusercontent.com/V2RAYCONFIGSPOOL/V2RAY_SUB/main/v2ray_configs.txt": 1.5,
    # Assign high weight to your private repo if you trust it
    # "https://raw.githubusercontent.com/your-user/your-private-repo/main/links.txt": 10.0 
}
# Weights for scoring factors
SCORE_WEIGHTS = { "source": 2.0, "recency": 1.5, "ping": -1.0 }

# --- SCRIPT SETTINGS ---
NEW_REMARK_NAME = "MyGitHubChannel"
OUTPUT_FILE = "working_servers.txt"
MAX_SERVERS_TO_SAVE = 500
NUM_PING_ROUNDS = 3 # Number of times to test servers for stability

# --- HELPER FUNCTIONS ---

def calculate_score(link_data, avg_ping):
    """Calculates a weighted score for a server based on source, age, and ping."""
    source = link_data.get('source', 'unknown')
    timestamp = link_data.get('timestamp', time.time())
    
    source_weight = SOURCE_WEIGHTS.get(source, 1.0)
    
    # Recency score degrades over 24 hours
    age_hours = (time.time() - timestamp) / 3600
    recency_score = max(0, 1 - (age_hours / 24))
    
    # Ping score penalizes higher pings
    ping_score = avg_ping / 1000 # Normalize ping

    final_score = (source_weight * SCORE_WEIGHTS['source'] +
                   recency_score * SCORE_WEIGHTS['recency'] +
                   ping_score * SCORE_WEIGHTS['ping'])
    return final_score


# --- MAIN WORKFLOW ---
async def main():
    all_links_data = {}

    # Load previously found servers to re-test them
    if os.path.exists(OUTPUT_FILE):
        with open(OUTPUT_FILE, 'r') as f:
            for line in f:
                uri = line.strip()
                if not uri: continue
                fingerprint = get_link_fingerprint(uri)
                # Mark as old by setting an old timestamp
                all_links_data[fingerprint] = {'uri': uri, 'source': 'local_file', 'timestamp': time.time() - 86400} 
        print(f"Loaded {len(all_links_data)} unique servers from previous run file.")

    async with aiohttp.ClientSession() as session:
        scrapers_to_run = [
            V2NodesScraper(), V2NodesSubscriptionScraper(), OpenProxyListScraper(),
            GitHubRawScraper(GITHUB_RAW_URLS, PRIVATE_GITHUB_URLS, GITHUB_TOKEN),
            TelegramScraper(TELEGRAM_CHANNEL_URLS),
        ]

        scraper_tasks = [scraper.run(session) for scraper in scrapers_to_run]
        results = await asyncio.gather(*scraper_tasks, return_exceptions=True)
        
        current_time = time.time()
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                print(f"Scraper '{scrapers_to_run[i].name}' failed: {result}")
                continue
            
            # Associate links with their source for scoring
            source_name = scrapers_to_run[i].name 
            for link in result:
                fingerprint = get_link_fingerprint(link)
                # Add new links or update if the new source is better/fresher
                if fingerprint not in all_links_data:
                    all_links_data[fingerprint] = {'uri': link, 'source': source_name, 'timestamp': current_time}

    unique_links_to_test = [data['uri'] for data in all_links_data.values()]
    random.shuffle(unique_links_to_test)
    print(f"\nTotal unique links to test (from scrapers + local file): {len(unique_links_to_test)}")

    # --- Multi-Round Ping Test for Stability ---
    ping_results_aggregator = defaultdict(list)
    alive_links_for_next_round = unique_links_to_test
    
    for i in range(NUM_PING_ROUNDS):
        if not alive_links_for_next_round: break
        print(f"\n--- Starting Ping Round {i + 1}/{NUM_PING_ROUNDS} with {len(alive_links_for_next_round)} servers ---")
        
        categorized = categorize_links(alive_links_for_next_round)
        if not categorized:
            print("No valid links to test in this round.")
            continue
            
        current_round_results = await test_links_ping(categorized)
        
        still_alive_this_round = []
        for protocol, results in current_round_results.items():
            for result in results:
                if result.get("status") == "alive":
                    ping_results_aggregator[result["link"]].append(result["ping_ms"])
                    still_alive_this_round.append(result["link"])
        
        alive_links_for_next_round = still_alive_this_round
        print(f"--- Round {i + 1} complete. {len(alive_links_for_next_round)} servers survived. ---")
        if i < NUM_PING_ROUNDS - 1:
            await asyncio.sleep(2) # Brief pause between rounds

    # --- Final Processing, Scoring, and Saving ---
    print("\nAll ping rounds complete. Calculating final scores...")
    final_servers = []
    for link_uri, pings in ping_results_aggregator.items():
        # Server must have survived all rounds to be considered stable
        if len(pings) == NUM_PING_ROUNDS:
            average_ping = sum(pings) / len(pings)
            fingerprint = get_link_fingerprint(link_uri)
            link_data = all_links_data.get(fingerprint)
            if link_data:
                score = calculate_score(link_data, average_ping)
                final_servers.append({'uri': link_uri, 'avg_ping': average_ping, 'score': score})

    print(f"Found {len(final_servers)} consistently alive (stable) servers.")
    
    # Sort by the calculated score in descending order (higher score is better)
    final_servers.sort(key=lambda x: x['score'], reverse=True)
    
    final_formatted_links = []
    for server_data in final_servers:
        formatted = format_and_replace_remark(
            server_data['uri'], 
            NEW_REMARK_NAME, 
            server_data['avg_ping']
        )
        final_formatted_links.append(formatted)

    links_to_save = final_formatted_links[:MAX_SERVERS_TO_SAVE]
    save_links_to_file(links_to_save, OUTPUT_FILE)
    print(f"\nProcess complete. Saved {len(links_to_save)} best servers to '{OUTPUT_FILE}'.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nProcess interrupted by user.")

