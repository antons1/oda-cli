import json
from datetime import date

import pytest
import requests
import responses as rsps_lib

from oda.auth import _STANDARD_HEADERS
from oda.client import (
    search, get_recommended, get_bonus, get_offers,
    get_orders, get_order, _parse_month_group,
    get_cart, add_to_cart, remove_from_cart,
)


def make_session():
    session = requests.Session()
    session.cookies.set("sessionid", "testsession")
    session.cookies.set("csrftoken", "testcsrf")
    session.headers.update(_STANDARD_HEADERS)
    return session


SEARCH_RESPONSE = {
    "type": "product",
    "attributes": {"total_count": 2},
    "items": [
        {
            "id": 132,
            "type": "product",
            "attributes": {
                "id": 132,
                "full_name": "Tine Lettmelk 1,75 l",
                "gross_price": "36.00",
                "gross_unit_price": "20.57",
                "unit_price_quantity_abbreviation": "l",
                "availability": {"is_available": True, "description": "", "description_short": "", "code": "available"},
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
                "availability": {"is_available": False, "description": "Midlertidig utsolgt", "description_short": "Utsolgt", "code": "out_of_stock"},
            },
        },
    ],
    "filters": [],
}

CART_RESPONSE = {
    "groups": [
        {
            "items": [
                {
                    "product": {
                        "id": 132,
                        "full_name": "Tine Lettmelk 1,75 l",
                        "availability": {"is_available": True, "description": "", "description_short": "", "code": "available"},
                    },
                    "quantity": 2,
                    "display_price_total": "72.00",
                }
            ]
        }
    ]
}


def mock_login_check(status=200):
    """Mock the endpoint used to tell a logged-in session from an anonymous one."""
    rsps_lib.add(rsps_lib.GET, "https://oda.com/api/v1/orders/", json={}, status=status)


def calls_with_method(method):
    return [c for c in rsps_lib.calls if c.request.method == method]


class TestSearch:
    @rsps_lib.activate
    def test_calls_correct_url(self):
        rsps_lib.add(rsps_lib.GET,
                     "https://oda.com/api/v1/search/mixed/",
                     json=SEARCH_RESPONSE, status=200)
        search(make_session(), "melk")
        assert rsps_lib.calls[0].request.url == \
            "https://oda.com/api/v1/search/mixed/?q=melk&type=product"

    @rsps_lib.activate
    def test_returns_all_items(self):
        rsps_lib.add(rsps_lib.GET,
                     "https://oda.com/api/v1/search/mixed/",
                     json=SEARCH_RESPONSE, status=200)
        results = search(make_session(), "melk")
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
        assert first["availability"] == "available"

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
        mock_login_check()
        rsps_lib.add(rsps_lib.GET,
                     "https://oda.com/api/v1/cart/",
                     json=CART_RESPONSE, status=200)
        get_cart(make_session())
        assert "group-by=recipes" in calls_with_method("GET")[-1].request.url

    @rsps_lib.activate
    def test_returns_normalized_cart_items(self):
        mock_login_check()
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
        assert item["availability"] == "available"

    @rsps_lib.activate
    def test_returns_empty_list_for_empty_cart(self):
        mock_login_check()
        rsps_lib.add(rsps_lib.GET,
                     "https://oda.com/api/v1/cart/",
                     json={"groups": []}, status=200)
        assert get_cart(make_session()) == []

    @rsps_lib.activate
    def test_exits_on_401(self):
        mock_login_check()
        rsps_lib.add(rsps_lib.GET,
                     "https://oda.com/api/v1/cart/",
                     status=401)
        with pytest.raises(SystemExit) as exc_info:
            get_cart(make_session())
        assert exc_info.value.code == 1


