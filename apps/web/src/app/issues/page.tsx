'use client';
import {Suspense,useEffect,useState} from 'react';
import {useSearchParams} from 'next/navigation';
import Link from 'next/link';
type Issue={id:string;title:string;status:string;classification:string|null};
function Issues(){const org=useSearchParams().get('org')||'1';const [items,setItems]=useState<Issue[]>([]);const [error,setError]=useState('');const [loading,setLoading]=useState(true);const [filter,setFilter]=useState('all');
  useEffect(()=>{setLoading(true);fetch(`/api/platform/v1/organisations/${org}/issues`).then(async r=>{if(!r.ok)throw Error((await r.json()).detail);return r.json()}).then(setItems).catch(e=>setError(String(e))).finally(()=>setLoading(false))},[org]);
  const shown=filter==='all'?items:items.filter(i=>i.status===filter);const states=[...new Set(items.map(i=>i.status))];
  return <main><p className="eyebrow">Request library</p><div className="workspace-header"><div><h1>Requests</h1><p className="page-lead">Follow every problem from first report through review and resolution.</p></div><Link href={`/issues/new?org=${org}`} className="button button-primary">New request</Link></div>
    <section className="panel"><div className="section-heading"><h2>All requests</h2><span className="status-pill">{items.length} total</span></div>{states.length>1&&<div className="button-row" style={{margin:'1rem 0'}}><button className={filter==='all'?'primary-action':''} onClick={()=>setFilter('all')}>All</button>{states.map(s=><button key={s} className={filter===s?'primary-action':''} onClick={()=>setFilter(s)}>{s.replaceAll('_',' ')}</button>)}</div>}{error&&<p role="alert">{error}</p>}{loading?<p>Loading requests…</p>:shown.length?shown.map(i=><Link className="list-row" href={`/issues/${i.id}?org=${org}`} key={i.id}><div><strong>{i.title}</strong><p className="field-hint">{i.classification?.replaceAll('_',' ')||'Awaiting classification'}</p></div><span className="status-pill">{i.status.replaceAll('_',' ')}</span></Link>):<div className="empty-state"><h3>{filter==='all'?'No requests yet':'No requests in this state'}</h3><p>Start with a short description of what needs attention.</p><Link href={`/issues/new?org=${org}`} className="button button-primary">Describe a problem</Link></div>}</section>
  </main>;
}
export default function Page(){return <Suspense fallback={<main>Loading requests…</main>}><Issues/></Suspense>}
