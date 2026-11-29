import pytest

from lead_agent.config import load_settings


def test_development_defaults():
    settings = load_settings({})
    assert settings.environment == "development"
    assert settings.max_follow_ups == 3


def test_production_requires_secrets():
    with pytest.raises(ValueError, match="API_KEY"):
        load_settings({"ENVIRONMENT": "production"})


def test_production_configuration():
    settings = load_settings(
        {
            "ENVIRONMENT": "production",
            "API_KEY": "a" * 32,
            "WEBHOOK_SECRET": "b" * 32,
            "IDENTITY_KEY": "c" * 32,
        }
    )
    assert settings.is_production


@pytest.mark.parametrize(
    "values,match",
    [
        ({"ENVIRONMENT": "invalid"}, "ENVIRONMENT"),
        ({"MAX_FOLLOW_UPS": "x"}, "integer"),
        ({"MAX_REQUEST_BYTES": "1"}, "1024"),
        ({"RATE_LIMIT_PER_MINUTE": "0"}, "positive"),
    ],
)
def test_invalid_configuration(values, match):
    with pytest.raises(ValueError, match=match):
        load_settings(values)
