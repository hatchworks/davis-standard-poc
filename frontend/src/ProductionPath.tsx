function Box({ x, y, w, h, title, lines, tone = "slate" }: { x: number; y: number; w: number; h: number; title: string; lines?: string[]; tone?: "slate" | "blue" | "green" | "violet" }) {
  const fill = { slate: "#f8fafc", blue: "#eff6ff", green: "#ecfdf5", violet: "#f5f3ff" }[tone];
  const stroke = { slate: "#cbd5e1", blue: "#93c5fd", green: "#6ee7b7", violet: "#c4b5fd" }[tone];
  return (
    <g>
      <rect x={x} y={y} width={w} height={h} rx={10} fill={fill} stroke={stroke} strokeWidth={1.5} />
      <text x={x + w / 2} y={y + 24} textAnchor="middle" fontSize={13} fontWeight={600} fill="#0f172a">{title}</text>
      {lines?.map((l, i) => <text key={i} x={x + w / 2} y={y + 44 + i * 16} textAnchor="middle" fontSize={11} fill="#475569">{l}</text>)}
    </g>
  );
}

const Arrow = ({ x1, y1, x2, y2 }: { x1: number; y1: number; x2: number; y2: number }) => (
  <line x1={x1} y1={y1} x2={x2} y2={y2} stroke="#64748b" strokeWidth={1.5} markerEnd="url(#arrow)" />
);

export default function ProductionPath() {
  return (
    <div className="max-w-5xl mx-auto py-6 px-4 space-y-6">
      <div>
        <h2 className="text-2xl font-semibold">How this runs for you</h2>
        <p className="text-slate-500 text-sm mt-1">Today the demo runs on Google Cloud with invented data. For you it runs on Microsoft: the same app, with Claude in Microsoft Foundry, results in Fabric, and your own systems connected.</p>
      </div>

      <div className="bg-white rounded-xl ring-1 ring-slate-200 p-4 overflow-x-auto">
        <svg viewBox="0 0 900 340" className="w-full min-w-[720px]">
          <defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#64748b" /></marker></defs>
          <Box x={10} y={120} w={170} h={84} title="Quotes and contracts" lines={["PDF, Word, email", "from your sales teams"]} />
          <Box x={250} y={105} w={230} h={114} tone="blue" title="Terms checker" lines={["Runs on Azure Container Apps", "Sign-in with Entra ID", "Rules engine scores the quote", "Audit log of every check"]} />
          <Box x={550} y={20} w={200} h={84} tone="violet" title="Claude in Microsoft Foundry" lines={["US data zone", "Azure billing and governance"]} />
          <Box x={250} y={20} w={230} h={64} tone="violet" title="MCP connectors" lines={["ERP, CRM, PLM: customer and", "order context for each check"]} />
          <Box x={550} y={130} w={170} h={74} tone="green" title="Fabric Lakehouse" lines={["Delta tables: checks,", "deviations"]} />
          <Box x={760} y={130} w={130} h={74} tone="green" title="Power BI" lines={["Margin and cash", "protected, by unit"]} />
          <Box x={250} y={250} w={230} h={64} title="Your terms sheets" lines={["Owned and edited by the business", "Changes re-score instantly"]} />
          <Box x={550} y={250} w={340} h={64} title="Approvals" lines={["Routed to Sales Director, Finance, Legal,", "Product engineering, VP / CFO"]} />
          <Arrow x1={180} y1={162} x2={248} y2={162} />
          <Arrow x1={365} y1={84} x2={365} y2={103} />
          <Arrow x1={480} y1={140} x2={548} y2={72} />
          <Arrow x1={480} y1={170} x2={548} y2={167} />
          <Arrow x1={720} y1={167} x2={758} y2={167} />
          <Arrow x1={365} y1={250} x2={365} y2={221} />
          <Arrow x1={480} y1={200} x2={548} y2={265} />
        </svg>
      </div>

      <div className="grid md:grid-cols-2 gap-4">
        <div className="bg-white rounded-xl ring-1 ring-slate-200 p-5">
          <div className="font-semibold mb-2">What stays the same</div>
          <ul className="list-disc ml-5 text-sm text-slate-700 space-y-1">
            <li>The extraction, scoring rules, redlines and screens you have just seen.</li>
            <li>Scoring is rule-based, so the same quote always gets the same score and every score can be audited.</li>
            <li>The business edits the thresholds. No prompt changes.</li>
            <li>The app already has a switch for Claude in Microsoft Foundry instead of Google Cloud.</li>
          </ul>
        </div>
        <div className="bg-white rounded-xl ring-1 ring-slate-200 p-5">
          <div className="font-semibold mb-2">What changes for production</div>
          <ul className="list-disc ml-5 text-sm text-slate-700 space-y-1">
            <li>Your real terms sheets, per business unit, replace the invented ones.</li>
            <li>Entra ID sign-in replaces the demo passcode.</li>
            <li>A connector to your ERP and CRM replaces the mock customer account lookup.</li>
            <li>Every check is logged and lands in Fabric for reporting.</li>
          </ul>
        </div>
      </div>

      <div className="rounded-xl bg-slate-900 text-white p-5">
        <div className="font-semibold">Built with your team, then run by your team</div>
        <p className="text-sm text-slate-300 mt-1">Your analysts and data scientists work alongside us from the first check. We start by doing the work together, then step back as they take over the rules, the connectors and the reporting.</p>
      </div>
    </div>
  );
}