class TestAddToCart:
    @rsps_lib.activate
    def test_posts_correct_body(self):
        mock_login_check()
        rsps_lib.add(rsps_lib.POST,
                     "https://oda.com/api/v1/cart/items/",
                     json=CART_RESPONSE, status=200)
        add_to_cart(make_session(), 132)
        body = json.loads(calls_with_method("POST")[0].request.body)
        assert body["items"][0]["product_id"] == 132
        assert body["items"][0]["quantity"] == 1

    @rsps_lib.activate
    def test_sends_csrftoken_header(self):
        mock_login_check()
        rsps_lib.add(rsps_lib.POST,
                     "https://oda.com/api/v1/cart/items/",
                     json=CART_RESPONSE, status=200)
        add_to_cart(make_session(), 132)
        assert calls_with_method("POST")[0].request.headers.get("x-csrftoken") == "testcsrf"

    @rsps_lib.activate
    def test_exits_on_401(self):
        mock_login_check()
        rsps_lib.add(rsps_lib.POST,
                     "https://oda.com/api/v1/cart/items/",
                     status=401)
        with pytest.raises(SystemExit) as exc_info:
            add_to_cart(make_session(), 132)
        assert exc_info.value.code == 1


class TestRemoveFromCart:
    @rsps_lib.activate
    def test_posts_negative_quantity(self):
        mock_login_check()
        rsps_lib.add(rsps_lib.GET,
                     "https://oda.com/api/v1/cart/",
                     json=CART_RESPONSE, status=200)
        rsps_lib.add(rsps_lib.POST,
                     "https://oda.com/api/v1/cart/items/",
                     json={}, status=200)
        remove_from_cart(make_session(), 132)
        body = json.loads(calls_with_method("POST")[0].request.body)
        assert body["items"][0]["product_id"] == 132
        assert body["items"][0]["quantity"] == -2  # negative of current qty

    @rsps_lib.activate
    def test_noop_when_product_not_in_cart(self):
        mock_login_check()
        rsps_lib.add(rsps_lib.GET,
                     "https://oda.com/api/v1/cart/",
                     json={"groups": []}, status=200)
        remove_from_cart(make_session(), 999)
        assert calls_with_method("POST") == []

    @rsps_lib.activate
    def test_sends_csrftoken_header(self):
        mock_login_check()
        rsps_lib.add(rsps_lib.GET,
                     "https://oda.com/api/v1/cart/",
                     json=CART_RESPONSE, status=200)
        rsps_lib.add(rsps_lib.POST,
                     "https://oda.com/api/v1/cart/items/",
                     json={}, status=200)
        remove_from_cart(make_session(), 132)
        assert calls_with_method("POST")[0].request.headers.get("x-csrftoken") == "testcsrf"


RECOMMENDED_RESPONSE = {
    "groups": [
        {
            "id": "likely-to-buy-products",
            "title": "Varer vi tror du trenger nå",
            "products": [
                {
                    "id": 132,
                    "full_name": "Tine Lettmelk 1,75 l",
                    "gross_price": "36.00",
                    "gross_unit_price": "20.57",
                    "unit_price_quantity_abbreviation": "l",
                    "availability": {"is_available": True, "code": "available"},
                }
            ],
        },
        {
            "id": "most-purchased-products",
            "title": "Varer du pleier å handle",
            "products": [
                {
                    "id": 437,
                    "full_name": "Tine Helmelk",
                    "gross_price": "23.50",
                    "gross_unit_price": "23.50",
                    "unit_price_quantity_abbreviation": "l",
                    "availability": {"is_available": True, "code": "available"},
                }
            ],
        },
    ]
}

OFFERS_RESPONSE = {
    "type": "product",
    "attributes": {},
    "items": [
        {
            "id": 291,
            "type": "product",
            "attributes": {
                "id": 291,
                "full_name": "FREIA Helnøtt",
                "gross_price": "29.90",
                "gross_unit_price": "149.50",
                "unit_price_quantity_abbreviation": "kg",
                "promotion": {"title": "2 for 49 kr", "description_short": "2 for 49 kr"},
                "discount": None,
                "availability": {"is_available": True, "code": "available"},
            },
        }
    ],
    "filters": [],
}

