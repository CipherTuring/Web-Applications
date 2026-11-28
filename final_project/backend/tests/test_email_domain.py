import pytest

from app.email_domain import InvalidInstitutionalEmail, normalize_institutional_email

D = "yachaytech.edu.ec"


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("a@yachaytech.edu.ec", "a@yachaytech.edu.ec"),
        (" A@YachayTech.edu.ec ", "a@yachaytech.edu.ec"),
        ("juan.perez@yachaytech.edu.ec", "juan.perez@yachaytech.edu.ec"),
        ("maria_l+test@yachaytech.edu.ec", "maria_l+test@yachaytech.edu.ec"),
    ],
)
def test_accepts_institutional(raw, expected):
    assert normalize_institutional_email(raw, D) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "a@evilyachaytech.edu.ec",
        "a@yachaytech.edu.ec.evil.com",
        "a@sub.yachaytech.edu.ec",
        "a@gmail.com",
        "a@yachaytech.edu",
        "a@@yachaytech.edu.ec",
        "a@b@yachaytech.edu.ec",
        "@yachaytech.edu.ec",
        ".a@yachaytech.edu.ec",
        "a..b@yachaytech.edu.ec",
        "a b@yachaytech.edu.ec",
        "yachaytech.edu.ec",
        "",
    ],
)
def test_rejects_others(raw):
    with pytest.raises(InvalidInstitutionalEmail):
        normalize_institutional_email(raw, D)
