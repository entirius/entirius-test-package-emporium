# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Contact mode steps (`@crm-contact-mode`): who works a company (`phone`, `ai`, `personal`), the handover rule that
runs when a company becomes `ai`, the stop of automation when it stops being `ai`, the bulk change and the list
filters. Build on the fresh companies of `crm_steps.py`; a rule a scenario creates is deleted when it ends, and every
company is the scenario's own, so `make bdd TAGS=@crm` re-runs on one database."""

from __future__ import annotations

import io

from behave import given, then, when

from entirius_tests.crm import COMMUNICATOR, LEADS, company_ref, ok, poll, url

HANDOVER_RULE_ORDER = 998  # next to the condition rule of crm_core_steps (999); `order` is unique per channel
OVERLAP_RULE_ORDERS = (996, 997)
PAGE = {"page_size": 100}
PHONE_ONLY_HEADER = "company_name,domain,lead_type,phone"


def _timeline(context, alias: str) -> list[dict]:
    path = f"threads/{context.saved[f'{alias}_thread']}/"
    return ok(context.api.get(url(context, COMMUNICATOR, path)))["timeline"]


def _review(context, message_id: int) -> dict:
    return ok(context.api.get(url(context, COMMUNICATOR, f"review/{message_id}/")))


def _company(context, alias: str) -> dict:
    return ok(context.api.get(url(context, LEADS, f"companies/{context.saved[alias]}/")))


def _set_mode(context, alias: str, mode: str) -> dict:
    path = f"companies/{context.saved[alias]}/"
    return ok(context.api.patch(url(context, LEADS, path), json={"contact_mode": mode}))


@then('the company "{alias}" is in the contact mode "{mode}"')
def step_mode_is(context, alias, mode):
    """Polled: a deal opened in the request and the bulk change write the mode before they answer, but a handover
    or a stop may still be in the worker."""
    found = poll(lambda: _company(context, alias)["contact_mode"] == mode)
    assert found, f"company {context.saved[alias]} is {_company(context, alias)['contact_mode']}, expected {mode}"


@when('the company "{alias}" is switched to the contact mode "{mode}"')
def step_switch(context, alias, mode):
    answer = _set_mode(context, alias, mode)
    assert answer["contact_mode"] == mode and answer["contact_mode_changed_at"], f"company: {answer}"


@given('an active handover rule drafts the static mail "{template_key}"')
def step_handover_rule(context, template_key):
    """A `contact_mode_ai` rule (no stage) writing a draft for the primary contact; deleted when the scenario ends.
    No hooks needed: a fresh company has none."""
    body = {
        "trigger": "contact_mode_ai",
        "action": "communicate",
        "template_key": template_key,
        "contact_strategy": "primary",
        "require_hooks": False,
        "cooldown_hours": 0,
        "order": HANDOVER_RULE_ORDER,
    }
    rule = ok(context.api.post(url(context, LEADS, "rules/"), json=body), 201)
    context.add_cleanup(context.api.delete, url(context, LEADS, f"rules/{rule['id']}/"))


@given('two active rules on the stage "{stage}" draft the static mail "{template_key}"')
def step_two_rules(context, stage, template_key):
    """Two `communicate` rules that both match (orders 996 and 997, the first writes); deleted when the scenario
    ends."""
    stages = ok(context.api.get(url(context, LEADS, "stages/")))["results"]
    stage_id = next(row["id"] for row in stages if row["key"] == stage)
    body = {"trigger": "stage_entered", "stage_id": stage_id, "action": "communicate", "template_key": template_key}
    body |= {"contact_strategy": "primary", "require_hooks": False, "cooldown_hours": 0}
    for order in OVERLAP_RULE_ORDERS:
        rule = ok(context.api.post(url(context, LEADS, "rules/"), json={**body, "order": order}), 201)
        context.add_cleanup(context.api.delete, url(context, LEADS, f"rules/{rule['id']}/"))
        context.saved[f"rule.{order}"] = rule["id"]


