"""Input validators for ObjectIds, tags, filenames, and SSRF-safe URLs."""

import ipaddress
import re
import socket
from pathlib import Path
from typing import Iterable
from urllib.parse import urlparse

from bson import ObjectId
from fastapi import HTTPException, status

SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def parse_object_id(value: str, field_name: str = "id") -> ObjectId:
    """Parse a string into a valid BSON ObjectId or raise 400."""
    if not ObjectId.is_valid(value):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {field_name} format.",
        )
    return ObjectId(value)


def normalize_tags(tags: Iterable[str]) -> list[str]:
    """Normalize tags to unique, lowercase, trimmed non-empty strings."""
    seen: set[str] = set()
    cleaned: list[str] = []
    for raw in tags:
        tag = raw.strip().lower()
        if tag and tag not in seen:
            seen.add(tag)
            cleaned.append(tag[:48])
    return cleaned[:25]


def sanitize_filename(filename: str) -> str:
    """Strip directory paths and unsafe characters from an uploaded filename."""
    basename = Path(filename or "document").name
    cleaned = SAFE_FILENAME_RE.sub("_", basename).strip("._")
    return cleaned[:160] or "document"


def _is_forbidden_ip(ip_str: str) -> bool:
    try:
        ip_obj = ipaddress.ip_address(ip_str)
    except ValueError:
        return True
    return (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def validate_public_http_url(raw_url: str, resolve_dns: bool = True) -> str:
    """Validate that a URL is public HTTP/HTTPS and does not target internal/SSRF networks."""
    url = (raw_url or "").strip()
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide a valid http:// or https:// URL.",
        )

    hostname = (parsed.hostname or "").strip().lower()
    if not hostname or hostname in ("localhost", "127.0.0.1", "::1", "0.0.0.0"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Local or private network URLs cannot be fetched.",
        )

    # Check literal IP hostnames immediately
    try:
        ipaddress.ip_address(hostname)
        if _is_forbidden_ip(hostname):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Private or reserved IP addresses are not permitted.",
            )
    except ValueError:
        # Domain name: optionally resolve DNS to guard against internal DNS records
        if resolve_dns:
            try:
                infos = socket.getaddrinfo(hostname, None)
                for info in infos:
                    ip_addr = info[4][0]
                    if _is_forbidden_ip(ip_addr):
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail="Target URL resolves to a restricted network address.",
                        )
            except socket.gaierror as exc:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Target hostname could not be resolved.",
                ) from exc

    return url
