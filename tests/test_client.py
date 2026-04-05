import json

import pytest
import requests
import responses as rsps_lib

from oda.auth import _STANDARD_HEADERS
from oda.client import search, get_cart, add_to_cart, remove_from_cart


def make_session():
    session = requests.Session()
    session.cookies.set("sessionid", "testsession")
    session.cookies.set("csrftoken", "testcsrf")
    session.headers.update(_STANDARD_HEADERS)
    return session


SEARCH_RESPONSE = {
    "type": "mixed",
    "attributes": {"total_count": 2},
    "items": [
        {
            "id": 49,
            "type": "category",
            "attributes": {"name": "Melk", "uri": "/no/categories/49-melk/"},
        },
        {
            "id": 132,
            "type": "product",
            "attributes": {
                "id": 132,
                "full_name": "Tine Lettmelk 1,75 l",
                "gross_price": "36.00",
                "gross_unit_price": "20.57",
                "unit_price_quantity_abbreviation": "l",
            },
        },
        {
            "id": 155,
            "type": "product",
            "attributes": {
                "id": 155,
                "full_name": "Q Melk Lett 1,75 l",
                "gross_price": "33.70",
                "gross_unit_price": "19.26",
                "unit_price_quantity_abbreviation": "l",
            },
        },
    ],
    "filters": [],
}

CART_RESPONSE = {
    "items": [
        {
            "id": 1001,
            "product": {
                "id": 132,
                "full_name": "Tine Lettmelk 1,75 l",
                "gross_price": "36.00",
            },
            "quantity": 2,
            "gross_price": "72.00",
        }
    ]
}


class TestSearch:
    @rsps_lib.activate
    def test_calls_correct_url(self):
        rsps_lib.add(rsps_lib.GET,
                     "https://oda.com/api/v1/search/mixed/",
                     json=SEARCH_RESPONSE, status=200)
        search(make_session(), "melk")
        assert rsps_lib.calls[0].request.url == \
            "https://oda.com/api/v1/search/mixed/?q=melk&type=mixed"

    @rsps_lib.activate
    def test_filters_to_product_type(self):
        rsps_lib.add(rsps_lib.GET,
                     "https://oda.com/api/v1/search/mixed/",
                     json=SEARCH_RESPONSE, status=200)
        results = search(make_session(), "melk")
        assert all(r["type"] == "product" for r in results)
        assert len(results) == 2

    @rsps_lib.activate
    def test_returns_normalized_product_fields(self):
        rsps_lib.add(rsps_lib.GET,
                     "https://oda.com/api/v1/search/mixed/",
                     json=SEARCH_RESPONSE, status=200)
        results = search(make_session(), "melk")
        first = results[0]
        assert first["id"] == 132
        assert first["name"] == "Tine Lettmelk 1,75 l"
        assert first["price"] == "36.00"
        assert first["unit_price"] == "20.57"
        assert first["unit"] == "l"

    @rsps_lib.activate
    def test_returns_empty_list_when_no_products(self):
        rsps_lib.add(rsps_lib.GET,
                     "https://oda.com/api/v1/search/mixed/",
                     json={"type": "mixed", "items": [], "attributes": {}, "filters": []},
                     status=200)
        results = search(make_session(), "xyzzy")
        assert results == []

    @rsps_lib.activate
    def test_exits_on_401(self):
        rsps_lib.add(rsps_lib.GET,
                     "https://oda.com/api/v1/search/mixed/",
                     status=401)
        with pytest.raises(SystemExit) as exc_info:
            search(make_session(), "melk")
        assert exc_info.value.code == 1


class TestGetCart:
    @rsps_lib.activate
    def test_calls_correct_url(self):
        rsps_lib.add(rsps_lib.GET,
                     "https://oda.com/api/v1/cart/",
                     json=CART_RESPONSE, status=200)
        get_cart(make_session())
        assert "group-by=recipes" in rsps_lib.calls[0].request.url

    @rsps_lib.activate
    def test_returns_normalized_cart_items(self):
        rsps_lib.add(rsps_lib.GET,
                     "https://oda.com/api/v1/cart/",
                     json=CART_RESPONSE, status=200)
        items = get_cart(make_session())
        assert len(items) == 1
        item = items[0]
        assert item["product_id"] == 132
        assert item["name"] == "Tine Lettmelk 1,75 l"
        assert item["quantity"] == 2
        assert item["price"] == "72.00"

    @rsps_lib.activate
    def test_returns_empty_list_for_empty_cart(self):
        rsps_lib.add(rsps_lib.GET,
                     "https://oda.com/api/v1/cart/",
                     json={"items": []}, status=200)
        assert get_cart(make_session()) == []

    @rsps_lib.activate
    def test_exits_on_401(self):
        rsps_lib.add(rsps_lib.GET,
                     "https://oda.com/api/v1/cart/",
                     status=401)
        with pytest.raises(SystemExit) as exc_info:
            get_cart(make_session())
        assert exc_info.value.code == 1


class TestAddToCart:
    @rsps_lib.activate
    def test_posts_correct_body(self):
        rsps_lib.add(rsps_lib.POST,
                     "https://oda.com/api/v1/cart/items/",
                     json=CART_RESPONSE, status=200)
        add_to_cart(make_session(), 132)
        body = json.loads(rsps_lib.calls[0].request.body)
        assert body["items"][0]["product_id"] == 132
        assert body["items"][0]["quantity"] == 1

    @rsps_lib.activate
    def test_sends_csrftoken_header(self):
        rsps_lib.add(rsps_lib.POST,
                     "https://oda.com/api/v1/cart/items/",
                     json=CART_RESPONSE, status=200)
        add_to_cart(make_session(), 132)
        assert rsps_lib.calls[0].request.headers.get("x-csrftoken") == "testcsrf"

    @rsps_lib.activate
    def test_exits_on_401(self):
        rsps_lib.add(rsps_lib.POST,
                     "https://oda.com/api/v1/cart/items/",
                     status=401)
        with pytest.raises(SystemExit) as exc_info:
            add_to_cart(make_session(), 132)
        assert exc_info.value.code == 1


class TestRemoveFromCart:
    @rsps_lib.activate
    def test_posts_negative_quantity(self):
        rsps_lib.add(rsps_lib.GET,
                     "https://oda.com/api/v1/cart/",
                     json=CART_RESPONSE, status=200)
        rsps_lib.add(rsps_lib.POST,
                     "https://oda.com/api/v1/cart/items/",
                     json={}, status=200)
        remove_from_cart(make_session(), 132)
        body = json.loads(rsps_lib.calls[1].request.body)
        assert body["items"][0]["product_id"] == 132
        assert body["items"][0]["quantity"] == -2  # negative of current qty

    @rsps_lib.activate
    def test_noop_when_product_not_in_cart(self):
        rsps_lib.add(rsps_lib.GET,
                     "https://oda.com/api/v1/cart/",
                     json={"items": []}, status=200)
        remove_from_cart(make_session(), 999)
        # No POST should have been made
        assert len(rsps_lib.calls) == 1

    @rsps_lib.activate
    def test_sends_csrftoken_header(self):
        rsps_lib.add(rsps_lib.GET,
                     "https://oda.com/api/v1/cart/",
                     json=CART_RESPONSE, status=200)
        rsps_lib.add(rsps_lib.POST,
                     "https://oda.com/api/v1/cart/items/",
                     json={}, status=200)
        remove_from_cart(make_session(), 132)
        assert rsps_lib.calls[1].request.headers.get("x-csrftoken") == "testcsrf"
