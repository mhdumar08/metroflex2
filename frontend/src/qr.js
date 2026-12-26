import jsQR from 'jsqr'

export const MAX_QR_FILE_BYTES = 12 * 1024 * 1024
export const MAX_SCAN_SIDE = 1600
const PREFIX = 'METROFLEX-DEMO:'

// This is only a UI format check. Authenticity, ownership, expiry and version
// are verified exclusively by the existing signed-ticket backend.
export function isMetroFlexPayload(value) {
  return typeof value === 'string' && value.length <= 3000 &&
    value.startsWith(PREFIX) &&
    /^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$/.test(value.slice(PREFIX.length))
}

export function scanDimensions(width, height, limit = MAX_SCAN_SIDE) {
  if (!Number.isFinite(width) || !Number.isFinite(height) || width < 1 || height < 1 ||
      !Number.isFinite(limit) || limit < 1) throw new Error('Invalid image dimensions.')
  const ratio = Math.min(1, limit / Math.max(width, height))
  return {width: Math.max(1, Math.round(width * ratio)), height: Math.max(1, Math.round(height * ratio))}
}

export function validateImageFile(file) {
  if (!file || !['image/png','image/jpeg','image/webp'].includes(file.type))
    throw new Error('Choose a PNG, JPEG or WebP image.')
  if (!file.size || file.size > MAX_QR_FILE_BYTES)
    throw new Error('Choose a non-empty image under 12 MB.')
}

export function decodePixels(data, width, height) {
  if (data.length !== width * height * 4) throw new Error('Invalid image data.')
  return jsQR(data, width, height, {inversionAttempts:'attemptBoth'})?.data || null
}

export function decodeFrame(source, width, height, canvas) {
  const size = scanDimensions(width, height)
  canvas.width=size.width;canvas.height=size.height
  const context=canvas.getContext('2d',{willReadFrequently:true})
  if(!context)throw new Error('Image processing is unavailable.')
  context.drawImage(source,0,0,size.width,size.height)
  const pixels=context.getImageData(0,0,size.width,size.height)
  return decodePixels(pixels.data,size.width,size.height)
}

export async function decodeImageFile(file) {
  validateImageFile(file)
  // Object URL is local and discarded immediately after decoding.
  const url=URL.createObjectURL(file)
  try {
    const img=new Image()
    img.src=url
    await img.decode()
    return decodeFrame(img,img.naturalWidth,img.naturalHeight,document.createElement('canvas'))
  } finally { URL.revokeObjectURL(url) }
}

export async function downloadQr(image, ticketId, version) {
  if(!image?.complete||!image.naturalWidth)throw new Error('Wait for the ticket QR to load.')
  const canvas=document.createElement('canvas')
  canvas.width=900;canvas.height=1050
  const context=canvas.getContext('2d')
  if(!context)throw new Error('PNG export is unavailable.')
  context.fillStyle='#fff';context.fillRect(0,0,900,1050)
  context.imageSmoothingEnabled=false
  context.drawImage(image,0,0,900,1050)
  const blob=await new Promise((resolve,reject)=>canvas.toBlob(value=>value?resolve(value):reject(new Error('PNG export failed.')),'image/png'))
  const url=URL.createObjectURL(blob)
  try{
    const link=document.createElement('a')
    link.href=url;link.download='MetroFlex-DEMO-'+ticketId.slice(0,8)+'-v'+version+'.png'
    document.body.appendChild(link);link.click();link.remove()
  }finally{setTimeout(()=>URL.revokeObjectURL(url),1000)}
}
