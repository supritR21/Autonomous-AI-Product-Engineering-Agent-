import {NextRequest,NextResponse} from 'next/server';
import {auth} from '@/lib/auth';
import {demoEmail,demoEnabled,demoMembership} from '@/lib/demo';
export const runtime='nodejs';
export async function GET(request:NextRequest){
  if(!demoEnabled())return NextResponse.json({enabled:false});
  const session=await auth.api.getSession({headers:request.headers});
  if(!session||!demoEmail(session.user.email))return NextResponse.json({enabled:true,active:false});
  const membership=await demoMembership(session.user.id);
  return NextResponse.json({enabled:true,active:!!membership,role:membership?.role,orgId:membership?.id},{headers:{'Cache-Control':'no-store'}});
}
