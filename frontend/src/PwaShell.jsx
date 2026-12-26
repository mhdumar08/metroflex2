import React,{createContext,useContext,useEffect,useRef,useState} from 'react'
import './pwa.css'

const ConnectionRevision=createContext(0)
export function useConnectionRevision(){return useContext(ConnectionRevision)}

export function isStandalone(browser=window){
  return Boolean(browser.matchMedia?.('(display-mode: standalone)').matches||browser.navigator?.standalone===true)
}

function InstallHelp({onClose,production,secure,failed}){
  const close=useRef(null)
  useEffect(()=>{close.current?.focus()},[])
  return <div className="pwa-dialog-backdrop" onClick={e=>{if(e.target===e.currentTarget)onClose()}}>
    <section className="pwa-dialog" role="dialog" aria-modal="true" aria-labelledby="pwa-help-title" onKeyDown={e=>{if(e.key==='Escape'){e.preventDefault();onClose()}}}>
      <div className="pwa-dialog-heading"><h2 id="pwa-help-title">Install MetroFlex</h2><button ref={close} className="pwa-close" onClick={onClose} aria-label="Close installation help">×</button></div>
      {!production?<p className="pwa-caution">This is the development server. Build the app and open its production preview to install it.</p>:!secure?<p className="pwa-caution">Installation requires HTTPS or a local loopback address on this device.</p>:failed?<p className="pwa-caution">The offline worker could not load. Check the production build and network connection.</p>:null}
      <ul>
        <li><strong>Desktop Chrome / Edge:</strong> use the install option in the address bar or browser menu, when available.</li>
        <li><strong>Android:</strong> open the browser menu and choose Install app or Add to Home screen.</li>
        <li><strong>iPhone / iPad:</strong> in Safari, open Share and choose Add to Home Screen.</li>
      </ul>
      <p>Install support depends on your browser. Ticket operations still require a connection and you sign in again when the app restarts.</p>
      <button className="button primary full" onClick={onClose}>Got it</button>
    </section>
  </div>
}

function ReconnectDialog({browserOnline,checking,error,onRetry}){
  const dialog=useRef(null)
  useEffect(()=>{dialog.current?.focus()},[])
  return <div className="pwa-dialog-backdrop pwa-connect-backdrop">
    <section className="pwa-dialog pwa-connection" role="alertdialog" aria-modal="true" aria-labelledby="pwa-connection-title" aria-describedby="pwa-connection-message" ref={dialog} tabIndex={-1}>
      <span className="pwa-connection-symbol" aria-hidden="true">↯</span>
      <h2 id="pwa-connection-title">{browserOnline?'Connection interrupted':'You’re offline'}</h2>
      <p id="pwa-connection-message">Ticket, payment and gate details are temporarily hidden. Reconnect and verify the server before continuing. If checkout was interrupted, check payment history before retrying.</p>
      {error&&<p className="pwa-caution" role="alert">{error}</p>}
      <button className="button primary full" onClick={onRetry} disabled={checking}>{checking?'Checking connection…':'Reconnect to MetroFlex'} <span aria-hidden="true">↻</span></button>
      <p className="pwa-small">No offline payment, booking or gate approval is available.</p>
    </section>
  </div>
}

