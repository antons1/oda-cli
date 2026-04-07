import pytest

from oda.formatter import format_search_results, format_cart


PRODUCTS = [
    {"id": 132, "type": "product", "name": "Tine Lettmelk 1,75 l",
     "price": "36.00", "unit_price": "20.57", "unit": "l", "availability": "available"},
    {"id": 155, "type": "product", "name": "Q Melk Lett 1,75 l",
     "price": "33.70", "unit_price": "19.26", "unit": "l", "availability": "out_of_stock"},
]

CART_ITEMS = [
    {"product_id": 132, "name": "Tine Lettmelk 1,75 l", "quantity": 2, "price": "72.00", "availability": "available"},
    {"product_id": 155, "name": "Q Melk Lett 1,75 l", "quantity": 1, "price": "33.70", "availability": "out_of_stock"},
]


class TestFormatSearchResults:
    def test_empty_list_returns_no_results(self):
        assert format_search_results([]) == "No results"

    def test_contains_product_id(self):
        result = format_search_results(PRODUCTS)
        assert "132" in result

    def test_contains_product_name(self):
        result = format_search_results(PRODUCTS)
        assert "Tine Lettmelk 1,75 l" in result

    def test_contains_price(self):
        result = format_search_results(PRODUCTS)
        assert "36.00" in result

    def test_contains_unit_price_with_unit(self):
        result = format_search_results(PRODUCTS)
        assert "20.57" in result
        assert "/l" in result

    def test_contains_all_products(self):
        result = format_search_results(PRODUCTS)
        assert "Q Melk Lett" in result

    def test_none_values_shown_as_dash(self):
        products = [{"id": 1, "name": "Test", "price": None, "unit_price": None, "unit": None}]
        result = format_search_results(products)
        assert result.count("-") >= 2  # price and unit_price both render as -

    def test_unit_price_without_unit(self):
        products = [{"id": 1, "name": "Test", "price": "10.00", "unit_price": "5.00", "unit": None}]
        result = format_search_results(products)
        assert "5.00" in result
        assert "/" not in result


class TestFormatCart:
    def test_empty_cart_returns_message(self):
        assert format_cart([]) == "Cart is empty"

    def test_contains_product_id(self):
        result = format_cart(CART_ITEMS)
        assert "132" in result

    def test_contains_product_name(self):
        result = format_cart(CART_ITEMS)
        assert "Tine Lettmelk 1,75 l" in result

    def test_contains_quantity(self):
        result = format_cart(CART_ITEMS)
        assert "2" in result

    def test_contains_price(self):
        result = format_cart(CART_ITEMS)
        assert "72.00" in result

    def test_contains_all_items(self):
        result = format_cart(CART_ITEMS)
        assert "Q Melk Lett" in result

    def test_none_values_shown_as_dash(self):
        items = [{"product_id": 1, "name": "Test", "quantity": 1, "price": None}]
        result = format_cart(items)
        assert "-" in result
