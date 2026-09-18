import datetime as dt

from utils.time_parse import format_duration, parse_duration


def test_parse_duration_hours():
    assert parse_duration("1h") == dt.timedelta(hours=1)


def test_parse_duration_minutes():
    assert parse_duration("30m") == dt.timedelta(minutes=30)


def test_parse_duration_invalid():
    assert parse_duration("banana") is None
    assert parse_duration("") is None


def test_format_duration_roundtrip():
    assert format_duration(dt.timedelta(hours=1, minutes=30)) == "1h 30m"
    assert format_duration(dt.timedelta(days=7)) == "7d"
    assert format_duration(dt.timedelta(seconds=0)) == "0s"
