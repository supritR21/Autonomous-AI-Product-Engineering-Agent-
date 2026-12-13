type Payment={id:number;amount:string;status:string;customer_id:number};
type Customer={id:number;name:string;balance:string};
type Agent={agent_id:number;name:string;productive_calls:number};
export const dynamic='force-dynamic';
export default async function Home(){
  const base=process.env.COLLECTOPS_API_URL||'http://localhost:8001';
  const [summary,payments,agents,customers,callingHours]=await Promise.all([
    fetch(`${base}/api/dashboard/collections`,{cache:'no-store'}).then(r=>r.json()),
    fetch(`${base}/api/payments`,{cache:'no-store'}).then(r=>r.json()),
    fetch(`${base}/api/agents/productivity`,{cache:'no-store'}).then(r=>r.json()),
    fetch(`${base}/api/customers`,{cache:'no-store'}).then(r=>r.json()),
    fetch(`${base}/api/config/calling-hours`,{cache:'no-store'}).then(r=>r.json()),
  ]);
  return <main className="collectops"><header className="co-header"><div><span className="co-mark">C</span><strong>CollectOps</strong></div><span className="co-badge">Demonstration data</span></header><section className="co-intro"><p className="co-eyebrow">Collections workspace</p><h1>Collection operations</h1><p>Explore sample customers, payments, agent activity and the configured calling window. The baseline contains intentional reporting defects for ResolveAI to investigate.</p><nav aria-label="Page sections"><a href="#customers">Customers</a><a href="#payments">Payments</a><a href="#agents">Agent productivity</a><a href="#calling">Calling policy</a></nav></section>
    <section className="co-summary"><div><span>Dashboard collected amount</span><strong>₹{summary.collected_amount}</strong><small>Current application calculation · subject to investigation</small></div><div><span>Customers</span><strong>{customers.length}</strong><small>Seeded sample records</small></div><div><span>Payments</span><strong>{payments.length}</strong><small>Completed and pending</small></div></section>
    <div className="co-grid"><section className="co-panel" id="customers"><h2>Customers</h2><div className="co-scroll"><table><thead><tr><th>ID</th><th>Name</th><th>Balance</th></tr></thead><tbody>{customers.map((c:Customer)=><tr key={c.id}><td>{c.id}</td><td>{c.name}</td><td>₹{c.balance}</td></tr>)}</tbody></table></div></section><section className="co-panel" id="payments"><h2>Payments</h2><div className="co-scroll"><table><thead><tr><th>ID</th><th>Customer</th><th>Amount</th><th>Status</th></tr></thead><tbody>{payments.map((p:Payment)=><tr key={p.id}><td>{p.id}</td><td>{p.customer_id}</td><td>₹{p.amount}</td><td><span className={`co-status co-${p.status}`}>{p.status}</span></td></tr>)}</tbody></table></div></section></div>
    <div className="co-grid"><section className="co-panel" id="agents"><h2>Agent productivity</h2>{agents.map((a:Agent)=><div className="co-row" key={a.agent_id}><span>{a.name}</span><strong>{a.productive_calls} productive calls</strong></div>)}</section><section className="co-panel" id="calling"><h2>Calling configuration</h2><p>Outbound collection calls are allowed during the organisation's configured window.</p><div className="co-window">{callingHours.start}–{callingHours.end_exclusive} <span>{callingHours.timezone}</span></div><small>Calls at or after 19:00 are intentionally blocked by policy.</small></section></div>
  </main>;
}
