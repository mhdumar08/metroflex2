import test from 'node:test'
import assert from 'node:assert/strict'
import {notificationKind,providerName,dateIST,countBadge,receiptFilename,downloadReceipt} from '../src/notificationUtils.js'
import {makeClient} from '../src/api.js'
const id='12c4f12a-06ec-46a9-a7b8-66ab5a4d911a'
test('notification categories label booking, top-ups, changes and deadline alerts',()=>{
  assert.equal(notificationKind('booking').label,'Booking confirmed')
  assert.equal(notificationKind('expiry_warning').tone,'warning')
  assert.equal(notificationKind('unknown').label,'Ticket activity')
})
test('unread count and display time are fixed to IST',()=>{
  assert.equal(countBadge(107),'99+')
  assert.equal(countBadge(0),'0')
  assert.match(dateIST('2026-12-26T10:00:00Z'),/3:30\s*pm IST/i)
  assert.equal(providerName('razorpay_test'),'Razorpay Test Mode')
})
test('safe receipt file name and malformed reference rejection',()=>{
  assert.equal(receiptFilename(id),'MetroFlex-DEMO-receipt-'+id+'.pdf')
  assert.throws(()=>receiptFilename('../secret'))
})
test('PDF download uses authenticated API and saves only a PDF',async()=>{
  let saved
  const api=makeClient('test-token',()=>{},async(url,opts)=>{
    assert.equal(url,'/api/receipts/'+id+'/pdf')
    assert.equal(opts.headers.Authorization,'Bearer test-token')
    assert.equal(opts.headers.Accept,'application/pdf')
    return new Response('%PDF-test',{headers:{'Content-Type':'application/pdf'}})
  })
  await downloadReceipt(api,id,(blob,name)=>saved={blob,name})
  assert.equal(saved.blob.type,'application/pdf')
  assert.equal(saved.name,receiptFilename(id))
})
test('reject non-PDF or empty blob before download',async()=>{
  await assert.rejects(downloadReceipt(async()=>new Blob(['oops'],{type:'text/html'}),id,()=>assert.fail('must not save')))
  await assert.rejects(downloadReceipt(async()=>new Blob([],{type:'application/pdf'}),id,()=>assert.fail('must not save')))
})
