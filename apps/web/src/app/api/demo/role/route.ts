import {NextRequest,NextResponse} from 'next/server';
import {auth} from '@/lib/auth';
import {changeDemoRole,demoEmail,demoEnabled,demoMembership,demoRoles,type DemoRole} from '@/lib/demo';
export const runtime='nodejs';
export async function POST(request:NextRequest){
  if(!demoEnabled())return NextResponse.json({detail:'Demo mode disabled'},{status:404});
  const session=await auth.api.getSession({headers:request.headers});
  if(!session||!demoEmail(session.user.email))return NextResponse.json({detail:'Demo session required'},{status:401});
  const origin=request.headers.get('origin');if(origin&&origin!==new URL(process.env.BETTER_AUTH_URL||request.url).origin)return NextResponse.json({detail:'Origin denied'},{status:403});
  const {role}=await request.json() as {role:string};
  if(!demoRoles.includes(role as DemoRole))return NextResponse.json({detail:'Unsupported role'},{status:400});
  const membership=await demoMembership(session.user.id);
  if(!membership)return NextResponse.json({detail:'Demo membership missing'},{status:403});
  await changeDemoRole(session.user.id,membership.id,role as DemoRole);
  return NextResponse.json({role,orgId:membership.id},{headers:{'Cache-Control':'no-store'}});
}