export default function PwaShell({children}){
  const [browserOnline,setBrowserOnline]=useState(()=>navigator.onLine!==false)
  const [blocked,setBlocked]=useState(()=>navigator.onLine===false)
  const [revision,setRevision]=useState(0),[checking,setChecking]=useState(false),[connectionError,setConnectionError]=useState('')
  const [promptEvent,setPromptEvent]=useState(null),[standalone,setStandalone]=useState(()=>isStandalone())
  const [help,setHelp]=useState(false),[ready,setReady]=useState(false),[waiting,setWaiting]=useState(false),[failed,setFailed]=useState(false)
  const verifyRef=useRef(null),installRef=useRef(null),lastFocus=useRef(null)
  const production=import.meta.env.PROD
  const secure=window.isSecureContext
  useEffect(()=>{
    const offline=()=>{
      verifyRef.current?.abort()
      setBrowserOnline(false);setBlocked(true);setConnectionError('');setHelp(false)
    }
    const online=()=>{setBrowserOnline(true);setConnectionError('')}
    window.addEventListener('offline',offline);window.addEventListener('online',online)
    return()=>{window.removeEventListener('offline',offline);window.removeEventListener('online',online);verifyRef.current?.abort()}
  },[])
  useEffect(()=>{
    const capture=event=>{event.preventDefault();setPromptEvent(event)}
    const installed=()=>{setPromptEvent(null);setStandalone(true);setHelp(false)}
    const media=window.matchMedia('(display-mode: standalone)')
    const change=()=>setStandalone(isStandalone())
    window.addEventListener('beforeinstallprompt',capture)
    window.addEventListener('appinstalled',installed)
    media.addEventListener?.('change',change)
    return()=>{window.removeEventListener('beforeinstallprompt',capture);window.removeEventListener('appinstalled',installed);media.removeEventListener?.('change',change)}
  },[])
  useEffect(()=>{
    if(!production||!secure||!navigator.serviceWorker)return
    let mounted=true,registration,workers=new Map(),lastChecked=0
    const update=()=>{
      if(!mounted||!registration)return
      setReady(Boolean(registration.active&&registration.active.state==='activated'))
      setWaiting(Boolean(registration.waiting&&navigator.serviceWorker.controller))
    }
    const watch=()=>{
      if(!registration)return
      for(const worker of [registration.installing,registration.waiting,registration.active]){
        if(worker&&!workers.has(worker)){
          const listener=()=>{update();watch();if(worker.state==='redundant'&&!registration.active)setFailed(true)}
          workers.set(worker,listener);worker.addEventListener('statechange',listener)
        }
      }
      update()
    }
    const check=()=>{
      if(document.visibilityState==='visible'&&registration&&Date.now()-lastChecked>60000){
        lastChecked=Date.now();registration.update().catch(()=>{})
      }
    }
    navigator.serviceWorker.register('/sw.js',{scope:'/',updateViaCache:'none'}).then(reg=>{
      if(!mounted)return
      registration=reg;lastChecked=Date.now()
      registration.addEventListener('updatefound',watch)
      navigator.serviceWorker.addEventListener('controllerchange',update)
      document.addEventListener('visibilitychange',check)
      watch()
    }).catch(()=>{if(mounted)setFailed(true)})
    return()=>{
      mounted=false
      registration?.removeEventListener('updatefound',watch)
      navigator.serviceWorker.removeEventListener('controllerchange',update)
      document.removeEventListener('visibilitychange',check)
      workers.forEach((listener,worker)=>worker.removeEventListener('statechange',listener))
    }
  },[production,secure])
  useEffect(()=>{
    if(!blocked&&!help)return
    const old=document.body.style.overflow
    lastFocus.current=document.activeElement
    document.body.style.overflow='hidden'
    return()=>{document.body.style.overflow=old;const target=lastFocus.current;if(target instanceof HTMLElement&&!target.closest('[inert]'))target.focus()}
  },[blocked,help])
  async function install(){
    if(!promptEvent||!production||!secure){setHelp(true);return}
    const event=promptEvent
    setPromptEvent(null)
    try{await event.prompt();await event.userChoice}catch{setHelp(true)}
  }
  async function verify(){
    if(checking)return
    if(navigator.onLine===false){setConnectionError('Your device is still offline. Check Wi-Fi or mobile data.');return}
    const controller=new AbortController()
    verifyRef.current=controller
    setChecking(true);setConnectionError('')
    const timer=setTimeout(()=>controller.abort(),8000)
    try{
      // Public API only, no passenger credential or mutation; never use any cache.
      const response=await fetch('/api/stations',{cache:'no-store',credentials:'omit',signal:controller.signal,headers:{Accept:'application/json'}})
      if(!response.ok||!Array.isArray(await response.json())||navigator.onLine===false)throw new Error('Backend not reachable')
      setRevision(n=>n+1);setBlocked(false)
    }catch{
      if(navigator.onLine!==false)setConnectionError('MetroFlex backend is unavailable. Make sure FastAPI is running and try again.')
    }finally{clearTimeout(timer);setChecking(false);verifyRef.current=null}
  }
  function dismissHelp(){setHelp(false);requestAnimationFrame(()=>installRef.current?.focus())}
  return <ConnectionRevision.Provider value={revision}>
    <div className="pwa-app-frame" data-connection-blocked={blocked?"true":"false"} inert={blocked||help?true:undefined}>
      <div className="pwa-strip">
        <div className="pwa-strip-status"><span className={'pwa-status-dot '+(browserOnline?'connected':'disconnected')}/><span>{browserOnline?'Connected to network':'Offline'}</span>{standalone&&<span className="pwa-installed-label">Installed app</span>}</div>
        {!standalone&&<button ref={installRef} type="button" className="pwa-install" onClick={install}><span aria-hidden="true">↓</span>{promptEvent&&production&&secure?'Install app':'Installation help'}</button>}
        {standalone&&ready&&<span className="pwa-ready">Offline help ready</span>}
      </div>
      {waiting&&<div className="pwa-update" role="status"><strong>Update ready.</strong> Finish any payment, close all MetroFlex tabs or app windows, then reopen.</div>}
      {children}
    </div>
    {help&&!blocked&&<InstallHelp onClose={dismissHelp} production={production} secure={secure} failed={failed}/>}
    {blocked&&<ReconnectDialog browserOnline={browserOnline} checking={checking} error={connectionError} onRetry={verify}/>}
  </ConnectionRevision.Provider>
}
