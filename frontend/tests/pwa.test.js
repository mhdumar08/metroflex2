import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import vm from 'node:vm'
import {CACHE_PREFIX,STATIC_PUBLIC,isBuildAsset,requestStrategy,correctContentType} from '../pwa/policy.mjs'
import {createWorkerSource} from '../pwa/worker.mjs'
const origin='http://127.0.0.1:4173'
const assets=[...STATIC_PUBLIC,'/assets/index-Abcd1234.js','/assets/index-Abcd1234.css']
function req(path,{method='GET',mode='cors',headers={}}={}){
  return {url:new URL(path,origin).href,method,mode,headers:new Headers(headers)}
}
test('PWA manifest has valid start/scope and required install icons',()=>{
  const manifest=JSON.parse(readFileSync(new URL('../public/manifest.webmanifest',import.meta.url)))
  assert.equal(manifest.start_url,'/');assert.equal(manifest.scope,'/');assert.equal(manifest.display,'standalone')
  for(const dimension of [192,512]){
    const icon=manifest.icons.find(i=>i.sizes===dimension+'x'+dimension&&i.purpose==='any')
    assert.ok(icon)
    const image=readFileSync(new URL('../public'+icon.src,import.meta.url))
    assert.equal(image.readUInt32BE(16),dimension);assert.equal(image.readUInt32BE(20),dimension)
  }
  assert.ok(manifest.icons.some(i=>i.purpose==='maskable'&&i.sizes==='512x512'))
})
test('public build assets are exact hashed files',()=>{
  assert.ok(isBuildAsset('/assets/index-Abcd1234.js'))
  assert.ok(isBuildAsset('/assets/index-Abcd1234.css'))
  for(const path of ['/api/tickets','/assets/index.js','/assets/index-Abcd1234.js.map','/assets/../auth/login','/private.json','/index.html'])assert.equal(isBuildAsset(path),false)
})
test('only exact public static allowlist is cached',()=>{
  for(const path of assets)assert.equal(requestStrategy(req(path),origin,assets),'public-static')
  for(const path of ['/assets/not-in-build-a1b2c3.js','/api/stations','/api/tickets','/api/tickets/abc/qr','/api/receipts','/api/admin/security/events','/api/payments/orders','/assets/index-Abcd1234.js?private=1','https://checkout.razorpay.com/v1/checkout.js'])assert.equal(requestStrategy(req(path),origin,assets),'network-only')
})
test('no mutation or authorization-bearing resource is intercepted',()=>{
  for(const method of ['POST','PUT','PATCH','DELETE','OPTIONS','HEAD'])assert.equal(requestStrategy(req('/offline.html',{method}),origin,assets),'network-only')
  assert.equal(requestStrategy(req('/assets/index-Abcd1234.js',{headers:{Authorization:'Bearer fake'}}),origin,assets),'network-only')
})
test('offline fallback is navigation-only and limited to MetroFlex entry routes',()=>{
  for(const path of ['/','/?homepage=1','/admin','/admin/','/index.html'])assert.equal(requestStrategy(req(path,{mode:'navigate'}),origin,assets),'navigation')
  for(const path of ['/api/auth/me','/api/admin/security/events','/unknown','https://example.com/'])assert.equal(requestStrategy(req(path,{mode:'navigate'}),origin,assets),'network-only')
})
test('asset response media types prevent caching an HTML fallback as JS or JSON',()=>{
  assert.ok(correctContentType('/assets/index-Abcd1234.js','text/javascript; charset=utf-8'))
  assert.ok(correctContentType('/manifest.webmanifest','application/manifest+json'))
  assert.ok(correctContentType('/offline.html','text/html'))
  assert.ok(correctContentType('/icons/a.png','image/png'))
  assert.equal(correctContentType('/assets/index-Abcd1234.js','text/html'),false)
  assert.equal(correctContentType('/manifest.webmanifest','text/html'),false)
})
function workerHarness({failPath=null}={}){
  const events={},stored=new Map([['unrelated-cache',new Map()],[CACHE_PREFIX+'old',new Map()]])
  const fetched=[],deleted=[]
  const urlOf=x=>typeof x==='string'?new URL(x,origin).href:x.url
  let forceOffline=false,claimed=false
  const scope={
    URL,Request,Headers,Response,
    self:{location:{origin},addEventListener:(event,fn)=>{events[event]=fn},clients:{claim:async()=>{claimed=true}}},
    caches:{open:async name=>{
      if(!stored.has(name))stored.set(name,new Map())
      const cache=stored.get(name)
      return {put:async(k,v)=>cache.set(urlOf(k),v.clone()),match:async k=>cache.get(urlOf(k))?.clone()}
    },keys:async()=>[...stored.keys()],delete:async name=>{deleted.push(name);return stored.delete(name)}},
    fetch:async request=>{
      if(forceOffline)throw new Error('offline')
      const path=new URL(request.url).pathname;fetched.push({path,credentials:request.credentials,cache:request.cache})
      const type=path.endsWith('.js')?'text/javascript':path.endsWith('.css')?'text/css':path.endsWith('.png')?'image/png':path.endsWith('.webmanifest')?'application/manifest+json':'text/html'
      return new Response(path,{status:path===failPath?404:200,headers:{'Content-Type':type}})
    }
  }
  vm.runInNewContext(createWorkerSource('new',assets),scope)
  const lifecycle=async event=>{let wait;events[event]({waitUntil:p=>{wait=p}});await wait}
  const intercept=request=>{let promise;events.fetch({request,respondWith:p=>{promise=p}});return promise}
  return {stored,fetched,deleted,lifecycle,intercept,offline:()=>{forceOffline=true},claimed:()=>claimed}
}
test('build worker installs only public assets anonymously and deletes only its own old cache',async()=>{
  const w=workerHarness();await w.lifecycle('install')
  assert.equal(w.fetched.length,assets.length);assert.ok(w.fetched.every(i=>i.credentials==='omit'&&i.cache==='reload'))
  assert.equal(w.stored.get(CACHE_PREFIX+'new').size,assets.length)
  await w.lifecycle('activate');assert.ok(w.claimed());assert.deepEqual(w.deleted,[CACHE_PREFIX+'old']);assert.ok(w.stored.has('unrelated-cache'))
})
test('precache failure cleans incomplete version and does not activate it',async()=>{
  const w=workerHarness({failPath:'/icons/icon-192.png'})
  await assert.rejects(w.lifecycle('install'));assert.ok(!w.stored.has(CACHE_PREFIX+'new'));assert.ok(w.stored.has(CACHE_PREFIX+'old'))
})
test('offline worker returns only public navigation page, never API or payment response',async()=>{
  const w=workerHarness();await w.lifecycle('install');w.offline()
  assert.match(await (await w.intercept(req('/admin',{mode:'navigate'}))).text(),/offline.html/)
  assert.equal(w.intercept(req('/api/tickets')),undefined)
  assert.equal(w.intercept(req('/api/gates/entry',{method:'POST'})),undefined)
  assert.equal(w.intercept(req('/api/payments/orders',{method:'POST'})),undefined)
  assert.equal(w.intercept(req('https://checkout.razorpay.com/v1/checkout.js')),undefined)
  assert.equal(w.stored.get(CACHE_PREFIX+'new').size,assets.length)
})
test('API client makes no request when device explicitly reports offline',async()=>{
  const {makeClient,ApiError}=await import('../src/api.js')
  const original=Object.getOwnPropertyDescriptor(globalThis,'navigator')
  let calls=0
  try{
    Object.defineProperty(globalThis,'navigator',{value:{onLine:false},configurable:true})
    const client=makeClient('fake-test-token',()=>{},async()=>{calls++;throw new Error('unexpected fetch')})
    await assert.rejects(client('/tickets/book',{method:'POST',body:{}}),e=>e instanceof ApiError&&e.status===0&&/offline/i.test(e.message))
    assert.equal(calls,0)
  }finally{
    if(original)Object.defineProperty(globalThis,'navigator',original);else delete globalThis.navigator
  }
})
