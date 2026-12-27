"""Local consultation and the narrow context shared with an opt-in provider."""

from __future__ import annotations

import re

from ..channel_guides import CHANNEL_LINES, CHANNEL_PRACTICES
from ..labels import (
    CENTER_LABELS,
    display_authority_professional,
    display_channel_label,
    display_definition,
    display_gate_theme,
    display_incarnation_cross,
    display_profile,
    display_strategy,
    display_type,
)
from ..observations import OPEN_LENSES, PROFILE_LENSES, decision_observation
from ..schema import InterpretationMapPackage
from ..web_models import ChatSession, SavedChart
from .validator import CHANNEL_RE, GATE_RE


def redact_profile(text: str, saved: SavedChart) -> str:
    """Remove known chart identifiers even if repeated in a question or history."""
    birth = saved.birth_profile
    values = (saved.user_name, birth.birth_date, birth.birth_time, birth.city, birth.region,
              birth.country, birth.timezone_name, saved.chart.input.timezone_name)
    for value in sorted({v.strip() for v in values if v and v.strip()}, key=len, reverse=True):
        text = re.sub(re.escape(value), "［已隐去］", text, flags=re.IGNORECASE)
    text = re.sub(r"(?<!\d)\d{4}[./年-]\s*\d{1,2}[./月-]\s*\d{1,2}日?(?!\d)", "［日期］", text)
    return re.sub(r"(?<!\d)\d{1,2}[:：时点]\d{1,2}分?(?!\d)", "［时间］", text)


def report_context(package: InterpretationMapPackage, key: str | None) -> str:
    """Pass a selected, server-owned paragraph, never a whole birth record."""
    selected = next((item for section in package.sections for item in section.items if item.key == key), None)
    if selected:
        return f"{package.title} · {selected.title}\n{selected.user_language}"
    return package.title


def _statement(text: str) -> str:
    return text.replace("？", "。").replace("?", "。")


def _answer(first: str, second: str, followup: str) -> str:
    return "\n\n".join((_statement(first), _statement(second), followup))


def _last_subject(session: ChatSession) -> str:
    return next((message.content for message in reversed(session.messages) if message.role == "user"), "")


def _find_channel(question: str, key: str | None) -> str | None:
    match = CHANNEL_RE.search(question)
    if not match and key:
        match = re.search(r"(\d{2})-(\d{2})", key)
    if match:
        a, b = sorted(map(int, match.groups()))
        return f"{a:02d}-{b:02d}"
    return next((code for code in CHANNEL_LINES if display_channel_label(code) in question), None)


