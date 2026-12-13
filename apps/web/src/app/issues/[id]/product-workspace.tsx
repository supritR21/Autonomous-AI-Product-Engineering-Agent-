'use client';
import {useEffect,useMemo,useState} from 'react';

export type Requirement={id:string;stakeholder_id:string;content:string;source_message_id:string|null;supersedes_id:string|null};
export type Conflict={id:string;requirement_ids:string[];policy_record_ids:string[];explanation:string;status:string;decision:string|null;decision_requirement_ids:string[]|null;decided_by:string|null};
export type PRDContent={business_problem:string;objectives:string[];affected_users:string[];functional_requirements:{description:string;source_requirement_ids:string[]}[];non_functional_requirements:string[];alternatives:string[];acceptance_criteria:string[];success_metrics:{name:string;target:string;measurement:string}[];risks:string[];edge_cases:string[];dependencies:string[];unanswered_questions:string[]};
export type PRD={id:string;version_number:number;content:PRDContent;content_hash:string;requirement_ids:string[];created_by:string;created_at:string};
export type PRDApproval={id:string;prd_version_id:string;content_hash:string;decision:string;actor_id:string};
export type Ticket={id:string;prd_version_id:string;title:string;description:string;acceptance_criteria:string[];dependencies:string[];requirement_ids:string[];status:string};
export type ProductDetail={classification:string|null;requirements:Requirement[];conflicts:Conflict[];prd_versions:PRD[];prd_approvals:PRDApproval[];tickets:Ticket[]};
type Props={issue:ProductDetail;org:string;busy:boolean;post:(path:string,body?:unknown)=>Promise<boolean>};

