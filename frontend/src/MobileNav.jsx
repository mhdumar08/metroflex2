import React,{useEffect,useRef,useState} from 'react'
import {countBadge} from './notificationUtils.js'

export const passengerNavigation=[
  ['book','Book journey','book','Book'],
  ['network','Network & routes','network','Routes'],
  ['journeys','My journeys','ticket','Journeys'],
  ['gate','Gate simulator','gate','Gate'],
  ['payments','Payments','payments','Payments'],
  ['activity','Notifications & receipts','activity','Activity']
]
export function NavIcon({name}){
  const paths={
    book:<><path d="M4 12h16M12 4v16"/><rect x="3" y="3" width="18" height="18" rx="5"/></>,
    network:<><path d="M6 5v14M6 10l12-5M6 14l12 5"/><circle cx="6" cy="5" r="2"/><circle cx="6" cy="19" r="2"/><circle cx="18" cy="5" r="2"/><circle cx="18" cy="19" r="2"/></>,
    ticket:<><path d="M21 7v3a2 2 0 0 0 0 4v3a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-3a2 2 0 0 0 0-4V7a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2Z"/><path d="M14 5v3m0 3v2m0 3v3"/></>,
    gate:<><path d="M3 8V4h4m10 0h4v4m0 8v4h-4m-10 0H3v-4M3 12h18"/><rect x="8" y="7" width="8" height="10" rx="1"/></>,
    payments:<><rect x="3" y="5" width="18" height="14" rx="3"/><path d="M3 10h18m-14 5h4"/></>,
    activity:<><path d="M18 8a6 6 0 0 0-12 0v5l-2 3h16l-2-3zM10 19a2 2 0 0 0 4 0"/></>,
    more:<><circle cx="5" cy="12" r="1.2"/><circle cx="12" cy="12" r="1.2"/><circle cx="19" cy="12" r="1.2"/></>
  }
  return <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{paths[name]}</svg>
}
export default function MobileNav({view,onNavigate,unread}){
  const [more,setMore]=useState(false)
  const nav=useRef(null),moreButton=useRef(null)
  const extraActive=view==='activity'||view==='payments'
  useEffect(()=>{
    if(!more)return
    const outside=e=>{if(!nav.current?.contains(e.target))setMore(false)}
    const escape=e=>{if(e.key==='Escape'){setMore(false);moreButton.current?.focus()}}
    document.addEventListener('pointerdown',outside);document.addEventListener('keydown',escape)
    return()=>{document.removeEventListener('pointerdown',outside);document.removeEventListener('keydown',escape)}
  },[more])
  function navigate(key){setMore(false);onNavigate(key);window.scrollTo({top:0,behavior:'auto'})}
  return <nav className="pwa-mobile-nav" aria-label="Mobile primary navigation" ref={nav}>
    {passengerNavigation.slice(0,4).map(([key,label,icon,short])=><button key={key} type="button" className={view===key?'pwa-nav-active':''} aria-current={view===key?'page':undefined} aria-label={label} onClick={()=>navigate(key)}><NavIcon name={icon}/><span>{short}</span></button>)}
    <button ref={moreButton} type="button" className={extraActive?'pwa-nav-active':''} aria-label={unread?'More, '+unread+' unread notifications':'More'} aria-expanded={more} aria-controls="pwa-more-panel" onClick={()=>setMore(v=>!v)}><NavIcon name="more"/><span>More</span>{unread>0&&<span className="pwa-mobile-badge">{countBadge(unread)}</span>}</button>
    {more&&<div className="pwa-more-panel" id="pwa-more-panel">{passengerNavigation.slice(4).map(([key,label,icon])=><button key={key} type="button" aria-current={view===key?'page':undefined} onClick={()=>navigate(key)}><NavIcon name={icon}/><span>{label}</span>{key==='activity'&&unread>0&&<span className="pwa-more-count">{countBadge(unread)}</span>}</button>)}</div>}
  </nav>
}
