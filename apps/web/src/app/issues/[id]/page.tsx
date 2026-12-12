'use client';
import {Suspense,useCallback,useEffect,useState} from 'react';
import {useParams,useSearchParams} from 'next/navigation';
import ProductWorkspace,{type ProductDetail} from './product-workspace';

type Proposal={id:string;parent_id:string|null;repository:string;source_prefix:string;base_commit:string;patch_hash:string;evidence_ids:string[];target_test:string;summary:string;rationale:string;status:string;attempt_number:number;patch:{path:string;old:string;new:string};diff:string|null;runner_result:{status:string;baseline:{cases:Record<string,string>;output:string};patched:{cases:Record<string,string>;output:string}}|null;branch:string|null;pr_url:string|null;pr_state:string|null;merged_at:string|null;deployed_at:string|null;deployment_reference:string|null;error:string|null};
type Detail=ProductDetail&{title:string;description:string;status:string;created_by:string;assignee_id:string|null;confirmed_by:string|null;root_cause:string|null;messages:{id:string;role:string;content:string}[];classification_history:{id:string;category:string;confidence:number;justification:string;evidence_message_ids:string[]}[];runs:{id:string;status:string;error:string|null}[];evidence:{id:string;execution_id:string;source_type:string;source_ref:string;content:unknown;collected_at:string}[];hypotheses:{id:string;description:string;status:string;evidence_ids:string[]}[];engineering_proposals:Proposal[];followups:{id:string;kind:string;recipient_id:string|null;status:string;attempt_count:number;due_at:string}[]};

