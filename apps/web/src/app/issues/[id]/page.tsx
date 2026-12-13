'use client';
import {Suspense,useCallback,useEffect,useState} from 'react';
import {useParams,useSearchParams} from 'next/navigation';
import {Assessment,ActivityTimeline,parseActivity,type ActivityItem,type ClassificationRecord} from './issue-insights';
import ProductWorkspace,{type ProductDetail} from './product-workspace';

type Proposal={id:string;parent_id:string|null;repository:string;source_prefix:string;base_commit:string;patch_hash:string;evidence_ids:string[];target_test:string;summary:string;rationale:string;status:string;attempt_number:number;patch:{path:string;old:string;new:string};diff:string|null;runner_result:{status:string;baseline:{cases:Record<string,string>;output:string};patched:{cases:Record<string,string>;output:string}}|null;branch:string|null;pr_url:string|null;pr_state:string|null;merged_at:string|null;deployed_at:string|null;deployment_reference:string|null;error:string|null};
type Detail=ProductDetail&{title:string;description:string;status:string;created_by:string;assignee_id:string|null;confirmed_by:string|null;root_cause:string|null;messages:{id:string;role:string;content:string}[];classification_history:ClassificationRecord[];runs:{id:string;status:string;error:string|null}[];evidence:{id:string;execution_id:string;source_type:string;source_ref:string;content:unknown;collected_at:string}[];hypotheses:{id:string;description:string;status:string;evidence_ids:string[]}[];engineering_proposals:Proposal[];followups:{id:string;kind:string;recipient_id:string|null;status:string;attempt_count:number;due_at:string}[]};
const bedrockDenied=(message:string|null)=>!!message?.includes('ValidationException')&&message.includes('Operation not allowed');
const bedrockGuidance='Amazon Bedrock denied model invocation for this AWS account. Check account verification, model access and IAM permissions in the Bedrock console before retrying.';
const modelJsonFailure=(message:string|null)=>!!message?.includes('Invalid JSON')&&message.includes('validation error');
const modelJsonGuidance='The model returned an invalid structured response. Retry the workflow or select a stronger model.';
const runError=(message:string|null)=>bedrockDenied(message)?bedrockGuidance:modelJsonFailure(message)?modelJsonGuidance:message;
const countLabel=(count:number,singular:string,plural=`${singular}s`)=>`${count} ${count===1?singular:plural}`;

