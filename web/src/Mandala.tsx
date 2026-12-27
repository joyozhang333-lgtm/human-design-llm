// The unfilled diagram is an index of the 64 gates, independent of any birth data.
const gates = [41,19,13,49,30,55,37,63,22,36,25,17,21,51,42,3,27,24,2,23,8,20,16,35,45,12,15,52,39,53,62,56,31,33,7,4,29,59,40,64,47,6,46,18,48,57,32,50,28,44,1,43,14,34,9,5,26,11,10,58,38,54,61,60];

export function Mandala() {
  return (
    <svg className="mandala" viewBox="-225 -225 450 450" aria-hidden="true" fill="none" stroke="currentColor">
      <circle r="211" strokeWidth=".7" />
      <circle r="184" strokeWidth=".6" />
      <circle r="159" strokeWidth=".6" strokeDasharray="1 3" />
      <path d="M-159 0H159M0 -159V159" stroke="#bcc0c5" strokeDasharray="2 4" />
      {gates.map((gate, i) => {
        const angle = 230 - (i + 0.5) * 360 / gates.length;
        return <g key={gate} transform={`rotate(${angle})`}>
          <path d="M0 -211V-184" strokeWidth={i % 16 === 0 ? 1.6 : .5} />
          <g transform="rotate(-2.8125)">
            <text y="-194" textAnchor="middle" transform={`rotate(${2.8125 - angle} 0 -197.5)`} fontSize="10" stroke="none" fill="currentColor">{gate}</text>
            <path d={i % 4 ? "M0 -184v6" : "M0 -184v13"} strokeWidth=".8" />
          </g>
        </g>;
      })}
      <g strokeLinejoin="round" strokeWidth="1.45">
        <path d="M-10 -101v20M0 -101v215M10 -101v20M-8 -65v25M8 -65v25M-8 -20v23M8 -20v23M-12 13v56M12 13v56M-10 78v38M10 78v38" />
        <path d="M-88 73Q-89 7 -14 -34M-88 73Q-68 8 -13 -31M-88 73Q-54 26 -15 -27M-88 73Q-53 42 -11 8M-88 73Q-46 40 -11 65M-88 73H88M-88 73Q-70 128 0 119M-88 73Q-51 116 0 115M-88 73L0 109" />
        <path d="M88 73Q89 7 14 -34M88 73Q69 7 14 -30M88 73Q44 104 13 75M88 73Q70 128 0 119M88 73Q51 116 0 115M88 73L0 109M14 -24L46 24L88 73M46 24L0 7M46 24Q-10 20 -80 66" />
        <g fill="white" strokeWidth="2">
          <path d="M0 -138L-22 -102H22ZM-22 -91H22L0 -55ZM-18 -47H18V-13H-18ZM0 -7L24 17L0 41L-24 17Z" />
          <path d="M47 10L34 36L65 31ZM-106 42L-59 73L-106 92ZM106 42L59 73L106 92ZM-18 55H18V89H-18ZM-18 102H18V136H-18Z" />
        </g>
        <path stroke="#a44344" d="M-105 43L-60 73L-105 91ZM0 -6L23 17L0 40L-23 17Z" />
        <circle r="4" cy="17" fill="#a44344" stroke="none" />
      </g>
    </svg>
  );
}
