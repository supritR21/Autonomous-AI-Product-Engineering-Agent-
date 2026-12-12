import {auth} from '@/lib/auth';
import {headers} from 'next/headers';
import {redirect} from 'next/navigation';
export default async function Dashboard() {
  const h=await headers(); const session=await auth.api.getSession({headers:h}); if(!session) redirect('/login');
  const token=await auth.api.getToken({headers:h});
  const response=await fetch(`${process.env.API_INTERNAL_URL}/api/v1/organisations`,{headers:{Authorization:`Bearer ${token?.token}`},cache:'no-store'});
  const organisations=response.ok?await response.json():[];
  return <main><div className="card"><h1>Dashboard</h1><p>Signed in as {session.user.email}</p><h2>Your organisations</h2>{organisations.length?organisations.map((org:{id:number;name:string;role:string})=><p key={org.id}><a href={`/issues?org=${org.id}`}>{org.name}</a> — {org.role} · <a href={`/knowledge?org=${org.id}`}>Knowledge</a> · <a href={`/tickets?org=${org.id}`}>Tickets</a> · <a href={`/followups?org=${org.id}`}>Follow-ups</a> · <a href={`/evaluations?org=${org.id}`}>Evaluations</a></p>):<p>No organisation membership has been assigned yet.</p>}</div></main>;
}
