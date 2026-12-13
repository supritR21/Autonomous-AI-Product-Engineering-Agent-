'use client';

import Link from 'next/link';
import {usePathname, useSearchParams} from 'next/navigation';
import {useEffect, useState} from 'react';

const primary=[['Overview','/dashboard'],['My requests','/issues'],['Approvals','/approvals'],['Follow-ups','/followups']];
const work=[['Engineering tickets','/tickets'],['Knowledge base','/knowledge']];
const system=[['Evaluations','/evaluations']];
const icons:Record<string,string>={'Overview':'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z','My requests':'M4 4h16v16H4z M8 9h8 M8 13h8 M8 17h5','Approvals':'M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z M9 12l2 2 4-4','Follow-ups':'M12 3a9 9 0 1 0 9 9 M12 7v5l3 2','Engineering tickets':'M4 4h16v5a3 3 0 0 0 0 6v5H4v-5a3 3 0 0 0 0-6z M9 4v16','Knowledge base':'M3 5a3 3 0 0 1 3-3h15v18H6a3 3 0 0 0-3 3z M3 5v15a3 3 0 0 1 3-3h15','Evaluations':'M4 20h16 M6 16l4-5 3 2 5-7'};
function Icon({name}:{name:string}){return <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={icons[name]||'M4 12h16'}/></svg>}

