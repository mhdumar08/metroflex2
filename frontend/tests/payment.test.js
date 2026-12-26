import test from 'node:test'
import assert from 'node:assert/strict'
import {assertTestCheckout,runCheckout,paymentMessage} from '../src/payment.js'

const order={id:'order-local',provider:'razorpay_test',demo_only:true,currency:'INR',checkout_allowed:true,
  key_id:'rzp_test_Example123',provider_order_id:'order_Abc123',amount_paise:800,status:'ready'}
test('only valid test-mode provider orders may launch hosted checkout',()=>{
  assert.doesNotThrow(()=>assertTestCheckout(order))
  for(const changed of [{key_id:'rzp_live_Example123'},{demo_only:false},{checkout_allowed:false},{currency:'USD'},{amount_paise:0},{provider_order_id:'../bad'},{provider:'simulated'}])
    assert.throws(()=>assertTestCheckout({...order,...changed}))
})
test('check existing capture before opening checkout',async()=>{
  const api=async(path,options)=>{
    assert.equal(path,'/payments/orders/order-local/reconcile')
    assert.equal(options.method,'POST')
    return {...order,status:'applied',result_ticket_id:'ticket'}
  }
  const result=await runCheckout(api,order,()=>assert.fail('should not open second checkout'))
  assert.equal(result.result_ticket_id,'ticket')
})
test('callback forwards only proof fields to server and waits for result',async()=>{
  let calls=0
  const api=async(path,options)=>{
    calls++
    if(calls===1)return order
    assert.equal(path,'/payments/orders/order-local/confirm')
    assert.deepEqual(options.body,{razorpay_order_id:'order_Abc123',razorpay_payment_id:'pay_ABC',razorpay_signature:'signature'})
    return {...order,status:'ready',checkout_allowed:false}
  }
  const result=await runCheckout(api,order,async()=>({proof:{razorpay_order_id:'order_Abc123',razorpay_payment_id:'pay_ABC',razorpay_signature:'signature',amount:9999}}))
  assert.equal(result.status,'ready')
  assert.match(paymentMessage(result),/not yet confirmed/)
})
test('dismissal reconciles without marking payment successful',async()=>{
  const paths=[]
  const result=await runCheckout(async(path)=>{paths.push(path);return order},order,async()=>({dismissed:true}))
  assert.equal(result.status,'ready')
  assert.deepEqual(paths,['/payments/orders/order-local/reconcile','/payments/orders/order-local/reconcile'])
})
test('authorized, stale or review order does not reopen checkout',async()=>{
  for(const response of [{...order,checkout_allowed:false},{...order,status:'review'},{...order,status:'stale'}]){
    const result=await runCheckout(async()=>response,order,()=>assert.fail('checkout should not reopen'))
    assert.equal(result,response)
  }
})
