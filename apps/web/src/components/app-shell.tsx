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
  const publicPage=path==='/'||path==='/login'||path==='/signup';
  useEffect(()=>{const saved=localStorage.getItem('resolveai-theme');if(saved)setTheme(saved)},[]);
  useEffect(()=>{document.documentElement.dataset.theme=theme;localStorage.setItem('resolveai-theme',theme)},[theme]);
  useEffect(()=>{function key(e:KeyboardEvent){if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();setPalette(v=>!v)}if(e.key==='Escape'){setPalette(false);setMenu(false)}}window.addEventListener('keydown',key);return()=>window.removeEventListener('keydown',key)},[]);
  useEffect(()=>{setMenu(false);setPalette(false)},[path]);
  if(publicPage)return <>{children}</>;
  const href=(url:string)=>url==='/dashboard'?url:`${url}?org=${org}`;
  const nav=(items:string[][])=>items.map(([label,url])=><Link key={url} href={href(url)} aria-current={path===url||url==='/issues'&&/^\/issues\/[^/]+$/.test(path)&&path!=='/issues/new'?'page':undefined} className="nav-link">{label}</Link>);
  return <div className="app-frame"><a className="skip-link" href="#main-content">Skip to content</a>
    <button className="mobile-menu" onClick={()=>setMenu(v=>!v)} aria-label="Toggle navigation" aria-expanded={menu}>☰</button>
    {menu&&<button className="nav-scrim" onClick={()=>setMenu(false)} aria-label="Close navigation"/>}
    <aside className={`app-sidebar ${menu?'is-open':''}`}>
      <Link href="/dashboard" className="brand"><span className="brand-mark">R</span><span><strong>ResolveAI</strong><small>Product & engineering</small></span></Link>
      <div className="sidebar-content"><p className="nav-caption">WORKSPACE</p><nav aria-label="Workspace">{nav(primary)}</nav><p className="nav-caption">MANAGE</p><nav aria-label="Manage">{nav(work)}</nav></div>
      <div className="sidebar-footer"><button className="quiet-button command-trigger" onClick={()=>setPalette(true)}>Search & navigate <kbd>Ctrl K</kbd></button><button className="quiet-button" onClick={()=>setTheme(theme==='light'?'dark':'light')}>{theme==='light'?'Dark appearance':'Light appearance'}</button></div>
    </aside>
    <div className="app-content" id="main-content"><header className="topbar"><span className="topbar-label">{path==='/issues/new'?'New request':path.startsWith('/issues/')?'Issue workspace':path==='/issues'?'Requests':path.slice(1).replaceAll('-',' ')||'Overview'}</span><div className="topbar-actions"><span className="environment-pill">ResolveAI workspace</span><Link href={href('/issues/new')} className="button button-primary">New request</Link></div></header>{children}</div>
    {palette&&<div className="dialog-backdrop" onMouseDown={()=>setPalette(false)}><div className="command-dialog" role="dialog" aria-modal="true" aria-label="Navigate workspace" onMouseDown={e=>e.stopPropagation()}><div className="command-heading"><span>Go to</span><button className="quiet-button" onClick={()=>setPalette(false)} aria-label="Close">Esc</button></div>{[...primary,...work].map(([label,url])=><Link key={url} href={href(url)} className="command-item" onClick={()=>setPalette(false)}>{label}<span>↗</span></Link>)}</div></div>}
  </div>;
}
