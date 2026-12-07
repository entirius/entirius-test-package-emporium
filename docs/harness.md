# Seed and harness

How the package is seeded and run inside the entirius-zeno harness (https://github.com/entirius/entirius-zeno).
None of the `make` targets on this page belongs to this repository's Makefile.

## Harness targets

In the entirius-zeno harness:

- `make clone-tests` clones this package next to the stack; `make seed` runs `scripts/seed.sh` against the stack's
  database; `make bdd [TAGS=@tag]` runs the behave suite; `make e2e` runs the Playwright suites.
- `make mail` starts the GreenMail sandbox the mail steps and `@harness` need.
- The harness passes `GREENMAIL_API_URL` to the seed: `seed.sh` purges GreenMail once when it is set (a `skipped:`
  line without it, a `warn:` line when the sandbox does not answer).
- `scripts/secret_scan.py --fixtures fixtures` reads text on stdin (service and worker logs, a Redis key list) and
  counts access tokens and legacy fixture keys in it, never printing a match; exit 1 on any.

## ContentDB pages in Polish

`fixtures/django_contentdb.cfg.yaml` holds the English CMS pages and the header/footer layout extenders;
`fixtures/django_contentdb.pl.cfg.yaml` (loaded right after it, `seed.sh` Step 2) adds a Polish draft + published
snapshot for the pages home, about, contact, product-showcase and blog landing. The Polish draft shares the English
page's route and is tied to it by a content set (the storefront picks the draft by the visitor's `lg`).
Reserved pks: Content 1001-1012, Draft / Published / ContentSet 1001-1006, DraftToContentSet 1001-1012 (900-917 belong
to the django-agreements legal pages). The routes of the five pages are declared again in that file only to attach the
Polish drafts. The home page's title (draft name, shown as the page heading, and `meta.title`) is a shop tagline in both
languages. The BDD ContentDB steps always pass `language=EN`, so the Polish drafts do not disturb them.

The footer layout extender has a Polish draft too (Content 1011/1012, Draft / Published / ContentSet 1006,
DraftToContentSet 1011-1012; route 13 declared again to attach it): same columns and links, category links in the Polish
url keys (`krzesla`, `sofy`, `pufy`, `biuro`, `wyprzedaz`). A storefront that picks the footer by the visitor's language
shows each visitor their own; an older one reads the newest answer first, so the Polish footer's Content is dated
2026-03-14, a day before the English one (2026-03-15), and the English footer stays first for it. The header (megamenu)
stays English only. On a database that is already seeded, load only the new records (`loaddata` of the part of the file
from the `# --- Footer (PL)` comment on) instead of reseeding.

## AI studio seeds

`seed.sh` Step 4e loads the service's own AI studio seeds from `$SVC_DIR/fixtures/common/`: `enrichment_workers.json`
(product writer, tagger, image and gallery image workers with their templates), `article_workflow.json` (the article
workflow, its step workers and templates) and `profile_demo.json` (company profile, version 1). A file the service does
not ship is skipped with a `skipped:` line. The step runs on the fresh database right after the package import and
before Step 4d: the files carry explicit pks, so workers or templates the ORM made first (`seed-comfy.py`) would be
overwritten, and `profile_demo.json` writes the profile past the profile service, which only an empty database takes.
Loading them again by hand on a seeded database replaces the comfy demo workers and any profile saved since.

## One-shot scenarios

`@lookup-oneshot`, `@leads-oneshot` (incl. the `@funnel` feature), `@communicator-oneshot` and `@toolbox-oneshot`
(`@toolbox-down`, simulated toolbox outage), plus the suppliers audit-trail and atlas push/merge scenarios, mutate a
specific pre-seeded row once per database — re-running them against an already-consumed database fails on purpose.
A BDD re-run needs a fresh seed (in the entirius-zeno harness: `make seed`).

## Module subsets

The seed and the suite follow the modules the service enables. `scripts/seed.sh` reads the enabled apps once
(`scripts/installed-apps.py`; a service that does not boot fails the seed at `init`) and wraps every step in
`guard <step> [app…]`, as does `scripts/import-package.sh`: a step whose apps are not all enabled prints
`skipped: <step> (<app> not enabled)`, a step that applies is fatal, and the last line reads `SEED OK in <N>s (profile
full, <S> skipped, <W> warnings)` after one line per skip and warning. `SEED_PROFILE` has one value, `full` (every data
set whose apps are enabled); anything else fails at `init`. `SEED_APPS="<labels>" scripts/seed.sh --dry-run` prints
the plan (`seed: plan <step> run` / `skip (<app> not enabled)`) without docker or a database. Features map to munin
module keys by directory (`entirius_tests.munin.FEATURE_MODULES`, `required_modules(path)`; `features/admin/` by file
prefix): `before_feature` skips a feature whose module the public registry does not list, with the reason `module
'<key>' not installed (munin registry)`, and a scenario tag `@module-<key>` does the same for one scenario (on an `Examples:` table, for its rows). The
registry does not list omnibus, reviews and vault: a tag naming one of them follows its stand-in
(`UNREGISTERED_MODULES`: pricemanager, checkout, checkout). A new
feature directory or admin prefix goes into the map (`tests/test_feature_modules.py` fails on an unmapped file).
