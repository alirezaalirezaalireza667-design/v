import json
import base64
from urllib.parse import urlparse, urlunparse, unquote, quote
import re

def get_link_fingerprint(uri):
    """
    Creates a simplified, unique identifier for a server configuration
    to filter out logical duplicates even if the remarks are different.
    """
    try:
        if uri.startswith("vmess://"):
            # For vmess, the core config is Base64 encoded. We decode it.
            encoded_part = uri.split('://', 1)[1]
            padded_part = encoded_part + '=' * (-len(encoded_part) % 4)
            config_str = base64.b64decode(padded_part).decode('utf-8', errors='ignore')
            config = json.loads(config_str)
            # Uniqueness is based on address, port, and user ID.
            return f"vmess_{config.get('add')}_{config.get('port')}_{config.get('id')}"
        else:
            # For vless, trojan, ss, uniqueness is based on user, host, and port.
            parsed = urlparse(uri)
            return f"{parsed.scheme}_{parsed.username}@{parsed.hostname}:{parsed.port}"
    except Exception:
        # If parsing fails for any reason, use the full URI as a fallback fingerprint.
        return uri

def categorize_links(links):
    """
    Groups a list of V2Ray links into a dictionary by their protocol (scheme).
    """
    categorized = {}
    for link in links:
        try:
            protocol = urlparse(link).scheme
            if protocol:
                if protocol not in categorized:
                    categorized[protocol] = []
                categorized[protocol].append(link)
        except (ValueError, IndexError):
            # Ignore malformed links that can't be parsed
            continue
    return categorized

def format_and_replace_remark(link, new_name, ping):
    """
    Updates the remark/fragment of a V2Ray link to a new name and appends
    the ping. Handles different link protocols correctly.
    """
    ping_str = f"| Ping: {ping}ms"
    try:
        if link.startswith("vmess://"):
            encoded_part = link.split('://', 1)[1]
            padded_part = encoded_part + '=' * (-len(encoded_part) % 4)
            config_str = base64.b64decode(padded_part).decode('utf-8', errors='ignore')
            config = json.loads(config_str)
            # Replace the 'ps' (remark) field
            config['ps'] = f"{new_name} {ping_str}"
            new_json_str = json.dumps(config, separators=(',', ':'))
            new_encoded_part = base64.b64encode(new_json_str.encode('utf-8')).decode('utf-8').rstrip("=")
            return f"vmess://{new_encoded_part}"
        else:
            # For other protocols, the remark is in the URL fragment part.
            parsed = urlparse(link)
            # Create a new fragment with the desired name and ping.
            new_fragment = f"{new_name} {ping_str}"
            # Reconstruct the URL with the new fragment, ensuring it's URL-encoded.
            new_parts = parsed._replace(fragment=quote(new_fragment))
            return urlunparse(new_parts)
    except Exception:
        # If formatting fails, return the original link to avoid data loss.
        return link

def save_links_to_file(links, filename):
    """Saves a list of links to a specified file, one link per line."""
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            f.write('\n'.join(links))
        print(f"Successfully saved {len(links)} links to {filename}")
    except IOError as e:
        print(f"Error: Could not write to file {filename}. Reason: {e}")

