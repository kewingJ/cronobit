from app.core.logging import loggable_path


def test_invitation_tokens_are_not_logged() -> None:
    assert (
        loggable_path("/api/v1/invitations/by-token/abc_DEF-123/accept")
        == "/api/v1/invitations/by-token/***/accept"
    )
    assert loggable_path("/api/v1/time-entries") == "/api/v1/time-entries"
