import os

import click

from oda.auth import login as do_login, get_session
from oda.client import search as search_products, get_cart, add_to_cart, remove_from_cart
from oda.formatter import format_search_results, format_cart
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