function IssueWorkspace(){
  const {id}=useParams<{id:string}>();
  const org=useSearchParams().get('org')||'1';
  const [issue,setIssue]=useState<Detail|null>(null);
  const [answer,setAnswer]=useState('');
  const [error,setError]=useState('');
  const [busy,setBusy]=useState(false);
  const [activity,setActivity]=useState<string[]>([]);
  const [viewer,setViewer]=useState('');const [role,setRole]=useState('');
  const base=`/api/platform/v1/organisations/${org}/issues/${id}`;
  const refresh=useCallback(async()=>{const r=await fetch(base);if(r.ok)setIssue(await r.json());else setError((await r.json()).detail||'Unable to load issue')},[base]);
  useEffect(()=>{refresh();fetch('/api/auth/get-session').then(r=>r.json()).then(data=>setViewer(data?.user?.id||''));fetch('/api/platform/v1/organisations').then(r=>r.json()).then(rows=>setRole(rows.find((row:{id:number})=>String(row.id)===org)?.role||''));const timer=setInterval(refresh,3000);const source=new EventSource(`${base}/events`);for(const kind of ['run_started','classification','question','run_completed','run_failed','tool_execution','hypothesis','root_cause'])source.addEventListener(kind,e=>{setActivity(a=>[...a.slice(-19),`${kind}: ${e.data}`]);refresh()});return()=>{clearInterval(timer);source.close()}},[base,refresh,org]);
  async function post(path:string,body?:unknown){setBusy(true);setError('');try{const r=await fetch(`${base}${path}`,{method:'POST',headers:body?{'Content-Type':'application/json'}:undefined,body:body?JSON.stringify(body):undefined});if(!r.ok){const result=await r.json();setError(result.detail||'Action failed')}await refresh()}catch{setError('Request failed')}finally{setBusy(false)}}
  async function send(e:React.FormEvent){e.preventDefault();await post('/messages',{content:answer});setAnswer('')}
  function approval(p:Proposal,decision:'approved'|'rejected'){return {decision,repository:p.repository,source_prefix:p.source_prefix,base_commit:p.base_commit,patch_hash:p.patch_hash}}
  return <main><div className="card">
    <h1>{issue?.title||'Issue'}</h1><p>Status: {issue?.status||'Loading'}</p><p>Classification: {issue?.classification||'Pending'}</p>
    {issue&&<section><h2>Ownership and resolution</h2><p>Requester: {issue.created_by} · Owner: {issue.assignee_id||'Unassigned'}</p>
      {(role==='admin'||role==='product_manager')&&<button disabled={busy} onClick={()=>{const assignee_id=prompt('Assign to an organisation member ID');if(assignee_id)post('/assign',{assignee_id})}}>Assign owner</button>}
      {viewer===issue.created_by&&issue.status!=='resolution_verified'&&<button disabled={busy} onClick={()=>post('/confirm-resolution')}>Confirm delivered resolution</button>}
      {(viewer===issue.created_by||role==='admin')&&<button disabled={busy} onClick={()=>{const reason=prompt('Why is this issue unresolved?');if(reason)post('/reopen',{reason})}}>Reopen unresolved issue</button>}
      {issue.confirmed_by&&<p>Verified by requester: {issue.confirmed_by}</p>}</section>}
    {issue?.root_cause&&<section><h2>Investigated root cause</h2><p>{issue.root_cause}</p></section>}
    <h2>Conversation</h2>{issue?.messages.map(m=><p key={m.id}><strong>{m.role}:</strong> {m.content}</p>)}
    <form onSubmit={send}><input value={answer} onChange={e=>setAnswer(e.target.value)} placeholder="Add information" required/><button disabled={busy}>Send</button></form>
    {error&&<p role="alert">{error}</p>}
    <h2>Classification history</h2>{issue?.classification_history.map(c=><p key={c.id}>{c.category} ({Math.round(c.confidence*100)}%): {c.justification}</p>)}
    <h2>Workflow runs</h2>{issue?.runs.map(r=><p key={r.id}>{r.status} {r.error||''} {(r.status==='blocked'||r.status==='failed')&&<button disabled={busy} onClick={()=>post(`/runs/${r.id}/retry`)}>Retry</button>}</p>)}
    <h2>Evidence</h2>{issue?.evidence.map(e=><details key={e.id}><summary>{e.source_type}: {e.source_ref} ({e.collected_at})</summary><pre style={{whiteSpace:'pre-wrap'}}>{JSON.stringify(e.content,null,2)}</pre><small>Execution {e.execution_id}</small></details>)}
    <h2>Hypothesis history</h2>{issue?.hypotheses.map(h=><p key={h.id}>{h.status}: {h.description} [{h.evidence_ids.join(', ')}]</p>)}
    {issue&&(issue.classification==='new_feature'||issue.classification==='enhancement'||issue.prd_versions.length>0)&&<ProductWorkspace issue={issue} org={org} busy={busy} post={post}/>}
    <h2>Engineering proposals</h2>
    {issue?.classification==='bug'&&issue.root_cause&&<button disabled={busy} onClick={()=>post('/engineering/proposals')}>Generate proposed fix</button>}
    {issue?.engineering_proposals.map(p=><article className="card" key={p.id}>
      <h3>{p.summary}</h3><p>Status: {p.status} · Attempt {p.attempt_number}</p><p>{p.rationale}</p>
      <p>Repository: {p.repository}<br/>Source path: {p.source_prefix ? `${p.source_prefix}/${p.patch.path}` : p.patch.path}<br/>Base commit: <code>{p.base_commit}</code><br/>Patch SHA-256: <code>{p.patch_hash}</code><br/>Trusted test: {p.target_test}</p>
      <p>Evidence IDs: {p.evidence_ids.join(', ')}</p>
      <details><summary>Review exact proposed change</summary><p>File: {p.patch.path}</p><h4>Replace</h4><pre style={{whiteSpace:'pre-wrap'}}>{p.patch.old}</pre><h4>With</h4><pre style={{whiteSpace:'pre-wrap'}}>{p.patch.new}</pre></details>
      {p.diff&&<details><summary>Verified diff</summary><pre style={{whiteSpace:'pre-wrap'}}>{p.diff}</pre></details>}
      {p.runner_result&&<details><summary>Sandbox test results: {p.runner_result.status}</summary><h4>Baseline</h4><pre>{JSON.stringify(p.runner_result.baseline.cases,null,2)}</pre><h4>After patch</h4><pre>{JSON.stringify(p.runner_result.patched.cases,null,2)}</pre></details>}
      {p.error&&<p role="alert">{p.error}</p>}
      {p.status==='awaiting_modification_approval'&&<div><button disabled={busy} onClick={()=>post(`/engineering/proposals/${p.id}/approve-modification`,approval(p,'approved'))}>Approve sandbox modification</button><button disabled={busy} onClick={()=>post(`/engineering/proposals/${p.id}/approve-modification`,approval(p,'rejected'))}>Reject</button></div>}
      {p.status==='modification_approved'&&<button disabled={busy} onClick={()=>post(`/engineering/proposals/${p.id}/execute`)}>Run approved patch in sandbox</button>}
      {p.status==='needs_reinvestigation'&&<button disabled={busy} onClick={()=>post(`/engineering/proposals/${p.id}/revise`)}>Reinvestigate and propose revision</button>}
      {p.status==='ready_to_publish'&&<div><button disabled={busy} onClick={()=>post(`/engineering/proposals/${p.id}/approve-publication`,approval(p,'approved'))}>Approve publishing exact patch</button><button disabled={busy} onClick={()=>post(`/engineering/proposals/${p.id}/approve-publication`,approval(p,'rejected'))}>Reject</button></div>}
      {(p.status==='publish_approved'||p.status==='publish_failed')&&<button disabled={busy} onClick={()=>post(`/engineering/proposals/${p.id}/publish`)}>Create draft pull request</button>}
      {p.pr_url&&<p><a href={p.pr_url} target="_blank" rel="noreferrer">Open pull request</a> · GitHub: {p.pr_state||'Awaiting sync'} <button disabled={busy} onClick={()=>post(`/engineering/proposals/${p.id}/sync-pr`)}>Sync status</button></p>}
      {p.pr_state==='merged'&&!p.deployed_at&&role==='admin'&&<button disabled={busy} onClick={()=>{const reference=prompt('Deployment reference (release or change ID)');if(reference)post(`/engineering/proposals/${p.id}/deployed`,{reference})}}>Record deployment</button>}
      {p.deployed_at&&<p>Deployed: {p.deployed_at} · {p.deployment_reference}</p>}
    </article>)}
    <h2>Follow-ups</h2>{issue?.followups.filter(f=>f.status!=='completed').map(f=><p key={f.id}>{f.kind.replaceAll('_',' ')} · {f.status} · next due {f.due_at} · reminders {f.attempt_count}</p>)}
    <h2>Agent activity</h2>{activity.map((item,index)=><p key={index}>{item}</p>)}
  </div></main>;
}
export default function Page(){return <Suspense fallback={<main>Loading issue…</main>}><IssueWorkspace/></Suspense>}
