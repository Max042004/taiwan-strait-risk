// Calendar days in Taipei. Quote maturities use the named contract dates.
export const day=86400000;
export const today=(time=Date.now())=>new Date(time+8*3600000).toISOString().slice(0,10);
export const gap=(a,b)=>(Date.parse(b)-Date.parse(a))/day;
export const sum=v=>v.reduce((a,b)=>a+b,0), avg=v=>sum(v)/v.length;
export function median(v){v.sort((a,b)=>a-b);return (v[Math.floor(v.length/2)]+v[Math.floor((v.length-1)/2)])/2}

export function projection(t,curve,date,r=1){
 const anchors=curve.map(x=>[gap(date,x.end),x.price]).filter(([dt])=>dt>0);
 if(!anchors.length||t>anchors.at(-1)[0]||t<0||!(r>0))return null;
 let start=0,H=0;
 for(const [end,p] of anchors){
   if(!Number.isFinite(p)||p<0||p>=1||end<=start)return null;
   const next=-Math.log1p(-p);
   if(next<H)return null;
   if(t<=end){
     // Only redistribute the first interval. Preserve every quoted endpoint.
     const early=start===0?Math.min(end,30):0;
     const f=(Math.min(t,early)*r+Math.max(0,t-start-early))/(early*r+end-start-early);
     return -Math.expm1(-H-(next-H)*f);
   }
   start=end;H=next;
 }
 return null;
}

export function block(rows,k,j,index){
 const end=rows.length-index*k;
 if(end<k)return null;
 const seq=rows.slice(end-k,end).map(r=>r[j]);
 return seq.includes(null)?null:sum(seq);
}
export const exercises=[["聯合利劍 A","2024-05-23",2],["聯合利劍 B","2024-10-14",1],["海峽雷霆等","2025-04-01",2],["正義使命","2025-12-29",2]];
function signal(rows,i,j,n){
 const prior=rows.slice(i-n,i).map(r=>r[j]).filter(x=>x!==null);
 if(rows[i][j]===null||prior.length<2)return null;
 const mean=avg(prior),sd=Math.sqrt(sum(prior.map(x=>(x-mean)**2))/(prior.length-1));
 return +(rows[i][j]>mean+2*sd)
}
export function flags(rows,n){
 return rows.map((r,i)=>{if(r[0]<'2024')return [r[0],null,null,null,null];
 const a=signal(rows,i,1,n),b=signal(rows,i,3,n);
 return [r[0],a,b,...(a===null||b===null?[null,null]:[a||b,a&&b])]})
}
export function score(series){
 const weeks=[];
 for(let i=7;i<series.length;i+=7){const w=series.slice(i-6,i+1).map(t=>t[3]);weeks.push([series[i][0],w.includes(null)?null:Math.max(...w)])}
 const pairs=weeks.slice(1).map(([d,y],k)=>[+d.slice(0,4),weeks[k][1],y]).filter(x=>!x.includes(null));
 return [...new Set(pairs.map(p=>p[0]))].filter(y=>y>=2025).map(y=>{
 const train=pairs.filter(p=>p[0]<y),test=pairs.filter(p=>p[0]===y);
 const rate=a=>avg(a.map(p=>p[2])),base=rate(train),pred=[0,1].map(x=>rate(train.filter(p=>p[1]===x)));
 return [y,test.length,avg(test.map(p=>(pred[p[1]]-p[2])**2)),avg(test.map(p=>(base-p[2])**2))]})
}

export function active(record,minutes,now=Date.now()){
 const elapsed=now-Date.parse(record?.at);
 return Boolean(record?.ok&&record.value!=null&&elapsed>=-60000&&elapsed<=minutes*60000);
}
export function midpoint(update){
 let bid=+update.best_bid,ask=+update.best_ask;
 if(update.event_type==="book"){
    bid=Math.max(...update.bids.map(x=>+x.price));ask=Math.min(...update.asks.map(x=>+x.price));
 }
 if(!(bid>0&&bid<=ask&&ask<1&&ask-bid<=.10+1e-9))return null;
 return (bid+ask)/2;
}
