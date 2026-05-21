"""Tests for the MiMo client (no real network calls)."""

import pytest

from mimo_commit.mimo_client import MiMoClient, MiMoError


def test_raises_when_api_key_missing() -> None:
    with pytest.raises(MiMoError):
        MiMoClient(api_key="")


def test_constructs_with_defaults() -> None:
    client = MiMoClient(api_key="sk-test-123")
    assert client.api_key == "sk-test-123"
    assert client.base_url.startswith("https://")
    assert client.model.startswith("mimo")


def test_strips_trailing_slash_from_base_url() -> None:
    client = MiMoClient(api_key="sk-test", base_url="https://example.com/v1/")
    assert client.base_url == "https://example.com/v1"
