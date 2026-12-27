import re
import sys
from datetime import date
from urllib.parse import urlparse, parse_qs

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


def _require_login(session: requests.Session) -> None:
    """Exit unless Oda recognises the session as logged in.

    Oda serves the cart endpoints to anonymous and expired sessions too: they
    answer 200 with an empty cart. The orders list requires login, so it is
    used to tell the two apart.
    """
    _check_response(session.get(f"{BASE_URL}/api/v1/orders/"))


def _csrftoken(session: requests.Session) -> str:
    token = session.cookies.get("csrftoken", "")
    if not token:
        click.echo("CSRF token missing. Run: oda login", err=True)
        sys.exit(1)
    return token


def _normalize_product(p: dict) -> dict:
    """Normalize a product dict (either from attributes or direct product fields)."""
    availability = p.get("availability") or {}
    return {
        "id": p["id"],
        "name": p.get("full_name", ""),
        "price": p.get("gross_price"),
        "unit_price": p.get("gross_unit_price"),
        "unit": p.get("unit_price_quantity_abbreviation"),
        "availability": availability.get("code", ""),
    }


def search(session: requests.Session, query: str) -> list[dict]:
    """Search Oda for products matching query. Returns normalized product list."""
    resp = session.get(
        f"{BASE_URL}/api/v1/search/mixed/",
        params={"q": query, "type": "product"},
    )
    _check_response(resp)
    return [_normalize_product(item["attributes"]) for item in resp.json().get("items", [])]


def get_recommended(session: requests.Session) -> list[dict]:
    """Return 'Ditt Oda' product groups (likely-to-buy and most-purchased)."""
    resp = session.get(f"{BASE_URL}/api/v1/products/recommended/")
    if resp.status_code == 404:
        # The 404 has only been observed anonymously, so the request is still
        # made. A dead session must be reported as such, not as a missing
        # endpoint.
        _require_login(session)
        click.echo(
            "Oda no longer offers the recommended products endpoint, "
            "so 'oda recommended' does not work.",
            err=True,
        )
        sys.exit(1)
    _check_response(resp)
    return [
        {
            "group_id": group["id"],
            "group_title": group["title"],
            "products": [_normalize_product(p) for p in group.get("products", [])],
        }
        for group in resp.json().get("groups", [])
    ]


def get_bonus(session: requests.Session) -> list[dict]:
    """Return products currently giving 10% bonus."""
    resp = session.get(
        f"{BASE_URL}/api/v1/search/mixed/",
        params={"q": "", "type": "product", "bonus": "true"},
    )
    _check_response(resp)
    return [_normalize_product(item["attributes"]) for item in resp.json().get("items", [])]


def get_offers(session: requests.Session) -> list[dict]:
    """Return products currently on sale, with deal description."""
    resp = session.get(
        f"{BASE_URL}/api/v1/search/mixed/",
        params={"q": "", "type": "product", "on_sale": "true"},
    )
    _check_response(resp)
    result = []
    for item in resp.json().get("items", []):
        a = item["attributes"]
        p = _normalize_product(a)
        promotion = a.get("promotion") or {}
        discount = a.get("discount") or {}
        p["deal"] = promotion.get("title") or discount.get("description_short") or ""
        result.append(p)
    return result


_NO_MONTHS = {
    "januar": 1, "februar": 2, "mars": 3, "april": 4,
    "mai": 5, "juni": 6, "juli": 7, "august": 8,
    "september": 9, "oktober": 10, "november": 11, "desember": 12,
}


def _parse_month_group(name: str, current_year: int) -> date:
    """Parse a Norwegian month group name like 'Mars' or 'Desember 2025' to a date."""
    lower = name.lower().strip()
    m = re.match(r"(\w+)\s+(\d{4})", lower)
    if m:
        month = _NO_MONTHS.get(m.group(1), 1)
        year = int(m.group(2))
    else:
        month = _NO_MONTHS.get(lower, 1)
        year = current_year
    return date(year, month, 1)


def get_orders(
    session: requests.Session,
    from_date: date | None = None,
    to_date: date | None = None,
) -> list[dict]:
    """Return a flat list of orders, optionally filtered by date range.

    Uses the API's through-date cursor for the to_date cutoff, then paginates
    backwards and filters client-side for from_date.
    """
    params = {}
    if to_date:
        params["through-date"] = to_date.isoformat()

    current_year = date.today().year
    orders = []
    url = f"{BASE_URL}/api/v1/orders/"

    while url:
        resp = session.get(url, params=params)
        _check_response(resp)
        params = {}  # only on first request
        data = resp.json()

        oldest_month_start = None
        for month in data.get("results", []):
            month_start = _parse_month_group(month["name"], current_year)
            if oldest_month_start is None or month_start < oldest_month_start:
                oldest_month_start = month_start
            if from_date and month_start < date(from_date.year, from_date.month, 1):
                continue
            for order in month.get("orders", []):
                delivery = order.get("delivery") or {}
                orders.append({
                    "order_number": order["order_number"],
                    "delivery_time": delivery.get("delivery_time", ""),
                    "gross_amount": order.get("gross_amount"),
                    "currency": order.get("currency", "NOK"),
                })

        # Paginate if we haven't gone back far enough yet
        get_more_url = data.get("get_more_url")
        if from_date and get_more_url and data.get("has_more"):
            # Extract through-date from get_more_url to check if we need another page
            qs = parse_qs(urlparse(get_more_url).query)
            cursor_str = (qs.get("through-date") or [""])[0]
            if cursor_str:
                cursor = date.fromisoformat(cursor_str)
                if cursor >= date(from_date.year, from_date.month, 1):
                    url = get_more_url
                    continue
        break

    return orders


def get_order(session: requests.Session, order_number: str) -> list[dict]:
    """Return items from a specific order."""
    resp = session.get(f"{BASE_URL}/api/v1/orders/{order_number}/")
    _check_response(resp)
    items = []
    for group in resp.json().get("items", {}).get("item_groups", []):
        for item in group.get("items", []):
            items.append({
                "product_id": item["product_id"],
                "description": item.get("description", ""),
                "quantity": item.get("quantity"),
                "gross_amount": item.get("gross_amount"),
            })
    return items


def get_cart(session: requests.Session) -> list[dict]:
    """Return current cart items as a normalized list."""
    _require_login(session)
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
    result = []
    for item in raw_items:
        product = item["product"]
        availability = product.get("availability") or {}
        result.append({
            "product_id": product["id"],
            "name": product.get("full_name", ""),
            "quantity": item["quantity"],
            "price": item.get("display_price_total"),
            "availability": availability.get("code", ""),
        })
    return result


def add_to_cart(session: requests.Session, product_id: int) -> None:
    """Add one unit of product_id to the cart."""
    _require_login(session)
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
    No-op if the product is not in the cart. The fetch goes through get_cart,
    which also enforces login.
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
