import { FormEvent, useEffect, useReducer, useState } from "react";
import {
  AccountUser,
  ArchivedChart,
  ArchivedSession,
  ChartCreateInput,
  claimGuestChart,
  useGuestToken,
  createChart,
  compareTimes,
  TimeComparison,
  fetchAccount,
  fetchArchivedCharts,
  fetchArchivedSessions,
  fetchChart,
  fetchProductConfig,
  fetchMainReading,
  logoutAccount,
  MainReadingResponse,
  SavedChartResponse
} from "./api";
import { AccountPanel, GuestReference } from "./AccountPanel";
import { Mandala } from "./Mandala";
import { TimeWindow } from "./TimeWindow";
import { cityOptionsForProvince, provinceGroups, regionTimezone, commonZones, otherZones } from "./chinaLocations";
import { buildLocalMainReading, ReadingFlow } from "./reading";
import { PUBLIC_VERSION } from "./version";
import "./styles.css";

const dayParts = [
  ["凌晨", "00:00", "06:00"],
  ["上午", "06:00", "12:00"],
  ["下午", "12:00", "18:00"],
  ["晚上", "18:00", "23:59"],
  ["一整天", "00:00", "23:59"]
];

const initialForm: ChartCreateInput = {
  user_name: "",
  birth_date: "",
  birth_time: "",
  timezone_name: "Asia/Shanghai"
};

type AppState = {
  phase: "intake" | "reading";
  generating: boolean;
  chart: SavedChartResponse | null;
  reading: MainReadingResponse | null;
  error: string | null;
};

type AppAction =
  | { type: "RESET" }
  | { type: "GENERATE_START" }
  | {
      type: "GENERATE_SUCCESS";
      chart: SavedChartResponse;
      reading: MainReadingResponse;
    }
  | { type: "GENERATE_FAIL"; message: string };

const initialState: AppState = {
  phase: "intake",
  generating: false,
  chart: null,
  reading: null,
  error: null
};

function appReducer(state: AppState, action: AppAction): AppState {
  switch (action.type) {
    case "RESET":
      return initialState;
    case "GENERATE_START":
      return { ...state, generating: true, error: null };
    case "GENERATE_SUCCESS":
      return {
        phase: "reading",
        generating: false,
        chart: action.chart,
        reading: action.reading,
        error: null
      };
    case "GENERATE_FAIL":
      return { ...state, phase: "intake", generating: false, error: action.message };
    default:
      return state;
  }
}

const guestStorageKey = "human-design-guest-charts";

function readGuestReferences(): GuestReference[] {
  try {
    const value: unknown = JSON.parse(window.localStorage.getItem(guestStorageKey) || "[]");
    if (!Array.isArray(value)) return [];
    return value.filter((item): item is GuestReference =>
      typeof item?.chartId === "string" && typeof item?.claimToken === "string"
    );
  } catch {
    return [];
  }
}

