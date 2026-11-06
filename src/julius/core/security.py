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


# ---------------------------------------------------------------------------
# Password Hashing & JWT Authentication Utilities
# ---------------------------------------------------------------------------

from datetime import UTC, datetime, timedelta
import bcrypt
import jwt


def hash_password(plain_password: str) -> str:
    """Hashes a plain-text password using salted bcrypt."""
    pw_bytes = plain_password.encode("utf-8")
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(pw_bytes, salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifies a plain-text password against a salted bcrypt hash."""
    try:
        pw_bytes = plain_password.encode("utf-8")
        hash_bytes = hashed_password.encode("utf-8")
        return bcrypt.checkpw(pw_bytes, hash_bytes)
    except Exception:
        return False


def create_access_token(
    data: dict[str, Any],
    secret_key: str,
    algorithm: str = "HS256",
    expires_delta: timedelta | None = None,
) -> str:
    """Encodes a signed JWT access token with an expiration timestamp."""
    to_encode = data.copy()
    now = datetime.now(UTC)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(days=7)
    to_encode.update({"iat": now, "exp": expire})
    return jwt.encode(to_encode, secret_key, algorithm=algorithm)


def decode_access_token(
    token: str,
    secret_key: str,
    algorithms: list[str] | None = None,
) -> dict[str, Any] | None:
    """Decodes and validates a signed JWT token.
    
    Returns payload dict if valid, or None if expired or tampered with.
    """
    if algorithms is None:
        algorithms = ["HS256"]
    try:
        payload = jwt.decode(token, secret_key, algorithms=algorithms)
        return payload
    except jwt.PyJWTError as exc:
        logger.debug("jwt_decode_failed", error=str(exc))
        return None


def create_action_token(
    user_id: str,
    secret_key: str,
    purpose: str,
    expires_delta: timedelta | None = None,
) -> str:
    """Creates a short-lived token for email verification or password reset."""
    if expires_delta is None:
        expires_delta = timedelta(hours=24)
    data = {"sub": user_id, "purpose": purpose}
    return create_access_token(data=data, secret_key=secret_key, expires_delta=expires_delta)


def verify_action_token(
    token: str,
    secret_key: str,
    expected_purpose: str,
) -> str | None:
    """Verifies an action token and returns the user_id if valid."""
    payload = decode_access_token(token, secret_key)
    if not payload:
        return None
    if payload.get("purpose") != expected_purpose:
        return None
    user_id = payload.get("sub")
    if not isinstance(user_id, str):
        return None
    return user_id

