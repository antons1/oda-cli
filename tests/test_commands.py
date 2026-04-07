import json
import os
from unittest.mock import patch, MagicMock, ANY

import pytest
import requests
from click.testing import CliRunner

from oda.cli import main

PRODUCTS = [
    {"id": 132, "name": "Tine Lettmelk 1,75 l", "price": "36.00",
     "unit_price": "20.57", "unit": "l", "availability": "available"},
]

OFFERS = [
    {"id": 291, "name": "FREIA Helnøtt", "price": "29.90",
     "unit_price": "149.50", "unit": "kg", "deal": "2 for 49 kr", "availability": "available"},
]

RECOMMENDED_GROUPS = [
    {
        "group_id": "likely-to-buy-products",
        "group_title": "Varer vi tror du trenger nå",
        "products": PRODUCTS,
    }
]

ORDERS = [
    {"order_number": "tk5az2", "delivery_time": "lørdag 5. april", "gross_amount": 542.5, "currency": "NOK"},
]

ORDER_ITEMS = [
    {"product_id": 132, "description": "Tine Lettmelk 1,75 l", "quantity": 2.0, "gross_amount": 72.0},
]

CART_ITEMS = [
    {"product_id": 132, "name": "Tine Lettmelk 1,75 l", "quantity": 2, "price": "72.00", "availability": "available"},
]


def make_session():
    session = requests.Session()
    session.cookies.set("sessionid", "testsession")
    session.cookies.set("csrftoken", "testcsrf")
    return session


class TestLogin:
    def test_calls_login_with_credentials(self):
        runner = CliRunner()
        with patch("oda.cli.do_login") as mock_login:
            mock_login.return_value = make_session()
            result = runner.invoke(main, ["login"], input="user@example.com\nsecret\n",
                                   env={"ODA_EMAIL": "", "ODA_PASSWORD": ""})
        mock_login.assert_called_once_with("user@example.com", "secret")
        assert result.exit_code == 0

    def test_reads_email_from_env(self):
        runner = CliRunner()
        with patch("oda.cli.do_login") as mock_login:
            mock_login.return_value = make_session()
            result = runner.invoke(main, ["login"], env={
                "ODA_EMAIL": "env@example.com",
                "ODA_PASSWORD": "envpass",
            })
        mock_login.assert_called_once_with("env@example.com", "envpass")
        assert result.exit_code == 0


class TestSearch:
    def test_calls_search_with_query(self):
        runner = CliRunner()
        with patch("oda.cli.get_session", return_value=make_session()), \
             patch("oda.cli.search_products", return_value=PRODUCTS) as mock_search:
            result = runner.invoke(main, ["search", "melk"])
        mock_search.assert_called_once_with(ANY, "melk")
        assert result.exit_code == 0

    def test_outputs_formatted_results(self):
        runner = CliRunner()
        with patch("oda.cli.get_session", return_value=make_session()), \
             patch("oda.cli.search_products", return_value=PRODUCTS):
            result = runner.invoke(main, ["search", "melk"])
        assert "Tine Lettmelk" in result.output

    def test_json_flag_outputs_json(self):
        runner = CliRunner()
        with patch("oda.cli.get_session", return_value=make_session()), \
             patch("oda.cli.search_products", return_value=PRODUCTS):
            result = runner.invoke(main, ["--json", "search", "melk"])
        data = json.loads(result.output)
        assert data[0]["id"] == 132

    def test_exits_with_no_results_message(self):
        runner = CliRunner()
        with patch("oda.cli.get_session", return_value=make_session()), \
             patch("oda.cli.search_products", return_value=[]):
            result = runner.invoke(main, ["search", "xyzzy"])
        assert "No results" in result.output


class TestCartShow:
    def test_calls_get_cart(self):
        runner = CliRunner()
        with patch("oda.cli.get_session", return_value=make_session()), \
             patch("oda.cli.get_cart", return_value=CART_ITEMS) as mock_cart:
            result = runner.invoke(main, ["cart", "show"])
        mock_cart.assert_called_once_with(ANY)
        assert result.exit_code == 0

    def test_outputs_formatted_cart(self):
        runner = CliRunner()
        with patch("oda.cli.get_session", return_value=make_session()), \
             patch("oda.cli.get_cart", return_value=CART_ITEMS):
            result = runner.invoke(main, ["cart", "show"])
        assert "Tine Lettmelk" in result.output

    def test_json_flag_outputs_json(self):
        runner = CliRunner()
        with patch("oda.cli.get_session", return_value=make_session()), \
             patch("oda.cli.get_cart", return_value=CART_ITEMS):
            result = runner.invoke(main, ["--json", "cart", "show"])
        data = json.loads(result.output)
        assert data[0]["product_id"] == 132

    def test_empty_cart_message(self):
        runner = CliRunner()
        with patch("oda.cli.get_session", return_value=make_session()), \
             patch("oda.cli.get_cart", return_value=[]):
            result = runner.invoke(main, ["cart", "show"])
        assert "Cart is empty" in result.output


