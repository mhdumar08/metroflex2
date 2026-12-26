export const MAX_DAYS=90
export function todayIST(now=new Date()){
  const p=new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Kolkata',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(now)
  const get=type=>p.find(item=>item.type===type)?.value
  return get('year')+'-'+get('month')+'-'+get('day')
}
export function shiftDay(day,offset){
  const d=new Date(day+'T00:00:00Z')
  d.setUTCDate(d.getUTCDate()+offset)
  return d.toISOString().slice(0,10)
}
export function quickRange(days,today=todayIST()){
  return {from:shiftDay(today,1-days),to:today}
}
export function rangeError(range,today=todayIST()){
  const parse=s=>{
    if(!/^\d{4}-\d{2}-\d{2}$/.test(s||''))return null
    const d=new Date(s+'T00:00:00Z')
    return Number.isFinite(d.getTime())&&d.toISOString().slice(0,10)===s?d.getTime():null
  }
  const start=parse(range.from),end=parse(range.to)
  if(start===null||end===null||start>end||range.to>today||(end-start)/86400000+1>MAX_DAYS)
    return 'Choose 1–90 days, ending on or before today (IST).'
  return ''
}
export function rangeQuery(range){return new URLSearchParams({from_date:range.from,to_date:range.to})}
export const number=value=>new Intl.NumberFormat('en-IN').format(value??0)
export function dateLabel(value){
  return new Intl.DateTimeFormat('en-IN',{day:'numeric',month:'short',timeZone:'UTC'}).format(new Date(value+'T00:00:00Z'))
}
export function timeLabel(value){
  return value?new Date(value).toLocaleString('en-IN',{dateStyle:'medium',timeStyle:'short',timeZone:'Asia/Kolkata'}):'—'
}
export function label(value){return value?String(value).replaceAll('_',' '):'—'}
export const providerLabel=provider=>provider==='razorpay_test'?'Razorpay test':provider==='simulated'?'Local simulator':label(provider)

const safeInt=value=>Number.isSafeInteger(value)?value:0
export function dailyCsv(daily){
  const header=['Date (IST)','Local gross (paise)','Razorpay test gross (paise)','Historical refunds (paise)','Tickets booked','Destination changes','Accepted entries','Accepted exits','Early exits','Rejected recorded scans']
  const rows=daily.map(day=>[
    /^\d{4}-\d{2}-\d{2}$/.test(day.date)?day.date:'',
    ...['simulated_gross_paise','razorpay_test_gross_paise','historical_refund_paise','bookings','modifications',
        'accepted_entries','accepted_exits','early_exits','rejected_scans'].map(k=>safeInt(day[k]))
  ])
  return [header,...rows].map(row=>row.join(',')).join('\r\n')+'\r\n'
}
export function downloadDailyCsv(daily,range){
  const blob=new Blob([dailyCsv(daily)],{type:'text/csv;charset=utf-8'})
  const url=URL.createObjectURL(blob)
  const link=document.createElement('a')
  link.href=url;link.download='MetroFlex-DEMO-analytics-'+range.from+'-to-'+range.to+'.csv'
  document.body.appendChild(link);link.click();link.remove()
  setTimeout(()=>URL.revokeObjectURL(url),1000)
}
