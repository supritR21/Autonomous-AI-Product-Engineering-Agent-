'use client';
import {Suspense,useEffect,useState} from 'react';
import {useSearchParams} from 'next/navigation';
import Link from 'next/link';

type Ticket={id:string;issue_id:string;title:string;description:string;status:string;acceptance_criteria:string[];dependencies:string[];requirement_ids:string[];prd_version_id:string};
function Tickets(){const org=useSearchParams().get('org')||'1';const [items,setItems]=useState<Ticket[]>([]);const [error,setError]=useState('');useEffect(()=>{fetch(`/api/platform/v1/organisations/${org}/tickets`).then(async r=>{if(!r.ok)throw Error((await r.json()).detail);return r.json()}).then(setItems).catch(e=>setError(String(e)))},[org]);return <main><div className="card"><p><Link href={`/issues?org=${org}`}>Issues</Link></p><h1>Engineering ticket board</h1>{error&&<p role="alert">{error}</p>}{items.length===0&&<p>No approved PRD tickets yet.</p>}{items.map(t=><article className="card" key={t.id}><h2>{t.title}</h2><p>Status: {t.status}</p><p>{t.description}</p><p>Acceptance criteria: {t.acceptance_criteria.join('; ')}</p><p>Dependencies: {t.dependencies.join('; ')||'None'}</p><p>Source requirements: {t.requirement_ids.join(', ')}</p><Link href={`/issues/${t.issue_id}?org=${org}`}>Open issue and PRD</Link></article>)}</div></main>}
export default function Page(){return <Suspense fallback={<main>Loading tickets…</main>}><Tickets/></Suspense>}
