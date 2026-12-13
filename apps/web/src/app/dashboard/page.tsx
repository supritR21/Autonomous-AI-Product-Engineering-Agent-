import Link from 'next/link';
import {auth} from '@/lib/auth';
import {headers} from 'next/headers';
import {redirect} from 'next/navigation';
import {demoEnabled} from '@/lib/demo';

type Organisation={id:number;name:string;role:string};
type Issue={id:string;title:string;status:string;classification:string|null};
type FollowUp={id:string;status:string};
const scenarios=[
  ['Collection dashboard','The collected amount includes a promised instalment that has not been paid.'],
  ['Agent productivity','Improve the agent productivity dashboard. What should count as productive?'],
  ['7 PM calling policy','Why does the calling screen block collectors after 7 PM?'],
  ['Conflicting requirements','One stakeholder wants attempted calls counted, while another wants successful calls only.'],
  ['Failed code change','A proposed collection total fix still fails the independent regression test.'],
];

export default async function Dashboard(){
  const h=await headers();const session=await auth.api.getSession({headers:h});if(!session)redirect(demoEnabled()?'/api/demo/start':'/login');
  const token=await auth.api.getToken({headers:h});const authHeaders={Authorization:`Bearer ${token?.token}`};
  let organisations:Organisation[]=[];let issues:Issue[]=[];let followups:FollowUp[]=[];let unavailable=false;
  try{
    const response=await fetch(`${process.env.API_INTERNAL_URL}/api/v1/organisations`,{headers:authHeaders,cache:'no-store'});
    if(!response.ok)throw Error('Organisations unavailable');organisations=await response.json();
    if(organisations[0]){const base=`${process.env.API_INTERNAL_URL}/api/v1/organisations/${organisations[0].id}`;const [issueResponse,followResponse]=await Promise.all([fetch(`${base}/issues`,{headers:authHeaders,cache:'no-store'}),fetch(`${base}/followups`,{headers:authHeaders,cache:'no-store'})]);if(issueResponse.ok)issues=await issueResponse.json();if(followResponse.ok)followups=await followResponse.json()}
  }catch{unavailable=true}
  if(demoEnabled()&&!unavailable&&!organisations.length)redirect('/api/demo/start');
  const org=organisations[0];const newUrl=org?`/issues/new?org=${org.id}`:'/issues/new';
  const active=issues.filter(issue=>!['resolution_verified','closed'].includes(issue.status));
  const pending=followups.filter(item=>item.status!=='completed');
  return <main><p className="eyebrow">{demoEnabled()?'Demo Workspace':'Your workspace'}</p><div className="workspace-header"><div><h1>What needs attention?</h1><p className="page-lead">Describe a problem, follow the investigation, and review what needs a human decision.</p></div><a className="button" href={process.env.COLLECTOPS_PUBLIC_URL||'http://localhost:3001'} target="_blank" rel="noreferrer">Open CollectOps ↗</a></div>
    {unavailable&&<p role="alert">The platform API is unavailable. Workspace activity could not be loaded.</p>}
    {org?<section className="panel request-composer"><p className="eyebrow">Start with one sentence</p><h2>What would you like ResolveAI to investigate?</h2><p>Write naturally. The request form will prepare a title and the agent will ask for missing context.</p><Link href={newUrl} className="button button-primary">Describe a problem</Link></section>:!unavailable&&<section className="empty-state"><h2>No organisation assigned</h2><p>Ask an administrator to add your account before creating a request.</p></section>}
    {org&&<><section className="metric-grid" aria-label="Current workspace activity"><div className="metric"><span>Requests</span><strong>{issues.length}</strong><p>Recorded in {org.name}</p></div><div className="metric"><span>Active work</span><strong>{active.length}</strong><p>Requests without verified closure</p></div><div className="metric"><span>Open follow-ups</span><strong>{pending.length}</strong><p>Reminders and decisions awaiting progress</p></div></section>
      <div className="split-layout"><section className="panel"><div className="section-heading"><h2>Recent requests</h2><Link href={`/issues?org=${org.id}`}>View all</Link></div>{issues.length?issues.slice(0,5).map(issue=><Link key={issue.id} href={`/issues/${issue.id}?org=${org.id}`} className="list-row"><div><strong>{issue.title}</strong><p className="field-hint">{issue.classification?.replaceAll('_',' ')||'Awaiting classification'}</p></div><span className="status-pill">{issue.status.replaceAll('_',' ')}</span></Link>):<p className="muted">No requests yet. Start with one of your own or a guided scenario.</p>}</section><section className="panel"><h2>Your access</h2><p><strong>{org.name}</strong></p><p className="field-hint">Current role · {org.role.replaceAll('_',' ')}</p><div className="stack"><Link href={`/approvals?org=${org.id}`}>Review inbox ↗</Link><Link href={`/knowledge?org=${org.id}`}>Knowledge library ↗</Link><Link href={`/followups?org=${org.id}`}>Follow-ups ↗</Link></div></section></div>
      {demoEnabled()&&<section className="panel"><div className="section-heading"><h2>Explore five scenarios</h2><span className="status-pill">Guided starting points</span></div><p className="field-hint">These prompts prefill a request. Submitting one creates a real issue in your isolated demo workspace.</p>{scenarios.map(([label,prompt],index)=><Link className="list-row" key={label} href={`${newUrl}&prompt=${encodeURIComponent(prompt)}`}><div><span className="step-number">0{index+1}</span> <strong>{label}</strong></div><span>Try scenario ↗</span></Link>)}</section>}</>}
    <p className="field-hint">Signed in as {session.user.email}</p>
  </main>
}
