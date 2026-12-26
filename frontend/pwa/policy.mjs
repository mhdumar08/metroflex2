// Shared worker policy. Only build-time public, static files may enter Cache Storage.
export const CACHE_PREFIX='metroflex-public-'
export const STATIC_PUBLIC=[
  '/offline.html','/manifest.webmanifest','/icons/icon-192.png','/icons/icon-512.png',
  '/icons/icon-maskable-512.png','/icons/apple-touch-icon.png'
]
export function isBuildAsset(path){
  return /^\/assets\/[A-Za-z0-9_.-]+-[A-Za-z0-9_-]{5,}\.(?:js|css|woff2?|png|webp|svg|jpg|jpeg|gif|ico)$/.test(path)
}
export function requestStrategy(request,origin,allowed){
  const url=new URL(request.url)
  if(request.method!=='GET'||url.origin!==origin||request.headers.has('Authorization')||
    url.pathname==='/api'||url.pathname.startsWith('/api/'))return 'network-only'
  if(request.mode==='navigate'){
    // Only MetroFlex's two UI entry URLs are eligible for the public offline page.
    return ['/', '/admin','/admin/','/index.html'].includes(url.pathname)?'navigation':'network-only'
  }
  if(!url.search&&allowed.includes(url.pathname))return 'public-static'
  return 'network-only'
}
export function correctContentType(path,type=''){
  type=type.toLowerCase().split(';')[0].trim()
  if(path.endsWith('.js'))return ['application/javascript','text/javascript','application/ecmascript','text/ecmascript'].includes(type)
  if(path.endsWith('.css'))return type==='text/css'
  if(path.endsWith('.html'))return type==='text/html'
  if(path.endsWith('.webmanifest'))return ['application/manifest+json','application/json'].includes(type)
  if(path.endsWith('.png'))return type==='image/png'
  if(path.endsWith('.webp'))return type==='image/webp'
  if(/\.jpe?g$/.test(path))return type==='image/jpeg'
  if(path.endsWith('.svg'))return type==='image/svg+xml'
  if(path.endsWith('.gif'))return type==='image/gif'
  if(path.endsWith('.ico'))return ['image/x-icon','image/vnd.microsoft.icon'].includes(type)
  if(/\.woff2?$/.test(path))return ['font/woff','font/woff2','application/font-woff','application/octet-stream'].includes(type)
  return false
}
