import React,{useEffect,useState,useCallback} from 'react'
import {money,stationName,shortId,timestamp} from './api.js'
import {runCheckout,paymentMessage} from './payment.js'

const labels={ready:'Awaiting payment',applied:'Applied',review:'Needs review',stale:'Closed / stale',creating:'Creating'}
export function PaymentModeNotice({config}){
  if(!config)return <div className="alert error" role="alert">Checking payment configuration…</div>
  if(config.mode==='simulated')return <div className="payment-mode"><strong>Local simulator</strong><span>No provider is connected. No money moves.</span></div>
  if(config.mode==='razorpay_test'&&config.configured)return <div className="payment-mode"><strong>Razorpay Test Mode</strong><span>Use only test payment details. No real money is charged.</span></div>
  return <div className="alert error" role="alert">Payment unavailable. Configure Razorpay test keys in the backend .env and restart. Live mode is not supported.</div>
}

export default function PaymentsPanel({api,config,stations,onRefresh,onTicket}){
  const [orders,setOrders]=useState([]),[error,setError]=useState(''),[note,setNote]=useState(''),[busy,setBusy]=useState(''),[loading,setLoading]=useState(true)
  const [page,setPage]=useState(0),[hasMore,setHasMore]=useState(false)
  const load=useCallback(async()=>{
    setLoading(true)
    try{const list=await api('/payments/orders?limit=20&offset='+page*20);setOrders(list);setHasMore(list.length===20)}
    catch(e){setError(e.message)}finally{setLoading(false)}
  },[api,page])
  useEffect(()=>{load()},[load])
  async function action(order,kind){
    setBusy(order.id);setError('');setNote('')
    try{
      const result=kind==='resume'?await runCheckout(api,order):await api('/payments/orders/'+order.id+'/'+kind,{method:'POST'})
      setNote(paymentMessage(result))
      if(result.status==='applied')await onRefresh(result.result_ticket_id)
    }catch(e){setError(e.message)}finally{await load();setBusy('')}
  }
  const connected=config?.mode==='razorpay_test'&&config?.configured
  return <section className="panel payments-panel">
    <div className="section-heading"><div><span className="kicker">PAYMENT RECORDS</span><h2>Test payment history</h2></div><button type="button" className="button secondary" disabled={!!busy||loading} onClick={load}>Refresh</button></div>
    <PaymentModeNotice config={config}/>
    <p className="fine">Provider orders are separate from completed fares. Checking status asks Razorpay whether a payment was actually captured. No new ticket or update is issued for an unpaid order.</p>
    {error&&<div className="alert error" role="alert">{error}</div>}
    {note&&<div className="alert" role="status">{note}</div>}
    {loading?<p className="fine">Loading orders…</p>:orders.length===0?<div className="empty"><strong>No test payment orders yet.</strong><p>Book a ticket or pay an additional fare in Razorpay Test Mode.</p></div>:<div className="payment-list">{orders.map(order=><article key={order.id} className="payment-row">
      <div className="payment-row-top"><div><strong>{order.purpose==='booking'?'Ticket booking':'Destination top-up'}</strong><span>{stationName(stations,order.source_id)} → {stationName(stations,order.destination_id)}</span></div><strong className="payment-amount">{money(order.amount_paise)}</strong></div>
      <div className="payment-meta"><span className={'payment-status '+order.status}>{labels[order.status]||order.status}</span><span>{timestamp(order.created_at)}</span><span>Ref {shortId(order.id)}</span></div>
      {order.provider_order_id&&<div className="payment-reference">Provider order: {order.provider_order_id}</div>}
      {order.provider_payment_id&&<div className="payment-reference">Payment: {order.provider_payment_id}</div>}
      {order.reason&&<div className="fine">{order.reason.replaceAll('_',' ')}</div>}
      <div className="payment-actions">
        {order.status==='ready'&&<><button type="button" className="button primary" disabled={!connected||!!busy} onClick={()=>action(order,'resume')}>Resume checkout</button><button type="button" className="button secondary" disabled={!connected||!!busy} onClick={()=>action(order,'abandon')}>Close unpaid order</button></>}
        {['ready','stale'].includes(order.status)&&<button type="button" className="button secondary" disabled={!connected||!!busy} onClick={()=>action(order,'reconcile')}>Check status</button>}
        {order.status==='applied'&&order.result_ticket_id&&<button type="button" className="button secondary" onClick={()=>onTicket(order.result_ticket_id)}>View ticket →</button>}
      </div>
      {order.status==='review'&&<p className="fine">Check this test payment in the provider dashboard. The app will not issue a refund or reapply an ambiguous capture.</p>}
      {order.status==='stale'&&<p className="fine">The local order is closed. Check status again if a late payment was captured; it will be marked for review.</p>}
    </article>)}</div>}
    <div className="payment-actions"><button type="button" className="button secondary" disabled={page===0||!!busy||loading} onClick={()=>setPage(p=>p-1)}>Previous</button><button type="button" className="button secondary" disabled={!hasMore||!!busy||loading} onClick={()=>setPage(p=>p+1)}>Next</button></div>
    <p className="fine">Closing an unpaid order does not cancel the external provider order. Never reuse a closed checkout window. All transactions are test-only.</p>
  </section>
}
