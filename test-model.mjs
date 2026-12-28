import {test} from 'node:test';
import assert from 'node:assert/strict';
import {active,block,flags,midpoint,projection,today} from './site/model.mjs';
const date='2026-12-28',quotes=[{end:'2027-06-30',price:.04},{end:'2027-12-31',price:.08}];
test('calendar rollover and horizon limits',()=>{
 assert.equal(today(Date.parse('2026-12-28T16:00Z')),'2026-12-29');
 for(const r of [.5,1,2]){
   assert.ok(Math.abs(projection(184,quotes,date,r)-.04)<1e-10);
   assert.ok(Math.abs(projection(368,quotes,date,r)-.08)<1e-10);
 }
 assert.equal(projection(369,quotes,date),null);
 assert.equal(projection(90,quotes,'2027-12-31'),null);
 assert.equal(projection(365,[{...quotes[0],price:.2},quotes[1]],date),null);
 assert.equal(projection(30,quotes,date).toFixed(5),'0.00663');
});
test('expired inputs and failed collection never count as fresh',()=>{
 const r={ok:true,at:date,value:0},now=Date.parse(date);
 assert.ok(active(r,15,now));assert.ok(!active(r,15,now+16*60000));assert.ok(!active({...r,ok:false},15,now));
});
test('joint signal excludes current day from baseline',()=>{
 const rows=Array.from({length:90},()=>['2023-12-10',2,0,3,0]);
 rows.push(['2024-01-01',10,0,8,0],['2024-01-02',0,0,null,0]);
 assert.deepEqual(flags(rows,90).slice(-2).map(r=>r[4]),[1,null]);
 assert.equal(block(rows,7,3,0),null);
});
test('order book midpoint rejects crossed or incomplete bids',()=>{
 assert.equal(midpoint({event_type:'book',bids:[{price:'0.07'}],asks:[{price:'0.09'}]}),.08);
 assert.equal(midpoint({best_bid:'0.08',best_ask:'0.04'}),null);
 assert.equal(midpoint({event_type:'book',bids:[],asks:[]}),null);
})
