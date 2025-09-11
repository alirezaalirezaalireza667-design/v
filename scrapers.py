import requests
from bs4 import BeautifulSoup
import base64
import asyncio
import aiohttp

# A base class for all scrapers to inherit from, promoting a consistent interface.
class Scraper:
    def __init__(self, name):
        self.name = name
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }

    async def run(self, session):
        raise NotImplementedError("Each scraper must implement the 'run' method.")

    def _extract_links_from_text(self, text):
        """Extracts V2Ray links from a block of text."""
        links = []
        for line in text.strip().splitlines():
            line = line.strip()
            if line.startswith(('vless://', 'vmess://', 'trojan://', 'ss://')):
                links.append(line)
        return links

# Scraper for V2Nodes.com individual server pages.
class V2NodesScraper(Scraper):
    def __init__(self):
        super().__init__("V2Nodes")
        self.base_url = "https://v2nodes.com/"

    async def run(self, session):
        print(f"[{self.name}] Starting scrape...")
        server_links = await self._scrape_main_page(session)
        if not server_links:
            return []
        
        tasks = [self._scrape_server_page(session, link) for link in server_links]
        results = await asyncio.gather(*tasks)
        
        all_links = [link for sublist in results for link in sublist]
        print(f"[{self.name}] Finished. Found {len(all_links)} links.")
        return all_links

    async def _scrape_main_page(self, session):
        try:
            async with session.get(self.base_url, headers=self.headers, timeout=15) as response:
                response.raise_for_status()
                text = await response.text()
                soup = BeautifulSoup(text, 'html.parser')
                
                server_links = []
                for a_tag in soup.select('#serversList a[href*="/servers/"]'):
                    relative_path = a_tag['href']
                    full_url = self.base_url.rstrip('/') + relative_path
                    server_links.append(full_url)
                return server_links
        except Exception as e:
            print(f"[{self.name}] Error fetching main page: {e}")
            return []

    async def _scrape_server_page(self, session, url):
        try:
            async with session.get(url, headers=self.headers, timeout=15) as response:
                response.raise_for_status()
                text = await response.text()
                soup = BeautifulSoup(text, 'html.parser')
                
                vless_textarea = soup.find('textarea')
                if vless_textarea:
                    return self._extract_links_from_text(vless_textarea.text)
                return []
        except Exception as e:
            print(f"[{self.name}] Error fetching server page {url}: {e}")
            return []

# Scraper for V2Nodes subscription link.
class V2NodesSubscriptionScraper(Scraper):
    def __init__(self):
        super().__init__("V2NodesSubscription")
        self.base_url = "https://www.v2nodes.com/"

    async def run(self, session):
        print(f"[{self.name}] Starting scrape...")
        subscription_url = await self._get_subscription_link(session)
        if not subscription_url:
            print(f"[{self.name}] Could not find subscription link.")
            return []

        try:
            async with session.get(subscription_url, headers=self.headers, timeout=20) as response:
                response.raise_for_status()
                content = await response.text()
                decoded_bytes = base64.b64decode(content.strip())
                decoded_string = decoded_bytes.decode('utf-8')
                links = self._extract_links_from_text(decoded_string)
                print(f"[{self.name}] Finished. Found {len(links)} links.")
                return links
        except Exception as e:
            print(f"[{self.name}] Error fetching or decoding subscription content: {e}")
            return []

    async def _get_subscription_link(self, session):
        try:
            async with session.get(self.base_url, headers=self.headers, timeout=15) as response:
                response.raise_for_status()
                text = await response.text()
                soup = BeautifulSoup(text, 'html.parser')
                
                sub_input = soup.find('input', {'id': 'subscription'})
                if sub_input and 'value' in sub_input.attrs:
                    return sub_input['value']
                return None
        except Exception as e:
            print(f"[{self.name}] Error getting subscription link from main page: {e}")
            return None
            
