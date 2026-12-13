import {randomBytes,randomUUID} from 'node:crypto';
import {NextRequest,NextResponse} from 'next/server';
import {auth} from '@/lib/auth';
import {createDemoOrganisation,demoEnabled,hasOrganisationMembership} from '@/lib/demo';

export const runtime='nodejs';
const starts=new Map<string,{count:number;until:number}>();
const appUrl=(path:string,request:NextRequest)=>new URL(path,process.env.BETTER_AUTH_URL||request.url);

export async function GET(request:NextRequest){
  if(!demoEnabled())return NextResponse.redirect(appUrl('/login',request));
  const existing=await auth.api.getSession({headers:request.headers});
  if(existing&&!request.nextUrl.searchParams.has('reset')&&await hasOrganisationMembership(existing.user.id))return NextResponse.redirect(appUrl('/dashboard',request));
  const ip=request.headers.get('x-forwarded-for')?.split(',')[0]?.trim()||'unknown';
  const now=Date.now();const previous=starts.get(ip);const current=previous&&previous.until>now?previous:{count:0,until:now+3600000};
  if(current.count>=10)return NextResponse.json({detail:'Demo session limit reached. Try later.'},{status:429});
  current.count++;starts.set(ip,current);
  const id=randomUUID();const email=`demo-${id}@resolveai.invalid`;
  try{
    const response=await auth.api.signUpEmail({body:{name:'Demo Visitor',email,password:randomBytes(32).toString('hex')},asResponse:true});
    if(!response.ok)throw Error('Demo identity could not be created');
    const data=await response.clone().json() as {user?:{id:string}};
    if(!data.user?.id)throw Error('Demo identity missing');
    const orgId=await createDemoOrganisation(data.user.id,id);
    const redirect=NextResponse.redirect(appUrl(`/dashboard?org=${orgId}`,request));
    for(const cookie of response.headers.getSetCookie())redirect.headers.append('set-cookie',cookie);
    redirect.headers.set('Cache-Control','no-store');
    return redirect;
  }catch(error){const kind=error instanceof Error?error.name:'UnknownError';console.error('Demo workspace start failed:',kind);return NextResponse.json({detail:'Demo workspace could not start'},{status:503})}
}
