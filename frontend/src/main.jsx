import React, {useState,useEffect,useMemo,useRef,useCallback} from 'react'
import {createRoot} from 'react-dom/client'
import {makeClient,money,active,stationName,shortId,timestamp,newReference} from './api.js'
import './styles.css'
import AdminApp from './AdminApp.jsx'
import NetworkPlanner from './NetworkPlanner.jsx'
import PassengerActivity,{usePassengerNotifications} from './PassengerActivity.jsx'
import {countBadge} from './notificationUtils.js'
import QRScanner from './QRScanner.jsx'
import {downloadQr} from './qr.js'
import PaymentsPanel,{PaymentModeNotice} from './PaymentsPanel.jsx'
import {runCheckout,paymentMessage} from './payment.js'
import PwaShell,{useConnectionRevision} from './PwaShell.jsx'
import MobileNav,{passengerNavigation,NavIcon} from './MobileNav.jsx'

const publicApi=makeClient()
const states={issued:'Ready to enter',entered:'In journey',completed:'Completed',cancelled:'Cancelled',expired:'Expired'}
function Alert({error,children}) { return children ? <div role={error?'alert':'status'} className={'alert '+(error?'error':'success')}>{children}</div> : null }
function Status({ticket}) {
  const label=(!active(ticket)&&['issued','entered'].includes(ticket.status))?'Time limit reached':states[ticket.status]||ticket.status
  return <span className={'status '+(active(ticket)?'live':'neutral')}><i/>{label}</span>
}
function Brand(){return <div className="brand"><span className="brand-mark"><span>M</span><i/></span><div><strong>metroflex<span>.</span></strong><small>Passenger portal</small></div></div>}
function StationSelect({label,stations,value,onChange,exclude,disabled}) {
  return <label className="field"><span>{label}</span><select value={value} onChange={e=>onChange(e.target.value)} disabled={disabled} required>
    <option value="">Choose a station</option>
    {stations.filter(s=>s.id!==exclude).map(s=><option key={s.id} value={s.id}>{s.name} · {s.line}</option>)}
  </select></label>
}
function Route({stations,ticket}) {
  return <div className="route"><div><span>From</span><strong>{stationName(stations,ticket.source_id)}</strong></div><span className="route-arrow" aria-hidden="true">→</span><div><span>Booked destination</span><strong>{stationName(stations,ticket.destination_id)}</strong></div></div>
}

function Auth({onLogin,notice}) {
  const [register,setRegister]=useState(false),[name,setName]=useState(''),[email,setEmail]=useState(''),[password,setPassword]=useState('')
  const [busy,setBusy]=useState(false),[error,setError]=useState('')
  async function submit(e) {
    e.preventDefault();setBusy(true);setError('')
    try {
      if(register) await publicApi('/auth/register',{method:'POST',body:{full_name:name,email,password}})
      const auth=await publicApi('/auth/login',{method:'POST',body:{email,password}})
      const profile=await makeClient(auth.access_token)('/auth/me')
      setPassword('');onLogin({token:auth.access_token,profile})
    } catch(e){setError(e.message)} finally {setBusy(false)}
  }
  return <main className="auth-shell">
    <section className="auth-story"><Brand/><div className="auth-copy"><p className="eyebrow">CHENNAI METRO · PROTOTYPE</p><h1>Plans change.<br/><em>Keep moving.</em></h1><p>Book a journey, change your destination on the move and arrive with an updated digital ticket.</p><div className="auth-route"><span className="dot"/><span>Airport</span><i/><span className="dot open"/><span>Guindy</span><i/><span className="dot end"/><span>Central</span></div></div>
    <footer>Independent student prototype. No real ticket or payment.</footer></section>
    <section className="auth-panel"><form onSubmit={submit} className="auth-form"><span className="kicker">PASSENGER ACCOUNT</span><h2>{register?'Create your account':'Welcome back.'}</h2><p className="muted">{register?'Register to start your first simulated journey.':'Sign in to access your bookings and digital tickets.'}</p>
      <Alert error>{error||notice}</Alert>
      {register&&<label className="field"><span>Full name</span><input value={name} onChange={e=>setName(e.target.value)} autoComplete="name" required maxLength={100}/></label>}
      <label className="field"><span>Email</span><input type="email" value={email} onChange={e=>setEmail(e.target.value)} autoComplete="email" required placeholder="you@example.com"/></label>
      <label className="field"><span>Password</span><input type="password" value={password} onChange={e=>setPassword(e.target.value)} autoComplete={register?'new-password':'current-password'} required minLength={register?12:1} maxLength={128}/></label>
      {register&&<small className="muted">At least 12 characters.</small>}
      <button className="button primary full" disabled={busy}>{busy?'Please wait…':register?'Create account':'Sign in'} <span>→</span></button>
      <p className="switch">{register?'Already registered?':'New to MetroFlex?'} <button type="button" className="text-button" onClick={()=>{setRegister(!register);setError('')}}>{register?'Sign in':'Create an account'}</button></p>
      <p className="switch"><a className="text-button" href="/admin">Administrator sign in →</a></p>
    </form></section>
  </main>
}

