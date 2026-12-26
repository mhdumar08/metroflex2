import React,{useEffect,useRef,useState} from 'react'
import {decodeFrame,decodeImageFile,isMetroFlexPayload} from './qr.js'

export default function QRScanner({onDecoded,decoded,disabled}){
  const [camera,setCamera]=useState(false),[starting,setStarting]=useState(false)
  const [reading,setReading]=useState(false),[error,setError]=useState(''),[hint,setHint]=useState('')
  const video=useRef(null), fileRef=useRef(null), alive=useRef(true), generation=useRef(0)
  const callback=useRef(onDecoded)
  callback.current=onDecoded
  useEffect(()=>{alive.current=true;return()=>{alive.current=false;generation.current++}},[])
  useEffect(()=>{
    if(!camera)return
    let stopped=false,stream,frame=0,last=0
    const canvas=document.createElement('canvas')
    const stop=()=>{
      stopped=true
      if(frame)cancelAnimationFrame(frame)
      stream?.getTracks().forEach(track=>track.stop())
      if(video.current)video.current.srcObject=null
    }
    const read=(now)=>{
      if(stopped)return
      try {
        if(now-last>=250&&video.current?.readyState>=2){
          last=now
          const value=decodeFrame(video.current,video.current.videoWidth,video.current.videoHeight,canvas)
          if(value&&isMetroFlexPayload(value)){
            stop();setCamera(false);setStarting(false);setHint('');setError('')
            callback.current(value);return
          }
          if(value)setHint('Not a MetroFlex demo QR. Try another ticket.')
        }
      }catch(e){stop();setCamera(false);setStarting(false);setError('Camera scan failed. Upload a QR image instead.');return}
      frame=requestAnimationFrame(read)
    }
    ;(async()=>{
      try{
        if(!navigator.mediaDevices?.getUserMedia)throw new Error('Camera unavailable on this browser or connection.')
        stream=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:'environment'},width:{ideal:1280},height:{ideal:720}},audio:false})
        if(stopped){stream.getTracks().forEach(track=>track.stop());return}
        video.current.srcObject=stream
        await video.current.play()
        if(stopped)return
        setStarting(false);frame=requestAnimationFrame(read)
      }catch(e){
        if(!stopped){stop();setCamera(false);setStarting(false);setError(e.name==='NotAllowedError'?'Camera permission denied. You can upload a QR image instead.':'Camera unavailable. Check permissions or upload a QR image.')}
      }
    })()
    return stop
  },[camera])
  useEffect(()=>{
    if(disabled&&camera){setCamera(false);setStarting(false)}
  },[disabled,camera])
  useEffect(()=>{
    const offline=()=>{setCamera(false);setStarting(false);setHint('');generation.current++;setReading(false);callback.current(null)}
    window.addEventListener('offline',offline);return()=>window.removeEventListener('offline',offline)
  },[])
  function start(){
    setError('');setHint('');callback.current(null);setStarting(true);setCamera(true)
  }
  function stop(){
    setCamera(false);setStarting(false);setHint('')
  }
  async function upload(e){
    const file=e.target.files?.[0];e.target.value=''
    if(!file)return
    const id=++generation.current
    callback.current(null);setReading(true);setError('');setHint('')
    try{
      const value=await decodeImageFile(file)
      if(!value)throw new Error('No readable QR code found. Use a clear, uncropped ticket image.')
      if(!isMetroFlexPayload(value))throw new Error('This is not a MetroFlex demo ticket QR.')
      if(alive.current&&id===generation.current)callback.current(value)
    }catch(e){if(alive.current&&id===generation.current)setError(e.message)}
    finally{if(alive.current&&id===generation.current)setReading(false)}
  }
  return <div className="scanner">
    <h3>Read a ticket QR</h3>
    <p className="fine">Use a downloaded MetroFlex PNG or point the camera at a demo ticket. Images are decoded locally; gate validation runs only when you press the validation button.</p>
    {camera&&<div className="camera-frame"><video ref={video} autoPlay playsInline muted aria-label="Live QR scanner camera"/><div className="scan-target"/>{starting&&<span className="camera-status">Waiting for camera…</span>}</div>}
    <div className="scanner-actions">
      <button type="button" className="button secondary" onClick={camera?stop:start} disabled={disabled||reading}>{camera?'Stop camera':'Start camera'}</button>
      <button type="button" className="button secondary" onClick={()=>fileRef.current?.click()} disabled={disabled||camera||reading}>{reading?'Reading image…':'Upload QR image'}</button>
      <input ref={fileRef} type="file" accept="image/png,image/jpeg,image/webp" aria-label="Upload ticket QR image" tabIndex={-1} onChange={upload} disabled={disabled||camera||reading} className="file-input"/>
    </div>
    {decoded&&<div className="scanner-ready" role="status"><span>✓ QR read. Ready for validation.</span><button type="button" className="text-button" onClick={()=>{callback.current(null);setError('')}} disabled={disabled}>Clear</button></div>}
    {hint&&<p className="fine" role="status">{hint}</p>}
    {error&&<div className="alert error" role="alert">{error}</div>}
  </div>
}
