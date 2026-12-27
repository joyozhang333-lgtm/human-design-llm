"""Local readings built exclusively from the calculated chart."""
from __future__ import annotations

from dataclasses import dataclass

from ..body_energy import CENTER_ENERGY_GUIDES
from ..channel_guides import CHANNEL_LINES
from ..observations import OPEN_LENSES, PROFILE_LENSES, decision_observation
from .facts import ChartFacts

# ---------------------------------------------------------------- L1：类型 × 权威 × 角色 合成一句人话

_TYPE_L1 = {
    "manifestor": "想主动发起一件事时，先让受影响的人知道你的计划",
    "generator": "面对一件具体的事，你也许更容易知道自己想不想做",
    "manifesting-generator": "即使已经想好怎么动手，也可以先看看自己愿不愿意做",
    "projector": "准备给人建议时，可以留心对方究竟希望你帮哪一部分",
    "mental-projector": "有人愿意耐心听你说完时，你也许更容易听清自己的想法",
    "reflector": "一件事放在不同场合里，你也许会有截然不同的感受",
}
_TYPE_L1["pure-generator"] = _TYPE_L1["generator"]
_TYPE_L1["pure-manifesting-generator"] = _TYPE_L1["manifesting-generator"]
_TYPE_L1["energy-projector"] = _TYPE_L1["classic-projector"] = _TYPE_L1["projector"]

_AUTH_L1 = {
    "sacral": "做决定时，留意听到具体选项的第一反应",
    "solar-plexus": "做决定时，比较心情起伏前后的想法",
    "splenic": "做决定时，把最初注意到的细节也算进去",
    "ego": "做决定时，想想自己真愿意承担多少",
    "self-projected": "把选择说出口，听听哪种生活更合心意",
    "mental": "找个放松的地方，和信任的人聊聊",
    "lunar": "大事若能缓一缓，可以观察一个月相周期",
}
_AUTH_L1["emotional"] = _AUTH_L1["solar-plexus"]
_AUTH_L1["ego-manifested"] = _AUTH_L1["ego-projected"] = _AUTH_L1["ego"]
_AUTH_L1["outer-authority"] = _AUTH_L1["mental"]

_PROFILE_HOOK = {
    "1-3": "学习时，查过资料再动手试试",
    "1-4": "也看看熟人常向你请教哪类难题",
    "2-4": "熟人也许看得出你独自练熟的本事",
    "2-5": "别人盼你解决的事未必都合你心意",
    "3-5": "亲自试过的办法也许能帮别人解围",
    "3-6": "过些日子再看看这次尝试教会了你什么",
    "4-6": "熟人也许最清楚你这些年怎样做事",
    "4-1": "可以和朋友谈谈长久以来钻研的事",
    "5-1": "别人来请教时，先核实手里的依据",
    "5-2": "也给自己留点不受打扰的时间",
    "6-2": "你的一个小习惯也许值得别人借鉴",
    "6-3": "做过的尝试可以成为别人的参考",
}


def build_l1(facts: ChartFacts) -> str:
    type_line = _TYPE_L1.get(facts.type_code, f"你的类型是{facts.type_cn}")
    auth_line = _AUTH_L1.get(facts.authority_code, f"决定方式是{facts.authority_cn}")
    hook = _PROFILE_HOOK.get(facts.profile_code, "")
    return f"{type_line}。{auth_line}。" + (f"{hook}。" if hook else "")


_TYPE_P1 = {
    "manifestor": "「{strategy}」可以从一件小事看起。比如改动团队的排期，提前让同事知道理由，他们就有时间调整自己的部分。",
    "generator": "「{strategy}」可以从两种问法体会。比起笼统地想今后做什么，听到具体的任务、时间和条件时，你也许更容易辨认自己的意愿。",
    "manifesting-generator": "「{strategy}」可以从开工前的一刻看起。你可能已经想好怎样省掉好几步，至于是否愿意做完整件事，还值得单独想一想。",
    "projector": "「{strategy}」可以从给人建议时体会。朋友讲起工作难题，想听听你的判断，和只想找个人说说，是两种不同的需要。",
    "reflector": "「{strategy}」可以用在不急着答复的选择上。比如考虑换工作，面谈时的感受和回家独处时的想法都值得听听。",
}
_TYPE_P1["pure-generator"] = _TYPE_P1["generator"]
_TYPE_P1["pure-manifesting-generator"] = _TYPE_P1["manifesting-generator"]
_TYPE_P1["energy-projector"] = _TYPE_P1["classic-projector"] = _TYPE_P1["mental-projector"] = _TYPE_P1["projector"]

