// Schematic artwork, not geographic coordinates. Actual adjacency, active
// status, routing, fares and transfers are always provided by FastAPI.
export const LINE_COLORS={Blue:'#1765a5',Green:'#26805d',Yellow:'#c18a28'}
export const MAP_WIDTH=1470,MAP_HEIGHT=800
const code=i=>'MF'+String(i).padStart(3,'0')
export const MAP_POINTS=Object.fromEntries([
  ...Array.from({length:14},(_,i)=>[code(i+1),{x:110+95*i,y:260,label:i===3?'above':i===13?'right':i%2?'below2':'below'}]),
  ...Array.from({length:12},(_,i)=>[code(i+15),{x:1345-95*i,y:112,label:i%2?'below2':'below'}]),
  [code(27),{x:515,y:374,label:'right'}],
  ...Array.from({length:14},(_,i)=>[code(i+28),{x:100+95*i,y:480,label:i===2?'above':i%2?'below2':'below'}]),
  ...Array.from({length:10},(_,i)=>[code(i+42),{x:110+135*i,y:710,label:i%2?'below2':'below'}])
])
export function edgeKey(a,b){return [a,b].sort().join('|')}
const bends={
  [edgeKey('MF004','MF028')]:[{x:395,y:392},{x:100,y:392}],
  [edgeKey('MF030','MF042')]:[{x:290,y:610},{x:110,y:610}]
}
export function edgePath(a,b){
  const first=MAP_POINTS[a],last=MAP_POINTS[b]
  if(!first||!last)return null
  let middle=bends[edgeKey(a,b)]||[]
  if((a==='MF028'&&b==='MF004')||(a==='MF042'&&b==='MF030'))middle=[...middle].reverse()
  return [first,...middle,last].map((p,i)=>(i?'L':'M')+p.x+' '+p.y).join(' ')
}
export function activeTopology(network){
  const byCode=new Map((network?.stations||[]).map(s=>[s.code,s]))
  const stationCodes=new Set((network?.corridors||[]).flatMap(c=>c.station_codes))
  const members=new Map([...stationCodes].map(c=>[c,[]]))
  const edges=[]
  for(const corridor of network?.corridors||[]){
    corridor.station_codes.forEach((c,i)=>{
      if(!members.get(c).includes(corridor.id))members.get(c).push(corridor.id)
      if(i>0){
        const a=corridor.station_codes[i-1],b=c
        edges.push({a,b,line:corridor.id,key:edgeKey(a,b),active:Boolean(byCode.get(a)?.is_active&&byCode.get(b)?.is_active)})
      }
    })
  }
  const stations=[...stationCodes].map(c=>({
    ...(byCode.get(c)||{code:c,name:c,id:null,is_active:false}),lines:members.get(c)
  }))
  return {stations,edges,missingPositions:stations.filter(s=>!MAP_POINTS[s.code]).map(s=>s.code)}
}
export function routeEdges(plan){
  return new Set((plan?.legs||[]).flatMap(leg=>leg.station_codes.slice(1).map((b,i)=>leg.line+':'+edgeKey(leg.station_codes[i],b))))
}
export function planKey(source,destination,fare){return [source,destination,fare].join(':')}
export function isRouteSelectionValid(stations,source,destination){
  return String(source)!==String(destination)&&[source,destination].every(id=>stations.some(s=>s.is_active&&String(s.id)===String(id)))
}
export function stationLabel(name){
  const shortened=name
    .replace('Puratchi Thalaivar Dr. M.G. Ramachandran Central Metro','Central')
    .replace('Puratchi Thalaivi Dr. J. Jayalalitha CMBT Metro','CMBT')
    .replace('Arignar Anna Alandur Metro','Alandur')
    .replace('OTA - Nanganallur Road','Nanganallur Rd')
    .replace('Poonamallee Government Hospital Metro','Poonamallee Govt. Hospital')
    .replace(/ Metro$/,'')
  const words=shortened.split(' '),lines=[]
  let current=''
  for(const word of words){
    if(current&&(current+' '+word).length>15){lines.push(current);current=word}
    else current=current?current+' '+word:word
  }
  if(current)lines.push(current)
  return lines
}
export function stationMatches(station,query){return (station.name+' '+station.code+' '+station.lines.join(' ')).toLowerCase().includes(query.trim().toLowerCase())}
