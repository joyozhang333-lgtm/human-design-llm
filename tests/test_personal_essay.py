"""Synthetic engine charts check the report against its source, not personality validity."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
import json

import pytest

from human_design.engine import calculate_chart
from human_design.generation.facts import extract_chart_facts
from human_design.generation.validator import CHANNEL_RE, validate
from human_design.labels import AUTHORITY_PROFESSIONAL_LABELS, CHANNEL_LABELS
from human_design.personal_essay import build_personal_essay
from human_design.schema import InputLocation


# Same synthetic clock as test_chart_crosscheck. Include uncommon authorities and
# enough dates for every complete channel to appear as a cited narrative focus.
SAMPLES = (3, 5, 6, 7, 8, 10, 15, 19, 20, 22, 24, 26, 28, 29, 30, 49, 50, 57, 83, 87, 97, 124, 201, 256)


def _instant(index):
    return datetime(1950, 1, 1, tzinfo=UTC) + index * timedelta(days=103, minutes=137)


@pytest.fixture(scope="module")
def samples():
    charts = {index: calculate_chart(_instant(index)) for index in SAMPLES}
    return {index: (chart, build_personal_essay(chart)) for index, chart in charts.items()}


def _basis(essay):
    return "\n".join(item for chapter in essay["chapters"] for item in chapter["basis"])


def _channels(essay):
    return {"-".join(match.groups()) for match in CHANNEL_RE.finditer(_basis(essay))}


def test_sample_coverage(samples):
    assert {chart.summary.profile.code for chart, _ in samples.values()} == {
        "1-3", "1-4", "2-4", "2-5", "3-5", "3-6", "4-1", "4-6", "5-1", "5-2", "6-2", "6-3",
    }
    assert {chart.summary.authority.code for chart, _ in samples.values()} == {
        "solar-plexus", "sacral", "splenic", "ego-manifested", "ego-projected",
        "self-projected", "outer-authority", "lunar",
    }
    assert set.union(*(_channels(essay) for _, essay in samples.values())) == set(CHANNEL_LABELS)


@pytest.mark.parametrize("index", SAMPLES)
def test_chapters_and_evidence_match_the_engine(samples, index):
    chart, essay = samples[index]
    facts = extract_chart_facts(chart)
    assert essay["title"].strip() and essay["lead"].strip()
    assert len(essay["chapters"]) >= 3
    text = [essay["title"], essay["lead"]]
    for chapter in essay["chapters"]:
        assert chapter["title"].strip()
        for field in ("paragraphs", "basis"):
            lines = chapter[field]
            assert isinstance(lines, list) and lines and all(line.strip() for line in lines)
        text.extend([chapter["title"], *chapter["paragraphs"], *chapter["basis"]])
    evidence = _basis(essay)
    for label in (facts.type_cn, facts.strategy_cn, facts.profile_cn, AUTHORITY_PROFESSIONAL_LABELS[facts.authority_code]):
        assert label in evidence
    cited = _channels(essay)
    assert bool(cited) == bool(chart.channels)
    assert cited <= {channel.code for channel in chart.channels}
    for code in cited:
        assert CHANNEL_LABELS[code] in evidence
    result = validate("\n".join(text), facts)
    assert not result.has_hard, result.violations


def test_all_defined_and_reflector_do_not_invent_a_missing_structure(samples):
    full, full_essay = samples[5]
    assert len(full.centers) == 9 and all(center.defined for center in full.centers)
    assert "未定义" not in _basis(full_essay)
    reflector, reflector_essay = samples[87]
    assert reflector.summary.type.code == "reflector"
    assert not reflector.channels and not any(center.defined for center in reflector.centers)
    assert not _channels(reflector_essay)
    assert not any(label in _basis(reflector_essay) for label in CHANNEL_LABELS.values())


def test_profile_boundary_changes_the_prose_even_with_identical_channels():
    end = _instant(177)
    before, after = (calculate_chart(t) for t in (end - timedelta(minutes=1), end))
    assert [c.summary.profile.code for c in (before, after)] == ["3-6", "4-6"]
    assert before.channels == after.channels and before.summary.authority == after.summary.authority

    def prose(chart):
        return [p for chapter in build_personal_essay(chart)["chapters"] for p in chapter["paragraphs"]]

    assert prose(before) != prose(after)


def test_report_ignores_private_input_metadata(samples):
    chart, essay = samples[20]
    private_input = replace(
        chart.input, raw_birth_time="合成输入", birth_datetime_local="合成当地时间",
        timezone_name="Synthetic/Zone", location=InputLocation("合成查询", "合成地点", 0.0, 0.0),
    )
    masked = replace(chart, input=private_input, birth_datetime_utc="合成时刻", generated_at_utc="生成时刻")
    assert build_personal_essay(masked) == essay
    payload = json.dumps(essay, ensure_ascii=False)
    assert chart.birth_datetime_utc[:10] not in payload
    assert all(field not in payload for field in ("user_name", "birth_date", "timezone_name", "location"))