function IssueWorkspace(){
  const {id}=useParams<{id:string}>();
  const org=useSearchParams().get('org')||'1';
  const [issue,setIssue]=useState<Detail|null>(null);
  const [answer,setAnswer]=useState('');
  const [error,setError]=useState('');
  const [busy,setBusy]=useState(false);
  const [activity,setActivity]=useState<ActivityItem[]>([]);
  const [related,setRelated]=useState<{id:string;title:string}[]>([]);
  const [viewer,setViewer]=useState('');const [role,setRole]=useState('');
  const base=`/api/platform/v1/organisations/${org}/issues/${id}`;
  const refresh=useCallback(async()=>{const r=await fetch(base);if(r.ok)setIssue(await r.json());else setError((await r.json()).detail||'Unable to load issue')},[base]);
  useEffect(()=>{refresh();fetch('/api/auth/get-session').then(r=>r.json()).then(data=>setViewer(data?.user?.id||''));fetch('/api/platform/v1/organisations').then(r=>r.json()).then(rows=>setRole(rows.find((row:{id:number})=>String(row.id)===org)?.role||''));fetch(`/api/platform/v1/organisations/${org}/issues`).then(r=>r.ok?r.json():[]).then(setRelated).catch(()=>{});const timer=setInterval(refresh,3000);const source=new EventSource(`${base}/events`);for(const kind of ['run_started','classification','question','run_completed','run_failed','tool_execution','hypothesis','root_cause'])source.addEventListener(kind,e=>{const item=parseActivity(e.lastEventId||`${kind}-${Date.now()}`,kind,e.data);if(kind==='run_failed')item.payload.reason=runError(String(item.payload.reason||''));setActivity(previous=>previous.some(entry=>entry.id===item.id)?previous:[...previous.slice(-49),item]);refresh()});return()=>{clearInterval(timer);source.close()}},[base,refresh,org]);
  async function post(path:string,body?:unknown){setBusy(true);setError('');try{const r=await fetch(`${base}${path}`,{method:'POST',headers:body?{'Content-Type':'application/json'}:undefined,body:body?JSON.stringify(body):undefined});if(!r.ok){const result=await r.json();setError(result.detail||'Action failed')}await refresh()}catch{setError('Request failed')}finally{setBusy(false)}}
  async function send(e:React.FormEvent){e.preventDefault();await post('/messages',{content:answer});setAnswer('')}
  function approval(p:Proposal,decision:'approved'|'rejected'){return {decision,repository:p.repository,source_prefix:p.source_prefix,base_commit:p.base_commit,patch_hash:p.patch_hash}}
  const latestClassification=issue?.classification_history.at(-1);
  return <main className="issue-page"><div>
    <p className="eyebrow">Issue workspace</p><div className="workspace-header"><div><h1>{issue?.title||'Loading issue…'}</h1><div className="button-row"><span className="status-pill">{issue?.status==='failed'&&issue.runs.some(r=>bedrockDenied(r.error))?'Blocked':issue?.status?.replaceAll('_',' ')||'Loading'}</span><span className="status-pill">{issue?.classification?.replaceAll('_',' ')||'Awaiting classification'}</span></div></div><a href="#conversation" className="button">Jump to conversation</a></div>
    {latestClassification&&<Assessment record={latestClassification} messages={issue?.messages||[]} related={related} org={org}/>}
    {issue&&<section className="panel"><div className="section-heading"><h2>Ownership and resolution</h2><span className="status-pill">{issue.assignee_id?'Assigned':'Unassigned'}</span></div><p className="ownership-summary"><span>Requester <strong>{viewer===issue.created_by?'You':`Member ${issue.created_by.slice(0,8)}`}</strong></span><span>Owner <strong>{issue.assignee_id?`Member ${issue.assignee_id.slice(0,8)}`:'Unassigned'}</strong></span></p>
      {(role==='admin'||role==='product_manager')&&<button disabled={busy} onClick={()=>{const assignee_id=prompt('Assign to an organisation member ID');if(assignee_id)post('/assign',{assignee_id})}}>Assign owner</button>}
      {viewer===issue.created_by&&issue.status!=='resolution_verified'&&issue.engineering_proposals.some(p=>p.deployed_at)&&<button disabled={busy} onClick={()=>post('/confirm-resolution')}>Confirm delivered resolution</button>}
      {(viewer===issue.created_by||role==='admin')&&<button disabled={busy} onClick={()=>{const reason=prompt('Why is this issue unresolved?');if(reason)post('/reopen',{reason})}}>Reopen unresolved issue</button>}
      <details className="identifier-details"><summary>Member identifiers</summary><p>Requester: <code>{issue.created_by}</code></p>{issue.assignee_id&&<p>Owner: <code>{issue.assignee_id}</code></p>}</details>
      {issue.confirmed_by&&<p>Verified by requester: {issue.confirmed_by}</p>}</section>}
    {issue?.root_cause&&<section className="panel"><p className="eyebrow">Investigation finding</p><h2>Root cause</h2><p>{issue.root_cause}</p></section>}
    <div className="split-layout"><div className="workspace-main panel" id="conversation"><div className="section-heading"><h2>Conversation</h2><span className="status-pill">{countLabel(issue?.messages.length||0,'message')}</span></div>{issue?.messages.length?issue.messages.map(m=><div className="message" key={m.id}><strong>{m.role}</strong><p>{m.content}</p></div>):<p className="muted">The conversation will appear here.</p>}
    <form onSubmit={send}><label htmlFor="message-answer">Add information or answer a question</label><textarea id="message-answer" value={answer} onChange={e=>setAnswer(e.target.value)} placeholder="Write a reply…" required rows={3}/><button type="submit" disabled={busy||!answer.trim()}>Send reply</button></form>
    {error&&<p role="alert">{error}</p>}
    {issue&&issue.classification_history.length>1&&<details className="classification-history"><summary>Earlier assessments · {issue.classification_history.length-1}</summary>{issue.classification_history.slice(0,-1).map(c=><p key={c.id}><span className="status-pill">{c.category.replaceAll('_',' ')}</span> {c.justification}</p>)}</details>}
    <section className="issue-subsection"><div className="section-heading"><h2>Workflow runs</h2><span className="status-pill">{countLabel(issue?.runs.length||0,'run')}</span></div>{issue?.runs.length?issue.runs.map((r,index)=><div className="workflow-item" key={r.id}><div><span className="status-pill" data-tone={r.status==='completed'?'success':r.status==='failed'?'error':r.status==='blocked'?'warning':undefined}>{bedrockDenied(r.error)?'blocked':r.status}</span><strong>Run {index+1}</strong><p>{runError(r.error)||((r.status==='completed'&&issue?.classification==='duplicate')?'A potential duplicate was recorded. Review the linked requests above.':r.status==='completed'?'The workflow reached its recorded end state.':'The workflow is processing this request.')}</p></div>{(r.status==='blocked'||r.status==='failed')&&<button disabled={busy} onClick={()=>post(`/runs/${r.id}/retry`)}>Retry workflow</button>}</div>):<p className="muted">No workflow has started yet.</p>}</section></div>
    <aside className="workspace-side"><section className="panel" id="evidence"><div className="section-heading"><h2>Evidence</h2><span className="status-pill">{countLabel(issue?.evidence.length||0,'source')}</span></div>{issue?.evidence.length?issue.evidence.map(e=><details key={e.id}><summary>{e.source_type.replaceAll('_',' ')} · {e.source_ref}</summary><small>{new Date(e.collected_at).toLocaleString()} · Execution {e.execution_id}</small><pre>{JSON.stringify(e.content,null,2)}</pre></details>):<p className="muted">Evidence gathered by the agent will appear here.</p>}<h3>Hypotheses</h3>{issue?.hypotheses.length?issue.hypotheses.map(h=><p key={h.id}><span className="status-pill">{h.status}</span> {h.description}</p>):<p className="muted">None recorded.</p>}</section></aside></div>
    {issue&&(issue.classification==='new_feature'||issue.classification==='enhancement'||issue.prd_versions.length>0)&&<ProductWorkspace issue={issue} org={org} busy={busy} post={post}/>}
    <section className="panel" id="review"><div className="section-heading"><h2>Engineering review</h2><span className="status-pill">{countLabel(issue?.engineering_proposals.length||0,'proposal')}</span></div>
    {issue?.classification==='bug'&&issue.root_cause&&<button disabled={busy} onClick={()=>post('/engineering/proposals')}>Generate proposed fix</button>}
    {issue&&!issue.engineering_proposals.length&&<div className="review-empty"><strong>{issue.classification==='duplicate'?'No separate fix proposed for a potential duplicate':'No engineering proposal yet'}</strong><p>{issue.classification==='duplicate'?'Review the related request in the AI assessment. Any investigation or fix should be traced to the right request.':issue.classification==='bug'?'A proposed change appears here after investigation supports a root cause.':'Proposed changes will appear here when this request reaches engineering review.'}</p></div>}
    {issue?.engineering_proposals.map(p=><article className="review-card" key={p.id}>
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
    </article>)}</section>
    <section className="panel"><h2>Follow-ups</h2>{issue?.followups.filter(f=>f.status!=='completed').length?issue.followups.filter(f=>f.status!=='completed').map(f=><p key={f.id}>{f.kind.replaceAll('_',' ')} · {f.status} · next due {new Date(f.due_at).toLocaleString()} · reminders {f.attempt_count}</p>):<p className="muted">No open follow-ups.</p>}</section>
    <ActivityTimeline items={activity}/>
  </div></main>;
}
export default function Page(){return <Suspense fallback={<main>Loading issue…</main>}><IssueWorkspace/></Suspense>}
