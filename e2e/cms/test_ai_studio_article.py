# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""AI studio in the CMS, scenario 6: an article written step by step in Studio.

The article workflow of the service seeds (`article_workflow.json`, search phrases first since service 4.1.0):
New → brief → search phrases (primary picked) → questions (answered, approved) → insights → outline (one AI
correction) → draft → voice → edit → metadata (search preview) → cover scenes → cover (a variant picked) → document →
"Open draft in Pages": the draft exists and is not published; the run cost is shown. Every run is new (its own brief),
so the test re-runs on one seed.
The search-phrases step researches through the toolbox SEO app and every later step needs it: without the app
(`/api/ai-seo/`) the first step fails, so the test checks that failure and stops with a skip. The cover pictures come
from the toolbox media app (`fake` image provider).
An Approve without answers is refused: below the template's `min_answers` the minimum note turns into an alert, with
no minimum a required question says so. When neither applies (the fake model marked every question optional and the
template asks for no minimum) the test warns that the check was not exercised.
"""

from __future__ import annotations

import re
import warnings

import pytest
from playwright.sync_api import Locator, Page, expect

from entirius_tests import ai_studio_e2e as studio
from entirius_tests import ai_studio_pages as pages
from entirius_tests.cms_e2e import require_module

pytestmark = [require_module("enrichment"), pytest.mark.desktop_only]

TOPIC = "BDD e2e: stowing a sofa before a hard burn"
ANSWER = "Every sofa locks to the floor rail."
OUTLINE_INSTRUCTION = "Add a section on spare parts."
CONTENT_ADMIN = "api-admin/contentdb/v1/content/blog-post"


def step_panel(page: Page, key: str) -> Locator:
    """The panel of a step once it waits for review (its output and the approve primary, named by its next step)."""
    page.get_by_test_id(f"step-{key}").click()
    panel = page.get_by_test_id(f"step-panel-{key}")
    expect(panel.get_by_test_id("step-approve")).to_be_visible(timeout=pages.AI_TIMEOUT)
    return panel


def approve(panel: Locator) -> None:
    panel.get_by_test_id("step-approve").click()
    expect(panel.get_by_test_id("step-approve")).to_have_count(0, timeout=pages.AI_TIMEOUT)


@pytest.fixture
def started_runs(enrichment_api: studio.AdminApi):
    """Runs the test starts; one left open (a failed or skipped test) is cancelled afterwards."""
    uids: list[str] = []
    yield uids
    for uid in uids:
        if enrichment_api.get(f"{studio.ENRICHMENT}/runs/{uid}/")["status"] not in ("done", "cancelled"):
            enrichment_api.post(f"{studio.ENRICHMENT}/runs/{uid}/cancel/")


def test_article_run_end_to_end(
    admin_page: Page, enrichment_api: studio.AdminApi, started_runs: list[str], toolbox_seo: bool
):
    page = admin_page
    uid = _start_run(page)
    started_runs.append(uid)
    if not toolbox_seo:
        page.get_by_test_id("step-keywords").click()
        expect(page.get_by_test_id("step-panel-keywords").get_by_test_id("step-failed")).to_be_visible(
            timeout=pages.AI_TIMEOUT
        )
        pytest.skip("the search-phrases step needs the AI toolbox SEO app (/api/ai-seo/), not served yet")

    _pick_keywords(page)
    _answer_questions(page, enrichment_api, uid)
    approve(step_panel(page, "insights"))
    _correct_outline(page)
    for key in ("draft", "voice", "edit"):
        approve(step_panel(page, key))
    meta = step_panel(page, "meta")
    expect(meta.get_by_test_id("meta-cards").get_by_test_id("search-snippet")).to_be_visible()
    studio.shoot(page, "06-article-meta", meta)
    approve(meta)
    approve(step_panel(page, "cover_brief"))
    _pick_cover(page)
    _open_draft(page, enrichment_api, uid)


def _start_run(page: Page) -> str:
    dialog = pages.open_guided(page, "Article")
    dialog.get_by_role("textbox", name="Topic").fill(TOPIC)
    studio.shoot(page, "06-article-brief", dialog)
    dialog.get_by_role("button", name="Start").click()
    page.wait_for_url(re.compile(r"/enrichment/studio/[0-9a-f]+"))
    return page.url.split("?")[0].rsplit("/", 1)[-1]


def _answer_questions(page: Page, api: studio.AdminApi, uid: str) -> None:
    """Missing answers stop Approve; every question gets an answer, saved when the field is left."""
    panel = step_panel(page, "questions")
    value = _questions_value(api, uid)
    questions = value["questions"]
    if value.get("min_answers"):
        panel.get_by_test_id("step-approve").click()
        expect(panel.get_by_test_id("questions-minimum")).to_have_attribute("role", "alert")
    elif any(not question.get("optional") for question in questions):
        panel.get_by_test_id("step-approve").click()
        expect(panel.get_by_text("An answer is required").first).to_be_visible()
    else:
        warnings.warn("missing-answer check not exercised: no minimum and every question optional", stacklevel=2)
    expect(panel.get_by_test_id("step-approve")).to_be_visible()  # refused: the step still waits for review
    for index, question in enumerate(questions):
        _answer(panel.get_by_test_id(f"question-{index}"), question)
    panel.get_by_role("heading", name="Questions").click()  # leaving the field saves the answers
    expect(panel.get_by_test_id("answers-saved")).to_be_visible()
    expect(panel.get_by_test_id("answers-dirty")).to_be_hidden()
    studio.shoot(page, "06-article-questions", panel)
    approve(panel)


def _questions_value(api: studio.AdminApi, uid: str) -> dict:
    """The questions step's value: `questions` and, when the template asks for one, `min_answers`."""
    run = api.get(f"{studio.ENRICHMENT}/runs/{uid}/")
    proposal_id = next(step["proposal_id"] for step in run["steps"] if step["key"] == "questions")
    return api.get(f"{studio.ENRICHMENT}/proposals/{proposal_id}/")["proposed_value"]


