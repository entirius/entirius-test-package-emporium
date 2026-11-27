# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Step definitions for agreements-specific operations."""

from __future__ import annotations

import uuid

import requests
from behave import given, when


@given('I ensure agreements definition "{slug}" is cleaned up')
def step_ensure_agreement_cleaned(context, slug):
    """Ensure a definition slug is available for creation.

    Since agreements admin API soft-deletes (is_active=False, slug remains),
    we can't truly remove it. Instead, if the definition exists, we hard-delete
    it via the API. If the API doesn't support hard-delete, we just accept
    that creating with this slug may need a PATCH instead of POST.

    Strategy: DELETE (soft), then PATCH is_active back for later re-deletion.
    The CRUD test should use PATCH to reset state if definition already exists.
    """
    url = context.api.url(f"api/agreements/v2/admin/definitions/{slug}/")
    # Just try to delete — accept any result
    context.api.delete(url)


# --- Public cookie banner ---


def _decision(banner: dict, action: str, *, decline_optional: bool = False) -> dict[str, bool]:
    """Categories of a decision that fits `action`: required ones true; optional ones true only for accept_all."""
    accept = action == "accept_all"
    optional = [c["key"] for c in banner["categories"] if not c["required"]]
    categories = {c["key"]: True if c["required"] else accept for c in banner["categories"]}
    if action == "custom":
        categories[optional[0]] = True  # one optional category accepted, the others declined
    if decline_optional:
        categories[optional[-1]] = False
    return categories


def _post_cookie_consent(context, action: str, *, revision_offset: int = 0, decline_optional: bool = False) -> None:
    banner = context.response_data
    body = {
        "consent_id": str(uuid.uuid4()),
        "revision": banner["revision"] + revision_offset,
        "language": banner["language"],
        "action": action,
        "categories": _decision(banner, action, decline_optional=decline_optional),
    }
    url = context.api.url(f"api/agreements/v2/{context.channel}/cookie-consents/")
    context.response = requests.post(url, json=body, timeout=30)
    context.response_data = context.response.json()


@when('I record a cookie consent "{action}" for the fetched banner')
def step_record_cookie_consent(context, action):
    """Anonymous decision (no JWT, no key) built from the banner the previous step fetched."""
    _post_cookie_consent(context, action)


@when('I record a cookie consent "{action}" for the fetched banner with a stale revision')
def step_record_cookie_consent_stale(context, action):
    _post_cookie_consent(context, action, revision_offset=1)


@when('I record a cookie consent "{action}" for the fetched banner with a declined optional category')
def step_record_cookie_consent_declined(context, action):
    _post_cookie_consent(context, action, decline_optional=True)