_DEFINITION_P3 = {
    "single": "图中的已定义部分相互连通。可以比较自己先想一遍和找人讨论后，判断有何不同。",
    "split": "图里有两组各自相连的中心。回想一次谈话，看看原本分开考虑的两件事怎样有了联系。",
    "triple-split": "图里有三组各自相连的中心。看看跟不同的人聊过以后，哪些想法变得清楚了。",
    "quadruple-split": "图里有四组各自相连的中心。可以比较在不同场合里，你分别注意到了什么。",
    "no": "九个中心都没有固定定义。可以观察同一件事在人多和独处时，给你的感受有何不同。",
}
_DEFINITION_P3["simple-split"] = _DEFINITION_P3["wide-split"] = _DEFINITION_P3["split"]


def _channel_sentence(facts: ChartFacts) -> str:
    # Choose a connection involving a Sun/Earth gate when possible, instead
    # of treating the smallest channel number as the strongest ability.
    axis = {gate.gate for gate in facts.top_gates[:4]}
    codes = [code for code in facts.channel_codes if code in CHANNEL_LINES]
    if not codes:
        return "图里没有完整通道，能力也可以从不同场合中反复出现的做法来认识。"
    code = max(codes, key=lambda c: len(axis.intersection(map(int, c.split("-")))))
    name = next((label for label in facts.channels_cn if label.startswith(code)), code)
    return f"从 {name}看，{CHANNEL_LINES[code]}。"


def _open_center_sentence(facts: ChartFacts) -> str:
    for code, question in OPEN_LENSES.items():
        if code in facts.open_center_codes:
            return f"图中{_center_cn(facts, code)}未定义，可以留意一个细节。{question}"
    return "图中九个中心都有定义。拿一次顺利和一次吃力的经历作对比，看看工作量相似时，哪里多花了力气。"


def _center_cn(facts: ChartFacts, code: str) -> str:
    from ..labels import CENTER_LABELS, normalize_center_title

    return normalize_center_title(CENTER_LABELS.get(code, code))


def _profile_sentence(facts: ChartFacts) -> str:
    return f"你的人生角色是 {facts.profile_cn}。{PROFILE_LENSES.get(facts.profile_code, '')}"


def build_l2(facts: ChartFacts) -> str:
    strategy = _TYPE_P1.get(facts.type_code, "你的行动策略是「{strategy}」。").format(strategy=facts.strategy_cn)
    # The first three paragraphs are the web summary. API readers also get
    # the fourth paragraph with a way to check the interpretation.
    return "\n\n".join((
        f"{strategy}{decision_observation(facts.authority_code)}",
        f"{_channel_sentence(facts)}{_profile_sentence(facts)}",
        f"{_open_center_sentence(facts)}如果不符合你的经历，这条可以先放下。",
        f"答案不在图里。回想一次让你感到{facts.signature_cn}的经历，再找一次让你感到{facts.not_self_cn}的经历。两次有哪些条件不同？",
    ))


MAP_TITLES = {
    "body": "身体与能量",
    "channels": "稳定能力线路",
    "wealth": "财富与工作",
    "talent": "天赋与角色路径",
    "relationship": "关系与边界",
    "mission": "人生主轴与使命",
    "professional": "个人人类图简要",
}


