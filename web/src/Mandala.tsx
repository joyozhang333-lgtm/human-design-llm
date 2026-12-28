import { useRef, useState } from "react";

// The ring is an index, independent of the visitor's personal chart.
const gates = [41,19,13,49,30,55,37,63,22,36,25,17,21,51,42,3,27,24,2,23,8,20,16,35,45,12,15,52,39,53,62,56,31,33,7,4,29,59,40,64,47,6,46,18,48,57,32,50,28,44,1,43,14,34,9,5,26,11,10,58,38,54,61,60];
const centers = [
  { name: "头顶中心", theme: "灵感与疑问", prompt: "一个问题反复冒出来，你会想立刻找到答案吗？", gates: [64,61,63], x: 0, y: -126, shape: "M0 -149L-23 -109H23Z" },
  { name: "阿姬娜中心", theme: "思考与判断", prompt: "遇到不同意见，你习惯先找证据，还是换个角度想？", gates: [47,24,4,17,43,11], x: 0, y: -82, shape: "M-23 -98H23L0 -58Z" },
  { name: "喉咙中心", theme: "表达与行动", prompt: "一群人商量事情时，你通常在什么时候开口？", gates: [62,23,56,16,20,31,8,33,35,12,45], x: 0, y: -34, shape: "M-18 -51H18V-17H-18Z" },
  { name: "G 中心", theme: "方向与认同", prompt: "跟谁在一起时，你做起自己来最自在？", gates: [1,2,7,10,13,15,25,46], x: 0, y: 14, shape: "M0 -10L24 14L0 38L-24 14Z" },
  { name: "意志力中心", theme: "承诺与意愿", prompt: "说出「我来吧」的那一刻，你想好了要做到哪一步吗？", gates: [21,26,40,51], x: 52, y: 21, shape: "M49 3L34 33L71 28Z" },
  { name: "脾中心", theme: "当下的直觉", prompt: "走进陌生的地方，你最先注意到什么？", gates: [48,57,44,50,32,28,18], x: -92, y: 71, shape: "M-109 42L-59 73L-109 96Z" },
  { name: "情绪中心", theme: "心情的起落", prompt: "昨天特别想做的事，今天想起来还有多期待？", gates: [36,22,37,6,49,55,30], x: 92, y: 71, shape: "M109 42L59 73L109 96Z" },
  { name: "荐骨中心", theme: "回应与投入", prompt: "有哪件事，别人刚提起来你就想动手试试？", gates: [5,14,29,34,27,59,9,3,42], x: 0, y: 68, shape: "M-18 51H18V85H-18Z" },
  { name: "根部中心", theme: "压力与动力", prompt: "手头的事一多，哪一件最让你想赶紧做完？", gates: [53,60,52,54,38,58,19,39,41], x: 0, y: 121, shape: "M-18 104H18V138H-18Z" }
];