function Booking({stations,api,onBooked,paymentConfig,preset,onPreview}) {
  const initial=(code)=>String(stations.find(s=>s.code===code)?.id||'')
  const [source,setSource]=useState(()=>preset?.source||initial('MF001')),[destination,setDestination]=useState(()=>preset?.destination||initial('MF005'))
  const [type,setType]=useState(()=>preset?.type||'discounted'),[quote,setQuote]=useState(null),[error,setError]=useState(''),[busy,setBusy]=useState(false),[loading,setLoading]=useState(false)
  const [failure,setFailure]=useState(false),[paymentNote,setPaymentNote]=useState('')
  const sandbox=paymentConfig?.mode==='razorpay_test'
  const canPay=Boolean(paymentConfig?.configured)
  const reference=useRef(null)
  const key=[source,destination,type].join(':')
  const valid=source&&destination&&source!==destination
  useEffect(()=>{
    if(!valid){setQuote(null);setLoading(false);return}
    const controller=new AbortController()
    setQuote(null);setLoading(true);setError('')
    api('/fares?'+new URLSearchParams({source_id:source,destination_id:destination,fare_type:type}),{signal:controller.signal})
      .then(data=>setQuote({key,data})).catch(e=>{if(e.name!=='AbortError')setError(e.message)})
      .finally(()=>{if(!controller.signal.aborted)setLoading(false)})
    return ()=>controller.abort()
  },[api,key,source,destination,type,valid])
  const current=quote?.key===key?quote.data:null
  async function book(e){
    e.preventDefault();if(!current||busy||!canPay)return
    setBusy(true);setError('');setPaymentNote('')
    const signature=key+':'+failure+':'+paymentConfig.mode
    if(!reference.current||reference.current.key!==signature)reference.current={key:signature,id:newReference()}
    try {
      let ticket
      if(sandbox){
        const order=await api('/payments/booking-orders',{method:'POST',body:{
          source_id:Number(source),destination_id:Number(destination),fare_type:type,
          booking_reference:reference.current.id,expected_fare_paise:current.amount_paise
        }})
        const result=await runCheckout(api,order)
        if(result.status!=='applied'){
          setPaymentNote(paymentMessage(result))
          if(['review','stale'].includes(result.status))reference.current=null
          return
        }
        ticket=await api('/tickets/'+result.result_ticket_id)
      }else{
        ticket=await api('/tickets/book',{method:'POST',body:{
          source_id:Number(source),destination_id:Number(destination),fare_type:type,
          booking_reference:reference.current.id,simulated_payment:failure?'failure':'success'
        }})
      }
      reference.current=null;onBooked(ticket)
    }catch(e){setError(e.message)}finally{setBusy(false)}
  }
  return <section className="panel booking"><div className="section-heading"><div><span className="kicker">BOOK A JOURNEY</span><h2>Where to?</h2></div><span className="round-icon" aria-hidden="true">↗</span></div>
  <form onSubmit={book}>
    <div className="stations"><StationSelect label="Boarding station" value={source} onChange={v=>{setSource(v);if(v===destination)setDestination('')}} stations={stations} disabled={busy}/>
    <button type="button" className="swap" aria-label="Swap stations" disabled={busy||!source||!destination} onClick={()=>{setSource(destination);setDestination(source)}}>⇅</button>
    <StationSelect label="Destination" value={destination} onChange={setDestination} stations={stations} exclude={Number(source)} disabled={busy}/></div>
    <span className="field-label">Fare type</span><div className="segments" role="group" aria-label="Fare type">{['discounted','standard'].map(t=><button key={t} type="button" disabled={busy} onClick={()=>setType(t)} aria-pressed={type===t} className={type===t?'selected':''}>{t==='discounted'?'Digital fare · 20% off':'Standard fare'}</button>)}</div>
    <div className="fare-preview"><div><span>Estimated fare</span><small>{loading?'Calculating…':current?'One passenger · one way':'Select two different stations'}</small></div><strong>{current?money(current.amount_paise):'—'}</strong></div>
    <button type="button" className="button secondary full np-preview-link" disabled={!valid||busy} onClick={()=>onPreview({source,destination,type})}>Preview route on network <span>↗</span></button>
    {!sandbox&&paymentConfig?.mode==='simulated'&&<label className="check"><input type="checkbox" checked={failure} onChange={e=>setFailure(e.target.checked)} disabled={busy}/> Simulate a failed payment</label>}
    <PaymentModeNotice config={paymentConfig}/>
    <Alert error>{error}</Alert><Alert>{paymentNote}</Alert>
    <button className="button primary full" disabled={busy||loading||!current||!canPay}>{busy?'Processing test payment…':sandbox?'Pay in Razorpay Test Mode':'Simulate payment & book'} <span>→</span></button>
    <p className="fine">No real money is charged. Demo fares are non-refundable.</p>
  </form></section>
}

