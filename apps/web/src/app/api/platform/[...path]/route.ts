import {auth} from '@/lib/auth';
import {headers} from 'next/headers';
import {NextRequest, NextResponse} from 'next/server';

async function forward(request:NextRequest, context:{params:Promise<{path:string[]}>}) {
  const h=await headers();
  const session=await auth.api.getSession({headers:h});
  if(!session) return NextResponse.json({detail:'Sign in required'},{status:401});
  const token=await auth.api.getToken({headers:h});
  if(!token?.token) return NextResponse.json({detail:'Token unavailable'},{status:401});
  const {path}=await context.params;
  const url=`${process.env.API_INTERNAL_URL}/api/${path.join('/')}${request.nextUrl.search}`;
  const response=await fetch(url,{method:request.method,headers:{Authorization:`Bearer ${token.token}`, ...(request.method==='POST'?{'Content-Type':'application/json'}:{})},body:request.method==='POST'?await request.text():undefined,cache:'no-store'});
  return new Response(response.body,{status:response.status,headers:{'Content-Type':response.headers.get('content-type') || 'application/json','Cache-Control':'no-store'}});
}
export const GET=forward;
export const POST=forward;