class TestCartAdd:
    def test_calls_add_to_cart_with_product_id(self):
        runner = CliRunner()
        with patch("oda.cli.get_session", return_value=make_session()), \
             patch("oda.cli.add_to_cart") as mock_add:
            result = runner.invoke(main, ["cart", "add", "132"])
        mock_add.assert_called_once_with(mock_add.call_args[0][0], 132)
        assert result.exit_code == 0

    def test_product_id_is_passed_as_int(self):
        runner = CliRunner()
        with patch("oda.cli.get_session", return_value=make_session()), \
             patch("oda.cli.add_to_cart") as mock_add:
            runner.invoke(main, ["cart", "add", "132"])
        _, product_id = mock_add.call_args[0]
        assert isinstance(product_id, int)


class TestRecommended:
    def test_outputs_group_titles_and_products(self):
        runner = CliRunner()
        with patch("oda.cli.get_session", return_value=make_session()), \
             patch("oda.cli.get_recommended", return_value=RECOMMENDED_GROUPS):
            result = runner.invoke(main, ["recommended"])
        assert "Varer vi tror du trenger nå" in result.output
        assert "Tine Lettmelk" in result.output
        assert result.exit_code == 0

    def test_json_flag(self):
        runner = CliRunner()
        with patch("oda.cli.get_session", return_value=make_session()), \
             patch("oda.cli.get_recommended", return_value=RECOMMENDED_GROUPS):
            result = runner.invoke(main, ["--json", "recommended"])
        data = json.loads(result.output)
        assert data[0]["group_id"] == "likely-to-buy-products"


class TestBonus:
    def test_outputs_products(self):
        runner = CliRunner()
        with patch("oda.cli.get_session", return_value=make_session()), \
             patch("oda.cli.get_bonus", return_value=PRODUCTS):
            result = runner.invoke(main, ["bonus"])
        assert "Tine Lettmelk" in result.output
        assert result.exit_code == 0


class TestTilbud:
    def test_outputs_products_with_deal(self):
        runner = CliRunner()
        with patch("oda.cli.get_session", return_value=make_session()), \
             patch("oda.cli.get_offers", return_value=OFFERS):
            result = runner.invoke(main, ["tilbud"])
        assert "FREIA Helnøtt" in result.output
        assert "2 for 49 kr" in result.output
        assert result.exit_code == 0


class TestOrders:
    def test_lists_orders(self):
        runner = CliRunner()
        with patch("oda.cli.get_session", return_value=make_session()), \
             patch("oda.cli.get_orders", return_value=ORDERS):
            result = runner.invoke(main, ["orders"])
        assert "tk5az2" in result.output
        assert result.exit_code == 0

    def test_shows_order_items_with_order_number(self):
        runner = CliRunner()
        with patch("oda.cli.get_session", return_value=make_session()), \
             patch("oda.cli.get_order", return_value=ORDER_ITEMS) as mock_get:
            result = runner.invoke(main, ["orders", "tk5az2"])
        mock_get.assert_called_once_with(ANY, "tk5az2")
        assert "Tine Lettmelk" in result.output
        assert result.exit_code == 0

    def test_json_flag_orders_list(self):
        runner = CliRunner()
        with patch("oda.cli.get_session", return_value=make_session()), \
             patch("oda.cli.get_orders", return_value=ORDERS):
            result = runner.invoke(main, ["--json", "orders"])
        data = json.loads(result.output)
        assert data[0]["order_number"] == "tk5az2"

    def test_from_date_and_to_date_passed_to_get_orders(self):
        from datetime import date as dt
        runner = CliRunner()
        with patch("oda.cli.get_session", return_value=make_session()), \
             patch("oda.cli.get_orders", return_value=ORDERS) as mock_orders:
            result = runner.invoke(main, ["orders", "--from-date", "2025-01-01", "--to-date", "2025-12-31"])
        _, kwargs = mock_orders.call_args
        assert kwargs["from_date"] == dt(2025, 1, 1)
        assert kwargs["to_date"] == dt(2025, 12, 31)
        assert result.exit_code == 0


class TestCartRemove:
    def test_calls_remove_from_cart_with_product_id(self):
        runner = CliRunner()
        with patch("oda.cli.get_session", return_value=make_session()), \
             patch("oda.cli.remove_from_cart") as mock_remove:
            result = runner.invoke(main, ["cart", "remove", "132"])
        mock_remove.assert_called_once_with(mock_remove.call_args[0][0], 132)
        assert result.exit_code == 0

    def test_product_id_is_passed_as_int(self):
        runner = CliRunner()
        with patch("oda.cli.get_session", return_value=make_session()), \
             patch("oda.cli.remove_from_cart") as mock_remove:
            runner.invoke(main, ["cart", "remove", "132"])
        _, product_id = mock_remove.call_args[0]
        assert isinstance(product_id, int)