function TicketQR({ticket,api}) {
  const [url,setUrl]=useState(''),[error,setError]=useState(''),[downloading,setDownloading]=useState(false)
  const imageRef=useRef(null)
  useEffect(()=>{
    setUrl('');setError('')
    if(!active(ticket))return
    let objectUrl;const controller=new AbortController()
    api('/tickets/'+ticket.id+'/qr',{blob:true,signal:controller.signal}).then(blob=>{
      if(controller.signal.aborted)return
      objectUrl=URL.createObjectURL(blob);setUrl(objectUrl)
    }).catch(e=>{if(e.name!=='AbortError')setError(e.message)})
    return ()=>{controller.abort();if(objectUrl)URL.revokeObjectURL(objectUrl)}
  },[api,ticket.id,ticket.version,ticket.status,ticket.expires_at])
  if(!active(ticket))return <div className="qr-empty">This ticket is no longer active.</div>
  async function save(){
    setDownloading(true);setError('')
    try{await downloadQr(imageRef.current,ticket.id,ticket.version)}
    catch(e){setError(e.message)}finally{setDownloading(false)}
  }
  return <div className="qr-wrap">{url?<><img ref={imageRef} src={url} alt="MetroFlex demonstration-only signed ticket QR"/><button type="button" className="button secondary qr-download" onClick={save} disabled={downloading}>{downloading?'Preparing PNG…':'Download QR ticket (PNG)'} <span>↓</span></button><Alert error>{error}</Alert></>:error?<Alert error>{error}</Alert>:<div className="qr-empty">Loading signed QR…</div>}</div>
}