export default function ProductWorkspace({issue,org,busy,post}:Props){
  const [requirement,setRequirement]=useState('');
  const [draft,setDraft]=useState('');
  const [editorError,setEditorError]=useState('');
  const [decisions,setDecisions]=useState<Record<string,string>>({});
  const [chosen,setChosen]=useState<Record<string,string[]>>({});
  const latest=useMemo(()=>issue.prd_versions.at(-1),[issue.prd_versions]);
  useEffect(()=>{if(latest)setDraft(JSON.stringify(latest.content,null,2))},[latest?.id]);
  const approval=issue.prd_approvals.filter(a=>a.prd_version_id===latest?.id).at(-1);
  const approved=!!latest&&approval?.decision==='approved'&&approval.content_hash===latest.content_hash;
  const pending=issue.conflicts.some(c=>c.status==='pending');
  async function saveDraft(){try{const parsed=JSON.parse(draft);setEditorError('');await post('/prd-versions',parsed)}catch{setEditorError('The PRD must be valid JSON')}}
  return <section id="product">
    <h2>Product requirements</h2>
    <p>Each stakeholder statement remains in the history. A new PRD version is required when material requirements change.</p>
    {latest&&<article className="panel prd-document"><div className="section-heading"><div><p className="eyebrow">Generated PRD · version {latest.version_number}</p><h3>Product direction</h3></div><span className="status-pill" data-tone={approved?'success':'warning'}>{approved?'Approved':approval?.decision||'Awaiting approval'}</span></div><h4>Business problem</h4><p>{latest.content.business_problem}</p><div className="prd-columns"><div><h4>Objectives</h4><ul>{latest.content.objectives.map((item,index)=><li key={index}>{item}</li>)}</ul><h4>Affected users</h4><ul>{latest.content.affected_users.map((item,index)=><li key={index}>{item}</li>)}</ul></div><div><h4>Acceptance criteria</h4><ul>{latest.content.acceptance_criteria.map((item,index)=><li key={index}>{item}</li>)}</ul></div></div><h4>Functional requirements</h4><ol>{latest.content.functional_requirements.map((item,index)=><li key={index}>{item.description}</li>)}</ol><h4>Success metrics</h4><ul>{latest.content.success_metrics.map((item,index)=><li key={index}><strong>{item.name}:</strong> {item.target} · {item.measurement}</li>)}</ul><details><summary>Alternatives, risks and open decisions</summary><h4>Alternatives</h4><ul>{latest.content.alternatives.map((item,index)=><li key={index}>{item}</li>)}</ul><h4>Risks</h4><ul>{latest.content.risks.map((item,index)=><li key={index}>{item}</li>)}</ul><h4>Unanswered questions</h4><ul>{latest.content.unanswered_questions.map((item,index)=><li key={index}>{item}</li>)}</ul></details></article>}
    <form onSubmit={async e=>{e.preventDefault();if(await post('/requirements',{content:requirement}))setRequirement('')}}>
      <label htmlFor="new-requirement">Add a requirement</label><textarea id="new-requirement" value={requirement} onChange={e=>setRequirement(e.target.value)} required/>
      <button disabled={busy}>Add requirement</button>
    </form>
    {issue.requirements.map(r=><p key={r.id}><strong>{r.stakeholder_id}</strong> [{r.id}]: {r.content}{r.supersedes_id&&` (supersedes ${r.supersedes_id})`}</p>)}
    {(issue.classification==='new_feature'||issue.classification==='enhancement')&&<button disabled={busy||pending} onClick={()=>post('/product/restart')}>Continue product agent</button>}
    <h2>Requirement conflicts</h2>
    {issue.conflicts.length===0&&<p>No conflicts recorded.</p>}
    {issue.conflicts.map(c=><article className="card" key={c.id}>
      <p><strong>{c.status}</strong>: {c.explanation}</p>
      {c.requirement_ids.map(id=><p key={id}><label><input type="checkbox" disabled={c.status!=='pending'} checked={(chosen[c.id]||[]).includes(id)} onChange={e=>setChosen(all=>({...all,[c.id]:e.target.checked?[...(all[c.id]||[]),id]:(all[c.id]||[]).filter(x=>x!==id)}))}/>{issue.requirements.find(r=>r.id===id)?.content||id}</label></p>)}
      {c.policy_record_ids.length>0&&<p>Relevant policy records: {c.policy_record_ids.join(', ')}</p>}
      {c.status==='pending'?<div><label htmlFor={`decision-${c.id}`}>Authorised decision</label><textarea id={`decision-${c.id}`} value={decisions[c.id]||''} onChange={e=>setDecisions(all=>({...all,[c.id]:e.target.value}))}/><button disabled={busy||!(decisions[c.id]||'').trim()||!(chosen[c.id]||[]).length} onClick={()=>post(`/conflicts/${c.id}/decide`,{decision:decisions[c.id],chosen_requirement_ids:chosen[c.id]})}>Record decision</button></div>:<p>Decision by {c.decided_by}: {c.decision}</p>}
    </article>)}
    <h2>PRD versions</h2>
    {issue.prd_versions.map(p=><details key={p.id}><summary>Version {p.version_number} · {p.created_by} · {new Date(p.created_at).toLocaleString()}</summary><p>Hash: <code>{p.content_hash}</code></p><pre style={{whiteSpace:'pre-wrap'}}>{JSON.stringify(p.content,null,2)}</pre></details>)}
    {latest&&<div><h3>Edit PRD as a new version</h3><p>Keep all required sections and cite stakeholder requirement IDs in each functional requirement.</p><textarea aria-label="PRD JSON editor" rows={20} value={draft} onChange={e=>setDraft(e.target.value)}/>{editorError&&<p role="alert">{editorError}</p>}<button disabled={busy||pending} onClick={saveDraft}>Save new version</button></div>}
    {latest&&<p>Latest version: {approved?'approved':approval?.decision||'awaiting approval'}</p>}
    {latest&&!approved&&<div><button disabled={busy||pending} onClick={()=>post(`/prd-versions/${latest.id}/approve`,{decision:'approved',content_hash:latest.content_hash})}>Approve latest PRD</button><button disabled={busy} onClick={()=>post(`/prd-versions/${latest.id}/approve`,{decision:'rejected',content_hash:latest.content_hash})}>Reject</button></div>}
    {latest&&approved&&<button disabled={busy||pending} onClick={()=>post(`/prd-versions/${latest.id}/tickets`)}>Generate engineering tickets</button>}
    <h2>Engineering tickets</h2><p><a href={`/tickets?org=${org}`}>Open organisation ticket board</a></p>
    {issue.tickets.map(t=><article className="card" key={t.id}><h3>{t.title}</h3><p>Status: {t.status}</p><p>{t.description}</p><p>Acceptance criteria: {t.acceptance_criteria.join('; ')}</p><p>Dependencies: {t.dependencies.join('; ')||'None'}</p><small>Requirement IDs: {t.requirement_ids.join(', ')}</small></article>)}
  </section>;
}