export function Mandala() {
  const [active, select] = useState(3);
  const [large, expand] = useState(false);
  const gesture = useRef<{ x: number; y: number } | null>(null);
  const center = centers[active];
  const move = (step: number) => select((active + step + centers.length) % centers.length);
  return (
    <section className={"intake-art" + (large ? " expanded" : "")} aria-label="认识人类图的九个中心"
      onKeyDown={event => {
        if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
        event.preventDefault();
        const next = (active + (event.key === "ArrowRight" ? 1 : -1) + centers.length) % centers.length;
        select(next);
        if ((event.target as Element).matches(".dial-hit")) {
          event.currentTarget.querySelectorAll<HTMLButtonElement>(".dial-hit")[next].focus({ preventScroll: true });
        }
      }}
      onTouchStart={event => {
        const point = event.touches[0];
        gesture.current = event.touches.length === 1 ? { x: point.clientX, y: point.clientY } : null;
      }}
      onTouchEnd={event => {
        const origin = gesture.current;
        gesture.current = null;
        if (!origin || !event.changedTouches.length) return;
        const point = event.changedTouches[0];
        const dx = point.clientX - origin.x;
        if (Math.abs(dx) > Math.max(44, 1.5 * Math.abs(point.clientY - origin.y))) move(dx < 0 ? 1 : -1);
      }}>
      <div className="dial-drawing">
        <svg className="mandala" viewBox="-225 -225 450 450" aria-hidden="true" fill="none" stroke="currentColor">
          <circle r="211" strokeWidth=".8" />
          <circle r="181" strokeWidth=".7" />
          <circle r="158" strokeWidth=".75" strokeDasharray="1 3" />
          <path d="M-158 0H158M0 -158V158" stroke="#c5c6c8" strokeDasharray="2 4" />
          {gates.map((gate, i) => {
            const angle = 230 - (i + .5) * 360 / gates.length;
            const lit = center.gates.includes(gate);
            return <g key={gate} transform={`rotate(${angle})`}>
              <path d="M0 -211V-181" strokeWidth={i % 16 === 0 ? 1.6 : .5} />
              {lit && <path d="M0 -211 A211 211 0 0 0 -20.68 -209.98 L-17.74 -180.13 A181 181 0 0 1 0 -181Z" fill="#a44344" stroke="none" />}
              <g transform="rotate(-2.8125)">
                <text y="-192.5" textAnchor="middle" transform={`rotate(${2.8125 - angle} 0 -196)`} fontSize="11" stroke="none" fill={lit ? "white" : "currentColor"}>{gate}</text>
                <path d={i % 4 ? "M0 -181v5" : "M0 -181v12"} strokeWidth=".8" />
              </g>
            </g>;
          })}
          <g strokeLinejoin="round" strokeWidth="1.45">
            <path d="M-10 -109v16M0 -111v228M10 -109v16M-7 -74v37M7 -74v37M-8 -26v30M8 -26v30M-12 13v56M12 13v56M-10 78v38M10 78v38" />
            <path d="M-88 73Q-89 7 -14 -34M-88 73Q-68 8 -13 -31M-88 73Q-54 26 -15 -27M-88 73Q-53 42 -11 8M-88 73Q-46 40 -11 65M-88 73H88M-88 73Q-70 128 0 119M-88 73Q-51 116 0 115M-88 73L0 109" />
            <path d="M88 73Q89 7 14 -34M88 73Q69 7 14 -30M88 73Q44 104 13 75M88 73Q70 128 0 119M88 73Q51 116 0 115M88 73L0 109M14 -24L52 21L88 73M52 21L0 7M52 21Q-10 20 -80 66" />
            {centers.map((c, index) => <path key={c.name} className="dial-center" d={c.shape} strokeWidth="2" fill={active === index ? "#a44344" : "white"} stroke={active === index ? "#a44344" : "currentColor"} />)}
          </g>
        </svg>
        {centers.map((c, index) => <button className="dial-hit" key={c.name} type="button" aria-label={c.name}
          style={{ left: (c.x + 225) / 4.5 + "%", top: (c.y + 225) / 4.5 + "%" }}
          aria-pressed={active === index} onClick={() => select(index)} />)}
        <button className="dial-resize" type="button" aria-expanded={large} onClick={() => expand(!large)} aria-label={large ? "收起中心图" : "放大中心图"} />
      </div>
      <div className="dial-caption">
        <div className="dial-controls">
          <span>九个中心　0{active + 1} / 09</span>
          <button type="button" aria-label="上一个中心" onClick={() => move(-1)}>←</button>
          <button type="button" aria-label="下一个中心" onClick={() => move(1)}>→</button>
        </div>
        <div className="dial-copy" aria-live="polite" aria-atomic="true">
          <h2>{center.name} <span>· {center.theme}</span></h2>
          <p>{center.prompt}</p>
        </div>
        <p className="dial-hint">点选图中形状，查看它对应的闸门</p>
      </div>
    </section>
  );
}
