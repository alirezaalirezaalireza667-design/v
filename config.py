# config.py

# --- Main Control ---
# The number of times the script will scrape all sources in a single GitHub Action run.
# Increasing this number will gather more links from fast channels, but increase runtime.
SCRAPE_CYCLES = 4

# The delay in seconds between each scraping cycle. This gives channels time to post new links.
CYCLE_INTERVAL_SECONDS = 75 # 1 minute 15 seconds

# --- Worker & Testing Configuration ---
# Number of concurrent workers to test links. 
# GitHub Action runners are powerful, so a high number is good.
TESTER_WORKER_COUNT = 200

# Timeout in seconds for each link test.
LINK_TEST_TIMEOUT = 8

# --- Source Configuration ---

# HIGH-PRIORITY TELEGRAM CHANNELS
# For these channels, ALL links that are found to be alive will be kept.
# Ideal for high-quality, trusted channels.
HIGH_PRIORITY_TELEGRAM_URLS = [
    "https://t.me/s/v2ray_configs_pool",
    "https://t.me/s/ConfigsHubPlus"
    # Add other trusted, high-frequency channels here
]

# STANDARD SOURCES
# For these sources, only the most recent X links that are found to be alive will be kept.
# This is useful for preventing the list from being flooded by lower-quality or older servers.
STANDARD_SOURCES_CONFIG = {
    "telegram_urls": [
        "https://t.me/s/DirectVPN", 
        "https://t.me/s/FreeV2rays", 
        "https://t.me/s/v2ray_outlineir",
        "https://t.me/s/VlessConfig", 
        "https://t.me/s/ConfigsHUB", 
        "https://t.me/s/PrivateVPNs",
      "https://t.me/s/v2ray_configs_pool",
      "https://t.me/s/v2nodes"
    ],
    "github_urls": [
        "https://raw.githubusercontent.com/V2RAYCONFIGSPOOL/V2RAY_SUB/main/v2ray_configs.txt",
        "https://raw.githubusercontent.com/mahdibland/V2RayAggregator/master/sub/sub_merge.txt",
      "https://raw.githubusercontent.com/STR97/STRUGOV/refs/heads/main/STR.BYPASS#STR.BYPASS%F0%9F%91%BE",
      "https://raw.githubusercontent.com/VpnforWindowsSub/configs/master/Eternity"
      
    ],
    "other_scrapers": [
        "V2NodesScraper",
        "V2NodesSubscriptionScraper",
        "OpenProxyListScraper"
    ],
    "limit": 300 # Keep the last 300 alive links from all these standard sources combined.
}

# --- Private Repository Sources (Optional) ---
# Add raw GitHub URLs from your private repositories here.
# These are treated as high-priority sources.
# Requires a GITHUB_TOKEN to be set in your environment.
PRIVATE_GITHUB_URLS = [
    # "https://raw.githubusercontent.com/your-user/your-private-repo/main/links.txt"
]

