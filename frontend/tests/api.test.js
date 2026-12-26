import test from 'node:test'
import assert from 'node:assert/strict'
import { makeClient, detailText, money, active, stationName, shortId, newReference } from '../src/api.js'

test('public quote does not send credentials',async()=>{
  const api=makeClient('',()=>{},async(path,opts)=>{
    assert.equal(path,'/api/fares?source_id=1&destination_id=5')
    assert.equal(opts.headers.Authorization,undefined)
    return Response.json({amount_paise:2400})
  })
  assert.equal((await api('/fares?source_id=1&destination_id=5')).amount_paise,2400)
})

test('authenticated booking preserves reference and JSON',async()=>{
  const reference=newReference()
  const api=makeClient('demo-token',()=>{},async(path,opts)=>{
    assert.equal(path,'/api/tickets/book')
    assert.equal(opts.headers.Authorization,'Bearer demo-token')
    assert.equal(opts.headers['Content-Type'],'application/json')
    assert.equal(JSON.parse(opts.body).booking_reference,reference)
    return Response.json({id:'demo'}, {status:201})
  })
  assert.equal((await api('/tickets/book',{method:'POST',body:{booking_reference:reference}})).id,'demo')
})

test('401 on protected request clears session',async()=>{
  let called=false
  const api=makeClient('demo-token',()=>called=true,async()=>Response.json({detail:'Invalid or expired credentials'},{status:401}))
  await assert.rejects(api('/tickets'),{status:401})
  assert.equal(called,true)
})
test('401 on anonymous login returns error without logout handler',async()=>{
  let called=false
  const api=makeClient('',()=>called=true,async()=>Response.json({detail:'Invalid credentials'},{status:401}))
  await assert.rejects(api('/auth/login'),{status:401})
  assert.equal(called,false)
})

test('gate rejection translated without hiding HTTP status',async()=>{
  const api=makeClient('',()=>{},async()=>Response.json({detail:'SUPERSEDED_TICKET'},{status:409}))
  await assert.rejects(api('/gates/exit'),{message:'SUPERSEDED TICKET',status:409})
})

test('network failure has actionable message',async()=>{
  const api=makeClient('',()=>{},async()=>{throw new Error('offline')})
  await assert.rejects(api('/stations'),{status:0,message:/FastAPI/})
})

test('QR requires blob response',async()=>{
  const api=makeClient('demo-token',()=>{},async(path,opts)=>{
    assert.equal(opts.headers.Accept,'image/svg+xml')
    return new Response('<svg/>',{headers:{'Content-Type':'image/svg+xml'}})
  })
  assert.equal(await (await api('/tickets/demo/qr',{blob:true})).text(),'<svg/>')
})
test('formatters and active-state handling',()=>{
  assert.equal(money(2400),'₹24')
  assert.equal(money(800),'₹8')
  assert.equal(shortId('abcdefghijkl'),'ABCDEFGH')
  assert.equal(stationName([{id:1,name:'Airport'}],1),'Airport')
  assert.equal(detailText([{msg:'Invalid body'}]),'Invalid body')
  assert.equal(active({status:'issued',expires_at:new Date(Date.now()+30000).toISOString()}),true)
  assert.equal(active({status:'completed',expires_at:new Date(Date.now()+30000).toISOString()}),false)
  assert.equal(active({status:'issued',expires_at:new Date(Date.now()-30000).toISOString()}),false)
})
