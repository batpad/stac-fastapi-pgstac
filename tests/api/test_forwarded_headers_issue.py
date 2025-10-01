"""
Tests for the forwarded headers issue described in the GitHub issue.

These tests demonstrate the incorrect behavior described in the issue:
1. Mixing values from different header sources (Forwarded + Host)
2. Ignoring X-Forwarded-For headers while honoring X-Forwarded-Proto
"""

import pytest
from starlette.testclient import TestClient


@pytest.mark.asyncio
async def test_forwarded_header_with_host_header_mixing_issue(
    load_test_data, app_client, load_test_collection
):
    """
    Test Case 1: With Forwarded header + Host header
    
    Request headers:
    - Host: stac-internal-url:8080
    - Forwarded: for=proxy.example.com;proto=https;host=proxy.example.com
    
    ACTUAL behavior (incorrect):
    - https://proxy.example.com:8080/collections
    - Takes hostname from Forwarded header but port from Host header
    
    EXPECTED behavior (correct):
    - https://proxy.example.com/collections
    - Should use values from Forwarded header only, no port mixing
    """
    coll = load_test_collection
    item = load_test_data("test_item.json")
    await app_client.post(f"/collections/{coll['id']}/items", json=item)
    
    response = await app_client.get(
        "/collections",
        headers={
            "Host": "stac-internal-url:8080",
            "Forwarded": "for=proxy.example.com;proto=https;host=proxy.example.com",
        },
    )
    
    response_json = response.json()
    
    # This test should FAIL initially, demonstrating the bug
    for link in response_json.get("links", []):
        href = link["href"]
        # Expected behavior: should NOT have port from Host header mixed in
        assert not href.startswith("https://proxy.example.com:8080/"), \
            f"URL incorrectly mixes Forwarded hostname with Host port: {href}"
        # Expected behavior: should use only Forwarded header values
        assert href.startswith("https://proxy.example.com/"), \
            f"URL should use only Forwarded header values: {href}"


@pytest.mark.asyncio 
async def test_x_forwarded_headers_ignored_issue(
    load_test_data, app_client, load_test_collection
):
    """
    Test Case 2: With X-Forwarded-* headers only
    
    Request headers:
    - Host: stac-internal-url:8080
    - X-Forwarded-For: proxy.example.com
    - X-Forwarded-Proto: https
    
    ACTUAL behavior (incorrect):
    - https://stac-internal-url:8080/collections
    - Ignores X-Forwarded-For but honors X-Forwarded-Proto
    
    EXPECTED behavior (correct):
    - https://proxy.example.com/collections
    - Should use X-Forwarded-For for hostname and X-Forwarded-Proto for scheme
    """
    coll = load_test_collection
    item = load_test_data("test_item.json")
    await app_client.post(f"/collections/{coll['id']}/items", json=item)
    
    response = await app_client.get(
        "/collections", 
        headers={
            "Host": "stac-internal-url:8080",
            "X-Forwarded-For": "proxy.example.com",
            "X-Forwarded-Proto": "https",
        },
    )
    
    response_json = response.json()
    
    # This test should FAIL initially, demonstrating the bug
    for link in response_json.get("links", []):
        href = link["href"]
        # Expected behavior: should NOT use Host header hostname when X-Forwarded-For is present
        assert not href.startswith("https://stac-internal-url:8080/"), \
            f"URL incorrectly ignores X-Forwarded-For header: {href}"
        # Expected behavior: should use X-Forwarded-For for hostname
        assert href.startswith("https://proxy.example.com/"), \
            f"URL should use X-Forwarded-For header for hostname: {href}"


@pytest.mark.asyncio
async def test_search_forwarded_header_with_host_mixing_issue(
    load_test_data, app_client, load_test_collection
):
    """
    Test the same issue but on search endpoint to demonstrate it affects multiple endpoints.
    """
    coll = load_test_collection
    item = load_test_data("test_item.json")
    await app_client.post(f"/collections/{coll['id']}/items", json=item)
    
    resp = await app_client.post(
        "/search",
        json={"collections": [item["collection"]]},
        headers={
            "Host": "stac-internal-url:8080", 
            "Forwarded": "for=proxy.example.com;proto=https;host=proxy.example.com",
        },
    )
    
    response_json = resp.json()
    
    # Check both search response links and feature links
    all_links = response_json.get("links", [])
    for feature in response_json.get("features", []):
        all_links.extend(feature.get("links", []))
    
    for link in all_links:
        href = link["href"]
        # Expected behavior: should NOT mix Forwarded hostname with Host port
        assert not href.startswith("https://proxy.example.com:8080/"), \
            f"Search URL incorrectly mixes Forwarded hostname with Host port: {href}"
        # Expected behavior: should use only Forwarded header values
        assert href.startswith("https://proxy.example.com/"), \
            f"Search URL should use only Forwarded header values: {href}"


@pytest.mark.asyncio
async def test_search_x_forwarded_headers_ignored_issue(
    load_test_data, app_client, load_test_collection
):
    """
    Test the X-Forwarded-* issue on search endpoint.
    """
    coll = load_test_collection
    item = load_test_data("test_item.json")
    await app_client.post(f"/collections/{coll['id']}/items", json=item)
    
    resp = await app_client.post(
        "/search",
        json={"collections": [item["collection"]]},
        headers={
            "Host": "stac-internal-url:8080",
            "X-Forwarded-For": "proxy.example.com", 
            "X-Forwarded-Proto": "https",
        },
    )
    
    response_json = resp.json()
    
    # Check both search response links and feature links
    all_links = response_json.get("links", [])
    for feature in response_json.get("features", []):
        all_links.extend(feature.get("links", []))
    
    for link in all_links:
        href = link["href"]
        # Expected behavior: should NOT ignore X-Forwarded-For
        assert not href.startswith("https://stac-internal-url:8080/"), \
            f"Search URL incorrectly ignores X-Forwarded-For header: {href}"
        # Expected behavior: should use X-Forwarded-For for hostname
        assert href.startswith("https://proxy.example.com/"), \
            f"Search URL should use X-Forwarded-For header for hostname: {href}"