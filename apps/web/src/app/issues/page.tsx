'use client';
import {Suspense,useEffect,useState} from 'react';
import {useSearchParams} from 'next/navigation';
import Link from 'next/link';
type Issue={id:string;title:string;status:string;classification:string|null};
function Issues(){
  const org=useSearchParams().get('org')||'1'; const [items,setItems]=useState<Issue[]>([]); const [error,setError]=useState('');
  useEffect(()=>{fetch(`/api/platform/v1/organisations/${org}/issues`).then(async r=>{if(!r.ok) throw Error((await r.json()).detail);return r.json()}).then(setItems).catch(e=>setError(String(e)))},[org]);
  return <main><div className="card"><p><Link href="/dashboard">Dashboard</Link> · <Link href={`/knowledge?org=${org}`}>Knowledge</Link> · <Link href={`/tickets?org=${org}`}>Tickets</Link></p><h1>Issues</h1><p><Link href={`/issues/new?org=${org}`}>Submit an issue</Link></p>{error&&<p>{error}</p>}{items.map(i=><p key={i.id}><Link href={`/issues/${i.id}?org=${org}`}>{i.title}</Link> — {i.status} {i.classification||''}</p>)}</div></main>;
}
export default function Page(){return <Suspense fallback={<main>Loading issues…</main>}><Issues/></Suspense>}
