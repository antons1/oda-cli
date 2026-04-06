import sys

import click
import requests

BASE_URL = "https://oda.com"


def _check_response(resp: requests.Response) -> None:
    """Exit with a clear message if the session has expired or the request failed."""
    if resp.status_code in (401, 403):
        click.echo("Session expired. Run: oda login", err=True)
        sys.exit(1)
    if not resp.ok:
        click.echo(f"Request failed: {resp.status_code}", err=True)
        sys.exit(1)


def _csrftoken(session: requests.Session) -> str:
    token = session.cookies.get("csrftoken", "")
    if not token:
        click.echo("CSRF token missing. Run: oda login", err=True)
        sys.exit(1)
    return token


def search(session: requests.Session, query: str) -> list[dict]:
    """Search Oda for products matching query. Returns normalized product list."""
    resp = session.get(
        f"{BASE_URL}/api/v1/search/mixed/",
        params={"q": query, "type": "product"},
    )
    _check_response(resp)
    data = resp.json()
    return [
        {
            "id": item["attributes"]["id"],
            "type": item["type"],
            "name": item["attributes"].get("full_name", ""),
            "price": item["attributes"].get("gross_price"),
            "unit_price": item["attributes"].get("gross_unit_price"),
            "unit": item["attributes"].get("unit_price_quantity_abbreviation"),
        }
        for item in data.get("items", [])
    ]


def get_cart(session: requests.Session) -> list[dict]:
    """Return current cart items as a normalized list."""
    resp = session.get(
        f"{BASE_URL}/api/v1/cart/",
        params={"group-by": "recipes"},
    )
    _check_response(resp)
    data = resp.json()
    raw_items = [
        item
        for group in data.get("groups", [])
        for item in group.get("items", [])
    ]
    return [
        {
            "product_id": item["product"]["id"],
            "name": item["product"].get("full_name", ""),
            "quantity": item["quantity"],
            "price": item.get("display_price_total"),
        }
        for item in raw_items
    ]


def add_to_cart(session: requests.Session, product_id: int) -> None:
    """Add one unit of product_id to the cart."""
    # Note: POST uses group_by (underscore); GET /cart/ uses group-by (hyphen) — both are
    # intentional, matching the actual Oda frontend API parameters.
    resp = session.post(
        f"{BASE_URL}/api/v1/cart/items/",
        params={"group_by": "recipes"},
        json={"items": [{"product_id": product_id, "quantity": 1}]},
        headers={
            "x-csrftoken": _csrftoken(session),
            "referer": f"{BASE_URL}/no/",
            "origin": BASE_URL,
        },
    )
    _check_response(resp)


def remove_from_cart(session: requests.Session, product_id: int) -> None:
    """Remove all units of product_id from the cart.

    Fetches the current cart to determine quantity, then sends a negative delta.
    No-op if the product is not in the cart.
    """
    items = get_cart(session)
    match = next((i for i in items if i["product_id"] == product_id), None)
    if match is None:
        return

    resp = session.post(
        f"{BASE_URL}/api/v1/cart/items/",
        params={"group_by": "recipes"},
        json={"items": [{"product_id": product_id, "quantity": -match["quantity"]}]},
        headers={
            "x-csrftoken": _csrftoken(session),
            "referer": f"{BASE_URL}/no/",
            "origin": BASE_URL,
        },
    )
    _check_response(resp)
