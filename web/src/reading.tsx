import { FormEvent, RefObject, useEffect, useRef, useState } from "react";
import {
  askQuestion,
  ArchivedSession,
  ChatEntrySource,
  createInterpretationMap,
  ReadingEssay,
  InterpretationMapResponse,
  MainReadingResponse,
  SavedChartResponse
} from "./api";
import { PUBLIC_VERSION } from "./version";

const planetSymbolPattern = /[♃♄⛢⊕☊☉☽☿♀♂♆♇]/g;
const bannedMetaPhrases = [
  "chart facts",
  "chart_facts",
  "reading context",
  "专业信息必须",
  "专业依据必须",
  "回到图表事实",
  "方便后续",
  "知识原子",
  "门线解读",
  "产品价值",
  "系统有没有编造",
  "当前解读地图",
  "当前图表事实",
  "可引用解读上下文",
  "本轮历史",
  "本次任务",
  "本次图表事实",
  "用户当前展开的条目",
  "白名单之外",
  "prompt",
  "fallback",
  "validator"
];
const internalInstructionPattern = /^(?:(?:系统提示|系统要求|输出要求|格式要求|回答要求|任务要求|规则|约束)[：:]|(?:请|必须|禁止|输出).{0,24}(?:JSON|Markdown|字数|字以内|系统提示|提示词|图表事实|内部字段|上下文|不得编造|仅使用))/i;
const englishRunPattern = /^\s*(?:[A-Za-z]{2,}[\s,;/|·—-]+){3,}[A-Za-z]{2,}\s*$/;

export function guardText(text: string): string {
  const cleaned = (text ?? "")
    .replace(planetSymbolPattern, "")
    .replace(/荐骨权威/g, "Sacral Authority（荐骨决策方式）")
    .replace(/情绪权威/g, "Emotional Authority（情绪清晰后决定）")
    .replace(/脾权威/g, "Splenic Authority（当下直觉）")
    .replace(/意志力权威/g, "Ego Authority（意志与承诺）")
    .replace(/自我投射权威/g, "Self-Projected Authority（听见自己的声音）")
    .replace(/环境权威/g, "Environmental Authority（环境与对话）")
    .replace(/月亮权威/g, "Lunar Authority（月亮周期）")
    .replace(/Strategy[：:]/g, "行动方式：")
    .replace(/盘面机制[：:]\s*/g, "")
    .replace(/[；;]\s*现实场景[：:]\s*/g, "。")
    .replace(/^现实场景[：:]\s*/gm, "");
  return cleaned
    .split("\n")
    .filter((line) => {
      const compact = line.trim();
      const lower = compact.toLowerCase();
      return compact.length > 0
        && !bannedMetaPhrases.some((phrase) => lower.includes(phrase))
        && !internalInstructionPattern.test(compact)
        && !englishRunPattern.test(compact);
    })
    .join("\n")
    .trim();
}

export function splitParagraphs(text: string): string[] {
  return guardText(text)
    .split(/\n{2,}|\n/)
    .map((paragraph) => paragraph.trim())
    .filter(Boolean);
}

function useExactAuthorityName(text: string, chart: SavedChartResponse): string {
  const labelByCode: Record<string, string> = {
    sacral: "荐骨权威",
    "solar-plexus": "情绪权威",
    emotional: "情绪权威",
    splenic: "脾权威",
    ego: "意志力权威",
    "ego-manifested": "意志力权威",
    "ego-projected": "意志力权威",
    "self-projected": "自我投射权威",
    mental: "环境权威",
    "outer-authority": "环境权威",
    lunar: "月亮权威"
  };
  const source = labelByCode[chart.chart.summary.authority.code];
  const exact = chart.display_summary.authority_professional;
  const normalized = source ? text.replaceAll(source, exact) : text;
  return normalized
    .replace(/[ \t]{2,}/g, " ")
    .trim();
}