# Scraper for raw text files from GitHub.
class GitHubRawScraper(Scraper):
    def __init__(self, urls, private_urls=None, token=None):
        super().__init__("GitHubRaw")
        self.urls = urls
        self.private_urls = private_urls or []
        if token:
            self.headers['Authorization'] = f'token {token}'

    async def run(self, session):
        print(f"[{self.name}] Starting scrape...")
        public_tasks = [self._fetch_raw_url(session, url) for url in self.urls]
        private_tasks = [self._fetch_raw_url(session, url, is_private=True) for url in self.private_urls]
        
        results = await asyncio.gather(*(public_tasks + private_tasks))
        
        all_links = [link for sublist in results for link in sublist]
        print(f"[{self.name}] Finished. Found {len(all_links)} links.")
        return all_links

    async def _fetch_raw_url(self, session, url, is_private=False):
        try:
            # Use specific headers for private repos if a token was provided
            headers = self.headers if is_private else {k: v for k, v in self.headers.items() if k != 'Authorization'}
            async with session.get(url, headers=headers, timeout=20) as response:
                response.raise_for_status()
                text = await response.text()
                return self._extract_links_from_text(text)
        except Exception as e:
            print(f"[{self.name}] Error fetching GitHub URL {url}: {e}")
            return []

# Scraper for Telegram channels.
class TelegramScraper(Scraper):
    def __init__(self, channel_urls):
        super().__init__("Telegram")
        self.channel_urls = channel_urls

    async def run(self, session):
        print(f"[{self.name}] Starting scrape...")
        tasks = [self._scrape_channel(session, url) for url in self.channel_urls]
        results = await asyncio.gather(*tasks)

        all_links = [link for sublist in results for link in sublist]
        print(f"[{self.name}] Finished. Found {len(all_links)} links.")
        return all_links

    async def _scrape_channel(self, session, url):
        try:
            async with session.get(url, headers=self.headers, timeout=20) as response:
                response.raise_for_status()
                text = await response.text()
                soup = BeautifulSoup(text, 'html.parser')
                
                links = []
                message_containers = soup.select('div.tgme_widget_message_text')
                for container in message_containers:
                    code_tags = container.select('pre, code')
                    if code_tags:
                        for tag in code_tags:
                            links.extend(self._extract_links_from_text(tag.get_text()))
                    else:
                        links.extend(self._extract_links_from_text(container.get_text()))
                return links
        except Exception as e:
            print(f"[{self.name}] Error scraping Telegram channel {url}: {e}")
            return []

# Scraper for OpenProxyList.com.
class OpenProxyListScraper(Scraper):
    def __init__(self):
        super().__init__("OpenProxyList")
        self.base_url = "https://openproxylist.com/v2ray/"

    async def run(self, session):
        print(f"[{self.name}] Starting scrape...")
        page_content = await self._scrape_main_page(session)
        if not page_content:
            return []

        soup = BeautifulSoup(page_content, 'html.parser')
        tasks = []

        raw_list_tag = soup.find('a', text='Raw List')
        if raw_list_tag and raw_list_tag.get('href'):
            tasks.append(self._fetch_content(session, raw_list_tag['href']))

        sub_list_tag = soup.find('a', text='V2Ray Subscription')
        if sub_list_tag and sub_list_tag.get('href'):
            tasks.append(self._fetch_content(session, sub_list_tag['href']))

        results = await asyncio.gather(*tasks)
        all_links = [link for sublist in results for link in sublist]
        print(f"[{self.name}] Finished. Found {len(all_links)} links.")
        return all_links

    async def _scrape_main_page(self, session):
        try:
            async with session.get(self.base_url, headers=self.headers, timeout=15) as response:
                response.raise_for_status()
                return await response.text()
        except Exception as e:
            print(f"[{self.name}] Error fetching main page: {e}")
            return None

    async def _fetch_content(self, session, url):
        try:
            async with session.get(url, headers=self.headers, timeout=20) as response:
                response.raise_for_status()
                text = await response.text()
                return self._extract_links_from_text(text)
        except Exception as e:
            print(f"[{self.name}] Error fetching content from {url}: {e}")
            return []