def build_map_body(facts: ChartFacts, map_type: str) -> str:
    """无模型时仍给出完整、全盘联动的地图解读，不留空白也不显示机器指令。"""
    if map_type not in MAP_TITLES:
        raise KeyError(map_type)

    type_para = _TYPE_P1.get(facts.type_code, "你的行动策略是「{strategy}」。").format(strategy=facts.strategy_cn)
    auth_para = decision_observation(facts.authority_code)
    profile_para = _profile_sentence(facts)
    definition_para = _DEFINITION_P3.get(facts.definition_code, f"你的定义方式是{facts.definition_cn}。")
    channels = _map_channel_text(facts)
    gates = _map_gate_text(facts)
    defined = "、".join(facts.defined_centers_cn) or "没有固定定义的中心"
    open_centers = "、".join(facts.open_centers_cn) or "开放中心较少"

    if map_type == "body":
        paragraphs = (
            type_para,
            auth_para,
            f"你的稳定身体资源主要来自{defined}。这里更像你可以反复使用的底盘；{channels}",
            f"{_open_center_sentence(facts)}想一想，哪一次没出现这种情况，当时有什么不同。",
        )
    elif map_type == "channels":
        paragraphs = (
            f"通道不是技能证书，而是你更容易反复调用的能力线路。你的实际盘面显示：{channels}",
            f"这些能力要放回{facts.profile_cn}的人生路径里看。{profile_para} 同一条通道，在合适的人、问题和节奏里会形成可信赖的贡献；为了证明自己而强行启动时，常常只剩下用力。",
            f"做决定时仍以{facts.authority_cn}为准。{auth_para} 通道说明你能怎样运作，却不能替你判断眼前这个合作、关系或方向是否适合。",
            f"先选一条已经在现实里反复被看见的线路，用作品、案例或一次具体沟通验证它。做完若更接近{facts.signature_cn}，说明这条能力正在成熟；若长期只剩{facts.not_self_cn}，就检查场域、承诺和启动时机。",
        )
    elif map_type == "wealth":
        paragraphs = (
            f"人类图不能替你预测收入数字，但能看出你怎样工作更不容易透支。{type_para}",
            f"真正涉及报价、合作和长期投入时，要回到{facts.authority_cn}。{auth_para}",
            f"你的可变现能力要从真实线路里找：{channels} 财富更可能来自把这些能力反复做成作品、方法、服务和信任，而不是追逐与你无关的热门方向。",
            f"你的人生角色是{facts.profile_cn}。{profile_para} 对你来说，保财不只是少花钱，更重要的是少接没有身体答案的承诺，把时间和注意力留给能积累复利的主线。",
        )
    elif map_type == "talent":
        paragraphs = (
            profile_para,
            f"你的天赋不能只从爻线判断，还要看已经接通的能力线路。{channels}",
            f"关键闸门给出更细的着力点：{gates} 不必把每一项都发展成职业，先找那件别人反复认可、你却觉得太容易的事。",
            f"挑两次做过相似工作的经历，比较一次感到{facts.signature_cn}、一次感到{facts.not_self_cn}时，分别投入了多少时间、结果有什么不同。",
        )
    elif map_type == "relationship":
        paragraphs = (
            f"你进入关系的方式要先服从{facts.strategy_cn}，做关系决定则要服从{facts.authority_cn}。不是感情越强烈就越正确，而是关系里你是否还能听见自己的身体答案。",
            profile_para,
            f"{definition_para} 这会影响你和谁在一起时感觉顺、什么时候需要流动或独处，但任何“被补全”的感觉都不能代替你的权威做决定。",
            f"关系里最容易被带走的入口在开放中心：{open_centers}。适合你的关系会让这些部分慢慢放松，也会尊重{channels}所代表的稳定表达，而不是逼你长期扮演不属于自己的角色。",
        )
    elif map_type == "mission":
        paragraphs = (
            f"你的人生主轴叫做{facts.cross_cn}。它不是一句命定口号，而是你会反复遇到、反复练习，并逐渐形成贡献的生命主题。",
            f"使命的入口仍然是{facts.strategy_cn}，决定方式仍然是{facts.authority_cn}。跳过这两步去追求宏大使命，往往只会先活出{facts.not_self_cn}。",
            f"你以{facts.profile_cn}的方式走这条路。{profile_para} 因此使命不是别人替你宣布的身份，而是你的角色路径和真实经历慢慢沉淀出的可信度。",
            f"你的使命需要借由真实能力落地：{channels} 当这些能力被持续用在正确的人和问题上，你会更接近{facts.signature_cn}。先用90天验证一条有身体回应的主线，不必急着给整个人生定案。",
        )
    else:
        paragraphs = (
            f"你的类型是{facts.type_cn}，更顺的行动策略是{facts.strategy_cn}，做决定时以{facts.authority_cn}为准。",
            profile_para,
            f"你的定义方式是{facts.definition_cn}。稳定中心包括{defined}，开放中心包括{open_centers}。",
            f"已接通的能力线路是：{channels} 人生主轴是{facts.cross_cn}。这些配置应当一起观察，而不是把任何一个术语当成对你的最终定义。",
        )
    return "\n\n".join(paragraph for paragraph in paragraphs if paragraph.strip())


