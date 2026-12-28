import {day,today,gap,block,median,flags,score,projection,active,midpoint,exercises} from './model.mjs';

const $=id=>document.getElementById(id);
const esc=v=>String(v??'—').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const tr=(...vals)=>'<tr>'+vals.map(v=>'<td>'+v+'</td>').join('')+'</tr>';
const fmt=t=>t?new Date(Date.parse(t)+day/3).toISOString().slice(0,16).replace('T',' '):'尚無資料';
const pct=v=>v===null?'—':(100*v).toFixed(2)+'%';
const kinds=['attack','blockade'],names=['領土進攻','本島封鎖'],ends=['2027-06-30','2027-12-31'];
const snapMinutes=45,sourceMinutes=90;
let horizon=30,sources={},generated,rows=[],results=[],busy=false,ws,connected=false;
let live=new Map(),lastMessage=0,lastQuote=0;
const custom=()=>$('simulate').checked;
const fields=()=>[...$('contracts').querySelectorAll('input')];
$('contracts').innerHTML=ends.map((end,i)=>tr(end,...kinds.map((k,j)=>'<input aria-label="'+end+names[j]+'百分比" id="'+k+i+'" type="number" min="0" max="99.99" step="0.01" disabled>'))).join('');
function price(k,i){
 const m=sources[k]?.value?.find(x=>x.end===ends[i]),q=live.get(m?.asset);
 if(connected&&q&&Date.now()-q.at<snapMinutes*60000&&q.at>=Date.parse(m.updated))return q.p;
 return active(sources[k],snapMinutes)&&active({ok:true,at:m?.updated,value:m?.price},snapMinutes)?m.price:null;
}
function curve(k){
 const points=[];
 for(const [i,end] of ends.entries()){
   if(end<=today())continue;
   const p=custom()?$(k+i).valueAsNumber/100:price(k,i);
   if(p===null||!(p>=0&&p<1)||p<points.at(-1)?.price)return [];
   points.push({end,price:p});
 }
 return points;
}
function forecast(){
 if(!custom())for(const k of kinds)ends.forEach((d,i)=>{
   const p=price(k,i);$(k+i).value=p==null||d<=today()?'':+(p*100).toFixed(4);
 });
 const curves=kinds.map(curve),calc=(c,t,r=1)=>pct(projection(t,c,today(),r));
 $('cards').innerHTML=curves.map((c,j)=>{
   const val=calc(c,horizon),low=calc(c,horizon,.5),high=calc(c,horizon,2);
   const hint=!c.length?'缺少有效報價或期限倒掛':val==='—'?'超出合約期限':low===high?'兩種時間假設結果相同':'敏感度 '+low+' – '+high;
   return '<div class="stat"><h3>'+names[j]+' · '+horizon+' 天</h3><strong>'+val+'</strong><small>'+hint+'</small></div>';
 }).join('');
 $('forecast').innerHTML=[7,30,90,365].map(t=>tr(t+' 天',...curves.map(c=>calc(c,t))).replace('<tr>',t===horizon?'<tr class="selected">':'<tr>')).join('');
 const available=curves.filter(c=>c.length).length;
 $('mode').textContent=custom()?'自訂情境':available===2?'市場換算':available?'部分報價缺失':'無有效報價';
 $('mode').classList.toggle('warn',custom()||available<2);
 const stream=connected&&live.size&&lastQuote&&Date.now()-lastQuote<snapMinutes*60000?'訂單簿更新 '+fmt(lastQuote)+'，未更新合約使用定時快照':'定時市場快照';
 $('stream').textContent=custom()?'自訂試算中，非市場報價':available?stream+'　·　基準日 '+today():'市場資料暫不可用，可在下方輸入自訂情境。';
 $('quoteTimes').textContent=kinds.map((k,j)=>names[j]+'抓取 '+fmt(sources[k]?.at)+(sources[k]?.ok?'':'（取用失敗）')+'，市場更新 '+(sources[k]?.value?.map(m=>fmt(m.updated)).join(' / ')||'—')).join('　');
}
function startStream(){
 const assets=kinds.flatMap(k=>sources[k]?.value?.filter(m=>m.end>today()).map(m=>m.asset)??[]);
 if(!assets.length||ws?.readyState<=1)return;
 const socket=new WebSocket('wss://ws-subscriptions-clob.polymarket.com/ws/market');ws=socket;
 lastMessage=Date.now();
 socket.onopen=()=>socket.send(JSON.stringify({type:'market',assets_ids:assets,custom_feature_enabled:true}));
 socket.onmessage=e=>{
   if(ws!==socket)return;
   lastMessage=Date.now();connected=true;
   if(e.data==='PONG')return;
   let msg;try{msg=JSON.parse(e.data)}catch{return}
   let change=false;
   for(const item of [msg].flat()){
     for(const book of item.price_changes??[item]){
       if(!assets.includes(book.asset_id)||!['book','best_bid_ask','price_change'].includes(item.event_type))continue;
       const stamp=Number(item.timestamp);
       if(!Number.isFinite(stamp)||Math.abs(Date.now()-stamp)>snapMinutes*60000||stamp<live.get(book.asset_id)?.at)continue;
       const p=midpoint(book);
       if(p===null)live.delete(book.asset_id);
       else live.set(book.asset_id,{at:stamp,p});
       if(p!==null)lastQuote=Math.max(lastQuote,stamp);
       change=true;
     }
   }
   if(change)forecast();
 };
 socket.onclose=()=>{if(ws===socket){connected=false;lastQuote=0;live.clear();forecast()}};
}
setInterval(()=>{
 if(!ws)return;
 if(Date.now()-lastMessage>35000)ws.close();
 else if(ws.readyState===1)ws.send('PING');
},10000);
$('horizon').onclick=e=>{
 if(!e.target.dataset.days)return;
 horizon=+e.target.dataset.days;
 for(const b of $('horizon').children)b.setAttribute('aria-pressed',String(+b.dataset.days===horizon));
 forecast();
};
$('simulate').onchange=()=>{for(const el of fields())el.disabled=!custom();forecast()};
$('contracts').oninput=forecast;
$('reset').onclick=()=>{$('simulate').checked=false;$('simulate').onchange()};