def _answer(field: Locator, question: dict) -> None:
    """Free text, or the first choice (radio buttons, a dropdown for long lists)."""
    if not question.get("choices"):
        field.get_by_role("textbox").fill(ANSWER)
    elif field.get_by_role("radio").count():
        field.get_by_role("radio").first.check()
    else:
        field.get_by_role("combobox").click()
        field.page.get_by_role("option").first.click()


def _pick_keywords(page: Page) -> None:
    panel = step_panel(page, "keywords")
    table = panel.get_by_test_id("keywords-table")
    table.get_by_test_id(re.compile(r"^keyword-row-")).first.get_by_test_id("keyword-primary").click()
    expect(table.get_by_test_id("keywords-primary")).not_to_have_text("—")
    studio.shoot(page, "06-article-keywords", table)
    approve(panel)


def _correct_outline(page: Page) -> None:
    panel = step_panel(page, "outline")
    panel.get_by_test_id("correction-toggle").click()
    panel.get_by_test_id("correction-instruction").locator("textarea").fill(OUTLINE_INSTRUCTION)
    panel.get_by_test_id("correction-send").click()
    expect(panel.get_by_test_id("correction-busy")).to_be_hidden(timeout=pages.AI_TIMEOUT)
    expect(panel.get_by_test_id("thread-ask-2").get_by_test_id("ask-text")).to_have_text(OUTLINE_INSTRUCTION)
    studio.shoot(page, "06-article-outline", panel)
    approve(panel)


def _pick_cover(page: Page) -> None:
    """Approve stays off until a variant is picked; a card hides its radio, so the card (its label) is clicked."""
    panel = step_panel(page, "cover")
    expect(panel.get_by_test_id("step-approve")).to_be_disabled()
    pick = panel.get_by_test_id("cover-pick").first
    pick.locator("xpath=ancestor::label[1]").click()
    expect(pick).to_be_checked()
    studio.shoot(page, "06-article-cover", panel)
    approve(panel)


def _open_draft(page: Page, api: studio.AdminApi, uid: str) -> None:
    """Approving the document creates the ContentDB draft — not published — and the run shows what it cost."""
    approve(step_panel(page, "compose"))
    expect(page.get_by_test_id("run-cost")).to_contain_text("$")
    link = page.get_by_test_id("open-draft")
    expect(link).to_be_visible()
    studio.shoot(page, "06-article-document", page.get_by_test_id("step-panel-compose"))
    draft = api.get(f"{studio.ENRICHMENT}/runs/{uid}/")["subject_ref"]
    assert draft, "the finished run names no draft"
    link.click()
    expect(page).to_have_url(re.compile(re.escape(draft)))
    assert api.get(f"{CONTENT_ADMIN}/{draft}/")["data"], "the draft is missing in ContentDB"
    assert api.get(f"{CONTENT_ADMIN}/{draft}/published/")["pagination"]["records"] == 0, "the draft is published"
