export const notificationKinds={
  booking:{label:'Booking confirmed',icon:'✓',tone:'positive'},
  payment:{label:'Additional fare',icon:'₹',tone:'positive'},
  change:{label:'Destination change',icon:'↔',tone:'change'},
  journey_complete:{label:'Journey completed',icon:'✓',tone:'positive'},
  expiry_warning:{label:'Validity alert',icon:'◷',tone:'warning'},
  expired:{label:'Validity ended',icon:'◷',tone:'warning'}
}
export function notificationKind(kind){return notificationKinds[kind]||{label:'Ticket activity',icon:'•',tone:'change'}}
export function dateIST(value){
  if(!value)return '—'
  return new Intl.DateTimeFormat('en-IN',{dateStyle:'medium',timeStyle:'short',timeZone:'Asia/Kolkata'}).format(new Date(value))+' IST'
}
export function providerName(provider){return provider==='razorpay_test'?'Razorpay Test Mode':provider==='simulated'?'Local simulator':'Unknown demo provider'}
export function countBadge(unread){return unread>99?'99+':String(Math.max(0,unread||0))}
export function receiptFilename(id){
  if(!/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i.test(id))throw new Error('Invalid receipt reference.')
  return 'MetroFlex-DEMO-receipt-'+id+'.pdf'
}
export async function downloadReceipt(api,id,save=saveBlob){
  const filename=receiptFilename(id)
  const blob=await api('/receipts/'+id+'/pdf',{blob:true,accept:'application/pdf'})
  if(blob.type!=='application/pdf'||!blob.size)throw new Error('The server did not return a PDF receipt.')
  save(blob,filename)
}
function saveBlob(blob,filename){
  const url=URL.createObjectURL(blob),a=document.createElement('a')
  a.href=url;a.download=filename;document.body.appendChild(a);a.click();a.remove()
  setTimeout(()=>URL.revokeObjectURL(url),1000)
}
