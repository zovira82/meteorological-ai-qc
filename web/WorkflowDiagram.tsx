export default function WorkflowDiagram() {
  const nodes = [
    { x: 16, title: "原始观测", sub: "时间 · 单位 · 缺测", color: "#7ea9d7" },
    {
      x: 242,
      title: "规则与模型",
      sub: "筛查疑点 · 组织事件",
      color: "#7bbcb4",
    },
    {
      x: 468,
      title: "AI 证据调查",
      sub: "调用工具 · 检索 · 数值校验",
      color: "#b1a1d9",
    },
    {
      x: 694,
      title: "人工复核",
      sub: "核对依据 · 修订 · 保存回执",
      color: "#dab68a",
    },
  ];
  return (
    <div className="workflow-diagram">
      <svg
        viewBox="0 0 920 170"
        role="img"
        aria-label="原始观测经规则模型筛查，AI 调用工具核对证据，最后人工复核，原始读数保留"
      >
        <defs>
          <marker
            id="flow-arrow"
            markerWidth="8"
            markerHeight="8"
            refX="6"
            refY="3"
            orient="auto"
          >
            <path d="M0 0L6 3L0 6" fill="none" stroke="#6c91aa" />
          </marker>
        </defs>
        {nodes.slice(0, -1).map((n) => (
          <path
            key={n.x}
            d={`M${n.x + 192} 62h30`}
            fill="none"
            stroke="#547c96"
            strokeWidth="1.5"
            markerEnd="url(#flow-arrow)"
          />
        ))}
        {nodes.map((n, i) => (
          <g key={n.x}>
            <rect
              x={n.x}
              y="20"
              width="192"
              height="84"
              rx="7"
              fill="#142b3c"
              stroke="#375469"
            />
            <path d={`M${n.x + 16} 38h22`} stroke={n.color} strokeWidth="3" />
            <text x={n.x + 16} y="64" fill="#e0eaf3" fontSize="16">
              {n.title}
            </text>
            <text x={n.x + 16} y="87" fill="#9bb3c5" fontSize="11">
              {n.sub}
            </text>
          </g>
        ))}
        <path
          d="M790 106v28H112v-28"
          fill="none"
          stroke="#41677d"
          strokeDasharray="5 4"
        />
        <text x="460" y="156" textAnchor="middle" fill="#8caebd" fontSize="11">
          原始观测不改写；证据、AI 报告与人工结论分别留存
        </text>
      </svg>
    </div>
  );
}
