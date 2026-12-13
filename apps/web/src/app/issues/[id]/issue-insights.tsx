import Link from 'next/link';

export type ClassificationRecord={id:string;category:string;confidence:number;justification:string;evidence_message_ids:string[]};
export type ActivityItem={id:string;kind:string;payload:Record<string,unknown>};
type SourceMessage={id:string;content:string};
type RelatedIssue={id:string;title:string};

const categoryName=(category:string)=>({bug:'Bug',new_feature:'New feature',enhancement:'Enhancement',configuration_or_operational:'Configuration or operations',duplicate:'Potential duplicate'}[category]||category.replaceAll('_',' '));
const categorySummary=(category:string)=>({bug:'A reported behavior may need investigation.',new_feature:'A new capability has been requested.',enhancement:'An existing experience may need improvement.',configuration_or_operational:'The issue may relate to settings or operations.',duplicate:'This report may match an existing request.'}[category]||'The agent recorded an assessment.');
const suggestedStep=(category:string)=>({bug:'Review the evidence and root cause before approving a fix.',new_feature:'Review the requirements and proposed product scope.',enhancement:'Review the requested improvement and product scope.',configuration_or_operational:'Review the evidence and operational context.',duplicate:'Open the related request to continue from the existing work.'}[category]||'Review the recorded evidence and decide what to do next.');
const text=(value:unknown)=>typeof value==='string'?value:'';
const short=(value:string)=>value.slice(0,8);

export function Assessment({record,messages,related,org}:{record:ClassificationRecord;messages:SourceMessage[];related:RelatedIssue[];org:string}){
  const confidence=Number.isFinite(record.confidence)?Math.round(record.confidence*100):null;
  return <section className="panel assessment-card" aria-labelledby="assessment-title">
    <div className="assessment-topline"><span className="eyebrow">AI assessment</span><span className="assessment-meta">Latest classification</span></div>
    <div className="assessment-heading"><div><h2 id="assessment-title">{categoryName(record.category)}</h2><p>{categorySummary(record.category)}</p></div><span className="assessment-spark" aria-hidden="true">✦</span></div>
    <div className="assessment-reason"><span className="assessment-label">Why the agent chose this</span><p>{record.justification}</p></div>
    <div className="assessment-next"><span className="assessment-label">Suggested next step</span><p>{suggestedStep(record.category)}</p></div>
    <div className="assessment-footer"><div><span className="assessment-label">Supporting context</span><div className="source-list">{record.evidence_message_ids.length?record.evidence_message_ids.map(sourceId=>{
      const message=messages.find(item=>item.id===sourceId);
      if(message)return <span className="source-chip" key={sourceId} title={message.content}>Your message · {message.content.slice(0,52)}{message.content.length>52?'…':''}</span>;
      const issue=related.find(item=>item.id===sourceId);
      return <Link className="source-chip source-link" href={`/issues/${sourceId}?org=${org}`} key={sourceId}>{issue?.title||`Related request ${short(sourceId)}`} <span aria-hidden="true">↗</span></Link>;
    }):<span className="muted">No supporting references were recorded.</span>}</div></div>
    {confidence!==null&&<p className="confidence-note"><strong>{confidence}%</strong> model confidence<br/><span>Agent estimate, not a verified finding</span></p>}</div>
  </section>;
}

export function parseActivity(id:string,kind:string,raw:string):ActivityItem{
  try{const value:unknown=JSON.parse(raw);return {id,kind,payload:value&&typeof value==='object'&&!Array.isArray(value)?value as Record<string,unknown>:{}}}
  catch{return {id,kind,payload:{}}}
}

function activityCopy(item:ActivityItem){
  const p=item.payload;
  switch(item.kind){
    case 'run_started':return {title:'Analysis started',detail:'The agent began reviewing this request.',tone:'active'};
    case 'classification':return {title:`Classified as ${categoryName(text(p.category))}`,detail:text(p.justification)||'A classification was recorded.',tone:'accent'};
    case 'question':return {title:'More information requested',detail:text(p.content)||'The agent asked a follow-up question.',tone:'active'};
    case 'tool_execution':return {title:`Evidence check${text(p.tool_name)?`: ${text(p.tool_name).replaceAll('_',' ')}`:''}`,detail:text(p.status)||'A tool result was recorded.',tone:'active'};
    case 'hypothesis':return {title:'Hypothesis recorded',detail:text(p.description)||'The agent recorded a hypothesis.',tone:'active'};
    case 'root_cause':return {title:'Root cause recorded',detail:text(p.root_cause)||'An evidence-backed finding was recorded.',tone:'accent'};
    case 'run_completed':return {title:'Workflow completed',detail:'This run reached its recorded end state.',tone:'success'};
    case 'run_failed':return {title:'Workflow stopped',detail:text(p.reason)||'The run stopped before completion.',tone:'error'};
    default:return {title:item.kind.replaceAll('_',' '),detail:'An activity event was recorded.',tone:'active'};
  }
}

export function ActivityTimeline({items}:{items:ActivityItem[]}){
  const grouped=new Map<string,ActivityItem[]>();
  for(const item of items){
    const run=typeof item.payload.run_id==='string'?item.payload.run_id:'Earlier activity';
    grouped.set(run,[...(grouped.get(run)||[]),item]);
  }
  return <section className="panel activity-panel" aria-labelledby="activity-title" aria-live="polite"><div className="section-heading"><div><p className="eyebrow">Progress</p><h2 id="activity-title">Agent activity</h2></div><span className="status-pill">{items.length} {items.length===1?'event':'events'}</span></div>
    {items.length?[...grouped].reverse().map(([run,events])=><div className="activity-run" key={run}><h3>Run {run.slice(0,8)}</h3><ol className="activity-list">{events.map(item=>{const copy=activityCopy(item);const when=typeof item.payload.created_at==='string'?new Date(item.payload.created_at).toLocaleTimeString():null;return <li className="activity-entry" data-tone={copy.tone} key={item.id}><span className="activity-dot" aria-hidden="true"/><div><strong>{copy.title}</strong><p>{copy.detail}</p>{when&&<small>{when}</small>}</div></li>})}</ol></div>):<p className="muted activity-empty">The agent’s steps will appear here when a workflow starts.</p>}
  </section>;
}
