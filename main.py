import asyncio
import time
import os
import aiohttp

# --- Import project modules ---
import config
from scrapers import (
    V2NodesScraper, 
    V2NodesSubscriptionScraper, 
    GitHubRawScraper, 
    TelegramScraper,
    OpenProxyListScraper
)
from tester import test_links_ping
from utils import get_link_fingerprint, categorize_links, format_and_replace_remark, save_links_to_file

# --- Main Application Logic ---
async def main():
    # A dictionary to hold all unique links found during all scraping cycles.
    # Structure: { "fingerprint": {"uri": link, "source": source_url}, ... }
    all_found_links = {}

    # --- Initialize Scrapers based on config.py ---
    scrapers = []
    scrapers.append(TelegramScraper(config.HIGH_PRIORITY_TELEGRAM_URLS))
    scrapers.append(TelegramScraper(config.STANDARD_SOURCES_CONFIG["telegram_urls"]))
    github_token = os.getenv('V2RAY_TOKEN')
    scrapers.append(GitHubRawScraper(
        public_urls=config.STANDARD_SOURCES_CONFIG["github_urls"],
        private_urls=config.PRIVATE_GITHUB_URLS,
        token=github_token
    ))
    available_scrapers = {"V2NodesScraper": V2NodesScraper, "V2NodesSubscriptionScraper": V2NodesSubscriptionScraper, "OpenProxyListScraper": OpenProxyListScraper}
    for name in config.STANDARD_SOURCES_CONFIG["other_scrapers"]:
        if name in available_scrapers:
            scrapers.append(available_scrapers[name]())

    # --- Scraping Cycles ---
    for i in range(config.SCRAPE_CYCLES):
        print(f"\n--- Starting Scraping Cycle {i + 1}/{config.SCRAPE_CYCLES} ---")
        
        async with aiohttp.ClientSession() as session:
            tasks = [scraper.run(session) for scraper in scrapers]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            cycle_links_found = 0
            for scraper_result in results:
                if isinstance(scraper_result, list):
                    for link, source_url in scraper_result:
                        fingerprint = get_link_fingerprint(link)
                        if fingerprint not in all_found_links:
                            all_found_links[fingerprint] = {"uri": link, "source": source_url}
                            cycle_links_found += 1
        
        print(f"Cycle {i + 1} complete. Found {cycle_links_found} new unique links.")
        print(f"Total unique links gathered so far: {len(all_found_links)}")

        if i < config.SCRAPE_CYCLES - 1:
            print(f"Waiting for {config.CYCLE_INTERVAL_SECONDS} seconds before next cycle...")
            await asyncio.sleep(config.CYCLE_INTERVAL_SECONDS)

    # --- Testing Phase ---
    links_to_test = [data['uri'] for data in all_found_links.values()]
    if not links_to_test:
        print("\nNo links found to test. Exiting.")
        return

    print(f"\n--- All scraping cycles complete. Testing {len(links_to_test)} total unique links. ---")
    categorized = categorize_links(links_to_test)
    test_results = await test_links_ping(
        categorized, 
        max_workers=config.TESTER_WORKER_COUNT, 
        timeout=config.LINK_TEST_TIMEOUT
    )

    # --- Processing and Saving ---
    alive_servers = []
    for protocol, results in test_results.items():
        for result in results:
            if result.get("status") == "alive":
                fingerprint = get_link_fingerprint(result["link"])
                source_info = all_found_links.get(fingerprint)
                if source_info:
                    alive_servers.append({
                        "uri": result["link"],
                        "ping": result["ping_ms"],
                        "source": source_info["source"]
                    })

    print(f"\n--- Test complete. Found {len(alive_servers)} alive servers. ---")
    
    high_priority_links = []
    standard_links = []
    for server in alive_servers:
        if server['source'] in config.HIGH_PRIORITY_TELEGRAM_URLS or server['source'] in config.PRIVATE_GITHUB_URLS:
            high_priority_links.append(server)
        else:
            standard_links.append(server)
            
    print(f"Found {len(high_priority_links)} alive links from high-priority sources.")
    print(f"Found {len(standard_links)} alive links from standard sources.")

    standard_links.sort(key=lambda x: x['ping'])
    
    final_servers = high_priority_links + standard_links[:config.STANDARD_SOURCES_CONFIG['limit']]
    final_servers.sort(key=lambda x: x['ping'])
    
    final_formatted_links = [format_and_replace_remark(s['uri'], "MyChannel", s['ping']) for s in final_servers]

    save_links_to_file(final_formatted_links, "working_servers.txt")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nProcess interrupted by user.")

