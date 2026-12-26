import React,{useState,useEffect,useMemo,useCallback} from 'react'
import {makeClient,money,shortId} from './api.js'
import {todayIST,quickRange,rangeError,rangeQuery,number,dateLabel,timeLabel,label,providerLabel,downloadDailyCsv} from './adminUtils.js'
import './admin.css'
import SecurityPanel from './SecurityPanel.jsx'
import {useConnectionRevision} from './PwaShell.jsx'

const publicAdmin=makeClient()
const categories=[['tickets','Tickets'],['payments','Fare ledger'],['modifications','Changes'],['gates','Gate events'],['orders','Test orders']]
const signedMoney=paise=>paise<0?'−'+money(-paise):money(paise)
function AdminBrand(){return <div className="ad-brand"><span className="ad-brand-icon">M</span><span><strong>metroflex<span>.</span></strong><small>Operations console</small></span></div>}
function Notice({children,error=false}){return children?<div role={error?'alert':'status'} className={'ad-notice '+(error?'ad-danger':'')}>{children}</div>:null}
function Status({value}){return <span className={'ad-status ad-status-'+String(value).replaceAll('_','-')}>{label(value)}</span>}
function Ref({id}){return id?<code className="ad-ref" title={id}>{shortId(id)}</code>:'—'}
function AdminLogin({onLogin,notice}){
  const [email,setEmail]=useState(''),[password,setPassword]=useState(''),[busy,setBusy]=useState(false),[error,setError]=useState('')
  async function login(event){
    event.preventDefault();if(busy)return;setBusy(true);setError('')
    try{
      const auth=await publicAdmin('/admin/login',{method:'POST',body:{email,password}})
      const profile=await makeClient(auth.access_token)('/admin/me')
      setPassword('');onLogin({token:auth.access_token,profile})
    }catch(e){setError(e.message)}finally{setBusy(false)}
  }
  return <div className="ad-login-shell">
    <section className="ad-login-story"><AdminBrand/><div><p className="ad-kicker">METROFLEX · DEMONSTRATION</p><h1>Every journey.<br/><em>Accounted for.</em></h1><p>Monitor fare collections, flexible destinations, virtual gates and payment verification in one place.</p></div><small>Read-only operations console · Not affiliated with CMRL</small></section>
    <section className="ad-login-side"><form className="ad-login-form" onSubmit={login}>
      <a href="/" className="ad-link">← Passenger portal</a>
      <h2>Admin sign in</h2><p className="ad-muted">Use the administrator account created from your local terminal.</p>
      <Notice error>{error||notice}</Notice>
      <label>Admin email<input type="email" autoComplete="username" value={email} onChange={e=>setEmail(e.target.value)} required/></label>
      <label>Password<input type="password" autoComplete="current-password" value={password} onChange={e=>setPassword(e.target.value)} required maxLength={128}/></label>
      <button className="ad-button ad-primary" disabled={busy}>{busy?'Signing in…':'Sign in to operations'} <span>→</span></button>
      <p className="ad-fine">Passenger credentials do not grant administrator access.</p>
    </form></section>
  </div>
}
function Metric({label,value,note,accent}){
  return <article className={'ad-card ad-metric '+(accent?'ad-metric-accent':'')}><span>{label}</span><strong>{value}</strong><small>{note}</small></article>
}
function Breakdown({title,provider,accent}){
  return <section className="ad-card ad-provider"><div className="ad-section-top"><h3><i className={'ad-dot '+accent}/>{title}</h3><span className="ad-test-label">DEMO</span></div><strong>{signedMoney(provider.net_paise)}</strong><p className="ad-muted">Net demo collections</p><div className="ad-provider-rows">
    <div><span>Bookings</span><b>{money(provider.booking_paise)}</b></div>
    <div><span>Destination top-ups</span><b>{money(provider.topup_paise)}</b></div>
    <div><span>Historical refunds</span><b>{money(provider.refund_paise)}</b></div>
    <div><span>Successful collection entries</span><b>{number(provider.successful_collections)}</b></div>
  </div></section>
}
function DailyChart({daily,range}){
  const [showData,setShowData]=useState(false)
  const peak=Math.max(0,...daily.map(d=>d.simulated_gross_paise+d.razorpay_test_gross_paise))
  const max=Math.max(100,Math.ceil(peak/100)*100)
  return <section className="ad-card ad-chart">
    <div className="ad-section-top"><div><h3>Daily gross collections</h3><p className="ad-muted">Successful fare bookings and top-ups, grouped by payment date (IST).</p></div><button className="ad-button ad-secondary ad-small" onClick={()=>downloadDailyCsv(daily,range)}>Export CSV ↓</button></div>
    <div className="ad-legend"><span><i className="ad-dot ad-sim"/> Local simulator</span><span><i className="ad-dot ad-test"/> Razorpay test</span></div>
    {peak===0?<div className="ad-empty">No successful fare collections in this period.</div>:<div className="ad-chart-layout">
      <div className="ad-chart-axis"><span>{money(max)}</span><span>{money(Math.round(max/2))}</span><span>₹0</span></div>
      <div className="ad-chart-scroll"><div className="ad-chart-columns" style={{minWidth:Math.max(daily.length*37,260)}} role="img" aria-label="Daily stacked bars for local simulated and Razorpay test gross collections">
        {daily.map(d=><div className="ad-chart-col" key={d.date} title={dateLabel(d.date)+': simulator '+money(d.simulated_gross_paise)+', Razorpay test '+money(d.razorpay_test_gross_paise)}>
          <div className="ad-bar-track"><div className="ad-bar-stack" style={{height:((d.simulated_gross_paise+d.razorpay_test_gross_paise)/max*100)+'%'}}>
            <div className="ad-bar-test" style={{flex:d.razorpay_test_gross_paise}}/><div className="ad-bar-sim" style={{flex:d.simulated_gross_paise}}/>
          </div></div><span>{dateLabel(d.date)}</span></div>)}
      </div></div>
    </div>}
    <button className="ad-text-button" type="button" aria-expanded={showData} onClick={()=>setShowData(v=>!v)}>{showData?'Hide daily data':'Show exact daily data'}</button>
    {showData&&<div className="ad-table-scroll"><table className="ad-table"><thead><tr><th>Date (IST)</th><th>Simulated</th><th>Razorpay test</th><th>Tickets</th><th>Changes</th><th>Rejected scans</th></tr></thead><tbody>{daily.map(d=><tr key={d.date}><td>{dateLabel(d.date)}</td><td>{money(d.simulated_gross_paise)}</td><td>{money(d.razorpay_test_gross_paise)}</td><td>{number(d.bookings)}</td><td>{number(d.modifications)}</td><td>{number(d.rejected_scans)}</td></tr>)}</tbody></table></div>}
  </section>
}
function Routes({routes}){
  const max=Math.max(1,...routes.map(r=>r.count))
  return <section className="ad-card"><h3>Most-booked routes</h3><p className="ad-muted">By original booking destination, not later changes.</p>
    {routes.length===0?<div className="ad-empty">No route bookings in this period.</div>:<div className="ad-route-list">{routes.map((r,i)=><div key={r.source+'|'+r.destination+'|'+i}><div className="ad-route-head"><span>{r.source} → {r.destination}</span><b>{number(r.count)}</b></div><div className="ad-route-track"><i style={{width:(r.count/max*100)+'%'}}/></div></div>)}</div>}
  </section>
}
function GateSummary({flow,reasons}){
  return <section className="ad-card"><div className="ad-section-top"><div><h3>Virtual gate performance</h3><p className="ad-muted">Recorded scans in the selected period.</p></div><div className="ad-gate-rate">{flow.acceptance_rate===null?'—':flow.acceptance_rate+'%'}<small>Accepted</small></div></div>
    <div className="ad-gate-track" aria-label="Accepted and rejected scan ratio"><i style={{flex:flow.accepted_scans||0}}/><b style={{flex:flow.rejected_scans||0}}/></div>
    <div className="ad-two-by-two"><div><span>Accepted entries</span><strong>{number(flow.accepted_entries)}</strong></div><div><span>Accepted exits</span><strong>{number(flow.accepted_exits)}</strong></div><div><span>Early exits (subset of exits)</span><strong>{number(flow.early_exits)}</strong></div><div><span>Rejected scans</span><strong className="ad-red">{number(flow.rejected_scans)}</strong></div></div>
    {reasons.length>0&&<div className="ad-reasons"><h4>Top rejection reasons</h4>{reasons.map(r=><div key={r.reason}><span>{label(r.reason)}</span><b>{number(r.count)}</b></div>)}</div>}
    <p className="ad-fine">Only recorded gate events are counted; some invalid QR or authentication attempts are rejected before an event is recorded.</p>
  </section>
}
function Snapshot({current,asOf}){
  return <section className="ad-card"><div className="ad-section-top"><div><h3>Ticket state now</h3><p className="ad-muted">All tickets, independent of date filter.</p></div><strong className="ad-big">{number(current.active)} <small>active</small></strong></div>
    <div className="ad-provider-rows">{[['Ready to enter','ready'],['In journey','in_journey'],['Completed','completed'],['Time limit / invalid state','time_limit_or_invalid'],['Cancelled','cancelled'],['Registered passengers','registered_passengers']].map(([text,key])=><div key={key}><span>{text}</span><b>{number(current[key])}</b></div>)}</div><p className="ad-fine">As of {timeLabel(asOf)} IST</p>
  </section>
}
function ModificationSummary({summary,orders,onOrders}){
  return <section className="ad-card"><h3>Destination changes</h3><div className="ad-provider-rows">
    <div><span>Paid changes</span><b>{number(summary.paid_changes)}</b></div><div><span>No additional fare</span><b>{number(summary.free_changes)}</b></div>
    <div><span>Additional fare recorded</span><b>{money(summary.additional_fare_paise)}</b></div>
    <div><span>Historical recorded refunds</span><b>{money(summary.historical_refund_paise)}</b></div>
    <div><span>Historical refund-review amounts</span><b>{money(summary.historical_refund_review_paise)}</b></div>
    </div><p className="ad-fine">Current policy: no passenger refunds. Earlier ledger records remain intact.</p>
    <div className="ad-review"><div><strong>Test orders requiring review</strong><p className="ad-muted">{number(orders.all_time_review)} across all dates · not counted as collections</p></div><button className="ad-button ad-secondary ad-small" onClick={onOrders}>View orders →</button></div>
    <p className="ad-fine">Orders created within range: {number(orders.ready)} waiting · {number(orders.applied)} applied · {number(orders.stale)} stale · {number(orders.review)} review · {number(orders.creating)} creating.</p>
  </section>
}
function Overview({data,range,onOrders}){
  const c=data.collections,f=data.flow
  return <>
    <div className="ad-metrics">
      <Metric label="Gross demo collections" value={money(c.gross_paise)} note="Successful bookings + top-ups" accent/>
      <Metric label="Tickets issued" value={number(f.bookings)} note="Selected date range"/>
      <Metric label="Destination changes" value={number(f.modifications)} note={number(data.modification_summary.free_changes)+' without additional fare'}/>
      <Metric label="Recorded gate scans" value={number(f.recorded_scans)} note={number(f.rejected_scans)+' rejected'}/>
    </div>
    <div className="ad-provider-grid">
      <Breakdown title="Local simulator" provider={data.providers.simulated} accent="ad-sim"/>
      <Breakdown title="Razorpay test" provider={data.providers.razorpay_test} accent="ad-test"/>
    </div>
    <DailyChart daily={data.daily} range={range}/>
    <div className="ad-split"><Routes routes={data.top_routes}/><GateSummary flow={f} reasons={data.rejection_reasons}/></div>
    <div className="ad-split"><Snapshot current={data.current} asOf={data.as_of}/><ModificationSummary summary={data.modification_summary} orders={data.gateway_orders} onOrders={onOrders}/></div>
  </>
}
const columns={
  tickets:[['Time (IST)',r=>timeLabel(r.time)],['Ticket',r=><Ref id={r.id}/>],['Original route',r=>r.source+' → '+r.original_destination],['Current destination',r=>r.destination],['Paid fare',r=>money(r.paid_fare_paise)],['Booking provider',r=>providerLabel(r.provider)],['Version',r=>r.version],['Status',r=><Status value={r.status}/>]],
  payments:[['Time (IST)',r=>timeLabel(r.time)],['Payment',r=><Ref id={r.id}/>],['Ticket',r=><Ref id={r.ticket_id}/>],['Kind',r=>label(r.kind)],['Provider',r=>providerLabel(r.provider)],['Amount',r=>signedMoney(r.kind==='refund'?-r.amount_paise:r.amount_paise)],['Status',r=><Status value={r.status}/>]],
  modifications:[['Time (IST)',r=>timeLabel(r.time)],['Ticket',r=><Ref id={r.ticket_id}/>],['Change',r=>r.previous_destination+' → '+r.new_destination],['Additional fare',r=>money(r.additional_payment_paise)],['Historical refund',r=>money(r.historical_refund_paise)],['Paid after',r=>money(r.paid_after_paise)],['Version',r=>r.previous_version+' → '+r.new_version]],
  gates:[['Time (IST)',r=>timeLabel(r.time)],['Ticket',r=><Ref id={r.ticket_id}/>],['Station',r=>r.station],['Direction',r=>label(r.direction)],['Decision',r=><Status value={r.status}/>],['Reason',r=>label(r.reason)],['QR version',r=>r.version]],
  orders:[['Created (IST)',r=>timeLabel(r.time)],['Order ref',r=><Ref id={r.id}/>],['Route',r=>r.source+' → '+r.destination],['Purpose',r=>label(r.purpose)],['Expected test amount',r=>money(r.amount_paise)],['Status',r=><Status value={r.status}/>],['Provider order ID',r=>r.provider_order_id||'—'],['Provider payment ID',r=>r.provider_payment_id||'—'],['Reason',r=>label(r.reason)]],
}
function Activity({api,range,category,setCategory,refresh,offset,setOffset}){
  const [data,setData]=useState(null),[error,setError]=useState(''),[loading,setLoading]=useState(true)
  const limit=20
  useEffect(()=>{
    const controller=new AbortController();setLoading(true);setError('');setData(null)
    const query=rangeQuery(range);query.set('limit',limit);query.set('offset',offset)
    api('/admin/activity/'+category+'?'+query,{signal:controller.signal}).then(result=>{if(!controller.signal.aborted)setData(result)})
      .catch(e=>{if(e.name!=='AbortError'&&!controller.signal.aborted)setError(e.message)})
      .finally(()=>{if(!controller.signal.aborted)setLoading(false)})
    return()=>controller.abort()
  },[api,range,category,offset,refresh])
  const specs=columns[category]
  return <section className="ad-card ad-activity">
    <div className="ad-tabs" role="group" aria-label="Activity category">{categories.map(([key,title])=><button key={key} aria-pressed={category===key} className={category===key?'active':''} onClick={()=>{setOffset(0);setCategory(key)}}>{title}</button>)}</div>
    <p className="ad-muted">{category==='orders'?'Test provider orders are not revenue. Review amounts are expected amounts, not verified collections.':category==='tickets'?'Tickets issued in this period, with their current status and destination.':category==='payments'?'Fare ledger records, including historical, failed or pending entries. Revenue counts only succeeded collections.':category==='modifications'?'Immutable destination change records.':'Recorded virtual gate events.'}</p>
    <Notice error>{error}</Notice>
    {loading?<div className="ad-empty" role="status">Loading records…</div>:data&&data.items.length>0?<div className="ad-table-scroll" tabIndex={0} aria-label="Activity records, horizontally scrollable"><table className="ad-table"><thead><tr>{specs.map(([heading])=><th key={heading}>{heading}</th>)}</tr></thead><tbody>{data.items.map(row=><tr key={row.id}>{specs.map(([heading,render])=><td key={heading}>{render(row)}</td>)}</tr>)}</tbody></table></div>:!error?<div className="ad-empty">No records in this period.</div>:null}
    <div className="ad-pagination"><span>{data?.items.length?'Showing '+(offset+1)+'–'+(offset+data.items.length):'No records shown'}</span><div><button className="ad-button ad-secondary ad-small" disabled={!offset||loading} onClick={()=>setOffset(n=>Math.max(0,n-limit))}>Previous</button><button className="ad-button ad-secondary ad-small" disabled={!data?.has_more||loading} onClick={()=>setOffset(n=>n+limit)}>Next</button></div></div>
  </section>
}
function Workspace({session,onLogout}){
  const [view,setView]=useState('overview'),[range,setRange]=useState(()=>quickRange(7)),[draft,setDraft]=useState(()=>quickRange(7))
  const [category,setCategory]=useState('tickets'),[offset,setOffset]=useState(0),[refresh,setRefresh]=useState(0)
  const [data,setData]=useState(null),[error,setError]=useState(''),[filterError,setFilterError]=useState(''),[loading,setLoading]=useState(true)
  const connectionRevision=useConnectionRevision()
  const api=useMemo(()=>makeClient(session.token,()=>onLogout('Admin session expired. Sign in again.')),[session.token,onLogout,connectionRevision])
  useEffect(()=>{
    if(view!=='overview')return
    const controller=new AbortController();setError('');setLoading(true);setData(null)
    api('/admin/analytics?'+rangeQuery(range),{signal:controller.signal}).then(result=>{if(!controller.signal.aborted)setData(result)})
    .catch(e=>{if(e.name!=='AbortError'&&!controller.signal.aborted)setError(e.message)})
    .finally(()=>{if(!controller.signal.aborted)setLoading(false)})
    return()=>controller.abort()
  },[api,range,refresh,view])
  function apply(next){
    const error=rangeError(next);setFilterError(error)
    if(error)return
    setDraft(next);setRange({...next});setOffset(0)
  }
  function openOrders(){setCategory('orders');setOffset(0);setView('activity')}
  return <div className="ad-workspace">
    <aside className="ad-sidebar"><AdminBrand/><nav aria-label="Admin navigation"><button className={view==='overview'?'active':''} onClick={()=>setView('overview')}><span>▤</span> Overview</button><button className={view==='activity'?'active':''} onClick={()=>setView('activity')}><span>↔</span> Activity records</button><button className={view==='security'?'active':''} onClick={()=>setView('security')}><span>◈</span> Security monitoring</button></nav>
      <div className="ad-sidebar-bottom"><p><i/> Read-only demo console</p><a href="/">Passenger portal ↗</a><button onClick={()=>onLogout('')}>Sign out ↗</button></div></aside>
    <main className="ad-main"><header className="ad-header"><div><p className="ad-kicker">OPERATIONS / ADMIN</p><h1>{view==='overview'?'Network overview':view==='security'?'Security monitoring':'Activity records'}</h1><p className="ad-muted">{view==='overview'?'Collections, journeys and gate activity.':view==='security'?'Authentication, gate and payment review signals.':'Review recorded transactions and ticket events.'}</p></div><div className="ad-profile"><span>{session.profile.full_name.slice(0,1).toUpperCase()}</span><div><b>{session.profile.full_name}</b><small>Read-only administrator</small></div></div></header>
      <div className="ad-demo-banner"><strong>Demonstration data only.</strong> Local simulator and Razorpay Test Mode amounts are not real CMRL revenue.</div>
      <form className="ad-filters" onSubmit={e=>{e.preventDefault();apply(draft)}}><div className="ad-range-shortcuts"><button type="button" className="ad-button ad-secondary ad-small" onClick={()=>apply(quickRange(7))}>Last 7 days</button><button type="button" className="ad-button ad-secondary ad-small" onClick={()=>apply(quickRange(30))}>Last 30 days</button></div><label>From (IST)<input type="date" value={draft.from} max={todayIST()} onChange={e=>setDraft(s=>({...s,from:e.target.value}))} required/></label><label>To (IST)<input type="date" value={draft.to} max={todayIST()} onChange={e=>setDraft(s=>({...s,to:e.target.value}))} required/></label><button className="ad-button ad-primary ad-small" type="submit">Apply</button><button type="button" className="ad-button ad-secondary ad-small" onClick={()=>setRefresh(n=>n+1)}>Refresh ↻</button></form>
      <Notice error>{filterError||(view==='overview'?error:'')}</Notice><div className="ad-period"><span>{dateLabel(range.from)} – {dateLabel(range.to)} · IST</span>{view==='overview'&&data&&<span>Updated {timeLabel(data.as_of)}</span>}</div>
      {view==='overview'?(loading?<div className="ad-card ad-empty" role="status">Loading dashboard…</div>:data?<Overview data={data} range={range} onOrders={openOrders}/>:null):
      view==='security'?<SecurityPanel api={api} range={range} refresh={refresh}/>:<Activity api={api} range={range} category={category} setCategory={setCategory} refresh={refresh} offset={offset} setOffset={setOffset}/>}
      <footer className="ad-footer">MetroFlex independent student prototype · Virtual gates · Sandbox payments · No real transit ticket or financial settlement.</footer>
    </main>
  </div>
}
export default function AdminApp(){
  const [session,setSession]=useState(null),[notice,setNotice]=useState('')
  const logout=useCallback(message=>{setSession(null);setNotice(message||'')},[])
  return session?<Workspace session={session} onLogout={logout}/>:<AdminLogin notice={notice} onLogin={s=>{setNotice('');setSession(s)}}/>
}
