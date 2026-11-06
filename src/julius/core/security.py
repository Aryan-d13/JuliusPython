"""Security Utilities and SSRF Protection for Julius.

Validates remote URLs against Server-Side Request Forgery (SSRF) and provides
centralized sanitization for paths and sensitive credentials in diagnostic logs.
"""

import ipaddress
import re
import socket
import urllib.parse
from typing import Any

from julius.core.logging import get_logger

logger = get_logger("julius.core.security")

# Matches Windows and POSIX absolute filesystem paths
PATH_REGEX = re.compile(r"([A-Za-z]:\\[\w\.\-\\\/]+|/[a-zA-Z0-9_\.\-]+/[a-zA-Z0-9_\.\-\/]+)")

# Prohibited private and metadata hostnames
PROHIBITED_HOSTNAMES = {
    "localhost",
    "metadata.google.internal",
    "instance-data",
}


class SSRFProtectionError(ValueError):
    """Raised when a remote URL targets private, loopback, or metadata services."""


def is_ip_allowed(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """Verifies whether an IP address is a public, routable internet address.

    Rejects private, loopback, link-local, reserved, multicast, or unspecified addresses.
    """
    if ip.is_loopback:
        return False
    if ip.is_private:
        return False
    if ip.is_link_local:
        return False
    if ip.is_multicast:
        return False
    if ip.is_reserved:
        return False
    if ip.is_unspecified:
        return False
    # Check 169.254.169.254 cloud metadata explicitly
    return str(ip) != "169.254.169.254"


def validate_remote_url(url: str, allow_private: bool = False) -> str:
    """Validates remote HTTP/HTTPS URL against SSRF and illegal network endpoints.

    Args:
        url: Remote media URL to validate.
        allow_private: If True, bypasses private IP validation (for local testing only).

    Returns:
        Cleaned, validated URL string.

    Raises:
        SSRFProtectionError: If URL targets private, loopback, or metadata networks.
    """
    clean_url = url.strip()
    parsed = urllib.parse.urlsplit(clean_url)

    # 1. Enforce HTTP/HTTPS scheme
    if parsed.scheme.lower() not in ("http", "https"):
        raise SSRFProtectionError(
            f"Invalid URL scheme '{parsed.scheme}'. Only 'http' and 'https' are allowed."
        )

    hostname = parsed.hostname
    if not hostname:
        raise SSRFProtectionError("URL does not contain a valid hostname.")

    hostname_lower = hostname.lower()

    if allow_private:
        return clean_url

    # 2. Block prohibited hostnames directly
    if hostname_lower in PROHIBITED_HOSTNAMES or hostname_lower.endswith((".localhost", ".local")):
        raise SSRFProtectionError(f"SSRF violation: Hostname '{hostname}' is not permitted.")

    # 3. Check if hostname is an IP literal
    try:
        ip = ipaddress.ip_address(hostname_lower)
        if not is_ip_allowed(ip):
            raise SSRFProtectionError(f"SSRF violation: IP address '{ip}' is private or reserved.")
        return clean_url
    except ValueError:
        pass  # Hostname is a domain name, proceed to DNS resolution

    # 4. Resolve DNS to verify all resolved IPs
    try:
        addr_info = socket.getaddrinfo(
            hostname, parsed.port or (443 if parsed.scheme == "https" else 80)
        )
        resolved_ips: set[str] = {item[4][0] for item in addr_info}
    except socket.gaierror as exc:
        raise SSRFProtectionError(f"Cannot resolve hostname '{hostname}': {exc}") from exc

    for ip_str in resolved_ips:
        try:
            ip = ipaddress.ip_address(ip_str)
            if not is_ip_allowed(ip):
                raise SSRFProtectionError(
                    f"SSRF violation: Hostname '{hostname}' resolves to restricted IP '{ip_str}'."
                )
        except ValueError as exc:
            raise SSRFProtectionError(f"Invalid resolved IP '{ip_str}': {exc}") from exc

    return clean_url


def sanitize_diagnostics(val: Any) -> Any:
    """Recursively masks internal absolute filesystem paths and sensitive tokens."""
    if isinstance(val, str):
        return PATH_REGEX.sub("[sanitized_path]", val)
    if isinstance(val, dict):
        cleaned = {}
        for k, v in val.items():
            if any(secret in k.lower() for secret in ("key", "token", "secret", "password")):
                cleaned[k] = "******"
            else:
                cleaned[k] = sanitize_diagnostics(v)
        return cleaned
    if isinstance(val, list):
        return [sanitize_diagnostics(item) for item in val]
    return val
