from skillpath.governance.pii import mask_names, mask_obj, mask_text, pseudonym


def test_masks_each_pii_type():
    text = "Mail a.b@example.com, call +91 98765 43210, Aadhaar 2345 6789 0123, PAN ABCDE1234F."
    masked, found = mask_text(text)
    assert set(found) == {"EMAIL", "PHONE", "AADHAAR", "PAN"}
    for raw in ("example.com", "98765", "2345 6789", "ABCDE1234F"):
        assert raw not in masked


def test_aadhaar_is_not_half_matched_as_phone():
    masked, found = mask_text("Aadhaar 2345 6789 0123")
    assert found == ["AADHAAR"] and "[AADHAAR_MASKED]" in masked


def test_mask_obj_reports_paths():
    _, hits = mask_obj({"resume": {"summary": "x@y.io"}, "notes": ["ok", "call 9876543210"]})
    assert {h["path"] for h in hits} == {"resume.summary", "notes[1]"}


def test_own_name_masking_is_word_bounded():
    out = mask_names({"t": "Priya owns it; priyanka does not"}, "Priya Raman")
    assert out["t"] == "[NAME_MASKED] owns it; priyanka does not"


def test_pseudonym_is_stable_and_salted(monkeypatch):
    a = pseudonym("E1001")
    assert a == pseudonym("E1001") and a.startswith("EK-")
    monkeypatch.setenv("SKILLPATH_SALT", "other")
    assert pseudonym("E1001") != a


def test_b7_other_people_are_masked_but_ordinary_words_are_not():
    from skillpath.governance.pii import mask_people
    text = "Ask Vikram Sethi; Daniel signs off. The test team will review. vikram sethi again."
    out = mask_people(text, ["Vikram Sethi", "Daniel Mathew", "Test Candidate"])
    assert "Vikram" not in out and "Daniel" not in out and "vikram sethi" not in out
    assert "test team will review" in out          # common words in names are never masked on their own
