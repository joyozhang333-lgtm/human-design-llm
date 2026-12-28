"""Synthetic chart fixtures exercise factual accuracy, not personality validity."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from human_design.body_energy import build_body_energy_profile
from human_design.channel_guides import CHANNEL_LINES, CHANNEL_PRACTICES
from human_design.engine import calculate_chart
from human_design.generation.cache import GenerationCache
from human_design.generation.consultation import local_consultation
from human_design.generation.facts import extract_chart_facts
from human_design.generation.fallback import build_l2
from human_design.generation.llm_engine import generate_detail_reading
from human_design.generation.prompt_builder import build_l1_prompt, build_l2_prompt
from human_design.generation.validator import build_repair_instruction, validate
from human_design.input import normalize_birth_input
from human_design.interpretation_maps import build_interpretation_map
from human_design.labels import CHANNEL_LABELS
from human_design.web_models import ChatMessage, ChatSession


@pytest.fixture(scope="module")
def chart():
    return calculate_chart(normalize_birth_input("1970-02-04T12:00:00+08:00"))


@pytest.fixture(scope="module")
def package(chart):
    return build_interpretation_map(chart, map_type="channels")


@pytest.fixture()
def session():
    return ChatSession("session_test", "chart_test", "overview", (), "", "")


def test_channel_notes_give_distinct_observations(chart):
    assert set(CHANNEL_LINES) == set(CHANNEL_PRACTICES) == set(CHANNEL_LABELS)
    assert len(set(CHANNEL_PRACTICES.values())) == 36
    notes = build_body_energy_profile(chart).channel_notes
    assert len({note.practice for note in notes}) == len(notes)
    for note in notes:
        assert CHANNEL_LINES[note.code] in note.expression
        assert note.practice == CHANNEL_PRACTICES[note.code]


@pytest.mark.parametrize("claim,kind", [
    ("你是显示者。", "chart_conflict"),
    ("你的人生角色是 5/1。", "chart_conflict"),
    ("你的喉咙中心已定义。", "chart_conflict"),
    ("你的荐骨中心是开放的。", "chart_conflict"),
    ("你是情绪权威。", "authority_name_conflict"),
    ("你的Emotional Authority适合隔夜再看。", "authority_name_conflict"),
    ("闸门 99 被激活。", "fabricated_gate"),
    ("你有25—51通道。", "fabricated_channel"),
])
def test_model_claims_checked_against_chart(chart, claim, kind):
    result = validate(claim, extract_chart_facts(chart))
    assert result.has_hard
    assert any(code == kind for code, _ in result.violations)
    assert len(build_repair_instruction(result.violations).splitlines()) > 2


def test_typography_and_ranges_are_not_hallucinations(chart):
    facts = extract_chart_facts(chart)
    assert validate("你是生产者，人生角色是 2/4。14–2 通道可以观察 3-5 天。", facts).ok
    assert validate(build_l2(facts), facts).ok
    assert "最强通道" not in build_l1_prompt(facts)[-1]["content"]


@pytest.mark.parametrize("stamp,expected", [
    ("1980-11-18T00:00:00+08:00", "没有完整通道"),
    ("2007-10-05T04:28:00+08:00", "不得虚构开放中心"),
])
def test_prompt_does_not_force_an_absent_structure(stamp, expected):
    chart = calculate_chart(normalize_birth_input(stamp))
    facts = extract_chart_facts(chart)
    assert expected in build_l2_prompt(facts)[-1]["content"]
    assert validate(build_l2(facts), facts).ok


def test_correct_channel_or_gate_to_review_is_selected(package, session):
    answer = local_consultation(package, "我的14-2通道呢？", None, session)
    assert "02-14" in answer and "荐骨中心" in answer
    assert answer.count("？") == 1
    assert len(answer.split("\n\n")) == 3
    assert "没有定义 25-51" in local_consultation(package, "我的25-51通道呢", None, session)
    assert "36 条完整通道" in local_consultation(package, "我的13-7呢", None, session)
    assert "02-14" in local_consultation(package, "闸门14有激活吗", None, session)
    assert "没有 99 号闸门" in local_consultation(package, "99号闸门呢", None, session)
    assert "47-64" in local_consultation(package, "这条呢", "channels.47-64", session)


def test_correction_overrides_selected_report(package, session):
    previous = session.append(ChatMessage("user", "我擅长什么？", ""))
    answer = local_consultation(package, "这不像我，我的经历正好相反。", "channels.47-64", previous)
    assert "把不符合的判断放下" in answer
    assert "47-64" not in answer
    assert "时区" in local_consultation(package, "跟别的网站排盘结果对不上", None, previous)
    assert "报价" in local_consultation(package, "我怎么报价", None, previous)
    assert "情绪中心未定义" in local_consultation(package, "我和伴侣吵架", None, previous)


def test_llm_detail_cache_does_not_mix_sections(tmp_path, chart):
    answers = iter(["先看中心的状态。", "再看每条通道。"])
    provider = SimpleNamespace(
        model="synthetic", configured=True, chat=lambda _: SimpleNamespace(content=next(answers))
    )
    cache = GenerationCache(tmp_path / "cache.db")

    def detail(key):
        return generate_detail_reading(chart, key, provider=provider, cache=cache, mode="llm").body

    assert detail("centers") == "先看中心的状态。"
    assert detail("channels") == "再看每条通道。"
    assert detail("centers") == "先看中心的状态。"


def test_opt_in_prompt_minimizes_known_profile_and_history(monkeypatch):
    from fastapi.testclient import TestClient
    from human_design.web_api import HumanDesignWebStore, create_app

    captured = []
    monkeypatch.setenv("DEEPSEEK_API_KEY", "synthetic")

    def chat(self, messages):
        captured.extend(message["content"] for message in messages)
        return SimpleNamespace(content="我们先看这次工作。你想怎么安排？")

    monkeypatch.setattr("human_design.web_api.DeepSeekClient.chat", chat)
    client = TestClient(create_app(HumanDesignWebStore()))
    chart = client.post("/api/charts", json={
        "birth_date": "1970-02-04", "birth_time": "12:00", "timezone_name": "Asia/Shanghai",
        "city": "测试市", "region": "测试省", "user_name": "虚构昵称",
    }).json()
    first = client.post("/api/chat", json={
        "chart_id": chart["chart_id"], "question": "虚构昵称，1970年2月4日，测试市，我要不要接这份工作？",
    }).json()
    assert captured == []
    response = client.post("/api/chat", json={
        "chart_id": chart["chart_id"], "session_id": first["session_id"],
        "question": "出生时间是12:00，测试省。这个项目应该怎样安排？", "external_ai_consent": True,
        "map_type": "channels", "map_item_key": "channels.47-64",
    })
    assert response.status_code == 200
    prompt = "\n".join(captured)
    assert "这个项目" in prompt and "接这份工作" in prompt
    assert "47-64" in prompt and "咨询师:" in prompt
    assert not any(word in prompt for word in (
        "1970", "12:00", "测试省", "测试市", "虚构昵称", "Asia/Shanghai", "结尾给 2 个",
    ))


def test_default_questions_and_different_followup_topics_are_distinct(package, session):
    answers = [local_consultation(package, question, None, session) for question in (
        "为什么有时答应得很快，后来却后悔？",
        "怎样判断一个机会值不值得投入？",
        "我的天赋怎样练成稳定能力？",
    )]
    assert len(set(answers)) == 3
    assert "后悔" in answers[0] and "Sacral Authority" in answers[1] and "02-14" in answers[2]
    assert "喉咙中心未定义" in local_consultation(package, "我的喉咙中心呢？", "channels.47-64", session)
    assert "时间范围" in local_consultation(package, "我出生时间不准", None, session)


@pytest.mark.parametrize("reply", ["我不太认同", "我不是很认同", "这不太准确", "这个不太符合我的情况"])
def test_soft_correction_preserves_lived_example(package, session, reply):
    question = reply + "。我往往先答应工作，过两天才觉得不愿意。"
    text = local_consultation(package, question, "channels.47-64", session)
    assert "收回" in text and "答应在先" in text
    assert "47-64" not in text and "时区" not in text
    assert text.count("？") == 1


def test_working_hours_are_distinct_from_interest_in_a_job(package, session):
    text = local_consultation(package, "我喜欢工作内容，但不愿意周末到场，要不要接？", None, session)
    assert "工作内容" in text and "休息时间" in text
    assert "报价" not in text


def test_chat_omits_gate_list_unless_requested(chart):
    from human_design.web_api import _chart_fact_digest

    assert "闸门：" not in _chart_fact_digest(chart)
    assert "闸门：" in _chart_fact_digest(chart, include_gates=True)


def test_counterexample_does_not_assume_regret(package, session):
    answer = local_consultation(package, "我不认同。我答应之后从来没后悔过。", None, session)
    assert "答应在先" not in answer and "把不符合的判断放下" in answer


@pytest.mark.parametrize("question", [
    "有一份工作邀请，我喜欢内容，可对方希望每个周末到场，我不愿意。结合我的图，怎样看这个矛盾？",
    "每周都要花 2-4 小时通勤，我不想答应。",
    "市中心的工作，我喜欢内容，但我不想加班。",
    "我在培训中心工作，老有人找我换班。",
    "我只晚了 2–4 分钟，为什么他会这么生气？",
])
def test_personal_question_uses_observations_not_an_inventory(chart, package, question):
    from human_design.observations import decision_observation, PROFILE_LENSES
    from human_design.web_api import _conversation_basis

    basis, technical = _conversation_basis(chart, question, package, None)
    assert not technical
    assert decision_observation(chart.summary.authority.code) in basis
    assert PROFILE_LENSES[chart.summary.profile.code] in basis
    assert not any(ch.code in basis for ch in chart.channels)
    assert "中心：" not in basis and "通道：" not in basis


@pytest.mark.parametrize("question, facts", [
    ("我的喉咙中心有定义吗", "喉咙中心"), ("47-64 怎么读", "47-64"),
    ("哪些闸门有激活", "闸门："), ("怎么看人生角色 2/4", "人生角色："),
])
def test_chart_questions_still_have_the_requested_facts(chart, package, question, facts):
    from human_design.web_api import _conversation_basis

    basis, technical = _conversation_basis(chart, question, package, None)
    assert technical and facts in basis


def test_chapter_reference_is_limited_to_real_evidence(chart, package):
    from human_design.web_api import _conversation_basis

    chapter = package.essay["chapters"][0]
    basis, technical = _conversation_basis(chart, chapter["question"], package, chapter["item_key"])
    assert not technical
    assert basis == "、".join(chapter["basis"])
    fake, technical = _conversation_basis(chart, "我在意的是什么", package, "gate.untrusted")
    assert "gate.untrusted" not in fake and "闸门：" not in fake and not technical
    talent, technical = _conversation_basis(chart, "我擅长什么？", package, None)
    assert not technical and CHANNEL_LINES[chart.channels[0].code] in talent
