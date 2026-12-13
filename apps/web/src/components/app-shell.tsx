'use client';

import Link from 'next/link';
import {usePathname, useSearchParams} from 'next/navigation';
import {useEffect, useState} from 'react';

const primary=[['Overview','/dashboard'],['Requests','/issues'],['New request','/issues/new'],['Approvals','/approvals'],['Follow-ups','/followups']];
const work=[['Tickets','/tickets'],['Knowledge','/knowledge'],['Evaluations','/evaluations']];

export default function AppShell({children}:{children:React.ReactNode}){
  const path=usePathname();
  const search=useSearchParams();
  const org=search.get('org')||'1';
  const [menu,setMenu]=useState(false);
  const [palette,setPalette]=useState(false);
  const [theme,setTheme]=useState('light');
  const [demo,setDemo]=useState<{enabled:boolean;active?:boolean;needsWorkspace?:boolean;role?:string;orgId?:number}|null>(null);
  const publicPage=path==='/'||path==='/login'||path==='/signup';
  useEffect(()=>{const saved=localStorage.getItem('resolveai-theme');if(saved)setTheme(saved)},[]);
  useEffect(()=>{document.documentElement.dataset.theme=theme;localStorage.setItem('resolveai-theme',theme)},[theme]);
  useEffect(()=>{function key(e:KeyboardEvent){if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();setPalette(v=>!v)}if(e.key==='Escape'){setPalette(false);setMenu(false)}}window.addEventListener('keydown',key);return()=>window.removeEventListener('keydown',key)},[]);
  useEffect(()=>{setMenu(false);setPalette(false)},[path]);
  useEffect(()=>{fetch('/api/demo/status').then(r=>r.json()).then(data=>{setDemo(data);if(data.needsWorkspace)window.location.assign('/api/demo/start')}).catch(()=>{})},[path]);
  if(publicPage)return <>{children}</>;
  const activeOrg=demo?.active?String(demo.orgId):search.get('org')||org;
  const href=(url:string)=>url==='/dashboard'?url:`${url}?org=${activeOrg}`;
  async function switchRole(role:string){const response=await fetch('/api/demo/role',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({role})});if(response.ok)window.location.href=`/dashboard`;}
  const nav=(items:string[][])=>items.map(([label,url])=><Link key={url} href={href(url)} aria-current={path===url||url==='/issues'&&/^\/issues\/[^/]+$/.test(path)&&path!=='/issues/new'?'page':undefined} className="nav-link">{label}</Link>);
  return <div className="app-frame"><a className="skip-link" href="#main-content">Skip to content</a>
    <button className="mobile-menu" onClick={()=>setMenu(v=>!v)} aria-label="Toggle navigation" aria-expanded={menu}>☰</button>
    {menu&&<button className="nav-scrim" onClick={()=>setMenu(false)} aria-label="Close navigation"/>}
    <aside className={`app-sidebar ${menu?'is-open':''}`}>
      <Link href="/dashboard" className="brand"><span className="brand-mark">R</span><span><strong>ResolveAI</strong><small>Product & engineering</small></span></Link>
      <div className="sidebar-content"><p className="nav-caption">WORKSPACE</p><nav aria-label="Workspace">{nav(primary)}</nav><p className="nav-caption">MANAGE</p><nav aria-label="Manage">{nav(work)}</nav></div>
      <div className="sidebar-footer">{demo?.active&&<div className="demo-profile"><span className="status-pill">Demo Workspace</span><label htmlFor="demo-role">Explore as</label><select id="demo-role" value={demo.role||'business_user'} onChange={e=>switchRole(e.target.value)}><option value="business_user">Business user</option><option value="product_manager">Product manager</option><option value="engineer">Software engineer</option><option value="admin">Demo administrator</option></select><a href="/api/demo/start?reset=1" className="quiet-button">Start a fresh workspace</a></div>}<button className="quiet-button command-trigger" onClick={()=>setPalette(true)}>Search & navigate <kbd>Ctrl K</kbd></button><button className="quiet-button" onClick={()=>setTheme(theme==='light'?'dark':'light')}>{theme==='light'?'Dark appearance':'Light appearance'}</button></div>
    </aside>
    <div className="app-content" id="main-content"><header className="topbar"><span className="topbar-label">{path==='/issues/new'?'New request':path.startsWith('/issues/')?'Issue workspace':path==='/issues'?'Requests':path.slice(1).replaceAll('-',' ')||'Overview'}</span><div className="topbar-actions"><span className="environment-pill">ResolveAI workspace</span><Link href={href('/issues/new')} className="button button-primary">New request</Link></div></header>{children}</div>
    {palette&&<div className="dialog-backdrop" onMouseDown={()=>setPalette(false)}><div className="command-dialog" role="dialog" aria-modal="true" aria-label="Navigate workspace" onMouseDown={e=>e.stopPropagation()}><div className="command-heading"><span>Go to</span><button className="quiet-button" onClick={()=>setPalette(false)} aria-label="Close">Esc</button></div>{[...primary,...work].map(([label,url])=><Link key={url} href={href(url)} className="command-item" onClick={()=>setPalette(false)}>{label}<span>↗</span></Link>)}</div></div>}
  </div>;
}
