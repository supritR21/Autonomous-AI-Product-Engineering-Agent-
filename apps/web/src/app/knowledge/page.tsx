'use client';
import {Suspense,useEffect,useState} from 'react';
import {useSearchParams} from 'next/navigation';
import Link from 'next/link';

type RecordItem={id:string;document_key:string;version_number:number;kind:string;title:string;content:string;source_ref:string;authority:string;verification_status:string;score:number};
function Knowledge(){
  const org=useSearchParams().get('org')||'1';
  const [query,setQuery]=useState('');const [items,setItems]=useState<RecordItem[]>([]);
  const [showUnverified,setShowUnverified]=useState(false);const [error,setError]=useState('');
  const [role,setRole]=useState('');const [key,setKey]=useState('');const [title,setTitle]=useState('');
  const [content,setContent]=useState('');const [source,setSource]=useState('');const [kind,setKind]=useState('business_document');const [verified,setVerified]=useState(false);
  useEffect(()=>{fetch('/api/platform/v1/organisations').then(r=>r.json()).then(rows=>setRole(rows.find((row:{id:number})=>String(row.id)===org)?.role||''))},[org]);
  async function search(e?:React.FormEvent){e?.preventDefault();if(query.trim().length<2)return;const r=await fetch(`/api/platform/v1/organisations/${org}/knowledge?query=${encodeURIComponent(query)}&include_unverified=${showUnverified}`);if(r.ok){setItems(await r.json());setError('')}else setError((await r.json()).detail||'Search failed')}
  async function add(e:React.FormEvent){e.preventDefault();const r=await fetch(`/api/platform/v1/organisations/${org}/knowledge`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({document_key:key,kind,title,content,source_ref:source,verified})});if(!r.ok){setError((await r.json()).detail||'Unable to save');return}setError('');setContent('');await search()}
  return <main><div className="card"><p><Link href={`/issues?org=${org}`}>Issues</Link></p><h1>Organisation knowledge</h1><p>Search current verified versions. Unverified drafts are shown only to product reviewers when requested.</p>
    <form onSubmit={search}><label htmlFor="knowledge-query">Search</label><input id="knowledge-query" value={query} onChange={e=>setQuery(e.target.value)} required/><button>Search</button>{(role==='admin'||role==='product_manager')&&<label><input type="checkbox" checked={showUnverified} onChange={e=>setShowUnverified(e.target.checked)}/> Include unverified</label>}</form>
    {error&&<p role="alert">{error}</p>}{items.map(item=><details key={item.id}><summary>{item.title} · v{item.version_number} · {item.verification_status}</summary><p>Type: {item.kind} · Authority: {item.authority} · Source: {item.source_ref}</p><p>{item.content}</p><small>Similarity: {Math.round(item.score*100)}%</small></details>)}
    {(role==='admin'||role==='product_manager')&&<form onSubmit={add}><h2>Add document version</h2><label htmlFor="knowledge-key">Document key</label><input id="knowledge-key" value={key} onChange={e=>setKey(e.target.value)} required/><label htmlFor="knowledge-title">Title</label><input id="knowledge-title" value={title} onChange={e=>setTitle(e.target.value)} required/><label htmlFor="knowledge-kind">Type</label><select id="knowledge-kind" value={kind} onChange={e=>setKind(e.target.value)}><option value="business_document">Business document</option><option value="historical_prd">Historical PRD</option><option value="bug_resolution">Verified bug resolution</option><option value="human_feedback">Human feedback</option></select><label htmlFor="knowledge-source">Source reference</label><input id="knowledge-source" value={source} onChange={e=>setSource(e.target.value)} required/><label htmlFor="knowledge-content">Content</label><textarea id="knowledge-content" value={content} onChange={e=>setContent(e.target.value)} required/><label><input type="checkbox" checked={verified} onChange={e=>setVerified(e.target.checked)}/> Mark verified (human reviewed)</label><button>Save new version</button></form>}
  </div></main>;
}
export default function Page(){return <Suspense fallback={<main>Loading knowledge…</main>}><Knowledge/></Suspense>}