def _map_channel_text(facts: ChartFacts) -> str:
    if not facts.channel_codes:
        return "你的图里没有固定接通的通道，能力更容易被环境和合作对象点亮，所以选场域比逼自己稳定输出更重要。"
    lines = []
    for code in facts.channel_codes[:4]:
        label = next((item for item in facts.channels_cn if item.startswith(code)), code)
        explanation = CHANNEL_LINES.get(code, "这是一条你可以稳定调用的能力线路")
        lines.append(f"{label}：{explanation}")
    return "；".join(lines) + "。"


def _map_gate_text(facts: ChartFacts) -> str:
    if not facts.top_gates:
        return "先从类型、权威和通道观察，不必强行放大单个闸门。"
    return "、".join(f"{gate.gate}号「{gate.theme_cn}」" for gate in facts.top_gates[:6]) + "。"


# ---------------------------------------------------------------- 想看更细（L3 结构化目录与正文）


@dataclass(frozen=True)
class DetailSection:
    key: str
    title: str
    summary: str


DETAIL_SECTIONS: tuple[DetailSection, ...] = (
    DetailSection("centers", "九大中心", "哪些中心稳定发力、哪些容易被外界放大，逐个看。"),
    DetailSection("channels", "通道", "你身体里已经接通的固定线路，逐条看它怎么用。"),
    DetailSection("variables", "运作方式微调", "吃饭、环境、动力、视角的小倾向——看看就好，不必当规定。"),
    DetailSection("cross", "轮回交叉与人生使命", "你反复会遇到、也会反复贡献出去的人生主题。"),
)

EXPLORE_ENTRIES: tuple[tuple[str, str, str], ...] = (
    ("talent", "天赋报告", "从身边人常来请教的问题，看看自己做得顺手的事。"),
    ("mission", "使命报告", "回看不同阶段里，你反复关心的事情。"),
    ("body", "身体报告", "身体怎样决定、压力从哪里进入、怎样恢复。"),
    ("wealth", "财富报告", "钱怎样进入、能力怎样变现、承诺怎样设边界。"),
    ("relationship", "关系报告", "连接方式、情绪边界和适合你的相处条件。"),
    ("professional", "专业信息", "核对类型、Strategy、Authority、中心和通道。"),
)


def build_detail_body(facts: ChartFacts, key: str) -> str:
    if key == "centers":
        lines = []
        for code in facts.defined_center_codes:
            guide = CENTER_ENERGY_GUIDES.get(code)
            if guide:
                lines.append(f"{_center_cn(facts, code)}（已定义）：{guide['body']}")
        for code in facts.open_center_codes:
            guide = CENTER_ENERGY_GUIDES.get(code)
            if guide:
                lines.append(f"{_center_cn(facts, code)}（开放）：{guide['open_body']}练习：{guide['practice']}")
        return "\n\n".join(lines)
    if key == "channels":
        if not facts.channel_codes:
            return "你的图里没有固定接通的通道。这不是缺了什么，而是你的能力更依赖场域被点亮——挑对环境，比强求稳定输出更重要。"
        lines = []
        for code, label in zip(facts.channel_codes, facts.channels_cn, strict=False):
            line = CHANNEL_LINES.get(code, "这是你身体里稳定重复出现的能量路径，观察它在哪些场景自然启动。")
            lines.append(f"{label}：{line}。")
        return "\n\n".join(lines)
    if key == "gates":
        lines = []
        for gate in facts.all_gates:
            if gate.sentence:
                lines.append(f"{gate.gate} 号闸门·{gate.theme_cn}（位于{gate.center_cn}）：{gate.sentence}")
            else:
                lines.append(f"{gate.gate} 号闸门·{gate.theme_cn}（位于{gate.center_cn}）")
        return "\n".join(lines)
    if key == "variables":
        intro = "这些是你运作方式的小倾向，看看就好，不必当规定："
        return intro + "\n\n" + "\n".join(f"· {line}" for line in facts.variables_cn)
    if key == "cross":
        return (
            f"你的人生主轴是「{facts.cross_cn}」。"
            "它不是职业名称，而是你一生反复会遇到、也会反复贡献出去的主题。"
            "可以观察一下：过去几年让你最有生命力的事，是不是都绕着这个主题转。"
        )
    raise KeyError(f"未知的细读键：{key}")


def detail_title(key: str) -> str:
    for section in DETAIL_SECTIONS:
        if section.key == key:
            return section.title
    # Keep the endpoint backwards compatible without listing the gate catalogue
    # in the user-facing result page.
    if key == "gates":
        return "完整闸门清单"
    raise KeyError(f"未知的细读键：{key}")