function Modify({ticket,stations,api,onUpdate,paymentConfig}) {
  const [dest,setDest]=useState(''),[quote,setQuote]=useState(null),[busy,setBusy]=useState(false),[error,setError]=useState(''),[note,setNote]=useState('')
  const ref=useRef(null)
  const key=ticket.id+':'+ticket.version+':'+dest
  const current=quote?.key===key?quote.data:null
  async function requestQuote(){
    setBusy(true);setError('');setNote('');setQuote(null)
    try{const data=await api('/tickets/'+ticket.id+'/modification-quote',{method:'POST',body:{new_destination_id:Number(dest)}});setQuote({key,data})}
    catch(e){setError(e.message)}finally{setBusy(false)}
  }
  async function confirm(){
    if(!current)return
    setBusy(true);setError('');setNote('')
    if(!ref.current||ref.current.key!==key)ref.current={key,id:newReference()}
    try {
      const body={new_destination_id:Number(dest),expected_version:current.current_version,
        expected_new_fare_paise:current.new_fare_paise,modification_reference:ref.current.id}
      if(current.additional_payment_paise>0&&paymentConfig?.mode==='razorpay_test'){
        const order=await api('/payments/modification-orders/'+ticket.id,{method:'POST',body})
        const result=await runCheckout(api,order)
        if(result.status!=='applied'){
          setNote(paymentMessage(result))
          if(['review','stale'].includes(result.status))ref.current=null
          return
        }
        setNote('Test payment verified. Destination changed to the new ticket version.')
      }else{
        const result=await api('/tickets/'+ticket.id+'/modify',{method:'POST',body:{...body,simulated_payment:'success'}})
        setNote('Destination changed. Ticket version '+result.new_version+' is now active.')
      }
      setQuote(null);setDest('');ref.current=null
      await onUpdate(ticket.id)
    }catch(e){setError(e.message)}finally{setBusy(false)}
  }
  if(!active(ticket))return null
  return <section className="panel modify"><div className="section-heading"><div><span className="kicker">FLEX YOUR JOURNEY</span><h2>Change destination</h2></div><span className="round-icon">↔</span></div>
    <StationSelect label="New destination" value={dest} onChange={v=>{setDest(v);setQuote(null);setError('');setNote('');ref.current=null}} stations={stations.filter(s=>s.id!==ticket.destination_id)} exclude={ticket.source_id} disabled={busy}/>
    <button className="button secondary full" disabled={busy||!dest} onClick={requestQuote}>{busy&&!current?'Calculating…':'Calculate new fare'}</button>
    {current&&<div className="quote-block"><div><span>Current fare</span><strong>{money(current.previous_fare_paise)}</strong></div><div><span>New fare</span><strong>{money(current.new_fare_paise)}</strong></div><div><span>Additional payment</span><strong>{money(current.additional_payment_paise)}</strong></div><div><span>Total paid after change</span><strong>{money(current.paid_after_paise)}</strong></div><p className="fine">Non-refundable: a lower or equal fare does not return any money. Previously paid amounts are retained.</p>
    {current.additional_payment_paise>0&&<PaymentModeNotice config={paymentConfig}/>}
    <button className="button primary full" disabled={busy||(current.additional_payment_paise>0&&!paymentConfig?.configured)} onClick={confirm}>{busy?'Updating…':current.additional_payment_paise>0?(paymentConfig?.mode==='razorpay_test'?'Pay additional fare in Test Mode':'Simulate payment & change'):'Confirm destination change'} <span>→</span></button><small>Previous QR version will be rejected.</small></div>}
    <Alert error>{error}</Alert><Alert>{note}</Alert>
  </section>
}

function TicketCard({ticket,stations,api,onUpdate,paymentConfig}) {
  return <div className="ticket-grid"><section className="ticket"><div className="ticket-top"><span>METROFLEX / DIGITAL PASS</span><Status ticket={ticket}/></div>
    <Route stations={stations} ticket={ticket}/><div className="ticket-meta"><div><span>Fare paid</span><strong>{money(ticket.paid_fare_paise)}</strong></div><div><span>Version</span><strong>{ticket.version}</strong></div><div><span>Ticket</span><strong title={ticket.id}>{shortId(ticket.id)}</strong></div></div>
    <div className="ticket-perforation"/>
    <TicketQR key={ticket.id+":"+ticket.version} ticket={ticket} api={api}/><div className="ticket-provider">{ticket.payment_provider==='razorpay_test'?'Booking paid via Razorpay Test Mode':'Booking paid via local simulator'}</div><div className="ticket-foot"><span>Expires: {timestamp(ticket.expires_at)}</span><strong>SIMULATION ONLY</strong></div></section>
    <Modify key={ticket.id} ticket={ticket} stations={stations} api={api} onUpdate={onUpdate} paymentConfig={paymentConfig}/></div>
}

