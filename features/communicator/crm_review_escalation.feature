@leads @communicator @crm @crm-escalation
Feature: CRM review escalation — a draft handed to the person who decides
  As a reviewer
  I want to hand a draft I cannot decide on to a colleague with a note
  So that it leaves my queue, waits in theirs, and they are told

  Data: the staff user `manager` of scripts/seed-access.py (may review). The admin user escalates; every scenario
  drafts its own fresh company's static `reply.thanks`, skipped when the scenario ends if it still waits. The
  target's bell is read when the scenario ends, so `make bdd TAGS=@crm` can be re-run on one database.

  Background:
    Given the channel is the primary channel
    And I am authenticated as an admin user
    And the communicator channel is in "sandbox" mode
    And a fresh company is imported as "company"
    And the company "company" gets a draft of the static mail "reply.thanks"

  Scenario: An escalated draft leaves the default queue and waits in the target's
    When the draft of "company" is escalated to the manager staff user
    Then the response status should be 200
    And the draft of "company" carries an escalation to the manager staff user with the note
    And the draft of "company" is not in the default review queue
    And the draft of "company" is in the review queue filtered by "only"
    And the draft of "company" is in the review queue filtered by "all"
    And the draft of "company" is not in the review queue filtered by "none"
    And the draft of "company" is in the manager staff user's queue of drafts escalated to them
    And the timeline of the company "company" shows the escalation to the manager staff user with the note

  Scenario: The target of an escalation is told in their bell
    When the draft of "company" is escalated to the manager staff user
    Then the manager staff user has a notification about the escalated draft of "company"
    And the editor staff user has no notification about the escalated draft of "company"

  Scenario: The target accepts the escalated draft and the escalation is closed
    When the draft of "company" is escalated to the manager staff user
    And the manager staff user accepts the draft of "company"
    Then the draft of "company" carries no escalation
    And the mail of the company "company" has status "approved"
    And the draft of "company" is not in the manager staff user's queue of drafts escalated to them

  Scenario: An escalation to a user who does not exist is refused
    When the draft of "company" is escalated to a user who does not exist
    Then the response status should be 400
    And the draft of "company" carries no escalation
    And the draft of "company" is in the default review queue
