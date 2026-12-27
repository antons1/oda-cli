---
name: oda
description: >
  Search groceries and manage a shopping cart on Oda.no using the `oda` CLI.
  Use when you need to find products, check what the user usually buys, find
  deals or bonus items, view or modify the cart, or look at past orders.
  Trigger phrases: "oda", "dagligvarer", "handleliste", "handlekurv", "bestilling",
  "search groceries", "add to cart", "check cart", "recent orders", "Ditt Oda".
---

# Oda CLI Skill

You have access to the `oda` CLI which interacts with Oda.no (Norwegian online grocery delivery).

## CLI binary

Full path: `/Library/Frameworks/Python.framework/Versions/3.13/bin/oda`

Always use `--json` flag for machine-readable output. Keep stderr: error messages such as "Session expired" are printed there.

Example:
```
oda --json search melk
```

## Authentication

Session is stored at `~/.config/oda/session.json` and persists across commands.

If any command returns an error containing "Session expired" or "Not logged in", tell the user:
```
oda login
```

Credentials can be set via environment variables `ODA_EMAIL` and `ODA_PASSWORD` — but never set or read these yourself; ask the user to handle authentication.

## Commands

### Search products

```bash
oda --json search <query>
```

Returns a list of products matching the query.

```json
[
  {"id": 430, "name": "Tine Lettmelk 1% fett", "price": "20.60", "unit_price": "20.60", "unit": "l", "availability": "available"},
  {"id": 437, "name": "Tine Helmelk", "price": "23.50", "unit_price": "23.50", "unit": "l", "availability": "available"}
]
```

Key fields: `id` (use for cart operations), `name`, `price` (NOK), `unit_price`, `unit`, `availability` (e.g. `available`, `out_of_stock`, `available_later`).

Product IDs are stable — save them for reuse in cart operations.

### Ditt Oda — recommended products

**Probably not working:** the endpoint answered 404 anonymously on 2026-12-27 and Oda's website no longer uses it; a logged-in request is not verified. If the command exits with an error, use `oda --json orders` and order details to find what the user usually buys, and skip the `recommended` steps below.

```bash
oda --json recommended
```

Returns grouped product lists personalised to the user's purchase history.

```json
[
  {
    "group_id": "likely-to-buy-products",
    "group_title": "Varer vi tror du trenger nå",
    "products": [{"id": 132, "name": "Tine Lettmelk 1,75 l", "availability": "available", ...}]
  },
  {
    "group_id": "most-purchased-products",
    "group_title": "Varer du pleier å handle",
    "products": [...]
  }
]
```

This is the fastest way to find the user's regular groceries. Use it before searching when building a recurring shopping list.

### Bonus products

```bash
oda --json bonus
```

Returns products currently giving 10% bonus. Same structure as search results.

Prefer bonus products over regular search results when they satisfy a need.

### On-sale products (tilbud)

```bash
oda --json tilbud
```

Returns products currently on sale. Includes a `deal` field describing the offer.

```json
[
  {"id": 291, "name": "FREIA Helnøtt", "price": "29.90", "unit_price": "149.50", "unit": "kg", "deal": "2 for 49 kr", "availability": "available"}
]
```

Prefer on-sale products over regular search results when they satisfy a need.

### Cart — view

```bash
oda --json cart show
```

Returns current cart contents.

```json
[
  {"product_id": 132, "name": "Tine Lettmelk 1,75 l", "quantity": 2, "price": "72.00", "availability": "available"}
]
```

### Cart — add

```bash
oda cart add <product_id>
```

Adds one unit of the product. Repeat the command to add more units.

No JSON output — check exit code (0 = success).

### Cart — remove

```bash
oda cart remove <product_id>
```

Removes **all units** of the product from the cart.

### Orders — list

```bash
oda --json orders
oda --json orders --from-date 2025-01-01
oda --json orders --to-date 2025-12-31
oda --json orders --from-date 2025-01-01 --to-date 2025-03-31
```

Returns recent orders, optionally filtered by date range. Dates are YYYY-MM-DD.

```json
[
  {"order_number": "tk5az2", "delivery_time": "man 30. mars, 07:42", "gross_amount": 2435.36, "currency": "NOK"}
]
```

### Orders — detail

```bash
oda --json orders <order_number>
```

Returns all line items from a specific order.

```json
[
  {"product_id": 132, "description": "Tine Lettmelk 1,75 l", "quantity": 2.0, "gross_amount": 72.0}
]
```

## Workflow: build a shopping list

1. Run `oda --json recommended` — check both groups for items the user regularly buys
2. Run `oda --json bonus` and `oda --json tilbud` — note any deals that cover a need
3. Run `oda --json search <item>` for anything not found above
4. Prefer: bonus > tilbud > recommended > search results
5. Add chosen products: `oda cart add <id>`
6. Verify: `oda --json cart show`

## Workflow: review past orders

```bash
oda --json orders --from-date 2025-01-01   # list orders from a date
oda --json orders <order_number>           # see what was in a specific order
```

Use order history to reconstruct a previous shopping list or analyse spending.

## Guidelines

- Always use `--json` when you need to process output programmatically.
- Use `recommended` before `search` — it's faster and more likely to find the right product IDs.
- Product IDs are stable across sessions. Cache them if you're building a recurring list.
- Check the `availability` field before adding products to the cart. Prefer `available` products; warn the user about `out_of_stock` or `available_later` items.
- When adding multiple units of a product, call `oda cart add <id>` once per unit.
- If a command fails with a non-zero exit code, report the error and do not retry automatically.
- Never attempt to log in on the user's behalf — always ask them to run `oda login`.