ORDERS_RESPONSE = {
    "get_more_url": None,
    "has_more": False,
    "results": [
        {
            "name": "April",
            "type": "month",
            "orders": [
                {
                    "order_number": "tk5az2",
                    "delivery": {"delivery_time": "lørdag 5. april, 10:00"},
                    "gross_amount": 542.5,
                    "currency": "NOK",
                    "status": {},
                    "bonus": None,
                    "last_changed_time": None,
                    "invoice_links": [],
                }
            ],
        }
    ],
}

ORDER_DETAIL_RESPONSE = {
    "info": {},
    "summary": {},
    "items": {
        "product_count": 2,
        "product_count_delivered": 2,
        "item_groups": [
            {
                "type": "delivered",
                "name": "Levert",
                "items": [
                    {
                        "product_id": 132,
                        "description": "Tine Lettmelk 1,75 l",
                        "quantity": 2.0,
                        "gross_amount": 72.0,
                        "currency": "NOK",
                    }
                ],
            }
        ],
        "alert_banner": None,
        "extra_item_groups": [],
    },
    "recipes": [],
    "dinner_lists": [],
    "active_survey_id": None,
    "options": {},
}


class TestGetRecommended:
    @rsps_lib.activate
    def test_calls_correct_url(self):
        rsps_lib.add(rsps_lib.GET,
                     "https://oda.com/api/v1/products/recommended/",
                     json=RECOMMENDED_RESPONSE, status=200)
        get_recommended(make_session())
        assert rsps_lib.calls[0].request.url == \
            "https://oda.com/api/v1/products/recommended/"

    @rsps_lib.activate
    def test_returns_groups_with_products(self):
        rsps_lib.add(rsps_lib.GET,
                     "https://oda.com/api/v1/products/recommended/",
                     json=RECOMMENDED_RESPONSE, status=200)
        groups = get_recommended(make_session())
        assert len(groups) == 2
        assert groups[0]["group_id"] == "likely-to-buy-products"
        assert groups[0]["group_title"] == "Varer vi tror du trenger nå"
        assert groups[0]["products"][0]["id"] == 132

    @rsps_lib.activate
    def test_exits_on_401(self):
        rsps_lib.add(rsps_lib.GET,
                     "https://oda.com/api/v1/products/recommended/",
                     status=401)
        with pytest.raises(SystemExit) as exc_info:
            get_recommended(make_session())
        assert exc_info.value.code == 1


class TestGetRecommendedNotFound:
    URL = "https://oda.com/api/v1/products/recommended/"

    @rsps_lib.activate
    def test_anonymous_session_is_told_to_log_in(self, capsys):
        rsps_lib.add(rsps_lib.GET, self.URL, status=404)
        mock_login_check(status=401)
        with pytest.raises(SystemExit) as exc_info:
            get_recommended(make_session())
        assert exc_info.value.code == 1
        assert "oda login" in capsys.readouterr().err

    @rsps_lib.activate
    def test_logged_in_session_is_told_the_endpoint_is_gone(self, capsys):
        rsps_lib.add(rsps_lib.GET, self.URL, status=404)
        mock_login_check()
        with pytest.raises(SystemExit) as exc_info:
            get_recommended(make_session())
        assert exc_info.value.code == 1
        err = capsys.readouterr().err
        assert "no longer" in err
        assert "oda login" not in err


class TestGetBonus:
    @rsps_lib.activate
    def test_calls_correct_url(self):
        rsps_lib.add(rsps_lib.GET,
                     "https://oda.com/api/v1/search/mixed/",
                     json=SEARCH_RESPONSE, status=200)
        get_bonus(make_session())
        assert "bonus=true" in rsps_lib.calls[0].request.url
        assert "type=product" in rsps_lib.calls[0].request.url

    @rsps_lib.activate
    def test_returns_normalized_products(self):
        rsps_lib.add(rsps_lib.GET,
                     "https://oda.com/api/v1/search/mixed/",
                     json=SEARCH_RESPONSE, status=200)
        products = get_bonus(make_session())
        assert len(products) == 2
        assert products[0]["id"] == 132