def local_consultation(
    package: InterpretationMapPackage, question: str, key: str | None, session: ChatSession,
) -> str:
    chart = package.chart
    summary = chart.summary
    previous = _last_subject(session)
    profile = display_profile(summary.profile.code, summary.profile.label)
    role = PROFILE_LENSES.get(summary.profile.code, "")
    authority = display_authority_professional(summary.authority.code, summary.authority.label)
    decision = decision_observation(summary.authority.code)
    strategy = display_strategy(summary.strategy.code, summary.strategy.label)
    channels = {channel.code: channel for channel in chart.channels}
    chosen = next((item for section in package.sections for item in section.items if item.key == key), None)
    if re.search(r"时间不[准详]|几点出生|时辰不|不知道.*时间|出生时间|夏令时|时区", question):
        return _answer(
            "出生时间有出入时，先别用哪段描述更像自己来倒推出生时刻。",
            "可以比较最早和最晚可能的时刻，以及区间内的其他时点。对结果有变化的项目先保留疑问，采样一致也不能排除两次采样之间发生变化。",
            "你能确认的最小时间范围是多大？",
        )

    # Corrections take priority over a suggested follow-up or a stale report tab.
    if re.search(r"不(?:是很|怎么|太|大|很|完全)?(?:准(?:确|[啊呀呢吧嘛。，？！!?,]|$)|符合|认同|像我|吻合|贴切|对劲)"
                 r"|不太像|不是这样|说错了|你说的不对|这不对|不一样的是|我恰好相反|正好相反|我反而|恰恰相反|跟我相反|对不上", question):
        if re.search(r"出生时|时区|排盘|别的图|别的网站|出生|算错|类型", question):
            return _answer(
                f"这次排出的类型是{display_type(summary.type.code, summary.type.label)}，人生角色是 {profile}。",
                "两张图要先核对出生地当地的日期、时刻和时区，尤其要留意当年是否实行夏令时。只凭性格描述无法决定哪张图算得对。",
                "另一张图里，具体是哪一项和这里不同？",
            )
        if (re.search(r"(?:先答应|答应了|答应后|同意后|接下后|承诺后).{0,28}(?:才发现|才觉得|后来|过.{0,3}天).{0,8}(?:不愿意|不想|后悔)", question)
                and not re.search(r"从不|从来没|没有|不会后悔|不后悔|没后悔|并不", question)):
            return _answer(
                "那句推测我先收回。你说的是答应在先，后来才发现自己不想做。",
                "这里有个值得分辨的地方。有人答应时就有一丝迟疑，后来才敢承认。也有人当时确实愿意，等到知道具体要花多少时间，想法才变了。",
                "回想最近那次，在你说好之前，有没有一瞬间想过先不答应？",
            )
        return _answer(
            "那就先把不符合的判断放下。你亲身经历的事，比这段解释更值得参考。",
            "一个人可以在不同场合有不同反应。也有可能这条解释本身就不适合你。" if previous else
            "图里能核对的是类型和通道等信息，关于你平时怎样做事的推测，需要由你自己的经历来检验。",
            "你刚才想到的那个反例里，当时发生了什么？" if len(question) < 16 else
            "照你刚才说的情况，原来那句话里哪一部分最需要改？",
        )
    # A new explicit question about a gate/center must supersede a previous
    # channel link that the browser still attaches to the conversation.
    gate_match = GATE_RE.search(question)
    center = next((c for c in chart.centers if CENTER_LABELS[c.code] in question), None)
    channel_code = _find_channel(question, chosen.key if chosen and not (gate_match or center) else None)
    if channel_code:
        if channel_code not in channels:
            active = {gate.gate for gate in chart.activated_gates}
            present = [str(g) for g in map(int, channel_code.split("-")) if g in active]
            detail = f"这两个号码中，图里能看到的是 {present[0]} 号闸门。单独出现一个闸门不构成完整通道。" if len(present) == 1 else "不能根据一段性格描述，把它当作你的已定义通道。"
            return _answer(
                f"这张图没有定义 {channel_code} 通道。" if channel_code in CHANNEL_LINES else
                f"{channel_code} 不属于人类图的 36 条完整通道。",
                detail, "你是在另一张图上看见这个编号，还是想了解它代表的能力？",
            )
        code = channel_code
        return _answer(
            f"你图里的 {code} 连接{'和'.join(CENTER_LABELS[c] for c in channels[code].centers)}。{CHANNEL_LINES[code]}。",
            f"结合 {profile} 这个人生角色，可以这样核对。{CHANNEL_PRACTICES[code]}",
            "最近哪一次，这种做法给你带来的结果跟预期不同？",
        )

    if gate_match:
        number = int(gate_match.group(1) or gate_match.group(2))
        gate = next((g for g in chart.activated_gates if g.gate == number), None)
        if not gate:
            return _answer(f"这张图的激活记录里没有 {number} 号闸门。", "单凭你的描述也不能补出这个闸门。", "你想核对的是哪一侧的记录？")
        lines = "、".join(str(line) for line in sorted({a.line for a in gate.activations}))
        connected = "、".join(code for code, channel in channels.items() if number in channel.gates)
        return _answer(
            f"{number} 号闸门在{CENTER_LABELS[gate.center]}，主题是「{display_gate_theme(number)}」，这里出现了第 {lines} 爻。",
            f"图上与它相连的完整通道有 {connected}。" if connected else "目前它没有与另一端接成完整通道，不能由此断定某项能力已经具备。",
            "你想知道这个主题跟最近哪件事的关系？",
        )

    if center:
        label = CENTER_LABELS[center.code]
        related = next((c.code for c in chart.channels if center.code in c.centers), None)
        return _answer(
            f"你的{label}已定义，连接它的 {related} 可以这样理解。{CHANNEL_LINES[related]}。" if related else
            f"你的{label}未定义。可以留意周围人的反应是否会影响你的想法和做法。",
            f"涉及是否答应时，还可以参考 {authority}。{decision}",
            OPEN_LENSES[center.code] if not related else "最近哪一次，你对此感受最明显？",
        )

    if re.search(r"什么类型|我的类型|我是.*者吗|什么人类图|我的策略|什么策略", question):
        return _answer(
            f"这张图的类型是{display_type(summary.type.code, summary.type.label)}，行动策略是「{strategy}」。",
            f"具体怎么做决定，可以参考 {authority}。{decision}", "你最近正在考虑哪一个选择？",
        )
    if re.search(r"人生角色|几爻|几分人|我的定义", question):
        return _answer(
            f"图上的人生角色是 {profile}。{role}",
            f"另外，{display_definition(summary.definition.code, summary.definition.label)}讲的是图中各个中心的连接方式，和人生角色是两项不同的信息。",
            "你更想从学习、工作还是相处的经历里核对这一点？",
        )
    if re.search(r"表达|开口|说话|抢话|被误解|冒犯", question):
        throat = next(c for c in chart.centers if c.code == "throat")
        return _answer(
            "话一出口就被误解，有时分歧在于对方当时想不想听建议。可以先回想自己开口之前的那几秒。",
            "你的喉咙中心已定义。表达习惯即使很稳定，对方此刻能不能听进去仍要看具体情境。" if throat.defined else
            "你的喉咙中心未定义。可以比较面对同一个人、有人催你表态和没人催促时，说话的速度有什么变化。",
            "你记得当时哪一句话让谈话变了方向吗？",
        )
    if re.search(r"周末|休息日|下班后|晚上", question) and re.search(r"工作|项目|合作|加班|到场", question):
        return _answer(
            "对工作内容的兴趣，和你愿意留多少休息时间给这份工作，可以分开考虑。",
            f"图里的「{strategy}」和 {authority} 可以放在这个细节上核对。试着想象同一份工作，一次只占工作日，一次还要占休息时间，留意自己对两种安排的反应。",
            "如果工作内容不变，哪一项时间上的约定会改变你的意愿？",
        )
    if re.search(r"后悔|答应得太快|答应太快", question):
        return _answer(
            "答应时很乐意，后来事情变多了，和一开始就犹豫、只是当时没说出来，这两种后悔值得分开看。",
            f"按照图里的 {authority}，可以回到答应之前的那一刻。{decision}",
            "最近一次你开始后悔，是在答应之后马上，还是做了一阵才有的？",
        )
    if re.search(r"决定|选择|要不要|该不该|接不接|权威|答应|承诺|决策|值不值得|是否值得|Authority", question, re.I):
        return _answer(
            f"在「{strategy}」之外，图上还有一项与决定有关的信息，叫 {authority}。",
            decision, "眼前这件事，具体要你答应的是什么？",
        )
    if chosen and not chosen.key.startswith("talent.profile"):
        practice = next(iter(chosen.practices), decision)
        return _answer(chosen.user_language.split("。")[0] + "。", practice, "照最近的经历看，哪一步最难做到？")

    # Carry the topic into a short reply when there is no explicit selection.
    subject = question if len(question) > 15 else f"{question} {previous}"
    if package.map_type == "wealth" or re.search(r"报价|定价|收入|工作|跳槽|加班|薪水|赚钱|客户", subject):
        pricing = bool(re.search(r"报价|定价|涨价|价格|收费", subject))
        return _answer(
            "报价时，可以先把约好的工作和后来额外做的部分分开算。" if pricing else "考虑一份工作时，可以把喜欢做的部分和每天实际占用时间最多的部分分开看。",
            f"图里对应的决定方式是 {authority}。{decision}收入和成本要用实际数字核对。",
            "上次报价之后，哪一项工作花的时间比预计多？" if pricing else "如果按真实的一周来算，你愿意把最多的时间花在哪项工作上？",
        )
    if package.map_type == "relationship" or re.search(r"关系|伴侣|恋爱|分手|争吵|吵架|冲突|冷战|边界", subject):
        emotional = next(c for c in chart.centers if c.code == "solar-plexus")
        return _answer(
            "两个人意见不合时，可以分开回想自己当时想说的话，以及最后实际说出口的话。",
            "你的情绪中心已定义。回看心情平复以后，哪些意见仍然没变，哪些只在争执最激烈时出现。" if emotional.defined else
            "你的情绪中心未定义。可以留意，对方放松下来以后，你对这件事的看法有没有跟着变。单凭这张图无法推断对方的心思。",
            "最近那次谈话里，你最希望对方听懂的是哪一句？",
        )
    if package.map_type == "mission" or re.search(r"使命|人生主题|轮回交叉|人生主轴", subject):
        cross = summary.incarnation_cross
        return _answer(
            f"这张图的轮回交叉叫「{display_incarnation_cross(cross.code, cross.label)}」。可以把它放在几段不同的经历里比较，光凭名字定不了职业。",
            f"你的人生角色是 {profile}。{role}", "这些年即使换过环境，你还愿意反复投入的是哪件事？",
        )
    if package.map_type == "body" or re.search(r"身体|休息|累|疲惫|内耗|压力", subject):
        sacral = next(c for c in chart.centers if c.code == "sacral")
        return _answer(
            "可以找两天工作量相近、回家后却累得很不一样的经历。",
            "你的荐骨中心已定义。留意两天里主动想做的事各有多少，以及哪件事做完后你还想继续。需要休息时不必勉强自己。" if sacral.defined else
            "你的荐骨中心未定义。看看哪次已经想停下，却因为别人还在忙而继续。这张图解释不了身体不适的原因。",
            "那天最早让你觉得想休息的，是哪一刻？",
        )
    if not channels:
        return _answer(
            "图中没有完整通道，这和有没有本事是两件事。可以选一件做过几次的事，比较自己在不同环境里的表现。",
            f"人生角色 {profile} 提供了另一个角度。{role}", "最近哪次换了合作对象，同一件事做起来就不一样了？",
        )
    recent = "".join(m.content for m in session.messages[-4:] if m.role == "assistant")
    code = next((c for c in channels if c not in recent), next(iter(channels)))
    return _answer(
        f"拿图中的 {code}「{display_channel_label(code)}」举例，{CHANNEL_LINES[code]}。",
        f"再看人生角色 {profile}。{role}",
        "最近一次别人专门来找你帮忙，看重的是你做的哪一步？",
    )
