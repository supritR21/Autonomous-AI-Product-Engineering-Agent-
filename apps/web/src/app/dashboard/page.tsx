import Link from 'next/link';
import {auth} from '@/lib/auth';
import {headers} from 'next/headers';
import {redirect} from 'next/navigation';
type Organisation={id:number;name:string;role:string};
export default async function Dashboard(){
  const h=await headers();const session=await auth.api.getSession({headers:h});if(!session)redirect('/login');
  const token=await auth.api.getToken({headers:h});
  let organisations:Organisation[]=[];let unavailable=false;
  try{const response=await fetch(`${process.env.API_INTERNAL_URL}/api/v1/organisations`,{headers:{Authorization:`Bearer ${token?.token}`},cache:'no-store'});if(response.ok)organisations=await response.json();else unavailable=true}catch{unavailable=true}
  return <main><p className="eyebrow">Your workspace</p><div className="workspace-header"><div><h1>Good to see you.</h1><p className="page-lead">Choose an organisation to see its requests, reviews, and knowledge.</p></div><Link href="/issues/new" className="button button-primary">Describe a problem</Link></div>
    {unavailable&&<p role="alert">The platform API is unavailable. Your organisations could not be loaded.</p>}
    <section className="panel"><div className="section-heading"><h2>Organisations</h2><span className="status-pill">{organisations.length} available</span></div>{organisations.length?organisations.map(org=><div className="list-row" key={org.id}><div><strong>{org.name}</strong><p className="field-hint">Your role · {org.role.replaceAll('_',' ')}</p></div><div className="button-row"><Link className="button" href={`/issues?org=${org.id}`}>Open requests</Link><Link href={`/followups?org=${org.id}`}>Follow-ups</Link></div></div>):!unavailable&&<div className="empty-state"><h3>No organisation assigned</h3><p>Ask a local administrator to add your account before creating a request.</p></div>}</section>
    <section className="metric-grid" aria-label="Workspace areas"><div className="metric"><span>Start</span><strong>01</strong><p>Describe a problem in your own words.</p></div><div className="metric"><span>Understand</span><strong>02</strong><p>Follow real agent activity and cited evidence.</p></div><div className="metric"><span>Decide</span><strong>03</strong><p>Review approvals and verify delivery.</p></div></section>
    <p className="field-hint">Signed in as {session.user.email}</p>
  </main>
}
