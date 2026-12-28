import { TimeComparison } from "./api";

const names: Record<string, string> = {
  type: "类型", strategy: "行动策略", authority: "内在权威",
  profile: "人生角色", definition: "定义", incarnation_cross: "轮回交叉"
};

function clock(local: string) {
  return local.slice(11, 16);
}

export function TimeWindow({ result, name, onEdit }: { name: string; result: TimeComparison; onEdit: () => void }) {
  const same = result.facets.filter(facet => facet.stable);
  const different = result.facets.filter(facet => !facet.stable);
  const showOffset = result.start.slice(19) !== result.end.slice(19);
  return (
    <main className="time-window">
      <button className="back-button" type="button" onClick={onEdit}>修改出生时间</button>
      <h1>{name}的时段对照</h1>
      <p>{result.start.slice(0, 10)}　{clock(result.start)} – {clock(result.end)} · {result.timezone_name}</p>
      <p>每隔 {result.interval_minutes} 分钟排一次，加上起止时刻，共比较了 {result.sample_count} 个时间点。下方标出的时间是第一次观察到变化的采样点，实际变化可能更早。</p>
      <section>
        <h2>随时间变化的部分</h2>
        {!different.length && !result.variable_channels.length && <p>这些时间点上的六项结果和完整通道都相同。相邻采样点之间仍可能有变化。</p>}
        <dl>
          {different.map(facet => <div key={facet.key}><dt>{names[facet.key]}</dt><dd>
            {facet.changes.map(change => <div key={change.local}><time>{clock(change.local)}{showOffset && " UTC" + change.local.slice(19)}</time>{change.value}</div>)}
          </dd></div>)}
          {result.variable_channels.length > 0 && <div><dt>部分时刻接通</dt><dd>{result.variable_channels.join("、")}</dd></div>}
        </dl>
      </section>
      <section>
        <h2>各采样点都相同的部分</h2>
        <dl>
          {same.map(facet => <div key={facet.key}><dt>{names[facet.key]}</dt><dd>{facet.changes[0].value}</dd></div>)}
          <div><dt>始终接通</dt><dd>{result.stable_channels.length ? result.stable_channels.join("、") : "没有共同的完整通道"}</dd></div>
        </dl>
      </section>
      <p>这次对照无法倒推出生时刻。找到更准确的记录后，再用具体时间查看完整图和解读。</p>
      <button type="button" className="primary-button" onClick={onEdit}>返回填写</button>
    </main>
  );
}
