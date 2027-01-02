from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_inbox_search_proxy_uses_workspace_scoped_message_index():
    source = (ROOT / "app/api/rani/search/route.ts").read_text()
    page = (ROOT / "app/page.tsx").read_text()

    assert "/v1/messages/search?" in source
    assert 'workspace_id: cfg.workspaceId' in source
    assert 'cache: "no-store"' in source
    assert 'setSearchResults(Array.isArray(data) ? data : [])' in page
    assert 'onClick={() => void searchWorkspaceMessages()}' in page


def test_inbox_search_proxy_maps_normalized_messages_to_inbox_contract():
    source = (ROOT / "app/api/rani/search/route.ts").read_text()

    for field in [
        "message_id: item.id",
        "conversation_id: item.conversation_id",
        "participant_name: item.participant_name",
        "participant_id: item.participant_id",
        "body: item.body",
        "direction: item.direction",
        "timestamp: item.timestamp",
    ]:
        assert field in source
