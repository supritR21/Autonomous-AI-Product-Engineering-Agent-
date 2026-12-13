import {auth} from '@/lib/auth';
import {NextRequest, NextResponse} from 'next/server';

async function forward(request:NextRequest, context:{params:Promise<{path:string[]}>}) {
  const h=request.headers;
  const session=await auth.api.getSession({headers:h});
  if(!session) return NextResponse.json({detail:'Sign in required'},{status:401});
  const token=await auth.api.getToken({headers:h});
  if(!token?.token) return NextResponse.json({detail:'Token unavailable'},{status:401});
  const {path}=await context.params;
  const url=`${process.env.API_INTERNAL_URL}/api/${path.join('/')}${request.nextUrl.search}`;
  const body=request.method==='POST'?await request.text():undefined;
  const send=(bearer:string)=>fetch(url,{method:request.method,headers:{Authorization:`Bearer ${bearer}`, ...(request.method==='POST'?{'Content-Type':'application/json'}:{}), ...(request.headers.get('last-event-id')?{'Last-Event-ID':request.headers.get('last-event-id')||''}:{})},body,cache:'no-store'});
  let response=await send(token.token);
  if(response.status===401){
    if(request.method!=='GET')return NextResponse.json({detail:'Session authentication changed. Your draft is preserved; refresh this page and send again.'},{status:401});
    const renewed=await auth.api.getToken({headers:h});
    if(renewed?.token)response=await send(renewed.token);
  }
  return new Response(response.body,{status:response.status,headers:{'Content-Type':response.headers.get('content-type') || 'application/json','Cache-Control':'no-store'}});
}
export const GET=forward;
export const POST=forward;