class TestGetOffers:
    @rsps_lib.activate
    def test_calls_correct_url(self):
        rsps_lib.add(rsps_lib.GET,
                     "https://oda.com/api/v1/search/mixed/",
                     json=OFFERS_RESPONSE, status=200)
        get_offers(make_session())
        assert "on_sale=true" in rsps_lib.calls[0].request.url

    @rsps_lib.activate
    def test_includes_deal_from_promotion(self):
        rsps_lib.add(rsps_lib.GET,
                     "https://oda.com/api/v1/search/mixed/",
                     json=OFFERS_RESPONSE, status=200)
        products = get_offers(make_session())
        assert products[0]["deal"] == "2 for 49 kr"

    @rsps_lib.activate
    def test_includes_deal_from_discount_when_no_promotion(self):
        response = {
            "type": "product",
            "attributes": {},
            "items": [
                {
                    "id": 100,
                    "type": "product",
                    "attributes": {
                        "id": 100,
                        "full_name": "Test",
                        "gross_price": "10.00",
                        "gross_unit_price": "10.00",
                        "unit_price_quantity_abbreviation": "kg",
                        "promotion": None,
                        "discount": {"description_short": "Salg!"},
                        "availability": {"is_available": True, "code": "available"},
                    },
                }
            ],
            "filters": [],
        }
        rsps_lib.add(rsps_lib.GET,
                     "https://oda.com/api/v1/search/mixed/",
                     json=response, status=200)
        products = get_offers(make_session())
        assert products[0]["deal"] == "Salg!"


class TestParseMonthGroup:
    def test_month_without_year_uses_current_year(self):
        assert _parse_month_group("April", 2026) == date(2026, 4, 1)

    def test_month_with_explicit_year(self):
        assert _parse_month_group("Desember 2025", 2026) == date(2025, 12, 1)

    def test_all_norwegian_months(self):
        for name, expected_month in [
            ("Januar", 1), ("Februar", 2), ("Mars", 3), ("April", 4),
            ("Mai", 5), ("Juni", 6), ("Juli", 7), ("August", 8),
            ("September", 9), ("Oktober", 10), ("November", 11), ("Desember", 12),
        ]:
            assert _parse_month_group(name, 2026).month == expected_month


ORDERS_RESPONSE_PAGE2 = {
    "get_more_url": None,
    "has_more": False,
    "results": [
        {
            "name": "Oktober 2025",
            "type": "month",
            "orders": [
                {
                    "order_number": "old123",
                    "delivery": {"delivery_time": "ons 1. oktober, 10:00"},
                    "gross_amount": 300.0,
                    "currency": "NOK",
                    "status": {},
                    "bonus": None,
                    "last_changed_time": None,
                    "invoice_links": [],
                }
            ],
        }
    ],
}


