from tabulate import tabulate


def _val(v) -> str:
    if v is None:
        return "-"
    return str(v)


def _unit_price(unit_price, unit) -> str:
    if unit_price is None:
        return "-"
    if unit:
        return f"{unit_price}/{unit}"
    return str(unit_price)


def format_search_results(products: list[dict]) -> str:
    """Format a list of product dicts as a human-readable table."""
    if not products:
        return "No results"

    rows = [
        [
            _val(p.get("id")),
            _val(p.get("name")),
            _val(p.get("price")),
            _unit_price(p.get("unit_price"), p.get("unit")),
        ]
        for p in products
    ]
    return tabulate(rows, headers=["ID", "Name", "Price", "Unit price"],
                    tablefmt="plain", disable_numparse=True)


def format_cart(items: list[dict]) -> str:
    """Format a list of cart item dicts as a human-readable table."""
    if not items:
        return "Cart is empty"

    rows = [
        [
            _val(i.get("product_id")),
            _val(i.get("name")),
            _val(i.get("quantity")),
            _val(i.get("price")),
        ]
        for i in items
    ]
    return tabulate(rows, headers=["ID", "Name", "Qty", "Price"],
                    tablefmt="plain", disable_numparse=True)
