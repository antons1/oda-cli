# CLAUDE.md — oda-cli

CLI for searching groceries and managing a shopping cart on Oda.no. Built for personal use and Claude agent automation.

## Setup

```bash
pip install -e ".[dev]"       # install with dev deps

# Install the agent skill globally (copy once after cloning):
cp .claude/skills/oda/SKILL.md ~/.claude/skills/oda/SKILL.md
```

## Commands

```bash
pip install -e ".[dev]"       # install with dev deps
python3 -m pytest tests/ -q   # run tests
oda login                     # authenticate
oda --help                    # list all commands
```

## Architecture

```
src/oda/
  auth.py       — login, session persistence (~/.config/oda/session.json)
  client.py     — all API calls, returns normalised dicts
  formatter.py  — human-readable tabulate output
  output.py     — JSON output (shared pattern with health-data project)
  cli.py        — click command wiring
tests/
  test_auth.py       — auth unit tests (responses mock library)
  test_client.py     — client unit tests
  test_formatter.py  — formatter unit tests
  test_commands.py   — CLI integration tests (CliRunner)
```

## Key API facts

- Base URL: `https://oda.com`
- Standard headers required on every request: `x-country: no`, `x-language: nb`, `x-client-app: tienda-web`
- Session cookies: `sessionid` + `csrftoken`

### CSRF

Django CSRF requires three things on mutating requests:
1. `csrftoken` cookie (obtained from `GET /no/user/login/` — NOT from `GET /`)
2. `x-csrftoken` header matching the cookie value
3. `Referer` and `Origin` headers pointing to `https://oda.com`

### Endpoints

| Purpose | Method | Endpoint |
|---|---|---|
| Get CSRF cookie | GET | `/no/user/login/` |
| Login | POST | `/api/v1/user/login/` |
| Search | GET | `/api/v1/search/mixed/?q=<q>&type=product` |
| Recommended (404 anonymously 2026-12-27; unused by Oda's frontend) | GET | `/api/v1/products/recommended/` |
| Bonus products | GET | `/api/v1/search/mixed/?q=&type=product&bonus=true` |
| On-sale products | GET | `/api/v1/search/mixed/?q=&type=product&on_sale=true` |
| Cart | GET | `/api/v1/cart/?group-by=recipes` |
| Cart mutate | POST | `/api/v1/cart/items/?group_by=recipes` |
| Orders list | GET | `/api/v1/orders/?through-date=YYYY-MM-DD` |
| Order detail | GET | `/api/v1/orders/<order_number>/` |

Note: GET `/api/v1/cart/` uses `group-by` (hyphen); POST `/api/v1/cart/items/` uses `group_by` (underscore). This is intentional.

### Response structure gotchas

- **Cart**: items are at `response.groups[*].items`, not a top-level `items[]`
- **Cart item price**: `display_price_total` (not `gross_price`)
- **Search**: `type=mixed` returns categories/product_lists for generic queries — always use `type=product`
- **Search items**: product fields are nested under `item.attributes`; recommended products have fields at the top level
- **Orders**: paginated backwards via `through-date` cursor. No native `from-date` support — handled client-side by following `get_more_url` and parsing Norwegian month group names

### Cart mutation

Cart uses delta quantities (not absolute):
- Add: `{"items": [{"product_id": ID, "quantity": 1}]}`
- Remove all: fetch current quantity first, then `{"items": [{"product_id": ID, "quantity": -N}]}`

## Patterns

### Adding a new command

1. Add function to `client.py` (returns normalised `list[dict]`)
2. Add formatter to `formatter.py` if needed (uses `tabulate` with `disable_numparse=True`)
3. Wire up in `cli.py` with `--json` support via `_use_json(ctx)`
4. Write tests: client test with mocked HTTP (`responses` library), formatter test, CLI test (`CliRunner`)

### Session handling

`get_session()` loads cookies from `~/.config/oda/session.json`; it does not check that they are still valid. On 401/403, `_check_response()` exits with "Session expired. Run: oda login".

The cart endpoints answer anonymous sessions with 200 and an empty cart, so a status check on them proves nothing. Call `_require_login()` before any request like that.

### Testing

- HTTP is mocked with the `responses` library (`@rsps_lib.activate` decorator)
- CLI is tested with Click's `CliRunner`
- Patch imports at the CLI level: `patch("oda.cli.get_session")`, `patch("oda.cli.search_products")`, etc.
- Tests that involve `ODA_EMAIL`/`ODA_PASSWORD` must explicitly clear them: `env={"ODA_EMAIL": "", "ODA_PASSWORD": ""}`

## Security notes

- Session file: written atomically (tempfile → chmod 0o600 → rename) to avoid TOCTOU race
- Config dir: created with `mode=0o700`
- Credentials are never logged or stored — only the session cookie is persisted
