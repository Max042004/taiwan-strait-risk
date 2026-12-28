// Run on deployment changes to check live subscriptions from the hosted runner.
import fs from 'node:fs';
import {midpoint} from './site/model.mjs';
const {sources}=JSON.parse(fs.readFileSync('site/data.json'));
const assets=['attack','blockade'].flatMap(k=>sources[k].value?.map(q=>q.asset)??[]);
if(!assets.length)throw Error('No market tokens available');
const socket=new WebSocket('wss://ws-subscriptions-clob.polymarket.com/ws/market');
const seen=new Set();
const deadline=setTimeout(()=>{console.log('Valid books',seen.size,'of',assets.length);process.exit(seen.size?0:1)},12000);
socket.onopen=()=>socket.send(JSON.stringify({type:'market',assets_ids:assets,custom_feature_enabled:true}));
socket.onmessage=({data})=>{
  if(data==='PONG')return;
  for(const book of [JSON.parse(data)].flat()){
    if(book.event_type==='book'&&assets.includes(book.asset_id)&&midpoint(book)!==null)seen.add(book.asset_id);
  }
  if(seen.size===assets.length){
    clearTimeout(deadline);
    console.log('Validated live order books:',seen.size);
    socket.close();
  }
};
socket.onerror=()=>{console.error('Market stream unavailable');process.exit(1)};
