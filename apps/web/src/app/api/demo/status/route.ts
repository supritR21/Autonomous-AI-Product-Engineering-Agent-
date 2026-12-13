import {NextRequest,NextResponse} from 'next/server';
import {auth} from '@/lib/auth';
import {demoEmail,demoEnabled,demoMembership,hasOrganisationMembership} from '@/lib/demo';
export const runtime='nodejs';
export async function GET(request:NextRequest){
  if(!demoEnabled())return NextResponse.json({enabled:false});
  const session=await auth.api.getSession({headers:request.headers});
  if(!session)return NextResponse.json({enabled:true,active:false,needsWorkspace:true},{headers:{'Cache-Control':'no-store'}});
  if(!demoEmail(session.user.email))return NextResponse.json({enabled:true,active:false,needsWorkspace:!await hasOrganisationMembership(session.user.id)},{headers:{'Cache-Control':'no-store'}});
  const membership=await demoMembership(session.user.id);
  return NextResponse.json({enabled:true,active:!!membership,needsWorkspace:!membership,role:membership?.role,orgId:membership?.id},{headers:{'Cache-Control':'no-store'}});
}