function GatePanel({ticket,stations,api,onUpdate,captured,onCapture}) {
  const [direction,setDirection]=useState(ticket.status==='entered'?'exit':'entry')
  const [station,setStation]=useState(String(ticket.status==='entered'?ticket.destination_id:ticket.source_id))
  const [busy,setBusy]=useState(false),[note,setNote]=useState(''),[error,setError]=useState('')
  const [mode,setMode]=useState(captured?'captured':'current')
  const [scanned,setScanned]=useState(null)
  const selectMode=value=>{setMode(value);setError('');setNote('');setScanned(null)}
  const [route,setRoute]=useState(null)
  useEffect(()=>{
    const controller=new AbortController()
    setRoute(null)
    api('/gates/allowed-exits/'+ticket.id,{signal:controller.signal})
      .then(setRoute).catch(e=>{if(e.name!=='AbortError')setError(e.message)})
    return ()=>controller.abort()
  },[api,ticket.id,ticket.version])
  async function capture(){
    setBusy(true);setError('');setNote('')
    try{const result=await api('/tickets/'+ticket.id+'/qr-payload');onCapture({payload:result.payload,version:ticket.version});setMode('captured');setScanned(null);setNote('Captured version '+ticket.version+' for testing.')}
    catch(e){setError(e.message)}finally{setBusy(false)}
  }
  async function scan(){
    setBusy(true);setError('');setNote('')
    try {
      const payload=mode==='scan'?scanned:mode==='captured'?captured?.payload:(await api('/tickets/'+ticket.id+'/qr-payload')).payload
      if(!payload)throw new Error('Select or scan a ticket QR first.')
      const result=await api('/gates/'+direction,{method:'POST',body:{station_id:Number(station),qr_payload:payload,expected_ticket_id:ticket.id}})
      setNote(result.status==='completed'?(result.early_exit?'Early exit accepted. Journey completed; no refund.':'Exit accepted. Journey completed.'):'Entry accepted. Journey is in progress.')
      await onUpdate(ticket.id)
    }catch(e){setError(e.message);if(e.status!==401)await onUpdate(ticket.id)}finally{setBusy(false)}
  }
  return <section className="panel gate-panel"><div className="section-heading"><div><span className="kicker">VIRTUAL AFC</span><h2>Gate simulator</h2></div><Status ticket={ticket}/></div>
  <Route stations={stations} ticket={ticket}/><div className="segments"><button className={direction==='entry'?'selected':''} aria-pressed={direction==='entry'} disabled={busy} onClick={()=>{setDirection('entry');setStation(String(ticket.source_id))}}>Entry gate</button><button className={direction==='exit'?'selected':''} aria-pressed={direction==='exit'} disabled={busy} onClick={()=>{setDirection('exit');setStation(String(ticket.destination_id))}}>Exit gate</button></div>
  <StationSelect label="Virtual gate station" value={station} onChange={setStation} stations={stations} disabled={busy}/>
  {direction==='exit'&&route&&<div className="route-policy">
    <strong>{route.allowed_exit_station_ids.includes(Number(station))?'Selected station is within the permitted route':'Selected station is outside the permitted route'}</strong>
    <p>Exit at the booked destination or an intermediate stop on the planned route. Early exits are non-refundable. Other exits are rejected.</p>
    {route.route_available&&<details><summary>Show permitted exit stations ({route.allowed_exit_station_ids.length})</summary><ol>{route.planned_route.slice(1).map(s=><li key={s.id}>{s.name}</li>)}</ol></details>}
    {!route.route_available&&<p>Route unavailable; only the booked destination can be validated.</p>}
  </div>}
  <span className="field-label">QR source</span>
  <div className="segments qr-modes" role="group" aria-label="QR source">
    <button type="button" className={mode==='current'?'selected':''} aria-pressed={mode==='current'} disabled={busy} onClick={()=>selectMode('current')}>Current QR</button>
    <button type="button" className={mode==='scan'?'selected':''} aria-pressed={mode==='scan'} disabled={busy} onClick={()=>selectMode('scan')}>Scan QR</button>
    <button type="button" className={mode==='captured'?'selected':''} aria-pressed={mode==='captured'} disabled={busy||!captured} onClick={()=>selectMode('captured')}>Captured {captured?'v'+captured.version:'QR'}</button>
  </div>
  {mode==='scan'?<QRScanner decoded={Boolean(scanned)} onDecoded={setScanned} disabled={busy}/>:<div className="gate-options"><button className="button secondary" disabled={busy||!active(ticket)} onClick={capture}>{captured?'Capture new QR':'Capture current QR'}</button>{mode==='captured'&&captured&&<p className="fine">Testing captured version {captured.version}. Older versions are rejected after a destination change.</p>}</div>}
  <button className="button primary full" disabled={busy||!station||(mode==='scan'?!scanned:mode==='captured'?!captured:!active(ticket))} onClick={scan}>{busy?'Validating…':mode==='scan'?'Validate scanned '+direction:'Simulate '+direction} <span>→</span></button>
  <Alert error>{error}</Alert><Alert>{note}</Alert><p className="fine">Owner-authenticated simulation. No physical gate is connected. No refunds are issued.</p></section>
}

