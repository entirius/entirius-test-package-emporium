# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Escalation steps (`@crm-escalation`): a draft in review handed to another reviewer with a note, the review queue
filters (`escalated=none|only|me|all`), the target's bell and the channel's default target. Build on the drafts of
`crm_steps.py` (`<alias>.message`); the bell is read with `read-all/` and the channel default put back when the
scenario ends."""

from __future__ import annotations

from behave import then, when

from entirius_tests.crm import COMMUNICATOR, NOTIFICATIONS, as_role, ok, poll, staff_id, url

PAGE = {"page_size": 100}
NOTE = "BDD: please decide on the price wording"
ESCALATED_TITLE = "escalated to you"
UNKNOWN_USER_ID = 99999


def _escalate(context, alias: str, body: dict) -> None:
    path = f"review/{context.saved[f'{alias}.message']}/escalate/"
    context.response = context.api.post(url(context, COMMUNICATOR, path), json={"note": NOTE, **body})
    context.response_data = context.response.json()


@when('the draft of "{alias}" is escalated to the {role} staff user')
def step_escalate(context, alias, role):
    context.add_cleanup(_read_bell, context, role)
    _escalate(context, alias, {"to_user_id": staff_id(context, role)})


@when('the draft of "{alias}" is escalated to a user who does not exist')
def step_escalate_unknown(context, alias):
    _escalate(context, alias, {"to_user_id": UNKNOWN_USER_ID})


def _in_queue(context, alias: str, escalated: str | None) -> bool:
    """The queue lists the oldest first: the scenario's draft is on the last page, so it is searched by count."""
    draft, params = context.saved[f"{alias}.message"], {**PAGE, **({"escalated": escalated} if escalated else {})}
    first = ok(context.api.get(url(context, COMMUNICATOR, "review/"), params=params))
    pages = max(1, -(-first["count"] // PAGE["page_size"]))
    for page in range(pages, 0, -1):
        rows = ok(context.api.get(url(context, COMMUNICATOR, "review/"), params={**params, "page": page}))
        if draft in [row["id"] for row in rows["results"]]:
            return True
    return False


@then('the draft of "{alias}" {verb} in the default review queue')
def step_default_queue(context, alias, verb):
    assert _in_queue(context, alias, None) == (verb == "is"), f"default queue, draft {verb}"


@then('the draft of "{alias}" {verb} in the review queue filtered by "{escalated}"')
def step_filtered_queue(context, alias, verb, escalated):
    assert _in_queue(context, alias, escalated) == (verb == "is"), f"escalated={escalated}, draft {verb}"


@then('the draft of "{alias}" {verb} in the {role} staff user\'s queue of drafts escalated to them')
def step_my_queue(context, alias, verb, role):
    with as_role(context, role):
        found = _in_queue(context, alias, "me")
    assert found == (verb == "is"), f"{role} escalated=me, draft {verb}"


@then('the draft of "{alias}" carries an escalation to the {role} staff user with the note')
def step_escalation_field(context, alias, role):
    path = f"review/{context.saved[f'{alias}.message']}/"
    escalation = ok(context.api.get(url(context, COMMUNICATOR, path)))["escalation"]
    assert escalation and escalation["escalated_to_id"] == staff_id(context, role), f"escalation: {escalation}"
    assert escalation["note"] == NOTE, f"escalation: {escalation}"


@then('the draft of "{alias}" carries no escalation')
def step_no_escalation(context, alias):
    path = f"review/{context.saved[f'{alias}.message']}/"
    escalation = ok(context.api.get(url(context, COMMUNICATOR, path)))["escalation"]
    assert escalation is None, f"escalation: {escalation}"


def _bell(context, role: str) -> list[dict]:
    with as_role(context, role):
        response = context.api.get(url(context, NOTIFICATIONS, "notifications/"), params=PAGE)
    return ok(response)["results"]


def _read_bell(context, role: str) -> None:
    """A personal entry nobody reads would escalate later and ring in other features."""
    with as_role(context, role):
        ok(context.api.post(url(context, NOTIFICATIONS, "notifications/read-all/"), json={}))


@then('the {role} staff user has a notification about the escalated draft of "{alias}"')
def step_escalation_bell(context, role, alias):
    ref = f"communicator.Message:{context.saved[f'{alias}.message']}"

    def found() -> list[dict]:
        return [row for row in _bell(context, role) if row["subject_ref"] == ref]

    rows = poll(found)
    # no personal data in the bell: the title names the draft and the template, the note stays on the draft
    assert len(rows) == 1 and ESCALATED_TITLE in rows[0]["title"], f"bell of {role}: {rows}"
    assert rows[0]["body"] == "", f"bell of {role}: {rows}"


@then('the {role} staff user has no notification about the escalated draft of "{alias}"')
def step_no_escalation_bell(context, role, alias):
    ref = f"communicator.Message:{context.saved[f'{alias}.message']}"
    rows = [row for row in _bell(context, role) if row["subject_ref"] == ref]
    assert not rows, f"bell of {role}: {rows}"


@when('the {role} staff user accepts the draft of "{alias}"')
def step_target_accepts(context, alias, role):
    path = f"review/{context.saved[f'{alias}.message']}/accept/"
    with as_role(context, role):
        accepted = ok(context.api.post(url(context, COMMUNICATOR, path), json={}))
    assert accepted["status"] == "approved", f"message: {accepted}"


@then('the timeline of the company "{alias}" shows the escalation to the {role} staff user with the note')
def step_escalation_timeline(context, alias, role):
    path = f"threads/{context.saved[f'{alias}_thread']}/"
    timeline = ok(context.api.get(url(context, COMMUNICATOR, path)))["timeline"]
    entries = [e for e in timeline if e["kind"] == "escalation"]
    assert len(entries) == 1 and entries[0]["escalation_note"] == NOTE, f"escalations: {entries}"
    assert entries[0]["message_id"] == context.saved[f"{alias}.message"], f"escalations: {entries}"
