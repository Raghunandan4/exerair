import pytest

from exerair.core.storage import db
from exerair.services import auth, clinic, live


@pytest.fixture(autouse=True)
def tmp_db(tmp_path, monkeypatch):
    monkeypatch.setenv("EXERAIR_DB_DIR", str(tmp_path))


def mk(email, name):
    return auth.create_user(email, name, "password123")


def pair():
    patient = mk("pat@x.com", "Pat Patient")
    doc = mk("clinic@gmail.com", "Dr Clinic")
    clinic.register_clinician(doc.id, "Desert Breathing Clinic")
    return patient, doc


def test_clinician_registration():
    patient, doc = pair()
    assert clinic.is_clinician(doc.id) and not clinic.is_clinician(patient.id)
    assert clinic.get_clinician(doc.id)["clinic_name"] == "Desert Breathing Clinic"
    with pytest.raises(ValueError):
        clinic.register_clinician(doc.id, "   ")


def test_request_by_email_then_patient_approves():
    patient, doc = pair()
    r = clinic.request_access(doc.id, "PAT@x.com", "live")          # email match ignores case
    assert r["status"] == "pending" and r["created"] and r["patient"]["id"] == patient.id
    again = clinic.request_access(doc.id, "pat@x.com", "live")
    assert again["created"] is False and again["id"] == r["id"]
    pending = clinic.pending_for_patient(patient.id)
    assert len(pending) == 1 and pending[0]["scope"] == "live"
    assert pending[0]["clinic_name"] == "Desert Breathing Clinic" and pending[0]["clinician_email"] == "clinic@gmail.com"
    assert clinic.granted_scopes(doc.id, patient.id) == set()        # not yet
    assert clinic.decide(r["id"], patient.id, True) is True
    assert clinic.granted_scopes(doc.id, patient.id) == {"live"}
    assert clinic.pending_for_patient(patient.id) == []


def test_only_the_patient_can_decide():
    patient, doc = pair()
    other = mk("other@x.com", "Other")
    r = clinic.request_access(doc.id, "pat@x.com", "live")
    assert clinic.decide(r["id"], other.id, True) is False
    assert clinic.decide(r["id"], doc.id, True) is False
    assert clinic.granted_scopes(doc.id, patient.id) == set()


def test_bad_requests_are_rejected():
    patient, doc = pair()
    with pytest.raises(ValueError):
        clinic.request_access(doc.id, "nobody@x.com", "live")
    with pytest.raises(ValueError):
        clinic.request_access(doc.id, "clinic@gmail.com", "live")          # yourself
    with pytest.raises(ValueError):
        clinic.request_access(doc.id, "pat@x.com", "forever")
    with pytest.raises(PermissionError):
        clinic.request_access(patient.id, "clinic@gmail.com", "live")      # patients are not clinics
    other_doc = mk("doc2@x.com", "Doc Two")
    clinic.register_clinician(other_doc.id, "Second Clinic")
    with pytest.raises(ValueError):
        clinic.request_access(doc.id, "doc2@x.com", "live")                # target is a clinic


def test_denied_request_can_be_asked_again():
    patient, doc = pair()
    r = clinic.request_access(doc.id, "pat@x.com", "live")
    assert clinic.decide(r["id"], patient.id, False)
    assert clinic.granted_scopes(doc.id, patient.id) == set()
    r2 = clinic.request_access(doc.id, "pat@x.com", "live")
    assert r2["created"] and r2["id"] != r["id"]


def test_time_ranges_cover_narrower_ones():
    patient, doc = pair()
    assert clinic.time_access(doc.id, patient.id) == (False, 0)
    r = clinic.request_access(doc.id, "pat@x.com", "monthly")
    clinic.decide(r["id"], patient.id, True)
    assert clinic.time_access(doc.id, patient.id) == (True, 30)
    weekly = clinic.request_access(doc.id, "pat@x.com", "weekly")          # already covered
    assert weekly["status"] == "approved" and weekly["created"] is False
    yearly = clinic.request_access(doc.id, "pat@x.com", "yearly")
    assert yearly["created"] is True
    clinic.decide(yearly["id"], patient.id, True)
    assert clinic.time_access(doc.id, patient.id) == (True, 365)
    allt = clinic.request_access(doc.id, "pat@x.com", "all")
    clinic.decide(allt["id"], patient.id, True)
    assert clinic.time_access(doc.id, patient.id) == (True, None)


