"""Synthetic chart coverage for the five narrative topics."""

from dataclasses import replace

import pytest

from human_design.engine import calculate_chart
from human_design.input import normalize_birth_input
from human_design.interpretation_maps import build_interpretation_map
from human_design.labels import CHANNEL_LABELS
from human_design.topic_essay import build_topic_essay

TOPICS = ("body", "talent", "wealth", "relationship", "mission")
SYNTHETIC_TIMES = (
    "1950-01-01T00:00+00:00",
    "1950-07-26T04:34+00:00",
    "2001-07-14T13:05+09:00",
    "1951-02-17T09:08+00:00",
    "1955-05-13T19:23+00:00",
    "1958-06-20T20:30+00:00",
    "1964-02-11T18:10+00:00",
    "1980-11-18T00:00+08:00",  # No channels
    "2007-10-05T04:28+08:00",  # Nine centers defined
)


def _text(essay):
    return essay["lead"] + "".join(p for c in essay["chapters"] for p in c["paragraphs"])


@pytest.mark.parametrize("timestamp", SYNTHETIC_TIMES)
def test_topic_essay_stays_within_chart_and_map(timestamp):
    chart = calculate_chart(normalize_birth_input(timestamp))
    actual = {c.code for c in chart.channels}
    paragraphs = set()
    for topic in TOPICS:
        package = build_interpretation_map(chart, map_type=topic)
        item_keys = {item.key for section in package.sections for item in section.items}
        essay = build_topic_essay(package)
        assert essay["title"] and essay["lead"]
        assert len(essay["chapters"]) == 3
        assert 650 <= len(_text(essay)) <= 1100
        assert timestamp not in str(essay)
        for chapter in essay["chapters"]:
            assert chapter["item_key"] in item_keys
            assert chapter["title"] and chapter["question"].endswith("？")
            assert len(chapter["basis"]) >= 2
            assert len(chapter["paragraphs"]) >= 2
            for paragraph in chapter["paragraphs"]:
                assert paragraph not in paragraphs
                paragraphs.add(paragraph)
        for key, label in CHANNEL_LABELS.items():
            if key not in actual:
                assert label not in str(essay)
        if not actual:
            assert "反映者" in _text(essay) or "没有完整通道" in _text(essay)
        if all(c.defined for c in chart.centers):
            assert "未定义" not in str(essay)
        if topic == "talent" and actual:
            key = essay["chapters"][0]["item_key"]
            assert key.removeprefix("talent.channel-") in actual
        if topic == "mission":
            sun = next(a for a in chart.personality.activations if a.planet_code == "sun")
            assert f"{sun.gate} 号闸门" in essay["lead"]


def test_unsupported_and_empty_maps_have_no_essay():
    chart = calculate_chart(normalize_birth_input(SYNTHETIC_TIMES[0]))
    package = build_interpretation_map(chart, map_type="body")
    assert build_topic_essay(replace(package, map_type="channel")) == {}
    assert build_topic_essay(replace(package, sections=())) == {}


def test_same_profile_has_different_examples_with_different_chart_structures():
    first, second = [
        calculate_chart(normalize_birth_input(t)) for t in (SYNTHETIC_TIMES[2], SYNTHETIC_TIMES[-1])
    ]
    assert first.summary.profile == second.summary.profile
    assert first.summary.authority == second.summary.authority
    for topic in TOPICS:
        a, b = [
            build_topic_essay(build_interpretation_map(c, map_type=topic)) for c in (first, second)
        ]
        assert _text(a) != _text(b)
