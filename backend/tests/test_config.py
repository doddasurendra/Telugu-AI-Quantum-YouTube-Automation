import pytest
from pydantic import ValidationError

from backend.app.core.config import ProductionMode, Settings, Visibility


def make(**kw):
    return Settings(_env_file=None, **kw)


def test_safe_defaults_and_no_personal_data():
    s = make()
    assert s.REVIEWER_EMAIL == ""            # no personal email committed as default
    assert s.REVIEWER_WHATSAPP_NUMBER == ""
    assert s.EXPECTED_CHANNEL_HANDLE == "@SurendraTechVerse"
    assert s.PRODUCTION_MODE is ProductionMode.FACELESS
    assert s.DEFAULT_UPLOAD_VISIBILITY is Visibility.PRIVATE
    assert s.PUBLIC_PUBLISHING_ENABLED is False
    assert s.AUTO_SELECT_ENABLED is False
    assert s.TIMEZONE == "Asia/Kolkata"


def test_weights_must_sum_to_one():
    with pytest.raises(ValidationError, match="sum to 1.0"):
        make(WEIGHT_RECENCY=0.5)


def test_final_approval_cannot_be_disabled():
    with pytest.raises(ValidationError, match="MANDATORY_FINAL_APPROVAL"):
        make(MANDATORY_FINAL_APPROVAL=False)


@pytest.mark.parametrize("field,value", [
    ("DAILY_RESEARCH_TIME", "7am"),
    ("DAILY_RESEARCH_TIME", "24:00"),
    ("TIMEZONE", "Mars/Olympus"),
    ("EXPECTED_CHANNEL_HANDLE", "SurendraTechVerse"),
    ("PROJECT_CODE_PREFIX", "astra"),
])
def test_invalid_values_rejected(field, value):
    with pytest.raises(ValidationError):
        make(**{field: value})


def test_secrets_are_masked_in_repr():
    s = make(SMTP_PASSWORD="hunter2-very-secret")
    assert "hunter2" not in repr(s)
    assert "hunter2-very-secret" in s.secret_values()


def test_review_channels_default_email_only_and_never_empty():
    assert make().REVIEW_NOTIFICATION_CHANNELS == ["EMAIL"]
    assert make(REVIEW_NOTIFICATION_CHANNELS=["email", "WHATSAPP"]).REVIEW_NOTIFICATION_CHANNELS == ["EMAIL", "WHATSAPP"]
    for bad in ([], ["SMS"]):
        with pytest.raises(ValidationError):
            make(REVIEW_NOTIFICATION_CHANNELS=bad)