export default function App() {
  const [state, dispatch] = useReducer(appReducer, initialState);
  const [form, setForm] = useState<ChartCreateInput>(initialForm);
  const [birthRegion, setBirthRegion] = useState("");
  const [birthCity, setBirthCity] = useState("");
  const [customZone, setCustomZone] = useState(false);
  const [approximate, setApproximate] = useState(false);
  const [startTime, setStartTime] = useState("");
  const [endTime, setEndTime] = useState("");
  const [comparison, setComparison] = useState<TimeComparison | null>(null);
  const timezone = customZone ? form.timezone_name || "" : regionTimezone(birthRegion);
  const [utcChoice, setUtcChoice] = useState("");
  const [offsets, setOffsets] = useState<string[]>([]);
  useEffect(() => {
    setUtcChoice("");
    setOffsets([]);
  }, [form.birth_date, form.birth_time, timezone, approximate]);
  const [availableVersion, setAvailableVersion] = useState<string | null>(null);
  const [archiveEnabled, setArchiveEnabled] = useState(false);
  const [user, setUser] = useState<AccountUser | null>(null);
  const [archivedCharts, setArchivedCharts] = useState<ArchivedChart[]>([]);
  const [guestReferences, setGuestReferences] = useState<GuestReference[]>(readGuestReferences);
  const [accountBusy, setAccountBusy] = useState(false);
  const [accountError, setAccountError] = useState<string | null>(null);
  const [restoredSessions, setRestoredSessions] = useState<ArchivedSession[]>([]);

  useEffect(() => {
    if (archiveEnabled) void refreshAccount().catch(() => undefined);
  }, [archiveEnabled]);

  useEffect(() => {
    let cancelled = false;

    async function checkVersion() {
      try {
        const config = await fetchProductConfig();
        if (!cancelled) setArchiveEnabled(config.archive_enabled);
        if (cancelled || config.product_version === PUBLIC_VERSION) return;
        const refreshKey = `human-design-refreshed:${config.api_version}`;
        if (!window.sessionStorage.getItem(refreshKey)) {
          window.sessionStorage.setItem(refreshKey, "1");
          window.location.reload();
          return;
        }
        setAvailableVersion(config.product_version);
      } catch {
        // Version checks must never block chart creation.
      }
    }

    void checkVersion();
    const handleFocus = () => void checkVersion();
    const handleVisibility = () => {
      if (document.visibilityState === "visible") void checkVersion();
    };
    window.addEventListener("focus", handleFocus);
    document.addEventListener("visibilitychange", handleVisibility);
    return () => {
      cancelled = true;
      window.removeEventListener("focus", handleFocus);
      document.removeEventListener("visibilitychange", handleVisibility);
    };
  }, []);

  function updateGuestReferences(next: GuestReference[]) {
    setGuestReferences(next);
    try {
      window.localStorage.setItem(guestStorageKey, JSON.stringify(next));
    } catch {
      setAccountError("浏览器不允许保存记录。关闭页面前，请先登录并保存这张图。");
    }
  }

  async function refreshAccount() {
    try {
      const current = await fetchAccount();
      setUser(current);
      setArchivedCharts(current ? await fetchArchivedCharts() : []);
      setAccountError(null);
      return current;
    } catch (error) {
      setAccountError(error instanceof Error ? error.message : "账号暂时无法连接。");
      return null;
    }
  }

  async function handleAuthenticated() {
    const current = await refreshAccount();
    if (!current) throw new Error("登录尚未完成，请重试。");
    if (state.chart && guestReferences.some(item => item.chartId === state.chart?.chart_id)) {
      clearBirthData();
      dispatch({ type: "RESET" });
    }
  }

  async function handleLogout() {
    setAccountBusy(true);
    setAccountError(null);
    try {
      await logoutAccount();
      setUser(null);
      setArchivedCharts([]);
      setRestoredSessions([]);
      clearBirthData();
      dispatch({ type: "RESET" });
    } catch (error) {
      setAccountError(error instanceof Error ? error.message : "退出失败，请重试。");
    } finally {
      setAccountBusy(false);
    }
  }

  async function handleClaim(reference: GuestReference) {
    setAccountBusy(true);
    setAccountError(null);
    try {
      await claimGuestChart(reference.chartId, reference.claimToken);
      updateGuestReferences(guestReferences.filter((item) => item.chartId !== reference.chartId));
      setArchivedCharts(await fetchArchivedCharts());
    } catch (error) {
      setAccountError(error instanceof Error ? error.message : "保存失败，请重试。");
    } finally {
      setAccountBusy(false);
    }
  }

  async function handleRestore(chartId: string) {
    setAccountBusy(true);
    setAccountError(null);
    try {
      const guest = guestReferences.find(entry => entry.chartId === chartId);
      if (guest) useGuestToken(chartId, guest.claimToken);
      const chart = await fetchChart(chartId);
      const [reading, sessions] = await Promise.all([
        fetchMainReading(chartId),
        fetchArchivedSessions(chartId)
      ]);
      setRestoredSessions(sessions);
      setComparison(null);
      dispatch({ type: "GENERATE_SUCCESS", chart, reading });
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (error) {
      setAccountError(error instanceof Error ? error.message : "内容暂时打不开，请重试。");
    } finally {
      setAccountBusy(false);
    }
  }

  async function handleCreateChart(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    dispatch({ type: "GENERATE_START" });
    try {
      if (approximate) {
        const result = await compareTimes(form.birth_date, startTime, endTime, timezone, form.user_name.trim());
        setComparison(result);
        dispatch({ type: "RESET" });
        window.scrollTo(0, 0);
        return;
      }
      const chart = await createChart({
        birth_date: form.birth_date,
        birth_time: form.birth_time + utcChoice,
        user_name: form.user_name.trim(),
        city: customZone ? undefined : birthCity,
        region: customZone ? undefined : birthRegion,
        timezone_name: timezone
      });
      window.scrollTo(0, 0);
      if (chart.claim_token) {
        updateGuestReferences([
          { chartId: chart.chart_id, claimToken: chart.claim_token },
          ...guestReferences.filter((item) => item.chartId !== chart.chart_id)
        ]);
      }
      if (user) await fetchArchivedCharts().then(setArchivedCharts).catch(() => undefined);
      setRestoredSessions([]);
      try {
        const reading = await fetchMainReading(chart.chart_id);
        dispatch({ type: "GENERATE_SUCCESS", chart, reading });
      } catch {
        dispatch({ type: "GENERATE_SUCCESS", chart, reading: buildLocalMainReading(chart) });
      }
    } catch (err) {
      if (err instanceof Error && !approximate) {
        const choices = [...err.message.matchAll(/UTC([+-]\d{2}:\d{2})/g)].map(match => match[1]);
        if (choices.length === 2) setOffsets(choices);
      }
      dispatch({
        type: "GENERATE_FAIL",
        message: err instanceof Error ? err.message : "生成没有成功，请检查出生信息后再试一次。"
      });
    }
  }

  function clearBirthData() {
    setForm(initialForm);
    setBirthRegion("");
    setBirthCity("");
    setCustomZone(false);
    setApproximate(false);
    setStartTime("");
    setEndTime("");
    setComparison(null);
  }

  function editBirthData() {
    const profile = state.chart?.birth_profile;
    if (profile) {
      const zone = profile.timezone_name || state.chart?.chart.input.timezone_name || "";
      const region = profile.region || "";
      const city = profile.city || "";
      const useZone = !cityOptionsForProvince(region).includes(city) || regionTimezone(region) !== zone;
      setCustomZone(useZone);
      setBirthRegion(useZone ? "" : region);
      setBirthCity(useZone ? "" : city);
      setApproximate(false);
      setForm({ user_name: state.chart?.user_name || "", birth_date: profile.birth_date, birth_time: profile.birth_time.slice(0, 5), timezone_name: zone });
    }
    setComparison(null);
    dispatch({ type: "RESET" });
    window.scrollTo(0, 0);
  }

  const account = <AccountPanel user={user} archiveEnabled={archiveEnabled} charts={archivedCharts} guestReferences={guestReferences} busy={accountBusy || state.generating} error={accountError} onAuthenticated={handleAuthenticated} onLogout={handleLogout} onRestore={handleRestore} onClaim={handleClaim} />;
  const update = availableVersion && <button type="button" className="update-notice" onClick={() => window.location.reload()}>新版本 {availableVersion} 已上线，点击刷新</button>;
  if (comparison) return <>{account}{update}<TimeWindow name={form.user_name.trim()} result={comparison} onEdit={editBirthData} /></>;

  if (state.phase === "reading" && state.chart && state.reading) {
    return (
      <>
        {account}{update}
        <ReadingFlow
          key={state.chart.chart_id}
          chart={state.chart}
          reading={state.reading}
          initialSessions={restoredSessions}
          onEdit={editBirthData}
          onReset={() => {
            clearBirthData();
            dispatch({ type: "RESET" });
            window.scrollTo(0, 0);
          }}
        />
      </>
    );
  }

  return (
    <>
      {account}{update}
      <main className="intake-stage">
        <div className="intake-layout">
          <header className="intake-title-row">
            <h1>人类图</h1>
            <p lang="en">Human Design</p>
          </header>
          <Mandala />
          <section className="intake-card">
            <p className="intake-sub">按出生地的当地时间排盘，读一读你怎样做决定、与人相处，又在什么事上愿意花力气。</p>
            <form onSubmit={handleCreateChart} className="birth-form" aria-busy={state.generating}>
              <fieldset disabled={state.generating || accountBusy}>
                <label htmlFor="user-name" className="nickname"><span>昵称 <small>必填，可以用化名</small></span>
                  <input id="user-name" required autoComplete="off" value={form.user_name} placeholder="怎么称呼你？"
                    onChange={e => {
                      const name = e.target.value.trim();
                      const visible = /[\p{L}\p{N}\p{P}\p{S}]/u.test(name.replace(/[\u115f\u1160\u2800\u3164\uffa0]/gu, ""));
                      e.target.setCustomValidity(!visible ? "请填写昵称，可以用化名。" :
                        Array.from(name).length > 40 || /[\p{Cc}\p{Cs}\p{Zl}\p{Zp}]/u.test(name) ? "昵称请写在一行内，最多 40 个字符。" : "");
                      setForm({ ...form, user_name: e.target.value });
                    }} />
                </label>
                <div className="time-switch" role="group" aria-label="出生时间的精确程度">
                  {["准确时间", "只记得时段"].map((label, i) => (
                    <button key={label} type="button" aria-pressed={approximate === Boolean(i)}
                      onClick={() => { setApproximate(Boolean(i)); dispatch({ type: "RESET" }); }}>{label}</button>
                  ))}
                </div>
                <div className="form-grid">
                  <label htmlFor="birth-date">出生日期
                    <input id="birth-date" type="date" required value={form.birth_date} onChange={e => setForm({ ...form, birth_date: e.target.value })} />
                  </label>
                  {approximate ?
                    <label htmlFor="day-range">出生时段
                      <select id="day-range" value={dayParts.find(([, start, end]) => start === startTime && end === endTime)?.[0] ?? ""}
                        onChange={event => {
                          const part = dayParts.find(([name]) => name === event.target.value);
                          setStartTime(part?.[1] ?? "");
                          setEndTime(part?.[2] ?? "");
                        }}>
                        <option value="">自定时间</option>
                        {dayParts.map(([name, start, end]) => <option key={name} value={name}>{name}　{start}–{end}</option>)}
                      </select>
                    </label> :
                    <label htmlFor="birth-time">出生时间
                      <input id="birth-time" type="time" required value={form.birth_time} onChange={e => setForm({ ...form, birth_time: e.target.value })} />
                    </label>}
                </div>
                {approximate && <div className="form-grid">
                  <label htmlFor="range-start">最早时间<input id="range-start" type="time" required value={startTime} onChange={e => setStartTime(e.target.value)} /></label>
                  <label htmlFor="range-end">最晚时间<input id="range-end" type="time" required value={endTime} onChange={e => setEndTime(e.target.value)} /></label>
                </div>}
                {customZone ? <label htmlFor="birth-zone">出生地时区
                  <select id="birth-zone" value={timezone} required onChange={e => setForm({ ...form, timezone_name: e.target.value })}>
                    <option value="">请选择时区</option>
                    <optgroup label="常用时区">{Object.entries(commonZones).map(([zone, name]) => <option key={zone} value={zone}>{name} · {zone}</option>)}</optgroup>
                    <optgroup label="更多时区">{otherZones.map(zone => <option key={zone} value={zone}>{zone}</option>)}</optgroup>
                  </select>
                </label> : <div className="form-grid">
                  <label htmlFor="birth-region">出生省份或地区
                    <select id="birth-region" required value={birthRegion} onChange={e => {
                      const next = e.target.value;
                      const cities = cityOptionsForProvince(next);
                      setBirthRegion(next);
                      setBirthCity(cities.length === 1 ? cities[0] : "");
                    }}>
                      <option value="">请选择</option>
                      {provinceGroups.map(group => <optgroup key={group.group} label={group.group}>
                        {group.provinces.map(item => <option key={item.region} value={item.region}>{item.label}</option>)}
                      </optgroup>)}
                    </select>
                  </label>
                  <label htmlFor="birth-city">出生城市
                    <select id="birth-city" required disabled={!birthRegion} value={birthCity} onChange={e => setBirthCity(e.target.value)}>
                      <option value="">请选择</option>
                      {cityOptionsForProvince(birthRegion).map(city => <option key={city} value={city}>{city}</option>)}
                    </select>
                  </label>
                </div>}
                <div className="zone-caption">
                  {birthRegion && !customZone && <span>按{commonZones[timezone]}{timezone === "Asia/Shanghai" ? "" : "时间"}计算</span>}
                  <button type="button" className="mode-link" onClick={() => {
                    if (!customZone) setForm({ ...form, timezone_name: "" });
                    setCustomZone(!customZone);
                    dispatch({ type: "RESET" });
                  }}>{customZone ? "按省市选择" : "海外出生或自选时区"}</button>
                </div>
                {!approximate && offsets.length === 2 && <label htmlFor="utc-offset">出生记录对应的时间
                  <select id="utc-offset" required value={utcChoice} onChange={e => setUtcChoice(e.target.value)}>
                    <option value="">请核对后选择</option>
                    {offsets.map((offset, index) => <option key={offset} value={offset}>{index === 0 ? "回拨前" : "回拨后"} · UTC{offset}</option>)}
                  </select>
                </label>}
                {state.error && !utcChoice && <p className="error-text" role="alert">{state.error}</p>}
                <button className="primary-button" type="submit">
                  {state.generating ? (approximate ? "正在比较各个时刻…" : "正在排盘…") : (approximate ? "查看时段对照" : form.user_name.trim() ? <span>生成{form.user_name.trim()}的人类图</span> : "生成我的人类图")}
                </button>
              </fieldset>
            </form>
            <p className="intake-footnote">{approximate ? "只比较同一天内的采样结果，不会保存为个人图。" : "排盘无需登录。解读供自我观察，不用于诊断或预测。"}</p>
          </section>
        </div>
        <footer className="intake-footer">
          <a href="/guide/">第一次看人类图 <span aria-hidden="true">↗</span></a>
          <span>{PUBLIC_VERSION}</span>
        </footer>
      </main>
    </>
  );
}