const labels=['共機架次','越線等架次','共艦艘日','公務船艘日'];
function history(){
 const x=sources.daily;
 rows=x?.value??[];
 $('activityBody').hidden=rows.length<365;
 if(rows.length<365){$('militaryStatus').textContent='日報不可用，暫停異常判讀。';return}
 const stale=!active(x,sourceMinutes)||gap(rows.at(-1)[0],today())>1;
 const n=+$('days').value;
 results=flags(rows,n);
 const series=results.filter(r=>r[0]>='2024'),last=series.at(-1);
 const count=(s,j)=>s.filter(r=>r[j]===1).length;
 const status=last[4]===null?'資料不足':last[4]?'海空同步異常':last[1]?'共機異常':last[2]?'共艦異常':'未達異常門檻';
 $('militaryStatus').classList.toggle('warn',stale||last[3]!==0);
 $('militaryStatus').textContent=(stale?'上次紀錄，非最新判讀　':'')+last[0]+' 日報 · '+status+'。近 30 天有 '+count(series.slice(-30),3)+' 天任一異常，'+count(series.slice(-30),4)+' 天同步異常。';
 $('windows').innerHTML=labels.map((s,i)=>tr(s,...[7,30,90].map(k=>{
   const ref=Array.from({length:12},(_,j)=>block(rows,k,i+1,j+1)).filter(v=>v!==null);
   return (block(rows,k,i+1,0)??'—')+' / '+(ref.length?median(ref):'—')+(ref.length<12?' ('+ref.length+')':'');
 }))).join('');
 $('week').innerHTML=rows.slice(-7).reverse().map(r=>tr('<a href="https://www.mnd.gov.tw/news/plaact/'+esc(r[5])+'">'+esc(r[0].slice(5))+'</a>',...r.slice(1,5).map(esc))).join('');
 const cases=exercises.map(([name,d,len])=>{
   const pos=series.findIndex(r=>r[0]===d);
   if(pos<7)return '';
   const before=count(series.slice(pos-7,pos),4),first=series.slice(pos,pos+len+1).find(r=>r[4]);
   return tr(name,d,before+' 天',first?.[0].slice(5)??'—');
 }).join('');
 const tests=score(series).map(([y,k,v,w])=>tr(y,k,v.toFixed(4),w.toFixed(4))).join('');
 $('backtest').innerHTML='<table>'+tr('軍演','首日','前 7 天同步','同期首次同步')+cases+'</table><p>觀察到結束後一日，涵蓋隔晨才公布的日報。同步反映活動強度，四個案例不足以估計開戰率。</p><table>'+tr('測試年','週數','上週分組','歷史平均')+tests+'</table><p>以週二到週一為單位，預測下週有無任一異常。只用當年以前的資料，分別按上週狀態分組與不分組估計。Brier 分數越小越好。排除缺資料的週轉移。</p>';
 chart();
}
function chart(){
 if(!rows.length)return;
 const j=+$('metric').value,series=Array.from({length:13},(_,i)=>block(rows,7,j,12-i));
 const max=Math.max(1,...series),width=Math.max(285,$('chart').clientWidth),step=width/13;
 let plot='<svg viewBox="0 0 '+width+' 210" role="img" aria-label="13 週合計，依序為 '+series.join('、')+'">';
 series.forEach((v,i)=>{
  const x=step*(i+.5),y=175-139*(v/max),d=rows.at(-1-7*(12-i))[0].slice(5).replace('-','/');
  plot+='<rect x="'+(x-step*.32)+'" y="'+y+'" width="'+(step*.64)+'" height="'+(175-y)+'" rx="4" fill="'+(i===12?'#047871':'#a1d8cf')+'"><title>'+esc(d)+' · '+v+'</title></rect><text text-anchor="middle" x="'+x+'" y="'+(y-7)+'" font-size="'+(width<500?10:13)+'" fill="#173640">'+(v??'—')+'</text>';
  if(width>560||i%3===0)plot+='<text text-anchor="middle" x="'+x+'" y="198" font-size="11" fill="#52717c">'+esc(d)+'</text>';
 });$('chart').innerHTML=plot+'</svg>';
}
$('days').onchange=history;$('metric').onchange=chart;window.addEventListener('resize',chart);
function csv(){
 const header='report_date,pla_aircraft_sorties,crossed_or_entered,pla_navy_ships,official_ships,mnd_report_url,lookback_days,air_flag,navy_flag,either_flag,joint_flag';
 return [header,...rows.map((r,i)=>[...r.slice(0,5),r[5]?'https://www.mnd.gov.tw/news/plaact/'+r[5]:'',$("days").value,...results[i].slice(1)].join(","))].join("\r\n")
}
$("save").onclick=()=>{const url=URL.createObjectURL(new Blob([csv()],{type:"text/csv;charset=utf-8"})),a=document.createElement("a");a.href=url;a.download="taiwan-daily-"+$("days").value+".csv";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};

