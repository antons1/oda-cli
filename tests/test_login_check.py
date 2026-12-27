"""Cart commands against the real client, with Oda's HTTP responses mocked.

Oda answers cart requests from anonymous and expired sessions with 200 and an
empty cart, so the status of a cart request says nothing about being logged in.
"""
from unittest.mock import patch

import pytest
import requests
import responses as rsps_lib
from click.testing import CliRunner

from oda.cli import main

ORDERS_URL = "https://oda.com/api/v1/orders/"
CART_URL = "https://oda.com/api/v1/cart/"
ITEMS_URL = "https://oda.com/api/v1/cart/items/"

EMPTY_CART = {"groups": []}
CART = {"groups": [{"items": [
    {"product": {"id": 132, "full_name": "Tine Lettmelk"}, "quantity": 2,
     "display_price_total": "72.00"},
]}]}

COMMANDS = [["cart", "show"], ["cart", "add", "132"], ["cart", "remove", "132"]]


def run(args):
    session = requests.Session()
    session.cookies.set("sessionid", "s")
    session.cookies.set("csrftoken", "c")
    with patch("oda.cli.get_session", return_value=session):
        return CliRunner().invoke(main, args)


def mock_oda(orders_status, cart):
    rsps_lib.add(rsps_lib.GET, ORDERS_URL, json={}, status=orders_status)
    rsps_lib.add(rsps_lib.GET, CART_URL, json=cart)
    rsps_lib.add(rsps_lib.POST, ITEMS_URL, json=cart)


def posts():
    return [c for c in rsps_lib.calls if c.request.method == "POST"]


@pytest.mark.parametrize("status", [401, 403])
@pytest.mark.parametrize("args", COMMANDS)
@rsps_lib.activate(assert_all_requests_are_fired=False)
def test_expired_session_fails_without_touching_the_cart(args, status):
    mock_oda(status, EMPTY_CART)
    result = run(args)
    assert result.exit_code != 0
    assert "oda login" in result.output
    assert "Added" not in result.output
    assert "Removed" not in result.output
    assert "Cart is empty" not in result.output
    assert posts() == []


@pytest.mark.parametrize("args", COMMANDS)
@rsps_lib.activate(assert_all_requests_are_fired=False)
def test_unverifiable_login_fails_without_touching_the_cart(args):
    mock_oda(500, EMPTY_CART)
    result = run(args)
    assert result.exit_code != 0
    assert posts() == []


@pytest.mark.parametrize("args,expected,post_count", [
    (["cart", "show"], "Tine Lettmelk", 0),
    (["cart", "add", "132"], "Added product 132", 1),
    (["cart", "remove", "132"], "Removed product 132", 1),
])
@rsps_lib.activate(assert_all_requests_are_fired=False)
def test_logged_in_session_works(args, expected, post_count):
    mock_oda(200, CART)
    result = run(args)
    assert result.exit_code == 0
    assert expected in result.output
    assert len(posts()) == post_count
