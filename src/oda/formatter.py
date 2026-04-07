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
            _val(p.get("availability")),
        ]
        for p in products
    ]
    return tabulate(rows, headers=["ID", "Name", "Price", "Unit price", "Availability"],
                    tablefmt="plain", disable_numparse=True)


def format_offers(products: list[dict]) -> str:
    """Format on-sale products, including deal description."""
    if not products:
        return "No results"

    rows = [
        [
            _val(p.get("id")),
            _val(p.get("name")),
            _val(p.get("price")),
            _unit_price(p.get("unit_price"), p.get("unit")),
            _val(p.get("deal")),
            _val(p.get("availability")),
        ]
        for p in products
    ]
    return tabulate(rows, headers=["ID", "Name", "Price", "Unit price", "Deal", "Availability"],
                    tablefmt="plain", disable_numparse=True)


def format_recommended(groups: list[dict]) -> str:
    """Format recommended product groups, one section per group."""
    if not groups:
        return "No recommendations"

    sections = []
    for group in groups:
        title = group.get("group_title", "")
        products = group.get("products", [])
        if not products:
            continue
        table = format_search_results(products)
        sections.append(f"{title}\n{table}")
    return "\n\n".join(sections) if sections else "No recommendations"


def format_orders(orders: list[dict]) -> str:
    """Format a list of orders."""
    if not orders:
        return "No orders"

    rows = [
        [
            _val(o.get("order_number")),
            _val(o.get("delivery_time")),
            _val(o.get("gross_amount")),
            _val(o.get("currency")),
        ]
        for o in orders
    ]
    return tabulate(rows, headers=["Order", "Delivered", "Amount", "Currency"],
                    tablefmt="plain", disable_numparse=True)


def format_order_items(items: list[dict]) -> str:
    """Format items from a single order."""
    if not items:
        return "No items"

    rows = [
        [
            _val(i.get("product_id")),
            _val(i.get("description")),
            _val(i.get("quantity")),
            _val(i.get("gross_amount")),
        ]
        for i in items
    ]
    return tabulate(rows, headers=["ID", "Description", "Qty", "Amount"],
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
            _val(i.get("availability")),
        ]
        for i in items
    ]
    return tabulate(rows, headers=["ID", "Name", "Qty", "Price", "Availability"],
                    tablefmt="plain", disable_numparse=True)