@then('the review queue holds exactly one draft of the rules about the company "{alias}"')
def step_one_rule_draft(context, alias):
    context.add_cleanup(_skip_automated, context, alias)
    drafts = poll(lambda: _automated_drafts(context, alias))
    assert len(drafts) == 1, f"drafts of the rules: {[row['id'] for row in drafts or []]}"


@then('the second rule is recorded as skipped for the company "{alias}" in favour of the first')
def step_superseded(context, alias):
    first, second = (context.saved[f"rule.{order}"] for order in OVERLAP_RULE_ORDERS)
    params = {"company": context.saved[alias], **PAGE}
    runs = ok(context.api.get(url(context, LEADS, "rule-runs/"), params=params))["results"]
    outcomes = {run["rule_id"]: run for run in runs}
    assert outcomes[first]["outcome"] == "fired", f"rule runs: {runs}"
    assert outcomes[second]["outcome"] == "skipped", f"rule runs: {runs}"
    assert f"superseded_by_rule:{first}" in outcomes[second]["detail"], f"rule runs: {runs}"


@when('the rules of the stage "{stage}" run for the company "{alias}"')
def step_stage_rules(context, stage, alias):
    """`test/evaluate/` runs the rules of the stage synchronously, as entering it would in the worker."""
    body = {"company_id": context.saved[alias], "trigger": "stage_entered", "stage_key": stage}
    ok(context.api.post(url(context, LEADS, "test/evaluate/"), json=body))


@then('the company "{alias}" has no rule run "{outcome}"')
def step_no_rule_run(context, alias, outcome):
    params = {"company": context.saved[alias], **PAGE}
    runs = ok(context.api.get(url(context, LEADS, "rule-runs/"), params=params))["results"]
    assert not [run for run in runs if run["outcome"] == outcome], f"rule runs: {runs}"


@when('the handover rules run for the company "{alias}"')
def step_handover_rules(context, alias):
    body = {"company_id": context.saved[alias], "trigger": "contact_mode_ai"}
    ok(context.api.post(url(context, LEADS, "test/evaluate/"), json=body))


def _automated_drafts(context, alias: str) -> list[dict]:
    """Drafts in review about the company that a rule wrote (not the scenario's own draft of `crm_steps`)."""
    ref, own = company_ref(context.saved[alias]), context.saved.get(f"{alias}.message")
    rows = ok(context.api.get(url(context, COMMUNICATOR, "review/"), params={"escalated": "all", **PAGE}))
    return [row for row in rows["results"] if row["thread"]["subject_ref"] == ref and row["id"] != own]


def _skip_automated(context, alias: str) -> None:
    for row in _automated_drafts(context, alias):
        context.api.post(url(context, COMMUNICATOR, f"review/{row['id']}/skip/"), json={})


@then('the review queue holds a draft of the rules about the company "{alias}"')
def step_rule_draft(context, alias):
    """Polled (the handover runs in the worker); skipped when the scenario ends unless it was withdrawn."""
    context.add_cleanup(_skip_automated, context, alias)
    drafts = poll(lambda: _automated_drafts(context, alias))
    assert drafts, f"no draft of the rules about company {context.saved[alias]}"
    context.saved[f"{alias}.automated"] = drafts[0]["id"]


@then('the draft of the rules about the company "{alias}" is withdrawn with the reason "{reason}"')
def step_rule_draft_withdrawn(context, alias, reason):
    draft = _review(context, context.saved[f"{alias}.automated"])
    assert draft["status"] == "rejected", f"draft {draft['id']} is {draft['status']}"
    entries = [e for e in _timeline(context, alias) if e.get("message_id") == draft["id"]]
    assert any(e["reject_reason"] == reason for e in entries), f"timeline of the draft: {entries}"


