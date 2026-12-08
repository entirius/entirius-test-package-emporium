@communicator @crm @crm-closed-days
Feature: Closed days of the send policy — nothing leaves and no follow-up starts while the office is closed
  As the sales team
  I want to close sending for a holiday break
  So that approved mail and follow-ups wait for the first open day instead of landing in a closed week

  Data: the send policy of fixtures/django_communicator.cfg.yaml (business days 08:00-17:00 in the channel
  timezone) and the follow-up sequence (first step 3 open days after the first mail). The channel clock runs
  in the holiday-free reference week (Monday 2026-09-21); a closed period a scenario adds is deleted when it ends,
  and the Background drains every due message and empties the sandbox mailbox, so the feature re-runs on one
  database. Every scenario counts only the sandbox mail to its own address.

  Background:
    Given I am authenticated as an admin user
    And the channel is the primary channel
    And the channel clock is monday 10:00
    And the send counters of the reference week are cleared
    And the communicator channel is in "sandbox" mode
    And the beat has drained every due message
    And the sandbox mailbox is empty

  Scenario: Mail approved before a closed range waits through it and leaves on the first open day after
    Given the channel clock is monday 18:00
    And the send policy is closed from tuesday to wednesday of the reference week
    When I create an approved "followup" message to "bdd-closed-days@example-shop-1.test" as "saved.closed"
    And the beat send task has run
    Then the outbound message "saved.closed" has status "approved"
    And the outbound message "saved.closed" has its next slot on thursday at 08:00
    Given the channel clock is tuesday 10:00
    When the beat send task has run
    Then the sandbox mailbox holds 0 messages to "bdd-closed-days@example-shop-1.test"
    And the outbound message "saved.closed" has status "approved"
    Given the channel clock is thursday 10:00
    When the beat send task has run
    Then the outbound message "saved.closed" has status "sent"
    And the sandbox mailbox holds 1 messages to "bdd-closed-days@example-shop-1.test"

  Scenario: A follow-up due on a closed day is not created there but on the first open day after
    When I create an approved "followup" message to "bdd-closed-followup@example-shop-1.test" as "saved.first"
    And the beat send task has run
    And I start the "followup" sequence in the thread of "saved.first"
    And the send policy is closed from thursday to thursday of the reference week
    And the channel clock moves 3 days forward
    And the beat send task has run
    Then the sandbox mailbox holds 1 messages to "bdd-closed-followup@example-shop-1.test"
    When the channel clock moves 1 days forward
    And the beat send task has run
    Then the sandbox mailbox holds 2 messages to "bdd-closed-followup@example-shop-1.test"
    And the last sandbox message to "bdd-closed-followup@example-shop-1.test" references the first one
