import test from 'node:test'
import assert from 'node:assert/strict'
import {MAP_POINTS, MAP_WIDTH, MAP_HEIGHT, edgePath, edgeKey, activeTopology, routeEdges, planKey, isRouteSelectionValid, stationLabel, stationMatches} from '../src/network.js'

const station=(code,id,active=true,name=code)=>({code,id,is_active:active,name})
const net={stations:[station('MF001',41),station('MF004',94,true,'Arignar Anna Alandur Metro'),station('MF028',233,false)],
  corridors:[{id:'Blue',station_codes:['MF001','MF004']},{id:'Green',station_codes:['MF004','MF028','MF029']}]}

test('all 51 schematic codes are unique and inside the drawing',()=>{
  assert.equal(Object.keys(MAP_POINTS).length,51)
  const coords=new Set()
  for(const p of Object.values(MAP_POINTS)){assert.ok(p.x>0&&p.y>0&&p.x<MAP_WIDTH&&p.y<MAP_HEIGHT);coords.add(p.x+':'+p.y)}
  assert.equal(coords.size,51)
})
test('edge keys are undirected; edge paths preserve endpoint order',()=>{
  assert.equal(edgeKey('MF004','MF028'),edgeKey('MF028','MF004'))
  assert.match(edgePath('MF004','MF028'),/^M395 260 .*L100 480$/)
  assert.match(edgePath('MF028','MF004'),/^M100 480 .*L395 260$/)
  assert.equal(edgePath('MF999','MF004'),null)
})
test('topology deduplicates interchange and resolves real IDs, not codes as IDs',()=>{
  const t=activeTopology(net)
  assert.equal(t.stations.length,4)
  assert.deepEqual(t.stations.find(s=>s.code==='MF004').lines,['Blue','Green'])
  assert.equal(t.stations.find(s=>s.code==='MF004').id,94)
  assert.equal(t.stations.find(s=>s.code==='MF029').id,null)
  assert.deepEqual(t.edges.map(e=>e.active),[true,false,false])
})
test('unknown map station reported rather than drawn incorrectly',()=>{
  const t=activeTopology({stations:[station('MF999',99)],corridors:[{id:'Blue',station_codes:['MF999']}]})
  assert.deepEqual(t.missingPositions,['MF999'])
})
test('only API itinerary edges highlight, including reverse paths',()=>{
  const edges=routeEdges({legs:[{line:'Blue',station_codes:['MF004','MF003','MF002']},{line:'Green',station_codes:['MF002','MF028']}]})
  assert.deepEqual([...edges],['Blue:MF003|MF004','Blue:MF002|MF003','Green:MF002|MF028'])
  assert.equal(routeEdges(null).size,0)
})
test('selection requires two distinct available numeric DB IDs',()=>{
  const t=activeTopology(net)
  assert.ok(isRouteSelectionValid(t.stations,'41','94'))
  assert.ok(!isRouteSelectionValid(t.stations,'41','41'))
  assert.ok(!isRouteSelectionValid(t.stations,'41','233'))
  assert.ok(!isRouteSelectionValid(t.stations,'41',''))
  assert.ok(!isRouteSelectionValid(t.stations,'1','4'))
})
test('route state key changes with fare or order',()=>{
  assert.notEqual(planKey('41','94','discounted'),planKey('41','94','standard'))
  assert.notEqual(planKey('41','94','discounted'),planKey('94','41','discounted'))
})
test('full station search and long label abbreviations',()=>{
  const s=activeTopology(net).stations[1]
  assert.ok(stationMatches(s,'alandur'))
  assert.ok(stationMatches(s,'MF004'))
  assert.ok(stationMatches(s,'green'))
  assert.equal(stationLabel(s.name).join(' '),'Alandur')
  assert.deepEqual(stationLabel('Puratchi Thalaivar Dr. M.G. Ramachandran Central Metro'),['Central'])
})