export default function AppShell({children}:{children:React.ReactNode}){
  const path=usePathname();
  const search=useSearchParams();
  const org=search.get('org')||'1';
  const [menu,setMenu]=useState(false);
  const [profileOpen,setProfileOpen]=useState(false);
  const [collapsed,setCollapsed]=useState(false);
  const [palette,setPalette]=useState(false);
  const [theme,setTheme]=useState('light');
  const [demo,setDemo]=useState<{enabled:boolean;active?:boolean;needsWorkspace?:boolean;role?:string;orgId?:number}|null>(null);
  const publicPage=path==='/'||path==='/login'||path==='/signup';
  useEffect(()=>{const saved=localStorage.getItem('resolveai-theme');if(saved)setTheme(saved);setCollapsed(localStorage.getItem('resolveai-sidebar-collapsed')==='true')},[]);
  useEffect(()=>{localStorage.setItem('resolveai-sidebar-collapsed',String(collapsed))},[collapsed]);
  useEffect(()=>{document.documentElement.dataset.theme=theme;localStorage.setItem('resolveai-theme',theme)},[theme]);
  useEffect(()=>{function key(e:KeyboardEvent){if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();setPalette(v=>!v)}if(e.key==='Escape'){setPalette(false);setMenu(false);setProfileOpen(false)}}window.addEventListener('keydown',key);return()=>window.removeEventListener('keydown',key)},[]);
  useEffect(()=>{setMenu(false);setPalette(false);setProfileOpen(false)},[path]);
  useEffect(()=>{fetch('/api/demo/status').then(r=>r.json()).then(data=>{setDemo(data);if(data.needsWorkspace)window.location.assign('/api/demo/start')}).catch(()=>{})},[path]);
  if(publicPage)return <>{children}</>;
  const activeOrg=demo?.active?String(demo.orgId):search.get('org')||org;
  const href=(url:string)=>url==='/dashboard'?url:`${url}?org=${activeOrg}`;
  async function switchRole(role:string){const response=await fetch('/api/demo/role',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({role})});if(response.ok)window.location.href=`/dashboard`;}
  const nav=(items:string[][])=>items.map(([label,url])=><Link key={url} href={href(url)} title={label} aria-label={label} aria-current={path===url||url==='/issues'&&/^\/issues\/[^/]+$/.test(path)&&path!=='/issues/new'?'page':undefined} className="nav-link"><Icon name={label}/><span className="nav-text">{label}</span></Link>);
  return <div className={`app-frame ${collapsed?'sidebar-collapsed':''}`}><a className="skip-link" href="#main-content">Skip to content</a>
    <button className="mobile-menu" onClick={()=>setMenu(v=>!v)} aria-label="Toggle navigation" aria-expanded={menu}>☰</button>
    {menu&&<button className="nav-scrim" onClick={()=>setMenu(false)} aria-label="Close navigation"/>}
    <aside className={`app-sidebar ${menu?'is-open':''}`}>
      <Link href="/dashboard" className="brand"><span className="brand-mark">R</span><span><strong>ResolveAI</strong><small>Product & engineering</small></span></Link>
      <div className="sidebar-content"><Link href={href('/issues/new')} className="sidebar-new" title="New request" aria-label="New request"><span aria-hidden="true">＋</span><span className="nav-text">New request</span></Link><button className="quiet-button sidebar-search" onClick={()=>setPalette(true)} title="Search and navigate" aria-label="Search and navigate"><span aria-hidden="true">⌕</span><span className="nav-text">Search and navigate</span></button><p className="nav-caption">WORKSPACE</p><nav aria-label="Workspace">{nav(primary)}</nav><p className="nav-caption">PRODUCT & ENGINEERING</p><nav aria-label="Product and engineering">{nav(work)}</nav><p className="nav-caption">SYSTEM</p><nav aria-label="System">{nav(system)}</nav></div>
      <div className="sidebar-footer"><button className="profile-trigger" onClick={()=>setProfileOpen(value=>!value)} aria-expanded={profileOpen} aria-controls="sidebar-profile-menu"><span className="profile-avatar" aria-hidden="true">{demo?.active?'D':'R'}</span><span className="nav-text"><strong>{demo?.active?'Demo workspace':'Workspace'}</strong><small>{demo?.role?.replaceAll('_',' ')||'Account settings'}</small></span><span className="profile-chevron nav-text" aria-hidden="true">⌃</span></button>{profileOpen&&<div className="profile-menu" id="sidebar-profile-menu"><p className="nav-caption">WORKSPACE CONTROLS</p>{demo?.active&&<><label htmlFor="demo-role">Explore as</label><select id="demo-role" value={demo.role||'business_user'} onChange={e=>switchRole(e.target.value)}><option value="business_user">Business user</option><option value="product_manager">Product manager</option><option value="engineer">Software engineer</option><option value="admin">Demo administrator</option></select></>}<button className="quiet-button" onClick={()=>setTheme(theme==='light'?'dark':'light')}>{theme==='light'?'Use dark appearance':'Use light appearance'}</button><button className="quiet-button collapse-control" onClick={()=>setCollapsed(value=>!value)}>{collapsed?'Expand sidebar':'Collapse sidebar'}</button>{demo?.active&&<button className="quiet-button" onClick={()=>{if(window.confirm('Start a fresh demo workspace? The current workspace will remain in your request history, but this session will switch to a new one.'))window.location.href='/api/demo/start?reset=1'}}>Start a fresh workspace</button>}</div>}</div>
    </aside>
    <div className="app-content" id="main-content"><header className="topbar"><span className="topbar-label">{path==='/issues/new'?'New request':path.startsWith('/issues/')?'Issue workspace':path==='/issues'?'Requests':path.slice(1).replaceAll('-',' ')||'Overview'}</span><div className="topbar-actions"><span className="environment-pill">ResolveAI workspace</span><Link href={href('/issues/new')} className="button button-primary">New request</Link></div></header>{children}</div>
    {palette&&<div className="dialog-backdrop" onMouseDown={()=>setPalette(false)}><div className="command-dialog" role="dialog" aria-modal="true" aria-label="Navigate workspace" onMouseDown={e=>e.stopPropagation()}><div className="command-heading"><span>Go to</span><button className="quiet-button" onClick={()=>setPalette(false)} aria-label="Close">Esc</button></div>{[...primary,...work,...system,['New request','/issues/new']].map(([label,url])=><Link key={url} href={href(url)} className="command-item" onClick={()=>setPalette(false)}>{label}<span>↗</span></Link>)}</div></div>}
  </div>;
}
