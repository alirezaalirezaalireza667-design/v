import re
import json
import base64
from urllib.parse import urlparse, urlunparse, unquote, quote
from collections import defaultdict

def get_link_fingerprint(uri):
    """Creates a unique but consistent identifier for a server to filter duplicates."""
    try:
        if uri.startswith("vmess://"):
            encoded_part = uri.split('://', 1)[1]
            padded_encoded_part = encoded_part + '=' * (-len(encoded_part) % 4)
            config_str = base64.b64decode(padded_encoded_part).decode('utf-8', errors='ignore')
            config = json.loads(config_str)
            return f"vmess_{config.get('add')}_{config.get('port')}_{config.get('id')}"
        else:
            parsed = urlparse(uri)
            return f"{parsed.scheme}_{parsed.hostname}_{parsed.port}_{parsed.username}"
    except Exception:
        return uri

def categorize_links(links):
    """Categorizes a list of links by their protocol (scheme)."""
    categorized = defaultdict(list)
    for link in links:
        try:
            protocol = urlparse(link).scheme
            if protocol in ['vless', 'vmess', 'trojan', 'ss']:
                categorized[protocol].append(link)
        except Exception as e:
            print(f"Could not parse protocol for link: {link[:50]}... Error: {e}")
    return categorized

def format_and_replace_remark(link, new_channel_name, avg_ping_ms=None):
    """
    Updates the remark of a V2Ray link, adds ping, and cleans up old channel names.
    """
    if link.startswith("vmess://"):
        return format_vmess_remark(link, new_channel_name)
    
    try:
        parsed = urlparse(link)
        remark = unquote(parsed.fragment)
        
        # More comprehensive list of patterns to replace
        replacements = {
            "v2ray_configs_pool": "", "@v2ray_configs_pool": "",
            "t.me/ConfigsHub": "", "ConfigsHub": "",
            "t.me/PrivateVPNs": "", "VlessConfig": "",
            "freenet4iran": "", "DirectVPN": "", "FreeV2rays": ""
        }
        for old, new in replacements.items():
            remark = remark.replace(old, new)

        # Clean up any remaining artifacts like multiple spaces or empty brackets
        remark = re.sub(r'\s+', ' ', remark).strip()
        remark = re.sub(r'\[\s*\]', '', remark).strip()
        
        # Add ping info if available
        ping_str = ""
        if avg_ping_ms is not None:
            # Remove old ping info first
            remark = re.sub(r'([🅿️🎯\s]*ping:[\d\.]*ms)', '', remark, flags=re.IGNORECASE).strip()
            remark = re.sub(r'([️\s]*[\d\.]*ms)', '', remark).strip()
            ping_str = f" 🎯ping:{avg_ping_ms:.0f}ms"

        # Construct the final remark
        final_remark = f"@{new_channel_name}{ping_str} {remark}"
        
        # Rebuild the URL with the new, clean fragment
        new_parts = parsed._replace(fragment=quote(final_remark.strip()))
        return urlunparse(new_parts)

    except Exception:
        return link

def format_vmess_remark(link, new_channel_name):
    """Specifically updates the 'ps' (remark) field within a vmess link's JSON config."""
    try:
        encoded_part = link.split('://', 1)[1]
        padded_encoded_part = encoded_part + '=' * (-len(encoded_part) % 4)
        config_str = base64.b64decode(padded_encoded_part).decode('utf-8', errors='ignore')
        config = json.loads(config_str)
        
        # Set a clean, new remark
        config['ps'] = f"@{new_channel_name}"
        
        new_json_str = json.dumps(config, separators=(',', ':'))
        new_encoded_part = base64.b64encode(new_json_str.encode('utf-8')).decode('utf-8').rstrip("=")
        
        return f"vmess://{new_encoded_part}"
    except Exception:
        return link

def save_links_to_file(links, filename):
    """Saves a list of links to a file, overwriting the existing file."""
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            for link in links:
                f.write(link + '\n')
        print(f"Successfully saved {len(links)} links to {filename}")
    except IOError as e:
        print(f"Error saving links to {filename}: {e}")

