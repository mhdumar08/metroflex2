import test from 'node:test'
import assert from 'node:assert/strict'
import {todayIST,quickRange,rangeError,rangeQuery,dailyCsv} from '../src/adminUtils.js'

test('IST date rollover independent of browser time zone',()=>{
  assert.equal(todayIST(new Date('2026-12-26T18:29:00Z')),'2026-12-26')
  assert.equal(todayIST(new Date('2026-12-26T18:31:00Z')),'2026-12-27')
})
test('quick ranges include current day',()=>{
  assert.deepEqual(quickRange(7,'2026-12-26'),{from:'2026-12-20',to:'2026-12-26'})
  assert.deepEqual(quickRange(7,'2027-01-02'),{from:'2026-12-27',to:'2027-01-02'})
})
test('date range rejects invalid, future or over-90-day input',()=>{
  for(const r of [{from:'2026-02-30',to:'2026-12-26'},{from:'',to:'2026-12-26'},
                  {from:'2026-12-26',to:'2026-12-25'},{from:'2026-12-25',to:'2026-12-27'},
                  {from:'2026-01-01',to:'2026-12-26'}])assert.ok(rangeError(r,'2026-12-26'))
  assert.equal(rangeError(quickRange(90,'2026-12-26'),'2026-12-26'),'')
  assert.ok(rangeError(quickRange(91,'2026-12-26'),'2026-12-26'))
})
test('API query uses exact date boundaries',()=>{
  assert.equal(rangeQuery({from:'2026-12-20',to:'2026-12-26'}).toString(),'from_date=2026-12-20&to_date=2026-12-26')
})
test('CSV preserves exact paise and neutralizes unexpected formula strings',()=>{
  const output=dailyCsv([{date:'2026-12-26',simulated_gross_paise:2400,razorpay_test_gross_paise:800,bookings:2},
                         {date:'=HYPERLINK("x")',simulated_gross_paise:'=1+1'}])
  assert.match(output,/2026-12-26,2400,800,0,2,0,0,0,0,0\r\n/)
  assert.ok(!output.includes('='))
  assert.match(output,/Local gross \(paise\)/)
})