@then('the draft of "{alias}" written at a person\'s request still waits for review')
def step_person_draft_kept(context, alias):
    draft = _review(context, context.saved[f"{alias}.message"])
    assert draft["status"] == "review_required", f"the person's draft {draft['id']} is {draft['status']}"


def _sent(context, alias: str) -> list[tuple[str, str]]:
    """Messages of the thread that left: a draft a rule wrote on the stage change waits in review and is not one."""
    entries = [e for e in _timeline(context, alias) if e["kind"] == "message"]
    return [(e["subject"], e["status"]) for e in entries if e["status"] == "sent"]


@then('the thread of the company "{alias}" got no follow-up')
def step_no_follow_up(context, alias):
    assert len(_sent(context, alias)) == 1, f"sent in the thread: {_sent(context, alias)}"


# --- Bulk change ---


def _bulk(context, ids: list[int], mode: str):
    body = {"company_ids": ids, "contact_mode": mode}
    context.response = context.api.post(url(context, LEADS, "companies/bulk-contact-mode/"), json=body)
    context.response_data = context.response.json()


@when('the companies "{first}" and "{second}" are switched to the contact mode "{mode}" in bulk')
def step_bulk(context, first, second, mode):
    _bulk(context, [context.saved[first], context.saved[second]], mode)


# --- Phones and the list filters ---


def _list_ids(context, alias: str, params: dict) -> list[int]:
    params = {"search": context.saved[f"{alias}.domain"], **params, **PAGE}
    rows = ok(context.api.get(url(context, LEADS, "companies/"), params=params))["results"]
    return [row["id"] for row in rows]


@then('the company "{alias}" {verb} in the list filtered by the contact mode "{modes}"')
def step_mode_filter(context, alias, verb, modes):
    ids = _list_ids(context, alias, {"contact_mode": modes})
    assert (context.saved[alias] in ids) == (verb == "is"), f"contact_mode={modes}: {ids}"


@then('the company "{alias}" {verb} in the list filtered by a phone "{value}"')
def step_phone_filter(context, alias, verb, value):
    ids = _list_ids(context, alias, {"has_phone": value})
    assert (context.saved[alias] in ids) == (verb == "is"), f"has_phone={value}: {ids}"


def _list_phone(context, alias: str) -> str:
    params = {"search": context.saved[f"{alias}.domain"], **PAGE}
    rows = ok(context.api.get(url(context, LEADS, "companies/"), params=params))["results"]
    return next(row for row in rows if row["id"] == context.saved[alias])["phone"]


@then('the list row of the company "{alias}" shows the phone "{phone}"')
def step_list_phone(context, alias, phone):
    assert _list_phone(context, alias) == phone, f"phone of the list row: {_list_phone(context, alias)!r}"


def _phone_only(context, alias: str, phone: str) -> None:
    """One row: the company of `alias` and a contact with a phone only (no name, no e-mail), in the request."""
    domain = context.saved[f"{alias}.domain"]
    csv = f"{PHONE_ONLY_HEADER}\n{context.saved[f'{alias}.name']},{domain},RETAILER,{phone}\n"
    files = {"file": ("bdd-crm-phone.csv", io.BytesIO(csv.encode()), "text/csv")}
    batch = ok(context.api.post(url(context, LEADS, "test/import-now/"), files=files))
    assert batch["status"] == "done" and not batch["skipped_count"], f"import: {batch}"


@when('a row with only the phone "{phone}" is imported for the company "{alias}"')
def step_phone_only_row(context, phone, alias):
    _phone_only(context, alias, phone)


@then('the company "{alias}" has {count:d} contacts with the phone "{phone}" and no e-mail')
def step_phone_contacts(context, alias, count, phone):
    contacts = _company(context, alias)["contacts"]
    found = [c for c in contacts if c["phone"] == phone and not c["email"]]
    assert len(found) == count, f"contacts: {[(c['email'], c['phone']) for c in contacts]}"
