"""Synthetic times and reference outputs from the offline cross-check in docs/chart-validation.md."""
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from human_design.engine import calculate_chart
from human_design.input import InputNormalizationError, normalize_birth_input, normalize_birth_time_range
from human_design.uncertainty import analyze_birth_time_range


def _instant(index: int) -> datetime:
    return datetime(1950, 1, 1, tzinfo=UTC) + index * timedelta(days=103, minutes=137)


@pytest.mark.parametrize("index,kind,authority,profile,channels", [
    (0, "classic-projector", "splenic", "1-3", "20-57 47-64"),
    (11, "manifesting-generator", "solar-plexus", "1-3", "02-14 13-33 19-49 23-43 24-61"),
    (19, "mental-projector", "outer-authority", "4-6", "23-43"),
    (20, "manifesting-generator", "sacral", "1-4", "11-56 20-34"),
    (30, "manifestor", "ego-manifested", "1-3", "13-33 25-51"),
    (50, "energy-projector", "ego-projected", "4-6", "23-43 25-51"),
    (87, "reflector", "lunar", "4-1", ""),
])
def test_reference_chart_structure(index, kind, authority, profile, channels):
    chart = calculate_chart(_instant(index))
    assert chart.summary.type.code == kind
    assert chart.summary.authority.code == authority
    assert chart.summary.profile.code == profile
    assert sorted(channel.code for channel in chart.channels) == channels.split()
    if authority == "splenic":
        assert "spleen" in {center.code for center in chart.centers if center.defined}
        assert any("spleen" in channel.centers for channel in chart.channels)


def test_all_26_planetary_activations_match_both_reference_calculators():
    chart = calculate_chart(_instant(20))
    planets = "sun earth moon north-node south-node mercury venus mars jupiter saturn uranus neptune pluto"
    for imprint, expected in [
        (chart.personality, "59.1 55.1 14.2 11.2 12.2 47.2 29.5 29.5 7.3 1.3 56.4 32.6 29.3"),
        (chart.design, "20.4 34.4 53.1 11.5 12.5 12.3 27.5 15.2 56.1 1.4 62.5 32.6 4.6"),
    ]:
        actual = {a.planet_code: f"{a.gate}.{a.line}" for a in imprint.activations}
        assert actual == dict(zip(planets.split(), expected.split(), strict=True))


def test_near_profile_boundary_warns_and_one_minute_changes_profile():
    end = _instant(177)
    result = analyze_birth_time_range(end - timedelta(minutes=1), end, interval_minutes=1)
    assert [row.summary.profile.code for row in result.samples] == ["3-6", "4-6"]
    assert any("人生角色" in note for note in calculate_chart(end).input.warnings)
    assert any("人生角色" in note for note in calculate_chart(_instant(20)).input.warnings)
    assert not calculate_chart(_instant(0)).input.warnings


@pytest.mark.parametrize("time,zone,message", [
    ("1988-04-17T02:20", "Asia/Shanghai", "不存在"),
    ("1988-09-11T01:30", "Asia/Shanghai", r"UTC\+09:00 或 UTC\+08:00"),
    ("2024-03-10T02:30", "America/New_York", "不存在"),
    ("2024-11-03T01:30", "America/New_York", "UTC-04:00 或 UTC-05:00"),
    ("2024-04-07T01:45", "Australia/Lord_Howe", "出现了两次"),
    ("2024-01-01", "UTC", "出生时间"),
])
def test_no_silent_guess_for_missing_or_ambiguous_clock(time, zone, message):
    with pytest.raises(InputNormalizationError, match=message):
        normalize_birth_input(time, timezone_name=zone)


def test_zone_aware_datetime_for_a_missing_hour_is_invalid():
    with pytest.raises(InputNormalizationError, match="不存在"):
        normalize_birth_input(datetime(2024, 3, 10, 2, 15, tzinfo=ZoneInfo("America/New_York")))


def test_historical_china_daylight_saving_uses_nine_hours():
    value = normalize_birth_input("1988-07-01T00:30", timezone_name="Asia/Shanghai")
    assert value.birth_datetime_utc == datetime(1988, 6, 30, 15, 30, tzinfo=UTC)


@pytest.mark.parametrize("start,end,expected", [
    ("2024-03-10T01:30", "2024-03-10T03:30", ["01:30-05:00", "03:00-04:00", "03:30-04:00"]),
    ("2024-11-03T00:30", "2024-11-03T02:30", [
        "00:30-04:00", "01:00-04:00", "01:30-04:00", "01:00-05:00",
        "01:30-05:00", "02:00-05:00", "02:30-05:00",
    ]),
    ("2024-11-03T01:30-04:00", "2024-11-03T01:30-05:00",
     ["01:30-04:00", "01:00-05:00", "01:30-05:00"]),
])
def test_time_window_counts_real_instants(start, end, expected):
    result = normalize_birth_time_range(start, end, timezone_name="America/New_York", interval_minutes=30)
    clocks = [s.chart_input.birth_datetime_local for s in result.samples]
    assert [stamp[11:16] + stamp[-6:] for stamp in clocks] == expected
    times = [s.birth_datetime_utc for s in result.samples]
    assert all(b - a == timedelta(minutes=30) for a, b in zip(times, times[1:]))


def test_inconsistent_offsets_and_ambiguous_endpoints_do_not_produce_a_window():
    with pytest.raises(InputNormalizationError, match="不符"):
        normalize_birth_time_range(
            "2024-11-03T01:00-03:00", "2024-11-03T01:30-05:00", timezone_name="America/New_York"
        )
    with pytest.raises(InputNormalizationError, match="回拨"):
        normalize_birth_time_range("2024-11-03T01:00", "2024-11-03T02:00", timezone_name="America/New_York")
