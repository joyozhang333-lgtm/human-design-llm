"""Readings and their follow-ups must refer to real items from the same synthetic chart."""

from datetime import UTC, datetime, timedelta

import pytest

from human_design.channel_essay import build_channel_essay, channel_lead
from human_design.engine import calculate_chart
from human_design.generation.facts import extract_chart_facts
from human_design.generation.validator import CHANNEL_RE, validate
from human_design.interpretation_maps import build_interpretation_map
from human_design.labels import AUTHORITY_PROFESSIONAL_LABELS, CENTER_LABELS, CHANNEL_LABELS


# Synthetic sequence from test_chart_crosscheck. Covers all 36 channels and
# includes the separate ego variants and a chart with no complete channels.
SAMPLES = (1, 2, 6, 8, 19, 26, 29, 30, 50, 68, 78, 87, 162, 182)


@pytest.fixture(scope="module")
def reports():
    start = datetime(1950, 1, 1, tzinfo=UTC)
    return {
        index: build_interpretation_map(
            calculate_chart(start + index * timedelta(days=103, minutes=137)),
            map_type="channels",
        )
        for index in SAMPLES
    }


def _codes(text):
    return {"-".join(m.groups()) for m in CHANNEL_RE.finditer(text)}


def test_every_channel_has_its_own_article(reports):
    articles = {
        chapter["item_key"]: chapter
        for package in reports.values() for chapter in package.essay["chapters"][:-1]
    }
    assert articles.keys() == {f"channels.{code}" for code in CHANNEL_LABELS}
    for field in ("title", "question"):
        assert len({article[field] for article in articles.values()}) == len(articles)
    paragraphs = []
    for article in articles.values():
        assert 200 <= len("".join(article["paragraphs"])) <= 320
        paragraphs.extend(article["paragraphs"])
    assert len(set(paragraphs)) == len(paragraphs)


@pytest.mark.parametrize("index", SAMPLES)
def test_evidence_and_follow_up_match_the_engine(reports, index):
    package = reports[index]
    chart = package.chart
    essay = package.essay
    assert essay == build_channel_essay(package)
    assert essay["title"].strip() and essay["lead"] == channel_lead(chart)
    assert len(essay["chapters"]) == len(chart.channels) + 1
    keys = {item.key for section in package.sections for item in section.items}
    text = [essay["title"], essay["lead"]]
    for chapter in essay["chapters"]:
        assert chapter["item_key"] in keys
        assert chapter["title"].strip() and chapter["question"].endswith("？")
        for field in ("paragraphs", "basis"):
            assert chapter[field] and all(line.strip() for line in chapter[field])
        text.extend([chapter["title"], *chapter["paragraphs"], *chapter["basis"], chapter["question"]])
    for channel, chapter in zip(chart.channels, essay["chapters"][:-1], strict=True):
        evidence = "".join(chapter["basis"])
        assert chapter["item_key"] == f"channels.{channel.code}"
        assert CHANNEL_LABELS[channel.code] in evidence
        assert all(CENTER_LABELS[center] in evidence for center in channel.centers)
    assert _codes("".join(text)) == {ch.code for ch in chart.channels}
    verdict = validate("\n".join(text), extract_chart_facts(chart))
    assert not verdict.has_hard, verdict.violations

    last = essay["chapters"][-1]
    evidence = " ".join(last["basis"])
    assert AUTHORITY_PROFESSIONAL_LABELS[chart.summary.authority.code] in evidence
    if not chart.channels:
        assert last["item_key"] == "channels.environmental-activation"
        assert "没有完整通道" in essay["lead"]
        assert not any(name in "".join(text) for name in CHANNEL_LABELS.values())
    elif len(chart.channels) == 1:
        assert last["item_key"] == "channels.integration"
        assert _codes(evidence) == {chart.channels[0].code}
    else:
        assert last["item_key"] == "channels.combination"
        assert len(_codes(evidence)) == 2
        pair = [c for c in chart.channels if c.code in _codes(evidence)]
        shared = set(pair[0].centers).intersection(pair[1].centers)
        body = "".join(last["paragraphs"])
        assert all(CHANNEL_LABELS[channel.code] in body for channel in pair)
        if shared:
            assert any(CENTER_LABELS[center] in body for center in shared)
        else:
            assert "各自连着不同的中心" in body


def test_shortened_package_does_not_link_to_omitted_items(reports):
    brief = build_interpretation_map(reports[6].chart, map_type="channels", depth="brief")
    keys = {item.key for section in brief.sections for item in section.items}
    essay = build_channel_essay(brief)
    assert {c["item_key"] for c in essay["chapters"]} == keys - {"channels.maturation"}