export function buildLocalMainReading(chart: SavedChartResponse): MainReadingResponse {
  const summary = chart.display_summary;
  return {
    l1: `你是${summary.type}。先按「${summary.strategy}」进入事情，再用 ${summary.authority_professional} 确认是否继续。`,
    l2: [
      typeExplanation(chart.chart.summary.type.code),
      authorityExplanation(chart.chart.summary.authority.code),
      profileExplanation(chart.chart.summary.profile.code)
    ].join("\n\n"),
    signature: guardText(summary.signature),
    not_self: guardText(summary.not_self_theme),
    detail_sections: [],
    explore: defaultReports(),
    generation_mode: "fallback"
  };
}

type ChatLine = { role: "user" | "assistant"; content: string };
type ChatContext = {
  mapType?: string;
  itemKey?: string;
  title: string;
  suggestedQuestion?: string;
};

type ReadingFlowProps = {
  chart: SavedChartResponse;
  reading: MainReadingResponse;
  initialSessions?: ArchivedSession[];
  onReset: () => void;
  onEdit: () => void;
};

export function ReadingFlow({ chart, reading, initialSessions = [], onReset, onEdit }: ReadingFlowProps) {
  const [reportKey, setReportKey] = useState<string | null>(null);
  const [report, setReport] = useState<InterpretationMapResponse | null>(null);
  const [reportLoading, setReportLoading] = useState(false);
  const [reportError, setReportError] = useState<string | null>(null);
  const [chatOpen, setChatOpen] = useState(false);
  const [chatContext, setChatContext] = useState<ChatContext | null>(null);
  const [question, setQuestion] = useState("");
  const [sessions, setSessions] = useState<ArchivedSession[]>(initialSessions);
  const [chatSessionId, setChatSessionId] = useState<string | undefined>(initialSessions[0]?.session_id);
  const [chatLines, setChatLines] = useState<ChatLine[]>(initialSessions[0]?.messages || []);
  const [chatBusy, setChatBusy] = useState(false);
  const [chatError, setChatError] = useState<string | null>(null);
  const [aiConsent, setAiConsent] = useState(false);
  const chatEndRef = useRef<HTMLDivElement | null>(null);
  const reportCache = useRef<Record<string, InterpretationMapResponse>>({});
  const reportRequestId = useRef(0);
  const returnScroll = useRef(0);

  const reportEntries = normalizeReports(reading.explore);
  const mainParagraphs = splitParagraphs(useExactAuthorityName(reading.l2, chart))
    .filter(Boolean)
    .slice(0, 3);

  useEffect(() => {
    if (chatLines.length > 0) chatEndRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [chatLines]);

  const reportScroll = useRef(0);

  async function openReport(key: string) {
    reportScroll.current = window.scrollY;
    const requestId = ++reportRequestId.current;
    setReportKey(key);
    setReportError(null);
    window.scrollTo({ top: 0, behavior: "smooth" });
    const cached = reportCache.current[key];
    if (cached) {
      setReport(cached);
      setReportLoading(false);
      return;
    }
    setReport(null);
    setReportLoading(true);
    try {
      const payload = await createInterpretationMap(chart.chart_id, key);
      reportCache.current[key] = payload;
      if (requestId === reportRequestId.current) setReport(payload);
    } catch (error) {
      if (requestId === reportRequestId.current) {
        setReportError(error instanceof Error ? error.message : "这份报告暂时打不开，请稍后再试。");
      }
    } finally {
      if (requestId === reportRequestId.current) setReportLoading(false);
    }
  }

  function closeReport() {
    reportRequestId.current += 1;
    setReportKey(null);
    setReport(null);
    setReportLoading(false);
    setReportError(null);
    window.requestAnimationFrame(() => window.scrollTo({ top: reportScroll.current, behavior: "instant" }));
  }

  function openConsultation(context?: ChatContext, nextQuestion?: string) {
    if (!chatOpen) returnScroll.current = window.scrollY;
    if (context) setChatContext(context);
    else if (chatContext?.mapType !== (reportKey ?? undefined)) setChatContext(null);
    if (nextQuestion) setQuestion(nextQuestion);
    setChatOpen(true);
  }

  function closeConsultation() {
    setChatOpen(false);
    window.setTimeout(() => window.scrollTo({ top: returnScroll.current, behavior: "auto" }), 0);
  }

  function returnToChart() {
    setChatOpen(false);
    if (reportKey) closeReport();
    else window.scrollTo(0, 0);
  }

  async function sendQuestion(
    text: string,
    itemKey?: string | null,
    source: ChatEntrySource = "chat_input",
    mapType?: string | null
  ) {
    const nextQuestion = text.trim();
    if (!nextQuestion || chatBusy) return;
    setQuestion("");
    setChatBusy(true);
    setChatError(null);
    setChatOpen(true);
    setChatLines((current) => [...current, { role: "user", content: nextQuestion }]);
    try {
      const response = await askQuestion(
        chart.chart_id,
        nextQuestion,
        chatSessionId,
        mapType === null ? reportKey ?? undefined : mapType ?? chatContext?.mapType ?? reportKey ?? undefined,
        itemKey === null ? undefined : itemKey ?? chatContext?.itemKey,
        source,
        aiConsent
      );
      setChatSessionId(response.session_id);
      setChatLines(response.session.messages);
      setSessions((current) => [response.session, ...current.filter((item) => item.session_id !== response.session_id)]);
    } catch (error) {
      setChatLines((current) => {
        const last = current.at(-1);
        return last?.role === "user" && last.content === nextQuestion ? current.slice(0, -1) : current;
      });
      setChatError(error instanceof Error ? error.message : "这条消息没有发出去，请再试一次。");
      setQuestion(nextQuestion);
    } finally {
      setChatBusy(false);
    }
  }

  function startFollowup(next: string, itemKey: string | undefined, title: string, mapType = reportKey ?? undefined) {
    const context = { mapType, itemKey, title, suggestedQuestion: next };
    openConsultation(context, next);
  }

  async function handleAsk(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const nextQuestion = question;
    await sendQuestion(
      nextQuestion,
      chatContext?.itemKey,
      chatContext?.suggestedQuestion === nextQuestion ? "followup_button" : "chat_input",
      chatContext?.mapType
    );
  }

  function selectSession(session: ArchivedSession) {
    if (chatBusy) return;
    setChatSessionId(session.session_id);
    setChatLines(session.messages);
    setChatContext(null);
    setQuestion("");
    setChatError(null);
  }

  function startNewSession() {
    if (chatBusy) return;
    setChatSessionId(undefined);
    setChatLines([]);
    setChatContext(null);
    setQuestion("");
    setChatError(null);
  }

  return (
    <div className={chatOpen ? "reading-shell chat-open" : "reading-shell"}>
      <header className="reading-topbar">
        <button type="button" className="brand-button" onClick={returnToChart}>人类图 <span>{PUBLIC_VERSION}</span></button>
        <div className="topbar-actions">
          <button type="button" className="chat-nav-button" onClick={() => openConsultation()}>问问这张图</button>
          <button type="button" className="text-button" onClick={onReset}>重新排盘</button>
        </div>
      </header>

      <div className={chatOpen ? "reading-workspace with-chat" : "reading-workspace"}>
        <div className="reading-content">
          {reportKey === null ? (
            <main className="reading-flow page-enter">
              <BodyGraph chart={chart} onEdit={onEdit} />
              <CoreFacts chart={chart} />
              {reading.essay ? (
                <section className="summary-section" aria-labelledby="summary-title">
                  <EssayReader essay={reading.essay} label="个人解读" />
                </section>
              ) : <WholeChartSummary paragraphs={mainParagraphs} />}
              <ChannelsSection chart={chart} overview={reading.channel_overview} onOpenReport={() => void openReport("channels")} />
              <ReportDirectory entries={reportEntries} onOpen={(key) => void openReport(key)} />
              <ConversationInvitation onOpen={() => openConsultation()} />
            </main>
          ) : (
            <main className="reading-flow report-view page-enter">
              <button type="button" className="back-button" onClick={closeReport}>回到我的人类图</button>
              {reportLoading && <ReportLoading />}
              {reportError && <p className="error-text">{reportError}</p>}
              {report && (
                <ReportReader
                  report={report}
                  onFollowup={(next, itemKey, title) => startFollowup(next, itemKey, title)}
                />
              )}
            </main>
          )}
        </div>

        <Consultation
          open={chatOpen}
          context={chatContext}
          lines={chatLines}
          sessions={sessions}
          selectedSessionId={chatSessionId}
          question={question}
          busy={chatBusy}
          error={chatError}
          aiConsent={aiConsent}
          endRef={chatEndRef}
          onQuestionChange={setQuestion}
          onConsentChange={setAiConsent}
          onSubmit={handleAsk}
          onClose={closeConsultation}
          onClearContext={() => setChatContext(null)}
          onPrompt={(next) => {
            const context = { title: next, mapType: reportKey ?? undefined };
            openConsultation(context, next);
          }}
          onSelectSession={selectSession}
          onNewSession={startNewSession}
        />
      </div>
    </div>
  );
}

function BodyGraph({ chart, onEdit }: { chart: SavedChartResponse; onEdit: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const local = chart.chart.input.birth_datetime_local;
  const place = chart.birth_profile?.city;
  const diagram = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(chart.bodygraph_svg);
  const offset = local.match(/[+-]\d\d:\d\d$/)?.[0] ?? "";
  return (
    <section className="bodygraph-section" aria-labelledby="bodygraph-title">
      <header className="section-heading compact">
        <h1 id="bodygraph-title">{chart.user_name ? `${chart.user_name}的人类图` : "我的人类图"}</h1>
        <div className="chart-byline">
          <span>{local.slice(0,10)}　{local.slice(11,16)}　{place || chart.chart.input.timezone_name} {offset && "UTC" + offset}</span>
          <button className="text-button" type="button" onClick={onEdit}>修改资料</button>
        </div>
      </header>
      {!chart.calculation_version && <p className="precision-note">这张图保留了旧版的排盘结果。要按新版核对，请点「修改资料」重新生成，原图仍会保留。</p>}
      {chart.precision_warnings.filter(note => !note.includes("已优先使用明确传入的时区") && !note.includes("UTC offset")).map(note => <p className="precision-note" key={note}>{note}</p>)}
      <button type="button" className="bodygraph-canvas" onClick={() => dialog.current?.showModal()} aria-label="放大身体图">
        <img src={diagram} alt={`${chart.display_summary.type}身体图，${chart.chart.channels.length} 条完整通道`} />
      </button>
      <div className="chart-caption">
        <span>红色为设计，黑色为个性。点图放大。</span>
        <a download="bodygraph.svg" href={diagram}>保存图片</a>
      </div>
      <nav className="chart-index" aria-label="阅读导航">
        <a href="#facts-title">基本信息</a><a href="#summary-title">解读</a><a href="#channels-title">通道</a><a href="#reports-title">主题报告</a>
      </nav>
      <dialog className="zoom-chart" ref={dialog} aria-label="身体图大图">
        <form method="dialog"><button className="text-button">关闭大图</button></form>
        <div><img src={diagram} alt="身体图细节" /></div>
      </dialog>
    </section>
  );
}

function CoreFacts({ chart }: { chart: SavedChartResponse }) {
  const summary = chart.display_summary;
  const facts = [
    { label: "类型", value: summary.type, explanation: typeExplanation(chart.chart.summary.type.code) },
    { label: "行动方式", value: summary.strategy, explanation: strategyExplanation(chart.chart.summary.strategy.code) },
    { label: "内在权威", value: summary.authority, explanation: authorityExplanation(chart.chart.summary.authority.code) },
    { label: "人生角色", value: summary.profile, explanation: profileExplanation(chart.chart.summary.profile.code) },
    { label: "定义", value: summary.definition, explanation: definitionExplanation(chart.chart.summary.definition.code) },
    {
      label: "人生主题",
      value: summary.incarnation_cross,
      explanation: "轮回交叉取自两组太阳与地球的位置。可以回想几次重要选择，看看其中有没有相似的主题。"
    }
  ];

  return (
    <section className="facts-section" aria-labelledby="facts-title">
      <header className="section-heading"><h2 id="facts-title">你的基本信息</h2></header>
      <div className="facts-list">
        {facts.map((fact) => (
          <details key={fact.label} className="fact-row">
            <summary><span>{fact.label}</span><strong>{fact.value}</strong></summary>
            <p>{fact.label === "内在权威" && <small>{summary.authority_professional}　</small>}{fact.explanation}</p>
          </details>
        ))}
      </div>
    </section>
  );
}

function WholeChartSummary({ paragraphs }: { paragraphs: string[] }) {
  if (paragraphs.length === 0) return null;
  return (
    <section className="summary-section" aria-labelledby="summary-title">
      <header className="section-heading"><h2 id="summary-title">从一次选择读懂这张图</h2></header>
      <div className="summary-list">
        {paragraphs.map((paragraph, index) => (
          <article key={`${index}-${paragraph.slice(0, 16)}`}><span>{index + 1}</span><p>{paragraph}</p></article>
        ))}
      </div>
    </section>
  );
}

function ChannelsSection({ chart, overview, onOpenReport }: { chart: SavedChartResponse; overview?: string; onOpenReport: () => void }) {
  const channels = chart.guidance.channel_notes;
  return (
    <section className="channels-section" aria-labelledby="channels-title">
      <header className="section-heading split-heading">
        <div><h2 id="channels-title">你的通道</h2><p>{overview || "图上两端都着色的连线是一条完整通道。"}</p></div>
        {channels.length > 0 && <b>{channels.length} 条</b>}
      </header>
      {channels.length > 0 ? (
        <div className="channel-list">
          {channels.map((channel) => (
            <details key={channel.code} className="channel-row">
              <summary><span>{channel.code}</span><strong>{guardText(channel.label)}</strong><small>{channel.centers.join(" → ")}</small></summary>
              <div>
                <p>{guardText(channel.expression)}</p>
                <p>{guardText(channel.body_flow)}</p>
                <p className="channel-practice"><span>试着观察</span>{guardText(channel.practice)}</p>
              </div>
            </details>
          ))}
        </div>
      ) : null}
      <button type="button" className="inline-report-link" onClick={onOpenReport}>{channels.length ? "读完整通道报告" : "了解没有完整通道的图"} <span aria-hidden="true">→</span></button>
    </section>
  );
}

function ReportDirectory({ entries, onOpen }: { entries: MainReadingResponse["explore"]; onOpen: (key: string) => void }) {
  return (
    <section className="report-directory" aria-labelledby="reports-title">
      <header className="section-heading"><h2 id="reports-title">主题报告</h2><p>选一个你现在最关心的主题。</p></header>
      <div className="report-links">
        {entries.map((entry) => (
          <button key={entry.key} type="button" onClick={() => onOpen(entry.key)}>
            <strong>{entry.title}</strong><small>{entry.hint}</small><span aria-hidden="true">→</span>
          </button>
        ))}
      </div>
    </section>
  );
}

function ConversationInvitation({ onOpen }: { onOpen: () => void }) {
  return (
    <section className="conversation-invitation" aria-labelledby="conversation-title">
      <div><h2 id="conversation-title">有一件具体的事想聊？</h2><p>哪一段和你的经历不符？从那件事聊起。</p></div>
      <button type="button" onClick={onOpen}>开始聊聊</button>
    </section>
  );
}

type Followup = (question: string, itemKey: string | undefined, title: string) => void;

function ReportReader({ report, onFollowup }: { report: InterpretationMapResponse; onFollowup: Followup }) {
  // Older servers still expose the short, structured paragraphs.
  const essay = report.essay ?? {
    title: guardText(report.title),
    lead: guardText(report.overview || report.description),
    chapters: report.sections.flatMap(section => section.items.map(item => ({
      title: guardText(item.title), paragraphs: splitParagraphs(item.user_language),
      basis: cleanLines(item.chart_basis), item_key: item.key, question: item.followup_questions[0]
    })))
  };
  const label = report.map_type === "channels" ? "通道" : defaultReports().find(entry => entry.key === report.map_type)?.title;
  return <EssayReader essay={essay} label={label || "主题报告"} onFollowup={onFollowup} />;
}

function saveEssay(essay: ReadingEssay, label: string) {
  // Keep names, birth records and chat history out of the portable reading.
  const text = ["# " + essay.title, essay.lead, ...essay.chapters.flatMap(c =>
    ["## " + c.title, ...c.paragraphs, "> 图中依据　" + c.basis.join(" · ")]
  ), "人类图 · " + label + "　供自我观察，文中的例子是假设情境。"].join("\n\n");
  const link = document.createElement("a");
  const url = URL.createObjectURL(new Blob([text], { type: "text/markdown;charset=utf-8" }));
  link.href = url;
  link.download = "人类图-" + label + ".md";
  document.body.append(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 10000);
}

function EssayReader({ essay, label, onFollowup }: { essay: ReadingEssay; label: string; onFollowup?: Followup }) {
  const main = !onFollowup;
  const Title = main ? "h2" : "h1";
  const Subhead = main ? "h3" : "h2";
  return (
    <article className="report-reader">
      <header className="essay-cover" id={main ? "summary-title" : "report-title"}>
        <div className="essay-meta">
          <span>{label}　/　约 {Math.max(1, Math.round(essay.chapters.reduce((n, c) => n + c.paragraphs.join("").length, essay.lead.length) / 350))} 分钟</span>
          <button type="button" onClick={() => saveEssay(essay, label)}>保存文章</button>
        </div>
        <Title>{essay.title}</Title>
        <p>{essay.lead}</p>
      </header>
      {!main && essay.chapters.length > 1 &&
        <nav className="report-toc" aria-label="报告目录">
          {essay.chapters.map((c, index) => <button key={index} type="button"
            onClick={() => document.getElementById("chapter-" + index)?.scrollIntoView({ block: "start" })}>
            <span>{String(index + 1).padStart(2, "0")}</span>{c.title}
          </button>)}
        </nav>}
      {essay.chapters.map((c, index) => (
        <section key={index} className="report-article" id={(main ? "main-" : "chapter-") + index}>
          <Subhead>{c.title}</Subhead>
          {c.paragraphs.map((paragraph, i) => <p key={i}>{paragraph}</p>)}
          <footer className="essay-actions">
            {!!c.basis.length &&
              <details className="evidence-disclosure">
                <summary>查看图中依据</summary>
                <ul>{c.basis.map((line, i) => <li key={i}>{line}</li>)}</ul>
              </details>}
            {onFollowup && c.question && <button type="button" className="article-followup"
              onClick={() => onFollowup(c.question!, c.item_key, c.title)}>聊聊这一段 <span aria-hidden="true">→</span></button>}
          </footer>
        </section>
      ))}
    </article>
  );
}

type ConsultationProps = {
  open: boolean;
  context: ChatContext | null;
  lines: ChatLine[];
  sessions: ArchivedSession[];
  selectedSessionId?: string;
  question: string;
  busy: boolean;
  error: string | null;
  aiConsent: boolean;
  endRef: RefObject<HTMLDivElement | null>;
  onQuestionChange: (value: string) => void;
  onConsentChange: (value: boolean) => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
  onClose: () => void;
  onClearContext: () => void;
  onPrompt: (question: string) => void;
  onSelectSession: (session: ArchivedSession) => void;
  onNewSession: () => void;
};

function Consultation({ open, context, lines, sessions, selectedSessionId, question, busy, error, aiConsent, endRef, onQuestionChange, onConsentChange, onSubmit, onClose, onClearContext, onPrompt, onSelectSession, onNewSession }: ConsultationProps) {
  const prompts = ["为什么有时答应得很快，后来却后悔？", "怎样判断一个机会值不值得投入？", "我的天赋怎样练成稳定能力？"];
  return (
    <aside className={open ? "consultation open" : "consultation"} aria-label="人类图咨询" aria-hidden={!open}>
      <header className="consultation-header">
        <div><h2>问问这张图</h2><p>可以从最近的一件小事说起。</p></div>
        <button type="button" onClick={onClose}>返回</button>
      </header>
      <div className="consultation-context-area">
        {context && (
          <div className="conversation-context"><div><span>正在聊</span><strong>{context.title}</strong></div><button type="button" onClick={onClearContext} aria-label="清除当前话题">×</button></div>
        )}
        {sessions.length > 0 && (
          <details className="conversation-sessions">
            <summary>{`对话记录（${sessions.length}）`}</summary>
            <div className="conversation-session-list">
              {sessions.map((session, index) => (
                <button
                  type="button"
                  key={session.session_id}
                  disabled={busy}
                  aria-current={selectedSessionId === session.session_id ? "true" : undefined}
                  onClick={() => onSelectSession(session)}
                >
                  {`对话 ${sessions.length - index} · ${new Date(session.updated_at_utc).toLocaleDateString("zh-CN")}`}
                </button>
              ))}
              <button type="button" disabled={busy} onClick={onNewSession}>新对话</button>
            </div>
          </details>
        )}
      </div>
      <div className="chat-history" aria-live="polite">
        {lines.length === 0 ? (
          <div className="chat-start">
            <p>也可以选一个问题，改成你自己的说法。</p>
            <div>{prompts.map((prompt) => <button key={prompt} type="button" onClick={() => onPrompt(prompt)}>{prompt}</button>)}</div>
          </div>
        ) : (
          lines.map((line, index) => (
            <article key={`${line.role}-${index}`} className={`chat-message ${line.role}`}><span>{line.role === "user" ? "你" : "解读"}</span><MarkdownView text={line.content} /></article>
          ))
        )}
        {busy && <p className="chat-thinking">正在看你的问题和盘面…</p>}
        {error && <p className="error-text">{error}</p>}
        <div ref={endRef} />
      </div>
      <form className="consultation-form" onSubmit={onSubmit}>
        <textarea disabled={busy} rows={2} value={question} placeholder="说说正在发生的事…" onChange={(event) => onQuestionChange(event.target.value)} />
        <label className="ai-consent"><input type="checkbox" checked={aiConsent} disabled={busy} onChange={(event) => onConsentChange(event.currentTarget.checked)} /><span>允许 DeepSeek 读取问题、对话和脱敏盘面。未勾选时仅用本站解读。请勿在对话里填写个人资料。</span></label>
        <button type="submit" disabled={busy || !question.trim()}>{busy ? "正在回应" : "发送"}</button>
      </form>
    </aside>
  );
}

function ReportLoading() {
  return <div className="report-loading" role="status"><span /><p>正在打开报告</p></div>;
}

export function MarkdownView({ text }: { text: string }) {
  const nodes = chatParagraphs(text);
  return (
    <div className="markdown">
      {nodes.slice(0, 40).map((line, index) => {
        const lastQuestion = index === nodes.length - 1 && /[？?]$/.test(line.text);
        return <p key={`${index}-${line.text.slice(0, 10)}`} className={[line.kind === "bullet" ? "bullet" : "", lastQuestion ? "dialogue-question" : ""].filter(Boolean).join(" ") || undefined}>{renderInlineMarkdown(line.text)}</p>;
      })}
    </div>
  );
}

function chatParagraphs(text: string): Array<{ text: string; kind?: "bullet" }> {
  const raw = guardText(text).split("\n").map(normalizeChatLine).filter((line) => line.text.length > 0);
  const paragraphs: Array<{ text: string; kind?: "bullet" }> = [];
  raw.forEach((line) => {
    if (line.kind || line.text.length <= 120) {
      paragraphs.push(line);
      return;
    }
    const sentences = line.text.match(/[^。！？!?]+[。！？!?]?/g)?.map((item) => item.trim()).filter(Boolean) ?? [line.text];
    for (let index = 0; index < sentences.length; index += 2) paragraphs.push({ text: sentences.slice(index, index + 2).join("") });
  });
  return paragraphs;
}

function normalizeChatLine(line: string): { text: string; kind?: "bullet" } {
  let clean = line.trim();
  let kind: "bullet" | undefined;
  if (!clean || /^```/.test(clean)) return { text: "" };
  clean = clean.replace(/^#{1,6}\s+/, "").replace(/^>\s+/, "");
  if (/^([-*•·]|[0-9]+[.)、])\s+/.test(clean)) {
    kind = "bullet";
    clean = clean.replace(/^([-*•·]|[0-9]+[.)、])\s+/, "");
  }
  return { text: clean.replace(/`([^`]+)`/g, "$1").replace(/```/g, "").trim(), kind };
}

function renderInlineMarkdown(text: string) {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, index) => part.startsWith("**") && part.endsWith("**") ? <strong key={index}>{part.slice(2, -2)}</strong> : <span key={index}>{part}</span>);
}

function cleanLines(lines: string[]): string[] {
  return Array.from(new Set(lines.map((line) => guardText(line).trim()).filter(Boolean)));
}

function defaultReports(): MainReadingResponse["explore"] {
  return [
    { key: "body", title: "身体", hint: "怎样做决定、使用能量、从压力里回来" },
    { key: "talent", title: "天赋", hint: "别人常请你帮忙的事，哪些值得继续练" },
    { key: "wealth", title: "财富", hint: "报价时，哪些额外付出常常被漏算" },
    { key: "relationship", title: "关系", hint: "你怎样靠近一个人，又不丢掉自己" },
    { key: "mission", title: "人生方向", hint: "回看不同阶段，哪些事你一直愿意做" }
  ];
}

function normalizeReports(entries: MainReadingResponse["explore"]): MainReadingResponse["explore"] {
  const defaults = defaultReports();
  const available = new Set(entries.map((entry) => entry.key));
  return defaults.filter((entry) => available.size === 0 || available.has(entry.key));
}

function typeExplanation(code: string): string {
  if (code.includes("projector")) return "投射者常用来讨论一个问题。你发现了一件能改进的事时，谁愿意听你说，又希望你参与到哪一步？";
  if (code.includes("manifesting")) return "有了兴趣，很快就想动手。回想上一次边做边改，做到哪一步你才知道自己想不想继续？";
  if (code === "manifestor") return "回想一件由你发起的事。最初的主意从哪里来，你又是什么时候把它告诉身边人的？";
  if (code === "reflector") return "这张图上没有完整通道。做同一件事，换个环境或换一群人，你的感受会有什么不同？";
  return "回想最近一件你做了很久还愿意继续的事。它是从哪个具体请求或机会开始的？";
}

function strategyExplanation(code: string): string {
  if (/invite|invitation/.test(code)) return "涉及长期合作时，可以先问清楚，对方欣赏的是你哪方面的判断，想请你来做什么。";
  if (code === "inform") return "有了主意，先让会受影响的人知道时间和安排，听听他们有什么实际困难。";
  if (code.includes("lunar")) return "如果事情等得起，给大决定留出约一个月，看看在不同的日子里哪些想法一直没变。";
  if (code === "respond-inform") return "有具体的事情想做时，先试一小步，再把接下来的打算告诉会受影响的人。";
  return "把一个笼统的机会换成具体选项。听到要做什么、跟谁一起、花多少时间，你的意愿有什么变化？";
}

function authorityExplanation(code: string): string {
  if (code.startsWith("ego")) return "把承诺具体说一遍。说到要付出多少时间和精力，你还愿意答应吗？";
  if (code === "sacral") return "听到一件具体的事，留意自己是想马上试试，还是一想到就提不起劲。";
  if (code === "solar-plexus" || code === "emotional") return "重要的事先留些时间，等心情有过起落，再看自己还愿意答应哪一部分。";
  if (code === "splenic") return "先记住当下那一瞬间的迟疑或安心。你留意到了什么细节，有没有办法再核实一下？";
  if (code === "self-projected") return "找个人听你说说两种选择各自会带来怎样的生活。讲到哪一种时，你很自然地还想往下说？";
  if (code === "lunar") return "遇到大事，给自己几周时间，记下和不同的人谈过以后，自己还想做什么。";
  return "找一个能让你安心说话的地方，跟信得过的人谈谈，听听自己反复提起的那件事。";
}

function profileExplanation(code: string): string {
  const [first, second] = code.split("-").map(Number);
  const role = ["", "弄清来龙去脉", "独处和练习", "亲手尝试", "与熟悉的人交流", "替人解决具体问题", "退一步看全局"];
  if (!role[first] || !role[second]) return "这两个数字分别来自个性太阳和设计太阳所在的爻。";
  return `前一个数字与${role[first]}有关，后一个与${role[second]}有关。回想你学会一件事的过程，哪一面更明显？`;
}

function definitionExplanation(code: string): string {
  if (code === "no") return "图上没有被完整通道连起来的中心。这里描述的是连线，与你有没有主见无关。";
  if (code === "single") return "顺着完整通道走，所有着色的中心都能彼此连通。";
  const count = code === "quadruple-split" ? "四" : code === "triple-split" ? "三" : "两";
  return `顺着完整通道走，图中着色的中心可以分成${count}组。每组内部相连，组与组之间没有完整的连线。`;
}
