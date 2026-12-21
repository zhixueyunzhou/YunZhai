from __future__ import annotations

import pytest

from app.utils.runtime import resolve_public_endpoint


def test_runtime_prefers_configured_public_endpoint() -> None:
    assert (
        resolve_public_endpoint(
            configured_endpoint="http://192.168.31.241:8000/",
            request_host="127.0.0.1:5173",
            scheme="http",
            detected_lan_ip="192.168.31.50",
        )
        == "http://192.168.31.241:8000"
    )


def test_runtime_keeps_non_loopback_request_host() -> None:
    assert (
        resolve_public_endpoint(
            configured_endpoint=None,
            request_host="192.168.31.241:8000",
            scheme="http",
            detected_lan_ip="10.0.0.2",
        )
        == "http://192.168.31.241:8000"
    )


def test_runtime_replaces_loopback_host_with_lan_ip() -> None:
    assert (
        resolve_public_endpoint(
            configured_endpoint=None,
            request_host="127.0.0.1:8000",
            scheme="http",
            detected_lan_ip="192.168.31.50",
        )
        == "http://192.168.31.50:8000"
    )


def test_runtime_replaces_localhost_with_lan_ip() -> None:
    assert (
        resolve_public_endpoint(
            configured_endpoint=None,
            request_host="localhost:8000",
            scheme="http",
            detected_lan_ip="192.168.31.50",
        )
        == "http://192.168.31.50:8000"
    )


@pytest.mark.parametrize("host", ["0.0.0.0:8000", "[::]:8000"])
def test_runtime_replaces_unspecified_bind_address(host: str) -> None:
    assert (
        resolve_public_endpoint(
            configured_endpoint=None,
            request_host=host,
            scheme="http",
            detected_lan_ip="192.168.31.50",
        )
        == "http://192.168.31.50:8000"
    )

