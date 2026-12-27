import {useId, useLayoutEffect, useMemo, useRef, useState} from "react";
import type {Observation} from "./types";
import {time} from "./api";

const hour=3600000;
type Props={rows:Observation[];index:number;difference:boolean;select:(i:number,lock:boolean)=>void;band?:boolean;locked:boolean};

export default function ObservationPlot({rows,index,difference,select,locked,band}:Props){
 const svg=useRef<SVGSVGElement>(null);
 const id=useId();
 const [size,setSize]=useState({width:700,height:255});
 useLayoutEffect(()=>{
   const ob=new ResizeObserver(([entry])=>{
     const {width,height}=entry.contentRect;
     if(width&&height)setSize(prev=>prev.width===width&&prev.height===height?prev:{width,height});
   });
   ob.observe(svg.current!);
   return ()=>ob.disconnect();
 },[]);
 const {width,height}=size;
 const left=40,right=width-16,top=height<160?29:36,bottom=height-(height<160?25:32);
 const {xs,ys,paths,xTicks,yTicks}=useMemo(()=>{
   const times=rows.map(r=>Date.parse(r.time)),start=times[0],duration=times[times.length-1]-start;
   const xs=times.map(t=>duration?left+(t-start)*(right-left)/duration:(left+right)/2);
   const values=difference?[rows.map(r=>r.neighbor_residual)]:[rows.map(r=>r.temp_c),rows.map(r=>r.neighbor_temp_v2)];
   const nums=values.flat().filter((v):v is number=>v!=null);
   const min=nums.length?Math.min(...nums):0,max=nums.length?Math.max(...nums):1;
   const step=[.2,.5,1,2,5,10,20,50,100].find(n=>n>=(max-min)/Math.max(2,Math.min(5,Math.floor((bottom-top)/18))))||100;
   const lo=Math.floor(min/step)*step,hi=Math.max(lo+step,Math.ceil(max/step)*step);
   const y=(v:number)=>bottom-(v-lo)/(hi-lo)*(bottom-top);
   const ys=values.map(a=>a.map(n=>n==null?null:y(n)));
   const paths=ys.map(series=>{
     const groups:number[][]=[];
     series.forEach((v,i)=>{
       if(v==null)return;
       if(!i||series[i-1]==null||times[i]-times[i-1]>hour*1.5)groups.push([]);
       groups[groups.length-1].push(i);
     });
     return groups.map(g=>({first:g[0],last:g[g.length-1],line:g.map((k,i)=>(i?"L":"M")+xs[k]+" "+series[k]).join(" ")}));
   });
   const yTicks=Array.from({length:1+Math.round((hi-lo)/step)},(_,i)=>({y:y(lo+i*step),label:+(lo+i*step).toFixed(1)+"°"}));
   const across=time(rows[0].time).slice(0,10)!==time(rows[rows.length-1].time).slice(0,10);
   const gap=across?115:68;
   const unit=([1,2,3,4,6,12,24,48,72,168].find(n=>n*hour>=duration*gap/Math.max(1,right-left))||336)*hour;
   const xTicks=[{x:xs[0],label:time(rows[0].time).slice(across?5:11)}];
   for(let t=Math.ceil(start/unit)*unit;t<start+duration;t+=unit){
     const x=left+(t-start)*(right-left)/duration;
     if(x-xTicks[xTicks.length-1].x>=gap && right-x>=gap)xTicks.push({x,label:time(new Date(t).toISOString()).slice(across?5:11)});
   }
   if(duration)xTicks.push({x:right,label:time(rows[rows.length-1].time).slice(across?5:11)});
   return {xs,ys,paths,xTicks,yTicks};
 },[rows,difference,right,bottom]);
 function move(e:React.PointerEvent<SVGSVGElement>,lock:boolean){
   const px=e.clientX-e.currentTarget.getBoundingClientRect().left;
   const nearest=xs.reduce((k,x,i)=>Math.abs(px-x)<Math.abs(px-xs[k])?i:k,0);
   if(lock||nearest!==index)select(nearest,lock);
 }
 const colors=["var(--tone)","var(--companion)"],cx=xs[index],tag=Math.max(left,Math.min(right-56,cx-28));
 return <svg className="observation-plot" ref={svg} tabIndex={0} role="slider" aria-label="逐条查看观测" aria-valuemin={0} aria-valuemax={rows.length-1} aria-valuenow={index} aria-valuetext={time(rows[index].time)+" UTC"}
    onKeyDown={e=>{if(["ArrowLeft","ArrowRight","Home","End"].includes(e.key)){e.preventDefault();select(e.key==="Home"?0:e.key==="End"?rows.length-1:index+(e.key==="ArrowRight"?1:-1),true)}}}
    onPointerDown={e=>{e.currentTarget.setPointerCapture(e.pointerId);move(e,true)}}
    onPointerMove={e=>{const drag=e.currentTarget.hasPointerCapture(e.pointerId);if(drag||(!locked&&e.pointerType==="mouse"))move(e,drag)}}>
   <defs><linearGradient id={id} x2="0" y2="1"><stop stopColor="var(--tone)" stopOpacity=".23"/><stop offset="1" stopColor="var(--tone)" stopOpacity=".015"/></linearGradient></defs>
   {yTicks.map(t=><g key={t.label}><path d={"M"+left+" "+t.y+"H"+right} stroke="var(--rule)"/><text x={left-8} y={t.y+4} textAnchor="end">{t.label}</text></g>)}
   {xTicks.map((t,i)=><text key={i} x={t.x} y={bottom+19} textAnchor={xs.length===1?"middle":!i?"start":i===xTicks.length-1?"end":"middle"}>{t.label}</text>)}
   {band&&xs.slice(1).map((x,j)=>ys.every(y=>y[j]!=null&&y[j+1]!=null)&&Date.parse(rows[j+1].time)-Date.parse(rows[j].time)<=hour*1.5?<polygon key={j} fill={"url(#"+id+")"} points={[[xs[j],ys[0][j]],[x,ys[0][j+1]],[x,ys[1][j+1]],[xs[j],ys[1][j]]].join(" ")}/>:null)}
   {paths.map((lines,j)=><g key={j}>{lines.map(({first,last,line})=>first===last?
    <circle key={first} cx={xs[first]} cy={ys[j][first]!} r="3" fill={colors[j]}/>:
    <g key={first}>{!j&&!band&&<path fill={"url(#"+id+")"} d={line+"V"+bottom+"H"+xs[first]+"Z"}/>}
    <path d={line} fill="none" stroke={colors[j]} strokeWidth={j?2.1:2.7} strokeDasharray={j?"6 6":undefined} strokeLinecap="round" strokeLinejoin="round"/></g>)}</g>)}
   <path d={"M"+cx+" "+top+"V"+bottom} stroke="var(--dim)" strokeDasharray="4 4"/>
   <rect x={tag} y={6} width={56} height={23} rx={7} fill="var(--ink)"/>
   <text x={tag+28} y={22} className="plot-stamp" textAnchor="middle">{time(rows[index].time).slice(11)}</text>
   {ys.map((s,i)=>s[index]!=null&&<circle key={i} cx={cx} cy={s[index]!} r={5.7} fill={colors[i]} stroke="var(--surface)" strokeWidth="2.5"/>)}
 </svg>
}