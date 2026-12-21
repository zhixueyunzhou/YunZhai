from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlsplit


def _is_usable_host(host: str | None) -> bool:
    if not host:
        return False
    normalized = host.strip().strip("[]").lower()
    if normalized in {"localhost", "localhost.localdomain"}:
        return False
    try:
        address = ipaddress.ip_address(normalized)
    except ValueError:
        return True
    return not (address.is_loopback or address.is_unspecified)


def detect_lan_ip() -> str | None:
    candidates: list[str] = []

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.settimeout(0.2)
            probe.connect(("8.8.8.8", 80))
            candidates.append(probe.getsockname()[0])
    except OSError:
        pass

    try:
        for result in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            candidates.append(str(result[4][0]))
    except OSError:
        pass

    for candidate in candidates:
        if _is_usable_host(candidate):
            return candidate
    return None


def _endpoint(host: str, port: int | None, scheme: str) -> str:
    formatted_host = f"[{host}]" if ":" in host else host
    if (
        port is None
        or (scheme == "http" and port == 80)
        or (scheme == "https" and port == 443)
    ):
        return f"{scheme}://{formatted_host}"
    return f"{scheme}://{formatted_host}:{port}"


def resolve_public_endpoint(
    *,
    configured_endpoint: str | None,
    request_host: str | None,
    scheme: str,
    detected_lan_ip: str | None = None,
) -> str:
    if configured_endpoint:
        configured = configured_endpoint.strip().rstrip("/")
        if configured.startswith(("http://", "https://")):
            return configured

    normalized_scheme = "https" if scheme.lower().startswith("https") else "http"
    parsed = urlsplit(f"//{request_host}") if request_host else None
    request_hostname = parsed.hostname if parsed else None
    request_port = parsed.port if parsed else None

    if _is_usable_host(request_hostname) and request_host:
        return f"{normalized_scheme}://{request_host.strip().rstrip('/')}"

    lan_ip = detected_lan_ip if detected_lan_ip is not None else detect_lan_ip()
    if _is_usable_host(lan_ip):
        assert lan_ip is not None
        return _endpoint(lan_ip, request_port, normalized_scheme)

    fallback_host = request_hostname or "127.0.0.1"
    return _endpoint(fallback_host, request_port, normalized_scheme)
