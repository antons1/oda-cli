import os

import click

from oda.auth import login as do_login, get_session
from oda.client import (
    search as search_products,
    get_recommended, get_bonus, get_offers,
    get_orders, get_order,
    get_cart, add_to_cart, remove_from_cart,
)
from oda.formatter import (
    format_search_results, format_offers, format_recommended,
    format_orders, format_order_items,
    format_cart,
)
from oda.output import output


def _use_json(ctx) -> bool:
    return ctx.obj and ctx.obj.get("json", False)


@click.group()
@click.version_option()
@click.option("--json", "use_json", is_flag=True, default=False,
              help="Output raw JSON instead of human-readable format")
@click.pass_context
def main(ctx, use_json):
    """Search groceries and manage your Oda.no shopping cart."""
    ctx.ensure_object(dict)
    ctx.obj["json"] = use_json


@main.command()
def login():
    """Authenticate with Oda and save session."""
    email = os.environ.get("ODA_EMAIL") or click.prompt("Email")
    # Note: avoid setting ODA_PASSWORD inline (e.g. ODA_PASSWORD=x oda login) as it
    # will appear in shell history. Prefer exporting from a secrets manager.
    password = os.environ.get("ODA_PASSWORD") or click.prompt("Password", hide_input=True)
    do_login(email, password)
    click.echo("Login successful.", err=True)


@main.command()
@click.argument("query")
@click.pass_context
def search(ctx, query):
    """Search for products by name or keyword."""
    session = get_session()
    results = search_products(session, query)
    if _use_json(ctx):
        output(results)
    else:
        click.echo(format_search_results(results))


@main.command()
@click.pass_context
def recommended(ctx):
    """Show 'Ditt Oda' — products you usually buy."""
    session = get_session()
    groups = get_recommended(session)
    if _use_json(ctx):
        output(groups)
    else:
        click.echo(format_recommended(groups))


@main.command()
@click.pass_context
def bonus(ctx):
    """Show products currently giving 10% bonus."""
    session = get_session()
    products = get_bonus(session)
    if _use_json(ctx):
        output(products)
    else:
        click.echo(format_search_results(products))


@main.command()
@click.pass_context
def tilbud(ctx):
    """Show products currently on sale."""
    session = get_session()
    products = get_offers(session)
    if _use_json(ctx):
        output(products)
    else:
        click.echo(format_offers(products))


@main.command()
@click.argument("order_number", required=False)
@click.option("--from-date", "from_date", type=click.DateTime(formats=["%Y-%m-%d"]),
              default=None, help="Show orders on or after this date (YYYY-MM-DD).")
@click.option("--to-date", "to_date", type=click.DateTime(formats=["%Y-%m-%d"]),
              default=None, help="Show orders on or before this date (YYYY-MM-DD).")
@click.pass_context
def orders(ctx, order_number, from_date, to_date):
    """List recent orders, or show items in a specific order."""
    session = get_session()
    if order_number:
        items = get_order(session, order_number)
        if _use_json(ctx):
            output(items)
        else:
            click.echo(format_order_items(items))
    else:
        from_d = from_date.date() if from_date else None
        to_d = to_date.date() if to_date else None
        order_list = get_orders(session, from_date=from_d, to_date=to_d)
        if _use_json(ctx):
            output(order_list)
        else:
            click.echo(format_orders(order_list))


@main.group()
def cart():
    """Manage your shopping cart."""
    pass


@cart.command("show")
@click.pass_context
def cart_show(ctx):
    """Show current cart contents."""
    session = get_session()
    items = get_cart(session)
    if _use_json(ctx):
        output(items)
    else:
        click.echo(format_cart(items))


@cart.command("add")
@click.argument("product_id", type=int)
@click.pass_context
def cart_add(ctx, product_id):
    """Add a product to the cart by product ID."""
    session = get_session()
    add_to_cart(session, product_id)
    click.echo(f"Added product {product_id} to cart.", err=True)


@cart.command("remove")
@click.argument("product_id", type=int)
@click.pass_context
def cart_remove(ctx, product_id):
    """Remove all units of a product from the cart by product ID."""
    session = get_session()
    remove_from_cart(session, product_id)
    click.echo(f"Removed product {product_id} from cart.", err=True)
