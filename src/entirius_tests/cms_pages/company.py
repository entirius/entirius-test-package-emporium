# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""CRM company card (`/crm/companies/<id>?tab=`): header, actions, the five tabs (overview, timeline, deals, tasks,
contacts; the intel analysis is part of overview, `?tab=intel` lands there) and the hand-written mail."""

from __future__ import annotations

from playwright.sync_api import Locator, Page, expect

from entirius_tests.cms_e2e import CMS_BASE_URL

TIMEOUT_MS = 15000


class CompanyPage:
    def __init__(self, page: Page) -> None:
        self.page = page
        self.taps = 0

    def open(self, company_id: int, tab: str = "overview") -> None:
        self.page.goto(f"{CMS_BASE_URL}/crm/companies/{company_id}?tab={tab}")
        expect(self.page.get_by_test_id("company-actions")).to_be_visible(timeout=TIMEOUT_MS)

    def open_tab(self, tab: str) -> None:
        self.taps += 1
        self.page.get_by_test_id(f"company-tab-{tab}").click()

    def create_customer_button(self) -> Locator:
        """The won-stage action. A CRM card (leads >= 0.5.0) keeps it in the "more" menu, which this opens; call it
        once per `open()`."""
        more = self.page.get_by_test_id("company-more")
        if more.count():
            more.click()
        return self.page.get_by_test_id("company-create-customer")

    def expect_open(self) -> None:
        expect(self.page.get_by_test_id("company-actions")).to_be_visible(timeout=TIMEOUT_MS)

    def timeline_entry(self, text: str) -> Locator:
        return self.page.get_by_test_id("timeline-event").filter(has_text=text).first

    def task(self, task_id: int) -> Locator:
        return self.page.locator(f'[data-testid="task-row"][data-task="{task_id}"]')

    def write_mail(self, subject: str, body: str) -> None:
        """The hand-written mail of the company card: compose, send, the dialog closes."""
        self.page.get_by_test_id("company-compose").click()
        dialog = self.page.get_by_test_id("compose-dialog")
        dialog.get_by_test_id("compose-subject").locator("input").fill(subject)
        dialog.get_by_test_id("compose-body").locator("textarea").fill(body)
        dialog.get_by_test_id("compose-send").click()
        expect(dialog).to_be_hidden(timeout=TIMEOUT_MS)
