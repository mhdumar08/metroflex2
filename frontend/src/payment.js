// Razorpay Test Mode only. The server creates orders and verifies captures.
const CHECKOUT_SCRIPT='https://checkout.razorpay.com/v1/checkout.js'
let loadingScript
export function assertTestCheckout(order){
  if(order?.provider!=='razorpay_test'||order.demo_only!==true||order.currency!=='INR'||
     !order.checkout_allowed||!/^rzp_test_[A-Za-z0-9]+$/.test(order.key_id||'')||
     !/^order_[A-Za-z0-9]+$/.test(order.provider_order_id||'')||
     !Number.isInteger(order.amount_paise)||order.amount_paise<100)
    throw new Error('Only verified MetroFlex test-mode orders can open checkout.')
}
export function loadCheckout(){
  if(typeof window.Razorpay==='function')return Promise.resolve(window.Razorpay)
  if(!loadingScript)loadingScript=new Promise((resolve,reject)=>{
    const script=document.createElement('script')
    script.src=CHECKOUT_SCRIPT;script.async=true
    const timer=setTimeout(()=>{script.remove();reject(new Error('Razorpay checkout did not load. Resume the order in Payments.'))},18000)
    script.onload=()=>{clearTimeout(timer);if(typeof window.Razorpay==='function')resolve(window.Razorpay)
      else{script.remove();reject(new Error('Checkout unavailable. Resume the order in Payments.'))}}
    script.onerror=()=>{clearTimeout(timer);script.remove();reject(new Error('Cannot load Razorpay checkout. Check your internet connection.'))}
    document.head.appendChild(script)
  }).catch(e=>{loadingScript=null;throw e})
  return loadingScript
}
export async function openCheckout(order){
  assertTestCheckout(order)
  const Razorpay=await loadCheckout()
  return new Promise((resolve,reject)=>{
    let completed=false
    const finish=result=>{if(!completed){completed=true;resolve(result)}}
    const options={
      key:order.key_id,order_id:order.provider_order_id,amount:order.amount_paise,currency:'INR',
      name:'MetroFlex DEMO',description:order.purpose==='booking'?'Test ticket booking':'Test destination top-up',
      theme:{color:'#0c705e'},handler:proof=>finish({proof}),
      modal:{ondismiss:()=>finish({dismissed:true})}
    }
    try{
      const checkout=new Razorpay(options)
      // Failed attempts may be retried inside Checkout; only handler/dismiss
      // ends the UI flow. No ticket is issued on a client-side failure.
      checkout.open()
    }catch(e){reject(new Error('Checkout could not open. Resume this order in Payments.'))}
  })
}
export async function runCheckout(api, initialOrder, opener=openCheckout){
  // Always reconcile before opening (e.g. after a reload or expired session).
  if(initialOrder.status==='applied'||initialOrder.status==='review')return initialOrder
  const root='/payments/orders/'+initialOrder.id
  const order=await api(root+'/reconcile',{method:'POST'})
  if(order.status!=='ready'||!order.checkout_allowed)return order
  const result=await opener(order)
  if(result.proof){
    const {razorpay_order_id,razorpay_payment_id,razorpay_signature}=result.proof
    return api(root+'/confirm',{method:'POST',body:{razorpay_order_id,razorpay_payment_id,razorpay_signature}})
  }
  return api(root+'/reconcile',{method:'POST'})
}
export function paymentMessage(order){
  if(order.status==='applied')return 'Test payment verified and applied.'
  if(order.status==='review')return 'Test payment needs review. No new ticket or change was issued. No refund was initiated.'
  if(order.status==='stale')return 'This checkout is no longer valid. Reconcile it in Payments if a late test capture occurs.'
  return 'Payment not yet confirmed. Resume or check its status from Payments.'
}
