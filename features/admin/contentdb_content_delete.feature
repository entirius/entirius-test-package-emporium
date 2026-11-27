@contentdb @admin @delete
Feature: ContentDB Content DELETE — protected routes and system content
  As a CMS admin
  I want DELETE on protected drafts to fail with a readable 400 error
  So that I can distinguish "blocked by design" from a server crash

  Background:
    Given the test package has been imported
    And the channel is the primary channel
    And I am authenticated as an admin user

  Scenario: Unauthenticated DELETE returns 401
    When I DELETE the ContentDB admin endpoint "content/static-page/c0000001-0001-4000-8000-000000000001/" without auth
    Then the response status should be 401

  # The seed has a home draft in English and one in Polish, and contentdb counts drafts per route, not per language,
  # so an HTTP delete of the English home succeeds. The protection is tested where the state can be rolled back: the
  # service shell deletes the Polish draft, tries the English one and rolls the transaction back (needs
  # SERVICE_CONTAINER, zeno `make bdd` passes it). The second step proves both pages are still there.
  Scenario: Deleting the last home draft is refused and nothing is lost
    When every other home draft is deleted and "c0000001-0001-4000-8000-000000000001" is tried, in a transaction that is rolled back
    Then the deletion should be refused with "Cannot delete the last home page"
    When I GET the ContentDB admin endpoint "content/static-page/c0000001-0001-4000-8000-000000000001/"
    Then the response status should be 200
    When I GET the ContentDB admin endpoint "content/static-page/c0001001-0001-4000-8000-000000001001/"
    Then the response status should be 200

  Scenario: Deleting system content (megamenu header) is blocked with 400
    When I DELETE the ContentDB admin endpoint "layout-extender/header/c0000017-0001-4000-8000-000000000001/"
    Then the response status should be 400
    And the response data list should contain "Cannot delete system content"