function publicData(){
 const specs=[
 ['flights','桃園機場 · 今日離場','https://data.gov.tw/dataset/26194',v=>['取消 '+v.cancelled+' / '+v.scheduled+' 班',v.date+' · 共掛合併估算，原因未分類']],
 ['port','高雄港 · 近 24 小時','https://data.gov.tw/dataset/16826',v=>[v.arrivals+' 進 / '+v.departures+' 出',fmt(v.as_of)+' · 扣除移泊']],
 ['fx','新台幣 / 美元','https://www.cbc.gov.tw/tw/lp-645-1.html',v=>[v.at(-1)[1].toFixed(3),v.at(-1)[0]+' · 5 交易日變化 '+((v.at(-1)[1]/v.at(-6)[1]-1)*100).toFixed(2)+'%']],
 ['us','美國國務院','https://travel.state.gov/en/international-travel/travel-advisories/destination.twn.html',v=>['旅遊警示 '+v.level+' 級',v.date+' · 旅遊警示不代表撤人令']],
 ['japan','日本外務省','https://www.anzen.mofa.go.jp/info/pcinfectionspothazardinfo_008.html',v=>[v.clear?'未列危險警示':'需查閱最新原文','台灣危險資訊']],
 ['jwc','船舶戰險 · JWC','https://lmalloyds.com/specialist-areas/underwriting/listed-areas/',v=>[v.taiwan?'名單提及 Taiwan':'未見 Taiwan 字樣',v.date+' · '+v.code+'，未比對區域座標']]
 ];
 $('sources').innerHTML=specs.map(([key,title,url,render])=>{
   const r=sources[key],v=r?.value,ok=active(r,sourceMinutes)&&!(key==='flights'&&v.date!==today());
   const [main,note]=v?render(v):['無資料','沒有可用紀錄'];
   return '<div class="tile"><a href="'+url+'">'+title+' ↗</a><strong>'+esc(main)+'</strong><small>'+esc(note)+'</small><small class="'+(ok?'':'warn')+'">'+(ok?'查詢 ':'未更新 · 上次 ')+fmt(r?.at)+'</small></div>';
 }).join('');
 const r=sources.coast;
 $('coast').innerHTML='<small>'+(active(r,sourceMinutes)?'查詢 ':'未更新 · 上次 ')+fmt(r?.at)+'</small>'+(r?.value?.items.map(t=>'<a href="https://www.cga.gov.tw/GipOpen/wSite/ct?xItem='+esc(t.id)+'&amp;ctNode=650&amp;mp=9997">'+esc(t.date)+'　'+esc(t.title)+' ↗</a>').join('')||'<p>本次沒有可顯示的相關標題。</p>');
}
function show(){
 $('stamp').textContent='台灣時間 · 最近彙整 '+fmt(generated);
 const out=Object.entries(sources).filter(([k,r])=>!active(r,kinds.includes(k)?snapMinutes:sourceMinutes));
 $('problem').hidden=!out.length;
 $('problem').textContent=out.length+' 項資料抓取失敗或過期。請核對各欄時間，缺值不代表平安。';
 publicData();history();forecast();startStream();
}
async function refresh(){
 if(busy)return;
 busy=true;$('refresh').disabled=true;
 try{
   const response=await fetch('./data.json?t='+Math.floor(Date.now()/60000),{cache:'no-store',signal:AbortSignal.timeout(15000)});
   if(!response.ok)throw Error('Snapshot unavailable');
   const data=await response.json();
   if(!data.sources?.daily||!Number.isFinite(Date.parse(data.generated)))throw Error('Invalid snapshot');
   if(!generated||Date.parse(data.generated)>=Date.parse(generated)){
     generated=data.generated;sources=data.sources;
   }
   show();
 }catch(err){
   if(generated){history();publicData();forecast()}
   $('problem').hidden=false;$('problem').textContent='更新中斷，請檢查網路或稍後重試。缺資料時請勿依賴試算。';
   if(!generated)$('stamp').textContent='資料尚未載入';
   console.error(err);
 }finally{busy=false;$('refresh').disabled=false}
}
$('checks').onchange=()=>{
 const [a,b,c]=[...$('checks').querySelectorAll('input')].map(x=>x.checked);
 $('action').textContent=c?'以官方警報、避難指示為準，不再使用事前推估。':a||b?'需重新評估，先確認影響範圍、交通、藥品和家人聯絡。':'未勾選額外事件，不代表已排除風險。';
};
$('checks').onchange();$('refresh').onclick=refresh;
document.addEventListener('visibilitychange',()=>{if(!document.hidden)refresh()});
setInterval(refresh,60000);refresh();
