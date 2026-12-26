import React,{useState,useEffect,useMemo,useRef} from 'react'
import {makeClient,money} from './api.js'
import {useConnectionRevision} from './PwaShell.jsx'
import {LINE_COLORS,MAP_WIDTH,MAP_HEIGHT,MAP_POINTS,activeTopology,edgePath,routeEdges,stationLabel,stationMatches,planKey,isRouteSelectionValid} from './network.js'
import './network.css'

const networkApi=makeClient()
const lineColor=line=>LINE_COLORS[line]||'#596c68'
const lineLabel=line=>line==='Yellow'?'Phase II branch':line+' line'
function LineChip({line,label}){return <span className="np-line-chip"><i style={{background:lineColor(line)}}/>{label||lineLabel(line)}</span>}
function StationChoice({stations,label,value,onChange,exclude}){
  return <label className="field np-choice"><span>{label}</span><select value={value} onChange={e=>onChange(e.target.value)}>
    <option value="">Select a station</option>
    {stations.filter(s=>String(s.id)!==String(exclude)).map(s=><option key={s.code} value={s.id}>{s.name} · {s.lines.map(lineLabel).join(' / ')}</option>)}
  </select></label>
}
function MapStation({station,selected,route,source,destination,onSelect}){
  const p=MAP_POINTS[station.code];if(!p)return null
  const endpoint=String(station.id)===String(source)?'From':String(station.id)===String(destination)?'To':null
  const inRoute=route.has(station.code)
  const color=station.lines.length>1?'#233e3b':lineColor(station.lines[0])
  const lx=p.label==='right'?14:0,ly=p.label==='above'?-18:p.label==='right'?4:p.label==='below2'?42:24
  const labelLines=stationLabel(station.name)
  return <g className={'np-station'+(selected?' np-selected':'')+(!station.is_active?' np-inactive':'')+(route.size&&!inRoute&&!endpoint?' np-dim':'')}
    transform={'translate('+p.x+' '+p.y+')'} role="button" tabIndex={0}
    aria-label={station.name+' · '+station.lines.map(lineLabel).join(', ')+(station.is_active?'':' · unavailable')+(endpoint?' · '+endpoint:'')}
    aria-pressed={selected} onClick={()=>onSelect(station.code)}
    onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();onSelect(station.code)}}}>
    <title>{station.name+' · '+station.lines.map(lineLabel).join(' / ')+(station.is_active?'':' · unavailable')}</title>
    <circle className="np-hit" r={18} fill="transparent"/>
    {(selected||endpoint)&&<circle r={endpoint?16:14} fill={endpoint?'#d9ead8':'#e0eee9'} stroke={endpoint?'#1b634e':'#9abdb0'} strokeWidth="1.8"/>}
    <circle r={station.lines.length>1?8:5.7} fill={inRoute?color:'#fff'} stroke={station.is_active?color:'#90a099'} strokeWidth={station.lines.length>1?3:2.3} strokeDasharray={station.is_active?undefined:'3 2'}/>
    {station.lines.length>1&&<circle r={2.8} fill={inRoute?'white':color}/>}
    <text className="np-node-label" x={lx} y={ly} textAnchor={p.label==='right'?'start':'middle'}>{labelLines.map((l,i)=><tspan key={i} x={lx} dy={i?14:0}>{l}</tspan>)}</text>
    {endpoint&&<g transform={p.label==='above'?'translate(-34 -7)':'translate(0 -28)'}><rect x="-21" y="-13" width="42" height="19" rx="7" fill="#17483c"/><text x="0" y="0" textAnchor="middle" fill="white" fontSize="10" fontWeight="800">{endpoint}</text></g>}
  </g>
}
function NetworkMap({network,topology,plan,source,destination,onSetSource,onSetDestination}){
  const [inspected,setInspected]=useState(''),[query,setQuery]=useState(''),[zoom,setZoom]=useState(1)
  const mapScroll=useRef(null)
  const station=topology.stations.find(s=>s.code===inspected)
  const selectedEdges=useMemo(()=>routeEdges(plan),[plan])
  const route=useMemo(()=>new Set(plan?.route.map(s=>s.code)||[]),[plan])
  const matches=query.trim()?topology.stations.filter(s=>stationMatches(s,query)).slice(0,8):[]
  const activeCount=topology.stations.filter(s=>s.is_active).length
  const width=zoom==='fit'?'100%':'max(100%, '+Math.round(1220*zoom)+'px)'
  function inspect(s){setInspected(s.code);setQuery('');const container=mapScroll.current,p=MAP_POINTS[s.code],svg=container?.querySelector('svg');if(container&&p&&svg){const x=p.x*svg.getBoundingClientRect().width/MAP_WIDTH;container.scrollTo({left:Math.max(0,x-container.clientWidth/2),behavior:'smooth'})}}
  return <section className="panel np-map-panel">
    <div className="np-panel-heading"><div><h2>Metro network</h2><p>{activeCount} mapped active stations · {network.corridors.length} modeled corridors</p></div><span className="np-map-note">Schematic · not to scale</span></div>
    <div className="np-map-toolbar">
      <div className="np-search"><label><span>Find a station</span><input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Search name or code" /></label>
        {query.trim()&&<div className="np-search-results" role="group" aria-label="Station search results">{matches.length?matches.map(s=><button key={s.code} type="button" onClick={()=>inspect(s)}>{s.name}<small>{s.lines.join(' / ')}{!s.is_active?' · unavailable':''}</small></button>):<p>No matching station.</p>}</div>}
      </div>
      <div className="np-zoom" role="group" aria-label="Map zoom"><button type="button" aria-label="Zoom out" disabled={zoom!=='fit'&&zoom<=0.75} onClick={()=>setZoom(z=>z==='fit'?0.75:Math.max(.75,z-.25))}>−</button><button type="button" aria-label="Fit map" aria-pressed={zoom==='fit'} onClick={()=>setZoom('fit')}>Fit</button><button type="button" aria-label="Zoom in" disabled={zoom!=='fit'&&zoom>=1.75} onClick={()=>setZoom(z=>z==='fit'?1:Math.min(1.75,z+.25))}>+</button><button type="button" aria-label="Reset map zoom" onClick={()=>setZoom(1)}>Reset</button></div>
    </div>
    <div className="np-legend">{network.corridors.map(c=><LineChip key={c.id} line={c.id} label={c.label}/>)}<span><i className="np-transfer-mark"/>Interchange</span><span><i className="np-unavailable-mark"/>Unavailable</span>{plan&&<span><i className="np-highlight-mark"/>Selected route</span>}</div>
    <div className="np-map-scroll" ref={mapScroll} tabIndex={0} aria-label="Scrollable schematic network. Select a station to inspect it.">
      <svg viewBox={'0 0 '+MAP_WIDTH+' '+MAP_HEIGHT} style={{width,display:'block',height:'auto'}} xmlns="http://www.w3.org/2000/svg" className="np-map" aria-label="MetroFlex station diagram">
        <rect width={MAP_WIDTH} height={MAP_HEIGHT} rx="12" fill="#f8faf7"/>
        <text x="70" y="45" className="np-map-caption">BLUE LINE · NORTHERN SECTION</text>
        <text x="70" y="208" className="np-map-caption">BLUE LINE · AIRPORT TO CENTRAL</text>
        <text x="157" y="439" className="np-map-caption">GREEN LINE</text>
        <text x="157" y="662" className="np-map-caption">PHASE II BRANCH · MODELED CONNECTION</text>
        {topology.edges.map(e=>{
          const d=edgePath(e.a,e.b);if(!d)return null
          const highlighted=selectedEdges.has(e.line+':'+e.key)
          return <path key={e.line+':'+e.key} d={d} stroke={lineColor(e.line)} fill="none" strokeWidth={highlighted?8:4.5}
            strokeLinejoin="round" strokeLinecap="round" strokeDasharray={e.active?undefined:'7 7'} opacity={e.active?(plan&&!highlighted ? .22 : .92):.25}/>
        })}
        {topology.stations.map(s=><MapStation key={s.code} station={s} selected={s.code===inspected} route={route} source={source} destination={destination} onSelect={setInspected}/>)}
      </svg>
    </div>
    <div className="np-inspector">
      <div><small>{station?'Selected station':'Explore the map'}</small><strong>{station?station.name:'Select a station dot or search above'}</strong>{station&&<div className="np-inspector-lines">{station.lines.map(l=><LineChip line={l} key={l}/>)}{!station.is_active&&<span className="np-unavailable-text">Unavailable in database</span>}</div>}</div>
      {station&&<div className="np-inspector-actions"><button className="button secondary" disabled={!station.is_active||String(station.id)===String(source)} onClick={()=>onSetSource(String(station.id))}>Use as boarding</button><button className="button primary" disabled={!station.is_active||String(station.id)===String(destination)} onClick={()=>onSetDestination(String(station.id))}>Use as destination</button></div>}
    </div>
    {topology.missingPositions.length>0&&<p className="np-warning">Some configured stations have no diagram position. Use the itinerary list for those stations.</p>}
    {network.missing_codes.length>0&&<p className="np-warning">{network.missing_codes.length} expected stations are missing from PostgreSQL and cannot be selected.</p>}
    {network.unmapped_active_stations.length>0&&<p className="np-warning">{network.unmapped_active_stations.length} active database stations are outside the current routing graph.</p>}
    <p className="np-fine">{network.note} Select or zoom the schematic; no live train location or service availability is represented.</p>
  </section>
}
function Itinerary({plan,context,onBook,onBack}){
  const changes=new Map(plan.interchanges.map(x=>[x.station.code,x]))
  return <section className="panel np-itinerary">
    <div className="np-panel-heading"><div><h2>Journey itinerary</h2><p>Minimum-stop path used by the virtual gate rules.</p></div><span className="np-route-stops">{plan.stop_count} {plan.stop_count===1?'stop':'stops'}</span></div>
    <div className="np-legs">{plan.legs.map((leg,index)=><div className="np-leg" key={leg.line+index} style={{'--np-line':lineColor(leg.line)}}><LineChip line={leg.line} label={leg.label}/><strong>{leg.from_station.name} → {leg.to_station.name}</strong><small>{leg.stops} {leg.stops===1?'stop':'stops'}</small></div>)}</div>
    <details className="np-station-details" open={plan.route.length<=9}><summary>All {plan.route.length} stations, including boarding</summary>
      <ol>{plan.route.map((s,i)=><li key={s.code}><i className={i===0||i===plan.route.length-1?'np-endpoint':''}/><div><strong>{s.name}</strong>{i===0?<small>Boarding station</small>:i===plan.route.length-1?<small>Destination</small>:changes.has(s.code)?<small>Change from {lineLabel(changes.get(s.code).from_line)} to {lineLabel(changes.get(s.code).to_line)}</small>:<small>Stop {i}</small>}</div></li>)}</ol>
    </details>
    {context?<button className="button secondary full" onClick={onBack}>Back to my journeys <span>→</span></button>:<button className="button primary full" onClick={()=>onBook({source:String(plan.source_id),destination:String(plan.destination_id),type:plan.fare_type})}>Use this route for booking <span>→</span></button>}
    <p className="np-fine">{context?'Planning only. To modify an issued ticket, use Change destination under My journeys.':'No payment occurs here. Booking recalculates the fare before payment.'}</p>
  </section>
}
export default function NetworkPlanner({initial,context,onBook,onBack}){
  const connectionRevision=useConnectionRevision()
  const initialized=useRef(Boolean(initial))
  const [network,setNetwork]=useState(null),[networkError,setNetworkError]=useState(''),[retry,setRetry]=useState(0)
  const [source,setSource]=useState(initial?.source||''),[destination,setDestination]=useState(initial?.destination||''),[type,setType]=useState(initial?.type||'discounted')
  const [result,setResult]=useState(null),[pending,setPending]=useState(false),[routeError,setRouteError]=useState(null)
  useEffect(()=>{
    const controller=new AbortController();setNetworkError('');setNetwork(null)
    networkApi('/network',{signal:controller.signal}).then(data=>{if(!controller.signal.aborted){setNetwork(data)
      const active=data.stations.filter(s=>s.is_active)
      if(!initialized.current){initialized.current=true;const airport=active.find(s=>s.code==='MF001')||active[0];const central=active.find(s=>s.code==='MF014'&&s.id!==airport?.id)||active.find(s=>s.id!==airport?.id)
        setSource(airport?String(airport.id):'');setDestination(central?String(central.id):'')}
    }}).catch(e=>{if(!controller.signal.aborted)setNetworkError(e.status===404?'Network API not installed. Register the Phase 16 router in backend/main.py and restart FastAPI.':e.message)})
    return ()=>controller.abort()
  },[retry,initial,connectionRevision])
  const topology=useMemo(()=>activeTopology(network),[network])
  const available=topology.stations.filter(s=>s.is_active)
  const valid=Boolean(network&&isRouteSelectionValid(available,source,destination))
  const key=planKey(source,destination,type)
  useEffect(()=>{
    setResult(null);setRouteError(null)
    if(!valid){setPending(false);return}
    const controller=new AbortController();setPending(true)
    networkApi('/network/plan?'+new URLSearchParams({source_id:source,destination_id:destination,fare_type:type}),{signal:controller.signal})
      .then(data=>{if(!controller.signal.aborted)setResult({key,data})})
      .catch(e=>{if(!controller.signal.aborted)setRouteError({key,message:e.message})})
      .finally(()=>{if(!controller.signal.aborted)setPending(false)})
    return ()=>controller.abort()
  },[valid,key,source,destination,type,network])
  const plan=valid&&result?.key===key?result.data:null
  const error=valid&&routeError?.key===key?routeError.message:''
  function changeSource(value){setSource(value);if(value===destination)setDestination('')}
  function changeDestination(value){setDestination(value);if(value===source)setSource('')}
  if(!network)return <section className="panel np-loading">{networkError?<><div className="alert error" role="alert">{networkError}</div><button className="button secondary" onClick={()=>setRetry(n=>n+1)}>Retry network</button></>:<p role="status">Loading the MetroFlex network…</p>}</section>
  return <div className="np-layout">
    {context&&<div className="np-context"><strong>Viewing ticket {context.id.slice(0,8).toUpperCase()} · version {context.version}</strong><p>The initial route uses the latest stored destination. Changing planner selections is a preview only; it does not modify the ticket or show your live location.</p></div>}
    <section className="panel np-planning"><div className="np-panel-heading"><div><h2>Plan your journey</h2><p>Choose stations on the map or from the lists.</p></div></div>
      <div className="np-inputs"><StationChoice label="Boarding station" stations={available} value={source} exclude={destination} onChange={changeSource}/>
        <button type="button" className="button secondary np-swap" aria-label="Swap route stations" disabled={!source||!destination} onClick={()=>{setSource(destination);setDestination(source)}}>⇄</button>
        <StationChoice label="Destination" stations={available} value={destination} exclude={source} onChange={changeDestination}/>
        <label className="field np-fare-type"><span>Fare type</span><select value={type} onChange={e=>setType(e.target.value)}><option value="discounted">Digital fare</option><option value="standard">Standard fare</option></select></label>
      </div>
      {error&&<div className="alert error" role="alert">{error}</div>}
      {!valid&&<p className="np-fine" role="status">Choose two different available stations. If a saved station is inactive, choose another to preview a route.</p>}
      <div className="np-estimates" aria-live="polite"><div className="np-estimate np-fare"><span>Estimated fare</span><strong>{plan?money(plan.amount_paise):'—'}</strong><small>{pending?'Calculating…':'One passenger · demo quote'}</small></div><div className="np-estimate"><span>Stops</span><strong>{plan?plan.stop_count:'—'}</strong><small>After boarding</small></div><div className="np-estimate"><span>Line changes</span><strong>{plan?plan.interchange_count:'—'}</strong><small>{plan?plan.interchange_count?'Interchanges required':'Direct journey':'Based on planned route'}</small></div></div>
      {plan&&type==='discounted'&&<p className="np-fine">Standard fare {money(plan.standard_fare_paise)} · digital fare {money(plan.amount_paise)} from the existing fare matrix.</p>}
    </section>
    <NetworkMap network={network} topology={topology} plan={plan} source={source} destination={destination} onSetSource={changeSource} onSetDestination={changeDestination}/>
    {plan&&<Itinerary key={key} plan={plan} context={context} onBook={onBook} onBack={onBack}/>}
  </div>
}
