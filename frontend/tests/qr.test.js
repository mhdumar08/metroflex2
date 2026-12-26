import test from 'node:test'
import assert from 'node:assert/strict'
import {decodePixels,isMetroFlexPayload,scanDimensions,validateImageFile,MAX_QR_FILE_BYTES} from '../src/qr.js'

test('only recognizes the demo prefix and a JWT-shaped payload',()=>{
  assert.equal(isMetroFlexPayload('METROFLEX-DEMO:abc.def.ghi'),true)
  for(const input of [null,'https://example.com','abc.def.ghi','METROFLEX-DEMO:abc','METROFLEX-DEMO:abc.d ef.ghi','METROFLEX-DEMO:'+('X'.repeat(3000))+'.def.ghi'])
    assert.equal(isMetroFlexPayload(input),false)
})
test('scan size caps dimensions and preserves aspect ratio',()=>{
  assert.deepEqual(scanDimensions(4000,3000),{width:1600,height:1200})
  assert.deepEqual(scanDimensions(250,500),{width:250,height:500})
  assert.deepEqual(scanDimensions(3000,4000),{width:1200,height:1600})
  assert.throws(()=>scanDimensions(0,200))
  assert.throws(()=>scanDimensions(Infinity,1))
})
test('image file validation accepts common raster images and rejects invalid types or sizes',()=>{
  for(const type of ['image/png','image/jpeg','image/webp'])
    assert.doesNotThrow(()=>validateImageFile({type,size:5000}))
  for(const file of [null,{type:'image/svg+xml',size:50},{type:'image/png',size:0},{type:'image/png',size:MAX_QR_FILE_BYTES+1}])
    assert.throws(()=>validateImageFile(file))
})
test('blank image does not decode; malformed pixel buffer is rejected',()=>{
  assert.equal(decodePixels(new Uint8ClampedArray(100*100*4).fill(255),100,100),null)
  assert.throws(()=>decodePixels(new Uint8ClampedArray(3),100,100))
})