function Events({ticket,stations,api,revision}){
  const [data,setData]=useState({changes:[],events:[]}),[error,setError]=useState('')
  useEffect(()=>{
    const controller=new AbortController()
    setError('')
    Promise.all([api('/tickets/'+ticket.id+'/modifications',{signal:controller.signal}),api('/gates/events?limit=100',{signal:controller.signal})])
      .then(([changes,events])=>setData({changes,events:events.filter(e=>e.ticket_id===ticket.id)}))
      .catch(e=>{if(e.name!=='AbortError')setError(e.message)})
    return ()=>controller.abort()
  },[api,ticket.id,ticket.version,ticket.status,revision])
  return <section className="panel timeline"><div className="section-heading"><div><span className="kicker">AUDIT HISTORY</span><h2>Journey activity</h2></div></div><Alert error>{error}</Alert>
    {data.changes.length===0&&data.events.length===0?<p className="muted">No gate or modification activity recorded yet.</p>:<div className="event-list">{[...data.changes.map(c=>({id:c.id,title:'Destination updated to '+stationName(stations,c.new_destination_id),detail:'Version '+c.previous_version+' → '+c.new_version+' · '+money(c.additional_payment_paise)+' additional',created_at:c.created_at,accepted:true})),...data.events.map(e=>({id:e.id,title:e.direction+' '+e.decision+' · '+stationName(stations,e.station_id),detail:e.reason.replaceAll('_',' '),created_at:e.created_at,accepted:e.decision==='accepted'}))].sort((a,b)=>new Date(b.created_at)-new Date(a.created_at)).map(e=><div key={e.id} className="event"><i className={e.accepted?'ok':'bad'}/><div><strong>{e.title}</strong><span>{e.detail}</span><small>{timestamp(e.created_at)}</small></div></div>)}</div>}
    </section>
}