def test_patient_can_revoke_and_clinic_loses_access():
    patient, doc = pair()
    r = clinic.request_access(doc.id, "pat@x.com", "live")
    clinic.decide(r["id"], patient.id, True)
    grants = clinic.grants_of_patient(patient.id)
    assert grants[0]["scope"] == "live" and grants[0]["clinic_name"] == "Desert Breathing Clinic"
    assert clinic.revoke(grants[0]["id"], patient.id) is True
    assert clinic.revoke(grants[0]["id"], patient.id) is False
    assert clinic.granted_scopes(doc.id, patient.id) == set()
    with pytest.raises(PermissionError):
        live.read(doc.id, patient.id)


def test_patients_of_lists_statuses():
    patient, doc = pair()
    r = clinic.request_access(doc.id, "pat@x.com", "live")
    clinic.decide(r["id"], patient.id, True)
    clinic.request_access(doc.id, "pat@x.com", "weekly")
    rows = clinic.patients_of(doc.id)
    assert len(rows) == 1 and rows[0]["email"] == "pat@x.com"
    assert rows[0]["scopes"] == {"live": "approved", "weekly": "pending"}


def test_live_is_blocked_until_approved_then_streams_state_and_events():
    patient, doc = pair()
    live.publish(patient.id, {"target": 35})
    with pytest.raises(PermissionError):
        live.read(doc.id, patient.id)
    r = clinic.request_access(doc.id, "pat@x.com", "live")
    clinic.decide(r["id"], patient.id, True)
    live.add_event(patient.id, "Hit 5 cmH2O")
    live.add_event(patient.id, "Hit 15 cmH2O")
    data = live.read(doc.id, patient.id)
    assert data["live"] is True and data["state"] == {"target": 35}
    assert [e["text"] for e in data["events"]] == ["Hit 5 cmH2O", "Hit 15 cmH2O"]
    last = data["events"][-1]["id"]
    live.add_event(patient.id, "Missed 35 - trying again")
    more = live.read(doc.id, patient.id, last)
    assert [e["text"] for e in more["events"]] == ["Missed 35 - trying again"]
    assert live.is_live(patient.id) is True


def test_stale_state_means_not_training_and_clear_ends_the_session():
    patient, doc = pair()
    r = clinic.request_access(doc.id, "pat@x.com", "live")
    clinic.decide(r["id"], patient.id, True)
    live.publish(patient.id, {"target": 5})
    with db() as conn:
        conn.execute("UPDATE live_state SET updated = updated - 10 WHERE user_id = ?", (patient.id,))
    data = live.read(doc.id, patient.id)
    assert data["live"] is False and data["state"] is None and data["age"] >= 9
    live.publish(patient.id, {"target": 5})
    assert live.read(doc.id, patient.id)["live"] is True
    live.clear(patient.id)
    after = live.read(doc.id, patient.id)
    assert after["live"] is False and after["events"][-1]["text"] == "Session ended"


def test_event_feed_is_pruned():
    patient, doc = pair()
    for i in range(live.KEEP_EVENTS + 25):
        live.add_event(patient.id, f"e{i}")
    with db() as conn:
        n = conn.execute("SELECT COUNT(*) FROM live_events WHERE user_id = ?", (patient.id,)).fetchone()[0]
    assert n <= live.KEEP_EVENTS + 1


def test_live_calls_never_raise_even_for_unknown_users():
    live.publish(9999, {"x": 1})
    live.add_event(9999, "hello")
    live.clear(9999)


def test_access_log_is_visible_to_the_patient():
    patient, doc = pair()
    clinic.log_access(doc.id, patient.id, "Opened live training")
    clinic.log_access(doc.id, patient.id, "Viewed weekly data")
    log = clinic.access_log_for_patient(patient.id)
    assert [l["what"] for l in log] == ["Viewed weekly data", "Opened live training"]
    assert log[0]["clinic_name"] == "Desert Breathing Clinic"


def test_describe_reads_well():
    assert live.describe("hit", 75, 90) == "Hit 75 cmH2O"
    assert "stepping back to 75" in live.describe("back", 90, 75)
    assert "one last try at 90" in live.describe("recheck", 75, 90)
    assert live.describe("mystery", 1, 2) == "mystery"


def test_status_map_reports_newest_status_per_scope():
    patient, doc = pair()
    r = clinic.request_access(doc.id, "pat@x.com", "live")
    clinic.decide(r["id"], patient.id, False)
    clinic.request_access(doc.id, "pat@x.com", "live")
    clinic.request_access(doc.id, "pat@x.com", "weekly")
    assert clinic.status_map(doc.id, patient.id) == {"live": "pending", "weekly": "pending"}


