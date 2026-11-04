import pytest

from exerair.services import assistant, auth, clinics, consult


@pytest.fixture(autouse=True)
def tmp_db(tmp_path, monkeypatch):
    monkeypatch.setenv("EXERAIR_DB_DIR", str(tmp_path))


def _user(email="c@x.com"):
    return auth.create_user(email, "Cam Test", "password123")


def test_directory_has_unique_ids_and_both_kinds():
    ids = [c.id for c in clinics.list_contacts()]
    assert len(ids) == len(set(ids))
    assert {"doctor", "clinic"} <= {c.kind for c in clinics.list_contacts()}


def test_create_describe_and_revoke_share():
    u = _user()
    s = consult.create_share(u.id, "dr-chen", "chat", ["progress"], ["mip", "mep"], "30d", "hello")
    assert [x.id for x in consult.list_active_shares(u.id)] == [s.id]
    assert "Inhale" in consult.describe_share(s)
    assert consult.revoke_share(u.id, s.id) is True
    assert consult.list_active_shares(u.id) == []
    assert consult.revoke_share(u.id, s.id) is False


def test_share_validation():
    u = _user()
    with pytest.raises(consult.ConsultError):
        consult.create_share(u.id, "dr-chen", "chat", [], ["mip"], "30d", "")
    with pytest.raises(consult.ConsultError):
        consult.create_share(u.id, "nobody", "chat", ["plan"], [], "30d")
    with pytest.raises(consult.ConsultError):
        consult.create_share(u.id, "dr-chen", "chat", ["plan"], ["bogus"], "30d")
    s = consult.create_share(u.id, "dr-chen", "voice", ["plan"], [], "7d")
    assert consult.describe_share(s) == "No health data shared"


def test_cannot_revoke_someone_elses_share():
    a, b = _user("a@x.com"), _user("b@x.com")
    s = consult.create_share(a.id, "dr-chen", "chat", ["plan"], [], "7d")
    assert consult.revoke_share(b.id, s.id) is False
    assert consult.get_share(b.id, s.id) is None
    assert len(consult.list_active_shares(a.id)) == 1


def test_chat_memory_and_announce_once():
    u = _user()
    s = consult.create_share(u.id, "dr-chen", "chat", ["plan"], ["mip"], "7d")
    assert consult.announce_share(u.id, "dr-chen", s) is True
    assert consult.announce_share(u.id, "dr-chen", s) is False
    consult.add_message(u.id, "dr-chen", "me", "hi")
    assert [m.sender for m in consult.chat_history(u.id, "dr-chen")] == ["system", "me"]
    reply = consult.contact_reply(clinics.get_contact("dr-chen"), "I have chest pain")
    assert "911" in reply


def test_assistant_urgent_and_topics():
    assert "911" in assistant.reply("I can't breathe")
    assert "30 reps" in assistant.reply("how do daily goals work")
    assert "doctor" in assistant.reply("something unrelated").lower()
