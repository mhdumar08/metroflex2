import {CACHE_PREFIX,requestStrategy,correctContentType} from './policy.mjs'

export function createWorkerSource(version,assets){
  return `/* Generated MetroFlex public-only offline worker. Do not edit dist/sw.js. */
const CACHE_PREFIX=${JSON.stringify(CACHE_PREFIX)};
const CACHE_NAME=CACHE_PREFIX+${JSON.stringify(version)};
const ALLOWED=${JSON.stringify(assets)};
${requestStrategy.toString()}
${correctContentType.toString()}
self.addEventListener('install',event=>{
  event.waitUntil((async()=>{
    const cache=await caches.open(CACHE_NAME);
    try{
      // No bearer credentials, cookies, redirects, request bodies or API fetches.
      for(const path of ALLOWED){
        const request=new Request(new URL(path,self.location.origin),{credentials:'omit',cache:'reload',redirect:'error'});
        const response=await fetch(request);
        if(!response.ok||!correctContentType(path,response.headers.get('content-type')||'')){
          throw new Error('MetroFlex public precache asset unavailable');
        }
        await cache.put(request,response);
      }
    }catch(error){
      await caches.delete(CACHE_NAME);
      throw error;
    }
  })());
  // Deliberately do not skipWaiting; finish checkout and close old tabs first.
});
self.addEventListener('activate',event=>{
  event.waitUntil((async()=>{
    const keys=await caches.keys();
    await Promise.all(keys.filter(key=>key.startsWith(CACHE_PREFIX)&&key!==CACHE_NAME).map(key=>caches.delete(key)));
    await self.clients.claim();
  })());
});
self.addEventListener('fetch',event=>{
  const strategy=requestStrategy(event.request,self.location.origin,ALLOWED);
  // API GETs, QR blobs, mutations, provider URLs and nonpublic paths never
  // receive a service worker response, even when offline. No background sync.
  if(strategy==='network-only')return;
  if(strategy==='navigation'){
    event.respondWith((async()=>{
      try{return await fetch(event.request,{cache:'no-store'});}
      catch(error){
        const cache=await caches.open(CACHE_NAME);
        return (await cache.match('/offline.html'))||new Response('MetroFlex requires an internet connection.',{status:503,headers:{'Content-Type':'text/plain; charset=utf-8','Cache-Control':'no-store'}});
      }
    })());
    return;
  }
  event.respondWith((async()=>{
    const cache=await caches.open(CACHE_NAME);
    const cached=await cache.match(event.request,{ignoreVary:true});
    // Never dynamically add a resource. Missing allowed assets are network-only.
    return cached||fetch(event.request);
  })());
});
`
}
