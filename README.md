# oda-cli

Command-line tool for searching groceries and managing a shopping cart on [Oda.no](https://oda.no).

Built for personal use and Claude agent automation. All data comes from Oda's frontend API — there is no official public API.

## Installation

```bash
pip install -e ".[dev]"
```

Requires Python 3.10+.

## Authentication

```bash
oda login
```

Prompts for email and password. Credentials are sent to Oda's login API and a session cookie is saved to `~/.config/oda/session.json` (mode 0600). The session lasts until Oda expires it.

Credentials can also be supplied via environment variables (useful for automation — avoid inline shell exports as they appear in history):

```bash
export ODA_EMAIL=you@example.com
export ODA_PASSWORD=yourpassword
oda login
```

Commands that use your account (`cart`, `orders`, `recommended`) exit with an error and print `Session expired. Run: oda login` when the session is no longer logged in. `search`, `bonus` and `tilbud` also work anonymously.

## Commands

All commands support `--json` for machine-readable output.

### Search

```bash
oda search <query>
```

Searches Oda's product catalogue. Returns ID, name, price, unit price, and availability.

```
$ oda search melk
ID     Name                    Price    Unit price    Availability
430    Tine Lettmelk 1% fett   20.60    20.60/l       available
437    Tine Helmelk            23.50    23.50/l       available
...
```

### Ditt Oda (recommended)

```bash
oda recommended
```

**Probably not working:** Oda's website no longer uses the endpoint behind this command, and it answered 404 to an anonymous request on 2026-12-27. A logged-in request is not verified. On a 404 the command says so and exits with an error.

It was built to show your personalised product lists — items Oda thinks you need now, and your most frequently purchased products.

### Bonus

```bash
oda bonus
```

Lists products currently giving 10% bonus.

### Tilbud (offers)

```bash
oda tilbud
```

Lists products currently on sale, with deal descriptions (e.g. "2 for 59 kr").

```
ID     Name              Price    Unit price    Deal            Availability
291    FREIA Helnøtt     29.90    149.50/kg     2 for 49 kr     available
...
```

### Cart

```bash
oda cart show                  # show current cart
oda cart add <product_id>      # add one unit by product ID
oda cart remove <product_id>   # remove all units of a product
```

Product IDs are stable — use `oda search` or `oda recommended` to find them.

### Orders

```bash
oda orders                                           # list recent orders
oda orders <order_number>                            # show items in a specific order
oda orders --from-date 2025-01-01                    # orders since a date
oda orders --to-date 2025-12-31                      # orders up to a date
oda orders --from-date 2025-01-01 --to-date 2025-03-31   # date range
```

```
$ oda orders
Order    Delivered                Amount    Currency
abc123   man 30. mars, 07:42      2435.00   NOK
...

$ oda orders abc123
ID     Description                          Qty    Amount
132    Tine Lettmelk 1,75 l                 2.0    72.0
...
```

## JSON output

All commands accept `--json` (before the subcommand):

```bash
oda --json search melk
oda --json recommended
oda --json orders --from-date 2025-01-01
oda --json cart show
```

## Architecture

| Module | Responsibility |
|---|---|
| `auth.py` | Login, session persistence (`~/.config/oda/session.json`) |
| `client.py` | All API calls — returns normalised Python dicts |
| `formatter.py` | Human-readable table output via `tabulate` |
| `output.py` | JSON output |
| `cli.py` | Click commands wiring everything together |

## Notes

- Oda uses a Django backend. CSRF token must be obtained from `GET /no/user/login/` (not from `/`) and sent as both a cookie and `x-csrftoken` header on mutating requests.
- The cart endpoints also answer anonymous requests (200, empty cart), so every cart command first checks that the session is logged in by fetching the orders list.
- The cart API changed from a top-level `items[]` structure to `groups[*].items[]` at some point. The current implementation handles the new structure.
- Search uses `type=product` to get actual products; `type=mixed` returns categories and product lists for generic queries like "melk".
- Orders are paginated by month using a `through-date` cursor. `--to-date` is passed directly to the API; `--from-date` is handled by following pagination until the cursor passes the requested date.
