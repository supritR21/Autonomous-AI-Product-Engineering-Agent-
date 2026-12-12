type Payment={id:number;amount:string;status:string;customer_id:number};
export const dynamic = 'force-dynamic';
export default async function Home() {
  const base=process.env.COLLECTOPS_API_URL || 'http://localhost:8001';
  const [summary,payments,agents,customers,callingHours]=await Promise.all([
    fetch(`${base}/api/dashboard/collections`,{cache:'no-store'}).then(r=>r.json()),
    fetch(`${base}/api/payments`,{cache:'no-store'}).then(r=>r.json()),
    fetch(`${base}/api/agents/productivity`,{cache:'no-store'}).then(r=>r.json()),
    fetch(`${base}/api/customers`,{cache:'no-store'}).then(r=>r.json()),
    fetch(`${base}/api/config/calling-hours`,{cache:'no-store'}).then(r=>r.json()),
  ]);
  return <main style={{maxWidth:900,margin:'40px auto',padding:24,background:'white',borderRadius:12}}><h1>CollectOps</h1><h2>Collection dashboard</h2><p style={{fontSize:32}}>₹{summary.collected_amount}</p><h2>Customers</h2><table cellPadding="12"><thead><tr><th>ID</th><th>Name</th><th>Balance</th></tr></thead><tbody>{customers.map((c:{id:number;name:string;balance:string})=><tr key={c.id}><td>{c.id}</td><td>{c.name}</td><td>₹{c.balance}</td></tr>)}</tbody></table><h2>Payments</h2><table cellPadding="12"><thead><tr><th>ID</th><th>Customer</th><th>Amount</th><th>Status</th></tr></thead><tbody>{payments.map((p:Payment)=><tr key={p.id}><td>{p.id}</td><td>{p.customer_id}</td><td>₹{p.amount}</td><td>{p.status}</td></tr>)}</tbody></table><h2>Agent productivity</h2>{agents.map((a:{agent_id:number;name:string;productive_calls:number})=><p key={a.agent_id}>{a.name}: {a.productive_calls} productive calls</p>)}<h2>Calling configuration</h2><p>{callingHours.start}–{callingHours.end_exclusive} ({callingHours.timezone})</p></main>;
}
