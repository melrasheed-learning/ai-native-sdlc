from ado_sync import issue_body, to_text


def test_board_html_becomes_plain_text_with_list_items():
    html = "<div>Customers <b>phone</b> us.</div><ul><li>one</li><li>two &amp; three</li></ul>"
    assert to_text(html) == "Customers phone us.\n- one\n- two & three"


def test_work_item_maps_to_an_intent_linked_back_with_ab_number():
    item = {"id": 123, "fields": {"System.Title": "Show next step", "System.AreaPath": "Claims\\Portal",
                                  "System.WorkItemType": "User Story",
                                  "System.CreatedBy": {"displayName": "J. Ortiz"}}}
    body = issue_body(item, "https://dev.azure.com/org/project/_workitems/edit/123")
    assert "### Problem\n_Not provided in Azure Boards._" in body
    assert "AB#123 · [User Story 123](https://dev.azure.com/org/project/_workitems/edit/123)" in body
    assert "Requested in Azure Boards by J. Ortiz." in body
    assert body.endswith("<!-- sdlc-source: azure-boards; external-id: AB#123 -->")
