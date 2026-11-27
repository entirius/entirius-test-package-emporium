# Configuration

Settings of the BDD suite: environment variables, `behave.ini`, channel discovery and reports. The defaults are
those of `features/environment.py` (`before_all`).

## Sources and priority

`behave.ini` is gitignored — copy `behave.ini.example` or generate via
`scripts/generate-behave-ini.sh`. Priority: env vars > `behave.ini` `[behave.userdata]` >
auto-discovery (`discover_channels()` scans `products--{channel}.csv` filenames).

## Key settings

| Key | Env var | Default | Description |
|-----|---------|---------|-------------|
| `api_base_url` | `API_BASE_URL` | `http://localhost:8000` | Backend API URL |
| `api_version` | `API_VERSION` | `1` | API version |
| `test_package_path` | `TEST_PACKAGE_PATH` | `package` | Path to CSV test data |
| `channels` | `CHANNELS` | auto-discover | Comma-separated channel list |
| `primary_channel` | `PRIMARY_CHANNEL` | first channel | Default channel for single-channel tests |
| `admin_username` | `ADMIN_USERNAME` | `admin` | Admin superuser for JWT auth |
| `admin_password` | `ADMIN_PASSWORD` | `admin123` | Admin password |
| `test_username` | `TEST_USERNAME` | `testuser` | Regular (non-admin) user for auth tests |
| `test_password` | `TEST_PASSWORD` | `testuser123` | Regular user password |
| `agreements_api_key` | `AGREEMENTS_API_KEY` | `zeno-dev-only-newsletter-subscribe-key` | `X-API-KEY` of the agreements public writes (consent submit): the service's `AGREEMENTS_API_KEY`, imported as an `agreements.subscribe` token; the default is zeno's dev value, and zeno's `make bdd` passes the one its `.env` sets |
| `stock_alerts_api_key` | `STOCK_ALERTS_API_KEY` | `zeno-dev-only-stock-alerts-subscribe-key` | `X-API-KEY` of the back-in-stock requests: the service's `STOCK_ALERTS_API_KEY`, stored by the seed as a `stock_alerts.subscribe` token (`scripts/seed-stock-alerts-key.py`); same default and `.env` rule as above |
| — | `SERVICE_CONTAINER` | — | The service container the `@stock-alerts` steps run the restock check in (`manage.py shell`); zeno's `make bdd` passes it |
| `viewer_username` / `viewer_password` | `VIEWER_USERNAME` / `VIEWER_PASSWORD` | `viewer` / `viewer123` | Access Viewer staff user (`@access`) |
| `editor_username` / `editor_password` | `EDITOR_USERNAME` / `EDITOR_PASSWORD` | `editor` / `editor123` | Access Editor staff user (`@access`) |
| `manager_username` / `manager_password` | `MANAGER_USERNAME` / `MANAGER_PASSWORD` | `manager` / `manager123` | Access Manager staff user (`@access`) |
| `accessadmin_username` / `accessadmin_password` | `ACCESSADMIN_USERNAME` / `ACCESSADMIN_PASSWORD` | `accessadmin` / `accessadmin123` | Access Administrator role, not superuser (`@access-security`) |
| `norole_username` / `norole_password` | `NOROLE_USERNAME` / `NOROLE_PASSWORD` | `norole` / `norole123` | Staff user without a role (`@access-security`) |

Access staff users (seeded only when `django_access` is installed, `ENVIRONMENT=development` only; dev defaults,
never real): `viewer`/`viewer123` (Viewer), `editor`/`editor123` (Editor), `manager`/`manager123` (Manager),
`accessadmin`/`accessadmin123` (Administrator role, not superuser), `norole`/`norole123` (staff without a role) —
staff, not superuser, each with a `Customer` row so the CMS login works (`scripts/seed-access.py`). The CRM seed
(`scripts/seed-crm.py`) gives them fictional first and last names (`manager` Anna Kowalska, `editor` Piotr Lis,
`viewer` Ewa Zielinska, `accessadmin` Marek Lewandowski, `norole` Ola Wojcik), so owners and salespeople show as
people; `admin` keeps none.

Storefront demo customer (seed Step 3b, dev defaults): `demo@example.com` / `Demo1234!!`, the account the storefront's
"Fill test data" button signs in with (`utils/validation/auth.schema.ts`). A verified `Customer` (language en) whose
username is its e-mail, as signup creates it; the seed resets the password on every run. No saved address.

Channel auto-discovery scans `test_package_path` for `products--{channel}.csv` filenames.
Point `test_package_path` at any directory with the standard CSV layout to switch datasets.

## End-to-end suites

`make e2e` reads `E2E_BASE_URL` (storefront, default `http://localhost:3100`, set in the Makefile) and `CMS_BASE_URL`
(admin CMS, default `http://localhost:8180`, `src/entirius_tests/cms_e2e.py`; `E2E_CMS_URL` wins over it, e.g. the CMS
dev server on `:8080`); `API_BASE_URL` as above. The AI studio tests add the toolbox settings — `docs/e2e-ai-studio.md`.

## Reports

JUnit XML output goes to `reports/` (gitignored). Used for CI integration.
