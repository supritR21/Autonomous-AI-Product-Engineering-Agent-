'use client';
import {Suspense,useEffect,useState} from 'react';
import {useSearchParams} from 'next/navigation';
import Link from 'next/link';

type FollowUp={id:string;issue_id:string;kind:string;recipient_id:string|null;status:string;attempt_count:number;due_at:string;last_sent_at:string|null};
function FollowUps(){const org=useSearchParams().get('org')||'1';const [items,setItems]=useState<FollowUp[]>([]);const [error,setError]=useState('');useEffect(()=>{fetch(`/api/platform/v1/organisations/${org}/followups`).then(async r=>{if(!r.ok)throw Error((await r.json()).detail);return r.json()}).then(setItems).catch(e=>setError(String(e)))},[org]);return <main><div className="card"><p><Link href={`/issues?org=${org}`}>Issues</Link></p><h1>Scheduled follow-ups</h1><p>These reminders appear in the product workspace. After three due reminders, an item is escalated.</p>{error&&<p role="alert">{error}</p>}{items.length===0&&<p>No follow-ups recorded yet.</p>}{items.map(item=><article className="card" key={item.id}><h2>{item.kind.replaceAll('_',' ')}</h2><p>Status: {item.status} · Recipient: {item.recipient_id||'Responsible team'} · Attempts: {item.attempt_count}</p><p>Due: {item.due_at} {item.last_sent_at&&`· Last reminder: ${item.last_sent_at}`}</p><Link href={`/issues/${item.issue_id}?org=${org}`}>Open issue</Link></article>)}</div></main>}
export default function Page(){return <Suspense fallback={<main>Loading follow-ups…</main>}><FollowUps/></Suspense>}