class TestGetOrders:
    @rsps_lib.activate
    def test_calls_correct_url(self):
        rsps_lib.add(rsps_lib.GET, "https://oda.com/api/v1/orders/",
                     json=ORDERS_RESPONSE, status=200)
        get_orders(make_session())
        assert rsps_lib.calls[0].request.url == "https://oda.com/api/v1/orders/"

    @rsps_lib.activate
    def test_returns_flat_order_list(self):
        rsps_lib.add(rsps_lib.GET, "https://oda.com/api/v1/orders/",
                     json=ORDERS_RESPONSE, status=200)
        orders = get_orders(make_session())
        assert len(orders) == 1
        assert orders[0]["order_number"] == "tk5az2"
        assert orders[0]["gross_amount"] == 542.5
        assert orders[0]["delivery_time"] == "lørdag 5. april, 10:00"

    @rsps_lib.activate
    def test_to_date_passed_as_through_date(self):
        rsps_lib.add(rsps_lib.GET, "https://oda.com/api/v1/orders/",
                     json=ORDERS_RESPONSE, status=200)
        get_orders(make_session(), to_date=date(2025, 12, 31))
        assert "through-date=2025-12-31" in rsps_lib.calls[0].request.url

    @rsps_lib.activate
    def test_from_date_filters_older_months(self):
        # Page 1 has April 2026; page 2 has Oktober 2025. from_date=2026-01-01 should stop after page 1.
        page1 = {
            "get_more_url": "https://oda.com/api/v1/orders/?through-date=2025-12-31",
            "has_more": True,
            "results": [{"name": "April", "type": "month", "orders": [
                {"order_number": "tk5az2", "delivery": {"delivery_time": "i dag"},
                 "gross_amount": 542.5, "currency": "NOK", "status": {}, "bonus": None,
                 "last_changed_time": None, "invoice_links": []}
            ]}],
        }
        rsps_lib.add(rsps_lib.GET, "https://oda.com/api/v1/orders/", json=page1, status=200)
        orders = get_orders(make_session(), from_date=date(2026, 1, 1))
        assert len(orders) == 1
        assert orders[0]["order_number"] == "tk5az2"
        assert len(rsps_lib.calls) == 1  # did not fetch page 2

    @rsps_lib.activate
    def test_from_date_fetches_next_page_when_needed(self):
        # from_date=2025-10-01: need page 2 because cursor 2025-12-31 > from_date
        page1 = {
            "get_more_url": "https://oda.com/api/v1/orders/?through-date=2025-12-31",
            "has_more": True,
            "results": [{"name": "April", "type": "month", "orders": [
                {"order_number": "tk5az2", "delivery": {"delivery_time": "i dag"},
                 "gross_amount": 542.5, "currency": "NOK", "status": {}, "bonus": None,
                 "last_changed_time": None, "invoice_links": []}
            ]}],
        }
        rsps_lib.add(rsps_lib.GET, "https://oda.com/api/v1/orders/", json=page1, status=200)
        rsps_lib.add(rsps_lib.GET, "https://oda.com/api/v1/orders/", json=ORDERS_RESPONSE_PAGE2, status=200)
        orders = get_orders(make_session(), from_date=date(2025, 10, 1))
        order_numbers = [o["order_number"] for o in orders]
        assert "tk5az2" in order_numbers
        assert "old123" in order_numbers
        assert len(rsps_lib.calls) == 2

    @rsps_lib.activate
    def test_exits_on_401(self):
        rsps_lib.add(rsps_lib.GET, "https://oda.com/api/v1/orders/", status=401)
        with pytest.raises(SystemExit) as exc_info:
            get_orders(make_session())
        assert exc_info.value.code == 1


class TestGetOrder:
    @rsps_lib.activate
    def test_calls_correct_url(self):
        rsps_lib.add(rsps_lib.GET, "https://oda.com/api/v1/orders/tk5az2/",
                     json=ORDER_DETAIL_RESPONSE, status=200)
        get_order(make_session(), "tk5az2")
        assert rsps_lib.calls[0].request.url == "https://oda.com/api/v1/orders/tk5az2/"

    @rsps_lib.activate
    def test_returns_flattened_items(self):
        rsps_lib.add(rsps_lib.GET, "https://oda.com/api/v1/orders/tk5az2/",
                     json=ORDER_DETAIL_RESPONSE, status=200)
        items = get_order(make_session(), "tk5az2")
        assert len(items) == 1
        assert items[0]["product_id"] == 132
        assert items[0]["description"] == "Tine Lettmelk 1,75 l"
        assert items[0]["quantity"] == 2.0
        assert items[0]["gross_amount"] == 72.0

    @rsps_lib.activate
    def test_exits_on_401(self):
        rsps_lib.add(rsps_lib.GET, "https://oda.com/api/v1/orders/tk5az2/", status=401)
        with pytest.raises(SystemExit) as exc_info:
            get_order(make_session(), "tk5az2")
        assert exc_info.value.code == 1
