import React,{useEffect,useState} from 'react'
import {rangeQuery,number,timeLabel,label} from './adminUtils.js'
import './security.css'

const categories=['auth','gate','payment','access','rate','admin','validation','system']
const categoryName={auth:'Authentication',gate:'Virtual gates',payment:'Payments & fares',access:'Access control',rate:'Rate limits',admin:'Admin access',validation:'Validation',system:'System'}
const eventLabel={ENTRY_NOT_ALLOWED:'Entry rejected · invalid state / possible repeat',EXIT_NOT_ALLOWED:'Exit rejected · invalid state / possible repeat',SUPERSEDED_TICKET:'Outdated ticket version',INVALID_DEMO_QR:'Untrusted or invalid demo QR',PAYMENT_REVIEW_REQUIRED:'Test payment requires review',RESOURCE_UNAVAILABLE:'Resource unavailable',AUTHORIZATION_REQUIRED:'Authentication or authorization required'}
function reason(code){return eventLabel[code]||label(code)}
function Metric({title,value,note,high}){return <article className={'ad-card ad-metric '+(high?'sec-highlight':'')}><span>{title}</span><strong>{number(value)}</strong><small>{note}</small></article>}
export default function SecurityPanel({api,range,refresh}){
  const [summary,setSummary]=useState(null),[rows,setRows]=useState(null),[error,setError]=useState(''),[eventError,setEventError]=useState('')
  const [category,setCategory]=useState(''),[severity,setSeverity]=useState(''),[offset,setOffset]=useState(0)
  const [loading,setLoading]=useState(true)
  const limit=20
  useEffect(()=>{
    const c=new AbortController();setSummary(null);setError('')
    api('/admin/security/overview?'+rangeQuery(range),{signal:c.signal}).then(d=>{if(!c.signal.aborted)setSummary(d)}).catch(e=>{if(!c.signal.aborted)setError(e.message)})
    return()=>c.abort()
  },[api,range,refresh])
  useEffect(()=>{setOffset(0)},[range])
  useEffect(()=>{
    const c=new AbortController();setRows(null);setLoading(true);setEventError('')
    const q=rangeQuery(range);q.set('limit',limit);q.set('offset',offset)
    if(category)q.set('category',category);if(severity)q.set('severity',severity)
    api('/admin/security/events?'+q,{signal:c.signal}).then(d=>{if(!c.signal.aborted)setRows(d)}).catch(e=>{if(!c.signal.aborted)setEventError(e.message)}).finally(()=>{if(!c.signal.aborted)setLoading(false)})
    return()=>c.abort()
  },[api,range,refresh,category,severity,offset])
  return <section className="sec-panel">
    <div className="sec-notice"><strong>Review signals, not proof of fraud.</strong> Suspicious or invalid requests can also result from mistakes, expired tickets, or repeated retries. This console monitors the MetroFlex prototype only.</div>
    {error?<div role="alert" className="ad-notice ad-danger">{error}</div>:!summary?<div role="status" className="ad-card ad-empty">Loading security overview…</div>:<>
      <div className="ad-metrics">
        <Metric title="Recorded security events" value={summary.total} note="Selected period · since Phase 18"/>
        <Metric title="High-priority signals" value={summary.high} note="Investigate, not confirmed fraud" high/>
        <Metric title="Rejected requests" value={summary.denied} note="Excludes rate-limit windows"/>
        <Metric title="Rate-limit windows" value={summary.rate_limit_windows} note="Deduplicated by rule and subject"/>
      </div>
      <div className="ad-split">
        <article className="ad-card"><h3>Repeated activity to review</h3><p className="ad-muted">Rule-based signals grouped within the selected dates.</p>
          {!summary.signals.length?<div className="ad-empty">No repeated-activity thresholds reached.</div>:<div className="sec-signals">{summary.signals.map((s,i)=><div key={s.type+s.subject}><div><strong>{s.type}</strong><p>{s.subject} · {timeLabel(s.latest)}</p></div><span className="sec-count">{s.count}</span></div>)}</div>}
          <p className="ad-fine">No automatic passenger bans or refunds are triggered. Up to 20 grouped signals shown.</p>
        </article>
        <article className="ad-card"><h3>Activity by category</h3><p className="ad-muted">Recorded events, not all API traffic.</p>
          {!summary.categories.length?<div className="ad-empty">No recorded security events.</div>:<div className="ad-route-list">{summary.categories.map(c=><div key={c.category}><div className="ad-route-head"><span>{categoryName[c.category]||c.category}</span><b>{number(c.count)}</b></div><div className="ad-route-track"><i style={{width:100*c.count/Math.max(1,summary.total)+'%'}}/></div></div>)}</div>}
        </article>
      </div>
    </>}
    <article className="ad-card sec-events">
      <div className="ad-section-top"><div><h3>Security event log</h3><p className="ad-muted">Redacted request metadata. No passwords, QR contents, tokens, payment signatures or raw IP addresses.</p></div></div>
      <div className="sec-filters"><label htmlFor="sec-category">Category<select id="sec-category" aria-label="Category" value={category} onChange={e=>{setCategory(e.target.value);setOffset(0)}}><option value="">All categories</option>{categories.map(c=><option key={c} value={c}>{categoryName[c]}</option>)}</select></label><label htmlFor="sec-severity">Severity<select id="sec-severity" aria-label="Severity" value={severity} onChange={e=>{setSeverity(e.target.value);setOffset(0)}}><option value="">All severities</option><option value="high">High</option><option value="warning">Warning</option><option value="info">Info</option></select></label></div>
      {eventError?<div role="alert" className="ad-notice ad-danger">{eventError}</div>:loading?<div className="ad-empty" role="status">Loading events…</div>:rows?.items.length?<div className="ad-table-scroll" tabIndex={0} aria-label="Security events, horizontally scrollable"><table className="ad-table sec-table"><thead><tr><th>Time (IST)</th><th>Severity</th><th>Event</th><th>Actor</th><th>Client ref</th><th>Outcome</th><th>HTTP</th><th>Request ref</th></tr></thead><tbody>{rows.items.map(e=><tr key={e.id}><td>{timeLabel(e.time)}</td><td><span className={'sec-severity sec-'+e.severity}>{label(e.severity)}</span></td><td><b>{reason(e.code)}</b><small>{categoryName[e.category]} · {label(e.operation)}</small></td><td>{e.actor_id?label(e.actor_role)+' #'+e.actor_id:'Anonymous'}{e.account_ref&&<small>Account {e.account_ref.slice(0,10)}…</small>}</td><td><code title={e.client_ref}>{e.client_ref.slice(0,10)}…</code></td><td>{label(e.outcome)}</td><td>{e.status_code}</td><td><code title={e.request_id}>{e.request_id.slice(0,8)}…</code></td></tr>)}</tbody></table></div>:<div className="ad-empty">No matching security events in this period.</div>}
      <div className="ad-pagination"><span>{rows?.items.length?'Showing '+(offset+1)+'–'+(offset+rows.items.length):'No records shown'}</span><div><button className="ad-button ad-secondary ad-small" disabled={!offset||loading} onClick={()=>setOffset(o=>Math.max(0,o-limit))}>Previous</button><button className="ad-button ad-secondary ad-small" disabled={!rows?.has_more||loading} onClick={()=>setOffset(o=>o+limit)}>Next</button></div></div>
    </article>
  </section>
}
