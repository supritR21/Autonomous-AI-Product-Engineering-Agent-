'use client';
import {Suspense,useState} from 'react';
import {useRouter,useSearchParams} from 'next/navigation';
function NewIssue(){
  const org=useSearchParams().get('org')||'1'; const router=useRouter(); const [title,setTitle]=useState(''); const [description,setDescription]=useState(''); const [error,setError]=useState('');
  async function submit(e:React.FormEvent){e.preventDefault(); const r=await fetch(`/api/platform/v1/organisations/${org}/issues`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title,description})});if(!r.ok){setError((await r.json()).detail||'Submission failed');return}const data=await r.json();router.push(`/issues/${data.id}?org=${org}`)}
  return <main><div className="card"><h1>Submit an issue</h1><form onSubmit={submit}><p><input value={title} onChange={e=>setTitle(e.target.value)} placeholder="Short title" required minLength={3}/></p><p><textarea value={description} onChange={e=>setDescription(e.target.value)} placeholder="Describe what you need or what happened" rows={8} style={{width:'100%'}} required/></p><button>Submit</button></form>{error&&<p>{error}</p>}</div></main>;
}
export default function Page(){return <Suspense fallback={<main>Loading form…</main>}><NewIssue/></Suspense>}
