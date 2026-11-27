@agreements @v2 @public @cookie-banner
Feature: Cookie banner public API
  As a storefront visitor
  I want the channel's cookie banner and a way to record my decision
  So that analytics and marketing cookies start only with my consent

  # The seed publishes the module's cookie_banner fixture (scripts/seed-cookie-banner.py), so the banner is served
  # and decisions are logged anonymously: no JWT, no key. Every consent_id is random, so the feature re-runs on one
  # database. The tests never publish a version: a new revision would make the stack's visitors answer again.

  Background:
    Given the test package has been imported
    And the channel is the primary channel

  # --- Banner ---

  Scenario: The banner is served with its revision and categories
    When I GET the v2 admin endpoint "agreements/{channel_idx}/cookie-banner/?language=en" without auth
    Then the response status should be 200
    And the response field "language" should equal "en"
    And the response field "definition_slug" should equal "cookie-banner"
    And the response field "revision" should not be null
    And the response field "text" should not be empty
    And the response field "buttons" should be a dict
    And the list "categories" should contain an item with "key" equal to "necessary"
    And the list "categories" should contain an item with "key" equal to "analytics"
    And the list "categories" should contain an item with "key" equal to "marketing"

  Scenario: The banner speaks Polish
    When I GET the v2 admin endpoint "agreements/{channel_idx}/cookie-banner/?language=pl" without auth
    Then the response status should be 200
    And the response field "language" should equal "pl"
    And the list "categories" should contain an item with "label" equal to "Niezbędne"

  Scenario: The necessary category is required and grants no consent signal
    When I GET the v2 admin endpoint "agreements/{channel_idx}/cookie-banner/?language=en" without auth
    Then the list "categories" should contain an item with "required" equal to "True"
    And the list "categories" should contain an item with "consent_mode" equal to "[]"

  Scenario: A channel without a banner answers 404
    When I GET the v2 admin endpoint "agreements/bdd-no-such-channel/cookie-banner/" without auth
    Then the response status should be 404
    And the error response should have error code "NOT_FOUND"

  # --- Decisions ---

  Scenario Outline: A <action> decision is recorded
    When I GET the v2 admin endpoint "agreements/{channel_idx}/cookie-banner/?language=en" without auth
    Then I save the response field "revision" as "saved.revision"
    When I record a cookie consent "<action>" for the fetched banner
    Then the response status should be 201
    And the response field "action" should equal "<action>"
    And the response field "language" should equal "en"
    And the response field "revision" should equal "{saved.revision}"
    And the response field "consent_id" should not be null

    Examples:
      | action     |
      | accept_all |
      | reject_all |
      | custom     |
      | withdraw   |

  Scenario: A decision on an outdated revision is refused
    When I GET the v2 admin endpoint "agreements/{channel_idx}/cookie-banner/?language=en" without auth
    And I record a cookie consent "accept_all" for the fetched banner with a stale revision
    Then the response status should be 409
    And the error response should have error code "STALE_REVISION"

  Scenario: An accept_all decision that declines a category is refused
    When I GET the v2 admin endpoint "agreements/{channel_idx}/cookie-banner/?language=en" without auth
    And I record a cookie consent "accept_all" for the fetched banner with a declined optional category
    Then the response status should be 400
    And the error response should have error code "INVALID_REQUEST"
