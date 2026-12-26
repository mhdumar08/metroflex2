import React,{useState,useEffect,useCallback,useRef} from 'react'
import {money,shortId} from './api.js'
import {notificationKind,providerName,dateIST,downloadReceipt} from './notificationUtils.js'
import './activity.css'

// Poll only while a passenger is signed in. Each sync is owner-scoped and
// idempotent, so navigation, concurrent tabs and retries cannot duplicate events.
export function usePassengerNotifications(api,auditRevision){
  const [summary,setSummary]=useState({unread_count:0,more_to_sync:false})
  const [revision,setRevision]=useState(0),[syncError,setSyncError]=useState(''),[syncing,setSyncing]=useState(false)
  const latest=useRef(null),previous=useRef(null)
  const sync=useCallback(async()=>{
    latest.current?.abort()
    const controller=new AbortController();latest.current=controller
    setSyncing(true);setSyncError('')
    try{
      const result=await api('/notifications/sync',{method:'POST',signal:controller.signal})
      if(!controller.signal.aborted){const old=previous.current;previous.current=result;setSummary(result);if(!old||result.inserted>0||old.unread_count!==result.unread_count)setRevision(v=>v+1)}
    }catch(e){
      if(!controller.signal.aborted)setSyncError(e.status===404?'Phase 17 notification API is not registered. Check backend/main.py.':e.message)
    }finally{
      if(!controller.signal.aborted)setSyncing(false)
    }
  },[api])
  useEffect(()=>{
    sync()
    const timer=setInterval(sync,30000)
    return ()=>{clearInterval(timer);latest.current?.abort()}
  },[sync])
  useEffect(()=>{if(auditRevision>0)sync()},[auditRevision,sync])
  return {summary,revision,sync,syncing,syncError}
}
function ErrorNotice({message}){return message?<div className="alert error" role="alert">{message}</div>:null}
function PageControls({offset,more,onPage,loading}){
  return <div className="pa-pages"><button className="button secondary" disabled={offset===0||loading} onClick={()=>onPage(Math.max(0,offset-20))}>← Previous</button><span>Page {offset/20+1}</span><button className="button secondary" disabled={!more||loading} onClick={()=>onPage(offset+20)}>Next →</button></div>
}
function ReadableDate({value}){return <time dateTime={value}>{dateIST(value)}</time>}
function DownloadButton({api,id,onError}){
  const [busy,setBusy]=useState(false)
  async function download(){
    if(busy)return
    setBusy(true);onError('')
    try{await downloadReceipt(api,id)}
    catch(e){onError(e.message)}
    finally{setBusy(false)}
  }
  return <button className="button secondary pa-download" disabled={busy} onClick={download}>{busy?'Preparing…':'Download PDF'} <span aria-hidden="true">↓</span></button>
}
function Inbox({api,notificationState,knownTickets,onTicket}){
  const [unreadOnly,setUnreadOnly]=useState(false),[offset,setOffset]=useState(0)
  const [data,setData]=useState(null),[error,setError]=useState(''),[actionError,setActionError]=useState(''),[loading,setLoading]=useState(true)
  const [marking,setMarking]=useState(''),[refresh,setRefresh]=useState(0)
  useEffect(()=>{
    const controller=new AbortController()
    setLoading(true);setError('')
    api('/notifications?'+new URLSearchParams({unread_only:String(unreadOnly),limit:'20',offset:String(offset)}),{signal:controller.signal})
      .then(r=>{if(!controller.signal.aborted){setData(r);if(r.items.length===0&&offset>0)setOffset(o=>Math.max(0,o-20))}})
      .catch(e=>{if(!controller.signal.aborted){setData(null);setError(e.message)}})
      .finally(()=>{if(!controller.signal.aborted)setLoading(false)})
    return ()=>controller.abort()
  },[api,unreadOnly,offset,notificationState.revision,refresh])
  async function mark(id){
    if(marking)return
    setActionError('');setMarking(id||'all')
    try{
      await api(id?'/notifications/'+id+'/read':'/notifications/read-all',{method:'POST'})
      if(!id)setOffset(0)
      setRefresh(n=>n+1)
      await notificationState.sync()
    }catch(e){setActionError(e.message)}
    finally{setMarking('')}
  }
  const unread=notificationState.summary.unread_count
  return <section className="panel pa-panel">
    <div className="pa-panel-head"><div><h2>Notification centre</h2><p>Committed booking, payment, destination and gate activity. Last 90 days.</p></div><button className="button secondary" disabled={notificationState.syncing} onClick={notificationState.sync}>{notificationState.syncing?'Checking…':'Check now ↻'}</button></div>
    <div className="pa-inbox-toolbar"><div className="pa-filter" role="group" aria-label="Notification filter">
      <button aria-pressed={!unreadOnly} onClick={()=>{setUnreadOnly(false);setOffset(0)}}>All activity</button><button aria-pressed={unreadOnly} onClick={()=>{setUnreadOnly(true);setOffset(0)}}>Unread ({unread})</button>
      </div><button className="button secondary pa-mark-all" disabled={!unread||Boolean(marking)} onClick={()=>mark(null)}>{marking==='all'?'Marking…':'Mark all read'}</button></div>
    {notificationState.summary.more_to_sync&&<div className="pa-info">More historical activity is available. Further checks will add it to your inbox.</div>}
    <ErrorNotice message={notificationState.syncError}/><ErrorNotice message={error}/><ErrorNotice message={actionError}/>
    {loading?<p className="pa-empty" role="status">Loading notifications…</p>:data?.items.length?<div className="pa-notification-list">
      {data.items.map(n=>{const info=notificationKind(n.kind);return <article key={n.id} className={'pa-notification '+(!n.read_at?'pa-unread':'')}>
        <div className={'pa-event-icon pa-'+info.tone} aria-hidden="true">{info.icon}</div>
        <div className="pa-event-body"><div className="pa-event-heading"><strong>{n.title}</strong>{!n.read_at&&<span className="pa-new-dot" aria-label="Unread" title="Unread"/>}<ReadableDate value={n.occurred_at}/></div>
          <p>{n.message}</p><div className="pa-ticket-ref">Ticket {shortId(n.ticket_id)}</div>
          <div className="pa-row-actions">{knownTickets.has(n.ticket_id)&&<button className="text-button" onClick={()=>onTicket(n.ticket_id)}>View ticket</button>}{n.payment_id&&<DownloadButton api={api} id={n.payment_id} onError={setActionError}/>}
          {!n.read_at&&<button className="button secondary pa-mark-read" disabled={Boolean(marking)} onClick={()=>mark(n.id)}>{marking===n.id?'Marking…':'Mark read'}</button>}</div></div>
        </article>})}
      </div>:!error?<div className="pa-empty"><strong>{unreadOnly?'You’re all caught up.':'No notifications yet.'}</strong><p>{unreadOnly?'No unread items in the selected period.':'Book or modify a demo ticket, or complete a virtual journey. New records appear after a check.'}</p></div>:null}
    <PageControls offset={offset} more={data?.has_more} onPage={setOffset} loading={loading}/>
    <p className="pa-fine">In-app alerts check for new activity about every 30 seconds while signed in. Deadline alerts are generated during checks, not delivered by SMS, email or background push.</p>
  </section>
}
function ReceiptList({api,ticketFilter,onClear,knownTickets,onTicket,revision}){
  const [offset,setOffset]=useState(0),[data,setData]=useState(null),[error,setError]=useState(''),[downloadError,setDownloadError]=useState(''),[loading,setLoading]=useState(true)
  useEffect(()=>{setOffset(0)},[ticketFilter])
  useEffect(()=>{
    const controller=new AbortController();setLoading(true);setError('')
    const query=new URLSearchParams({limit:'20',offset:String(offset)})
    if(ticketFilter)query.set('ticket_id',ticketFilter)
    api('/receipts?'+query,{signal:controller.signal}).then(r=>{if(!controller.signal.aborted)setData(r)})
      .catch(e=>{if(!controller.signal.aborted){setData(null);setError(e.message)}})
      .finally(()=>{if(!controller.signal.aborted)setLoading(false)})
    return ()=>controller.abort()
  },[api,ticketFilter,offset,revision])
  return <section className="panel pa-panel">
    <div className="pa-panel-head"><div><h2>Digital receipts</h2><p>Download one PDF for each successful booking or additional-fare payment.</p></div></div>
    <div className="pa-info"><strong>Demonstration only.</strong> Receipts document local simulator or Razorpay Test Mode ledger entries, not real money or official CMRL travel.</div>
    {ticketFilter&&<div className="pa-ticket-filter"><span>Viewing receipts for ticket <b>{shortId(ticketFilter)}</b></span><button className="text-button" onClick={onClear}>Show all receipts</button></div>}
    <ErrorNotice message={error}/><ErrorNotice message={downloadError}/>
    {loading?<p className="pa-empty" role="status">Loading receipts…</p>:data?.items.length?<div className="pa-receipt-list">
      {data.items.map(r=><article key={r.id} className="pa-receipt"><div className="pa-receipt-main"><div className="pa-receipt-title"><span className="pa-event-icon pa-positive" aria-hidden="true">▤</span><div><strong>{r.kind==='booking'?'Booking receipt':'Additional fare receipt'}</strong><small><ReadableDate value={r.recorded_at}/></small></div></div><strong className="pa-receipt-amount">{money(r.amount_paise)}</strong></div>
      <div className="pa-receipt-route"><span>{r.kind==='booking'?'Original booking':r.route_snapshot_available?'Destination change':'Historical route unavailable'}</span><strong>{r.kind==='adjustment'&&r.previous_destination?r.previous_destination+' → '+r.destination:r.destination?r.source+' → '+r.destination:r.source}</strong></div>
      <div className="pa-receipt-meta"><span className="pa-provider">{providerName(r.provider)}</span><span>Ticket {shortId(r.ticket_id)}{r.ticket_version?' · v'+r.ticket_version:''}</span><span title={r.id}>Ref {shortId(r.id)}</span></div>
      <div className="pa-row-actions">{knownTickets.has(r.ticket_id)&&<button className="text-button" onClick={()=>onTicket(r.ticket_id)}>View ticket</button>}<DownloadButton api={api} id={r.id} onError={setDownloadError}/></div></article>)}</div>:!error?<div className="pa-empty"><strong>No eligible receipts.</strong><p>Only successful booking and additional-fare ledger entries have a receipt. Pending, failed and review orders do not.</p></div>:null}
    <PageControls offset={offset} more={data?.has_more} onPage={setOffset} loading={loading}/>
    <p className="pa-fine">Each receipt describes the original payment event, not the current balance or current ticket destination. Historical refunds are not issued or processed here.</p>
  </section>
}
export default function PassengerActivity({api,notificationState,tab,onTab,ticketFilter,onClear,knownTickets,onTicket}){
  return <div className="pa-layout"><div className="pa-tabs" role="group" aria-label="Passenger activity section">
    <button className={tab==='inbox'?'active':''} aria-pressed={tab==='inbox'} onClick={()=>onTab('inbox')}>Notifications <span>{notificationState.summary.unread_count}</span></button>
    <button className={tab==='receipts'?'active':''} aria-pressed={tab==='receipts'} onClick={()=>onTab('receipts')}>Digital receipts</button></div>
    {tab==='inbox'?<Inbox api={api} notificationState={notificationState} knownTickets={knownTickets} onTicket={onTicket}/>:
      <ReceiptList api={api} ticketFilter={ticketFilter} onClear={onClear} knownTickets={knownTickets} onTicket={onTicket} revision={notificationState.revision}/>}
  </div>
}