function TicketList({tickets,stations,onSelect,selectedId}){
  return <section className="panel journey-list"><div className="section-heading"><div><span className="kicker">YOUR BOOKINGS</span><h2>My journeys</h2></div><span className="count">{tickets.length}</span></div>
  {tickets.length===0?<div className="empty"><span className="round-icon">↗</span><strong>No journeys yet</strong><p>Book your first demonstration ticket to get started.</p></div>:<div className="ticket-rows">{tickets.map(t=><button key={t.id} onClick={()=>onSelect(t.id)} className={'ticket-row '+(selectedId===t.id?'chosen':'')}><div><strong>{stationName(stations,t.source_id)} → {stationName(stations,t.destination_id)}</strong><span>{shortId(t.id)} · {timestamp(t.issued_at)}</span><Status ticket={t}/></div><div className="row-price">{money(t.paid_fare_paise)}<span>→</span></div></button>)}</div>}</section>
}
function Workspace({session,onLogout}) {
  const [stations,setStations]=useState([]),[tickets,setTickets]=useState([]),[view,setView]=useState('book'),[selectedId,setSelectedId]=useState('')
  const [error,setError]=useState(''),[note,setNote]=useState(''),[loading,setLoading]=useState(true)
  const [revalidating,setRevalidating]=useState(false),[refreshFailed,setRefreshFailed]=useState(false)
  const loadedOnce=useRef(false)
  const [captures,setCaptures]=useState({}),[auditRevision,setAuditRevision]=useState(0)
  const [paymentConfig,setPaymentConfig]=useState(null)
  const [activityTab,setActivityTab]=useState('inbox'),[receiptFilter,setReceiptFilter]=useState(null)
  const [bookingPreset,setBookingPreset]=useState(null),[plannerPreset,setPlannerPreset]=useState(null),[plannerContext,setPlannerContext]=useState(null)
  const connectionRevision=useConnectionRevision()
  const [verifiedConnection,setVerifiedConnection]=useState(connectionRevision)
  const awaitingVerification=loadedOnce.current&&verifiedConnection!==connectionRevision
  const api=useMemo(()=>makeClient(session.token,()=>onLogout('Session expired. Sign in again.')),[session.token,onLogout,connectionRevision])
  const notifications=usePassengerNotifications(api,auditRevision)
  const knownTickets=useMemo(()=>new Set(tickets.map(t=>t.id)),[tickets])
  const refresh=useCallback(async(id)=>{
    try {
      const data=await api('/tickets?limit=100')
      setTickets(data);setAuditRevision(n=>n+1); if(id)setSelectedId(id)
    }catch(e){setError(e.message)}
  },[api])
  const load=useCallback(async()=>{
    const recheck=loadedOnce.current
    if(recheck)setRevalidating(true);else setLoading(true)
    setRefreshFailed(false);setError('')
    try{
      const [s,t]=await Promise.all([api('/stations'),api('/tickets?limit=100')])
      setStations(s);setTickets(t);loadedOnce.current=true
      try{setPaymentConfig(await api('/payments/config'))}catch(e){setPaymentConfig({mode:'invalid',configured:false});setError('Payment configuration unavailable. Check the Phase 14 payment router and database migration.')}
      setVerifiedConnection(connectionRevision)
    }catch(e){setError(e.message);if(recheck)setRefreshFailed(true)}
    finally{setLoading(false);setRevalidating(false)}
  },[api,connectionRevision])
  useEffect(()=>{load()},[load])
  const selected=tickets.find(t=>t.id===selectedId)||tickets.find(active)||tickets[0]
  function select(id){setSelectedId(id);setView('journeys')}
  function showActivity(tab='inbox',ticketId=null){setActivityTab(tab);setReceiptFilter(ticketId);setView('activity');setNote('')}
  function showNetwork(preset=null,context=null){setPlannerPreset(preset);setPlannerContext(context);setView('network');setNote('')}
  function usePlannedRoute(preset){setBookingPreset(preset);setPlannerContext(null);setView('book');setNote('Route selected. Review the fare before booking.')}
  function booked(ticket){setBookingPreset(null);setTickets(old=>[ticket,...old.filter(t=>t.id!==ticket.id)]);setSelectedId(ticket.id);setView('journeys');setNote('Ticket booked successfully. '+(ticket.payment_provider==='razorpay_test'?'Test payment verified.':'Simulated payment confirmed.'));refresh(ticket.id)}
  function navigate(key){if(key==='network')showNetwork();else if(key==='activity')showActivity();else{setView(key);setNote('')}}
  const name=session.profile.full_name.split(' ')[0]
  return <div className="workspace"><aside className="sidebar"><Brand/><nav aria-label="Primary navigation">{passengerNavigation.map(([key,label,icon])=><button key={key} type="button" aria-current={view===key?'page':undefined} className={view===key?'nav-active':''} onClick={()=>navigate(key)}><span className="nav-icon" aria-hidden="true"><NavIcon name={icon}/></span>{label}{key==='activity'&&notifications.summary.unread_count>0&&<span className="pa-nav-count" aria-label={notifications.summary.unread_count+' unread notifications'}>{countBadge(notifications.summary.unread_count)}</span>}{view===key&&<i/>}</button>)}</nav><div className="sidebar-bottom"><div className="demo-block"><span className="demo-dot"/> Prototype system<small>Simulated fares and gates</small></div><button className="logout" onClick={()=>onLogout('')}>Sign out <span>↗</span></button></div></aside>
    <MobileNav view={view} onNavigate={navigate} unread={notifications.summary.unread_count}/>
    <main className="main"><header className="header"><div><p className="eyebrow">METROFLEX / PASSENGER PORTAL</p><h1>{view==='book'?'Hello, '+name+'.':view==='journeys'?'Your journeys.':view==='payments'?'Payments.':view==='network'?'Network & routes.':view==='activity'?'Notifications & receipts.':'Gate simulator.'}</h1><p>{view==='book'?'Start a journey or manage an active pass.':view==='journeys'?'Your tickets, destination changes and activity.':view==='payments'?'Resume and verify sandbox payments.':view==='network'?'Explore the modeled network and choose a journey.':view==='activity'?'Stay up to date with your journeys and demo fare records.':'Test entry and exit against your signed ticket.'}</p></div><div className="profile"><span>{name.slice(0,1).toUpperCase()}</span><div><strong>{session.profile.full_name}</strong><small>Passenger</small></div></div></header>
    <Alert error>{error}</Alert><Alert>{note}</Alert>
    {loading?<section className="panel"><p>Connecting to MetroFlex backend…</p></section>:stations.length===0?<section className="panel"><p>Station data unavailable.</p><button className="button secondary" onClick={load}>Retry connection</button></section>:<>
      {(revalidating||awaitingVerification)&&!refreshFailed&&<section className="panel" role="status">Refreshing live journey and payment details…</section>}
      {refreshFailed&&<section className="panel"><p className="muted">Current ticket information could not be verified.</p><button className="button secondary" onClick={load}>Retry live refresh</button></section>}
      <div className={revalidating||refreshFailed||awaitingVerification?'pwa-refresh-hidden':''} inert={revalidating||refreshFailed||awaitingVerification?true:undefined}>
      {view==='book'&&<div className="dashboard-grid"><Booking stations={stations} api={api} onBooked={booked} paymentConfig={paymentConfig} preset={bookingPreset} onPreview={preset=>{setBookingPreset(preset);showNetwork(preset)}}/><div className="dashboard-side"><section className="summary"><span className="kicker">JOURNEY OVERVIEW</span><h2>{tickets.filter(active).length} active {tickets.filter(active).length===1?'pass':'passes'}</h2><p>Track, adjust or validate your active tickets.</p><button className="button light" onClick={()=>setView('journeys')}>View my journeys →</button></section><TicketList tickets={tickets.slice(0,4)} stations={stations} onSelect={select} selectedId={selected?.id}/></div></div>}
      {view==='journeys'&&<><div className="journey-layout"><TicketList tickets={tickets} stations={stations} onSelect={select} selectedId={selected?.id}/>{selected?<div><TicketCard ticket={selected} stations={stations} api={api} onUpdate={refresh} paymentConfig={paymentConfig}/><div className="np-ticket-links"><button className="button secondary" onClick={()=>showNetwork({source:String(selected.source_id),destination:String(selected.destination_id),type:selected.fare_type},selected)} >View booked route ↗</button><button className="button secondary" onClick={()=>showActivity('receipts',selected.id)}>Fare receipts ↓</button><button className="button secondary gate-link" onClick={()=>setView('gate')}>Open virtual gate simulator →</button></div><Events ticket={selected} stations={stations} api={api} revision={auditRevision}/></div>:<section className="panel empty"><h2>Book your first journey.</h2><button className="button primary" onClick={()=>setView('book')}>Book ticket →</button></section>}</div></>}
      {view==='activity'&&<PassengerActivity api={api} notificationState={notifications} tab={activityTab} onTab={setActivityTab} ticketFilter={receiptFilter} onClear={()=>setReceiptFilter(null)} knownTickets={knownTickets} onTicket={select}/>}
      {view==='network'&&<NetworkPlanner initial={plannerPreset} context={plannerContext} onBook={usePlannedRoute} onBack={()=>setView('journeys')}/>}
      {view==='payments'&&<PaymentsPanel api={api} config={paymentConfig} stations={stations} onRefresh={refresh} onTicket={select}/>}
      {view==='gate'&&<div className="journey-layout"><TicketList tickets={tickets} stations={stations} selectedId={selected?.id} onSelect={id=>setSelectedId(id)}/>{selected?<div><GatePanel key={selected.id} ticket={selected} stations={stations} api={api} onUpdate={refresh} captured={captures[selected.id]} onCapture={value=>setCaptures(old=>({...old,[selected.id]:value}))}/><Events ticket={selected} stations={stations} api={api} revision={auditRevision}/></div>:<section className="panel empty">Book a ticket before using the gate simulator.</section>}</div>}
    </div></>}<footer className="main-footer">MetroFlex — independent student prototype. Not affiliated with CMRL. No real payments or valid transit tickets.</footer></main></div>
}
function App(){
  const [session,setSession]=useState(null),[notice,setNotice]=useState('')
  const logout=useCallback(message=>{setSession(null);setNotice(message||'')},[])
  return session?<Workspace session={session} onLogout={logout}/>:<Auth notice={notice} onLogin={data=>{setNotice('');setSession(data)}}/>
}
createRoot(document.getElementById('root')).render(<PwaShell>{/^\/admin\/?$/.test(window.location.pathname)?<AdminApp/>:<App/>}</PwaShell>)
