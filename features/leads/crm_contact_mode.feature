@leads @communicator @crm @crm-contact-mode
Feature: CRM contact mode — who works a company: the phone, a person or the AI
  As a sales manager
  I want automation to write only to the companies I hand to it, and a person's own mail to work everywhere
  So that a company we call or meet never gets an automated mail, audit or follow-up

  Data: the rules of the leads channel (fixtures/django_leads.cfg.yaml: new -> request_audit, contacted
  -> lead.cold.b2b) and the follow-up sequence (3/5/7 open days), the autostart sequence for the length of a scenario
  only. A company is `personal` unless the import or a change says otherwise. Every scenario imports its own company
  with a unique `bdd-` domain; the handover rule (`contact_mode_ai`, the static `reply.thanks`) exists for the length
  of its scenario only, and drafts a scenario leaves in review are skipped when it ends, so `make bdd TAGS=@crm` can be
  re-run on one database. Phone numbers are from the range reserved for drama (+44 7700 900xxx).

  Background:
    Given the channel is the primary channel
    And I am authenticated as an admin user
    And the channel clock is monday 10:00
    And the send counters of the reference week are cleared
    And the communicator channel is in "sandbox" mode
    And the sequence "followup" is the autostart sequence of the channel

  Scenario: A personally worked company gets no automated audit or draft from the rules
    Given a fresh company is imported as "company"
    When the rules of the stage "new" run for the company "company"
    And the rules of the stage "contacted" run for the company "company"
    Then the company "company" has a rule run "blocked"
    And the company "company" has an activity "blocked" containing "blocked: contact_mode"
    And the company "company" has no rule run "fired"
    And the review queue holds no draft about the company "company"

  Scenario: A person's draft and its mail work on a personally worked company
    Given a fresh company is imported as "company"
    Then the company "company" is in the contact mode "personal"
    When the company "company" is contacted with the static mail "reply.thanks"
    Then the mail of the company "company" has status "sent"
    And the company "company" is in stage "contacted"

  Scenario: A personally worked company gets no follow-up: the sequence stops as blocked
    Given a fresh company is imported as "company"
    And the company "company" is contacted with the static mail "reply.thanks"
    And the thread of the company "company" runs the sequence "followup" with a follow-up due
    When the channel clock moves 3 days forward
    And the beat send task has run
    Then the sequence in the thread of "company" is stopped with reason "blocked"
    And the thread of the company "company" got no follow-up
    And the company "company" has an activity "blocked" containing "blocked: contact_mode"

  Scenario: Rotation does not reach a company handed to a person
    Given a fresh company in the contact mode "ai" is imported as "company"
    And the company "company" gets a draft of the static mail "reply.thanks"
    When the company "company" is switched to the contact mode "personal"
    And I run the leads test action "rotate-now" with body
      """
      {}
      """
    Then the company "company" has rotation count 0

  Scenario: Switching to AI hands a company in an open stage past New to the mail queue
    Given an active handover rule drafts the static mail "reply.thanks"
    And a fresh company is imported as "company"
    And the company "company" moves through the stages "intel"
    When the company "company" is switched to the contact mode "ai"
    Then the company "company" has an activity "note" containing "contact mode: personal -> ai"
    And the company "company" has an activity "rule" containing "handover started"
    And the review queue holds a draft of the rules about the company "company"
    And the company "company" is in stage "intel"

  Scenario: Switching away from AI stops the sequence and withdraws the unsent automated draft only
    Given an active handover rule drafts the static mail "reply.thanks"
    And a fresh company in the contact mode "ai" is imported as "company"
    And the company "company" is contacted with the static mail "reply.thanks"
    And the thread of the company "company" runs the sequence "followup" with a follow-up due
    When the handover rules run for the company "company"
    Then the review queue holds a draft of the rules about the company "company"
    When the company "company" gets a draft of the static mail "reply.thanks"
    And the company "company" is switched to the contact mode "phone"
    Then the sequence in the thread of "company" is stopped with reason "manual"
    And the draft of the rules about the company "company" is withdrawn with the reason "contact mode changed"
    And the draft of "company" written at a person's request still waits for review
    And the company "company" has an activity "note" containing "automation stopped"

  Scenario: Opening a deal hands the company to a person
    Given a fresh company in the contact mode "ai" is imported as "company"
    When a deal "BDD contact mode deal" worth "1200.00" is opened on the company "company"
    Then the company "company" is in the contact mode "personal"
    And the company "company" has an activity "note" containing "contact mode: ai -> personal"

  Scenario: Several companies change their contact mode at once
    Given a fresh company is imported as "first"
    And a fresh company is imported as "second"
    When the companies "first" and "second" are switched to the contact mode "phone" in bulk
    Then the response status should be 200
    And the response field "updated" should equal integer 2
    And the company "first" is in the contact mode "phone"
    And the company "second" is in the contact mode "phone"
    When the companies "first" and "second" are switched to the contact mode "phone" in bulk
    Then the response field "updated" should equal integer 0

  Scenario: The company list filters by contact mode and phone and shows the phone
    Given a fresh company is imported as "company" with the columns
      | column | value           |
      | phone  | +44 7700 900123 |
    When the company "company" is switched to the contact mode "phone"
    Then the list row of the company "company" shows the phone "+44 7700 900123"
    And the company "company" is in the list filtered by the contact mode "phone"
    And the company "company" is in the list filtered by the contact mode "ai,phone"
    And the company "company" is not in the list filtered by the contact mode "personal"
    And the company "company" is in the list filtered by a phone "true"
    And the company "company" is not in the list filtered by a phone "false"

  Scenario: An imported row with only a phone adds a phone contact, once
    Given a fresh company is imported as "company"
    When a row with only the phone "+44 7700 900456" is imported for the company "company"
    And a row with only the phone "+44 7700 900456" is imported for the company "company"
    Then the company "company" has 1 contacts with the phone "+44 7700 900456" and no e-mail
    And the company "company" is in the list filtered by a phone "true"

  Scenario: Rule conditions and scoring can read the contact mode and the number of phones
    When I GET the v2 admin endpoint "leads/admin/{channel_idx}/fields/"
    Then the item with "name" equal to "contact_mode" should exist
    And the item with "name" equal to "phones_count" should exist