def test_cancel_removes_only_waiting_requests():
    patient, doc = pair()
    clinic.request_access(doc.id, "pat@x.com", "live")
    assert clinic.cancel_request(doc.id, patient.id, "live") is True
    assert clinic.cancel_request(doc.id, patient.id, "live") is False
    assert clinic.pending_for_patient(patient.id) == []
    assert clinic.patients_of(doc.id) == []


def test_cancel_never_touches_an_approval():
    patient, doc = pair()
    r = clinic.request_access(doc.id, "pat@x.com", "live")
    clinic.decide(r["id"], patient.id, True)
    assert clinic.cancel_request(doc.id, patient.id, "live") is False
    assert clinic.granted_scopes(doc.id, patient.id) == {"live"}


def test_resend_gives_the_patient_a_fresh_request():
    patient, doc = pair()
    first = clinic.request_access(doc.id, "pat@x.com", "live")
    new_id = clinic.resend_request(doc.id, patient.id, "live")
    assert new_id is not None and new_id != first["id"]
    pending = clinic.pending_for_patient(patient.id)
    assert [r["id"] for r in pending] == [new_id]
    clinic.decide(new_id, patient.id, True)
    assert clinic.resend_request(doc.id, patient.id, "live") is None
    assert clinic.resend_request(doc.id, patient.id, "weekly") is None


def test_resend_after_a_denial_and_forget_patient():
    patient, doc = pair()
    r = clinic.request_access(doc.id, "pat@x.com", "live")
    clinic.decide(r["id"], patient.id, False)
    again = clinic.resend_request(doc.id, patient.id, "live")
    assert again is not None and len(clinic.pending_for_patient(patient.id)) == 1
    clinic.decide(again, patient.id, False)
    w = clinic.request_access(doc.id, "pat@x.com", "weekly")
    clinic.decide(w["id"], patient.id, True)
    assert clinic.forget_patient(doc.id, patient.id) >= 1
    assert clinic.granted_scopes(doc.id, patient.id) == {"weekly"}


def test_db_location_names_the_file(tmp_path):
    assert str(tmp_path) in clinic.db_location()


def test_clinic_is_online_only_while_its_heartbeat_is_fresh(monkeypatch):
    import time
    patient, doc = pair()
    assert clinic.is_online(doc.id) is False
    clinic.heartbeat(doc.id)
    assert clinic.is_online(doc.id) is True
    real = time.time
    monkeypatch.setattr(time, "time", lambda: real() + 60)
    assert clinic.is_online(doc.id) is False


def test_search_finds_clinics_and_shows_online_and_sharing():
    patient, doc = pair()
    clinic.heartbeat(doc.id)
    hits = clinic.search_clinics(patient.id, "")
    mine = next(h for h in hits if h["id"] == doc.id)
    assert mine["online"] is True and mine["scopes"] == {}
    assert doc.id in [h["id"] for h in clinic.search_clinics(patient.id, mine["clinic_name"][:2].lower())]
    assert clinic.search_clinics(patient.id, "zzzzqq") == []


def test_patient_can_connect_and_the_clinic_sees_it():
    patient, doc = pair()
    clinic.share_with_clinic(patient.id, doc.id, ["live", "monthly"])
    assert clinic.granted_scopes(doc.id, patient.id) == {"live", "monthly"}
    assert clinic.can_live(doc.id, patient.id)
    assert [x["patient_id"] for x in clinic.unseen_links(doc.id)] == [patient.id]
    clinic.mark_links_seen(doc.id, patient.id)
    assert clinic.unseen_links(doc.id) == []
    clinic.share_with_clinic(patient.id, doc.id, ["weekly"])          # update switches the rest off
    assert clinic.granted_scopes(doc.id, patient.id) == {"weekly"}
    assert clinic.unseen_ids(doc.id) == {patient.id}
    assert clinic.stop_sharing(patient.id, doc.id) >= 1
    assert clinic.granted_scopes(doc.id, patient.id) == set()


def test_sharing_approves_a_waiting_request_instead_of_duplicating_it():
    patient, doc = pair()
    clinic.request_access(doc.id, "pat@x.com", "live")
    clinic.share_with_clinic(patient.id, doc.id, ["live"])
    assert clinic.pending_for_patient(patient.id) == []
    assert clinic.granted_scopes(doc.id, patient.id) == {"live"}


def test_sharing_needs_something_and_a_real_clinic():
    import pytest
    patient, doc = pair()
    with pytest.raises(ValueError):
        clinic.share_with_clinic(patient.id, doc.id, [])
    with pytest.raises(ValueError):
        clinic.share_with_clinic(patient.id, 99999, ["live"])
