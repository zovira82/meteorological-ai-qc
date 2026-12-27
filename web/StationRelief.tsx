import {useEffect,useState} from "react";
import {terrain} from "./terrain";
import type {Region} from "./regionData";

// Per-station label directions, in pack order. Only labels move, never the locations.
const placements: Record<string,string>={
 京津冀:"RLBR",云贵桂:"RTL",川渝:"RRL",长三角:"BLRR",粤港澳:"RRRL",
 东北:"LRLR",湘鄂豫皖:"LLRR",闽浙:"RLR",桂琼:"LRL",晋陕甘蒙:"RLLR"
};
const cached=new Map<string,string>();
function shadedRelief(bytes:ArrayBuffer,night=false){
 const w=384,h=250, z=new Int16Array(bytes);
 if(z.length!==w*h)throw Error("地形数据不完整");
 const canvas=document.createElement('canvas');
 canvas.width=w;canvas.height=h;
 const ctx=canvas.getContext('2d')!,pixels=ctx.createImageData(w,h);
 for(let j=0;j<z.length;j++){
   const dx=z[j%w===w-1?j:j+1]-z[j%w?j-1:j];
   const dy=z[j>=w*(h-1)?j:j+w]-z[j<w?j:j-w];
   const light=34*Math.tanh((dx+dy)/190);
   const high=Math.min(1,Math.sqrt(Math.max(z[j],0)/2000));
   const sea=Math.min(1,Math.abs(z[j])/450);
   const color=night ?
     (z[j]<=0?[8-3*sea,30-7*sea,65-12*sea]:
     [19+13*high+.32*light,63+36*high+.8*light,96+38*high+light]) :
     z[j]<=0?[137-27*sea,201-19*sea,239-7*sea]:
     [233-high*68+light,245-high*40+.87*light,251-high*24+.57*light];
   pixels.data.set([...color,255],4*j);
 }
 ctx.putImageData(pixels,0,0);
 return canvas.toDataURL();
}

export default function StationRelief({network,site,onSelect}:{network:Region;site:number;onSelect:(i:number)=>void}){
 const {file,points}=terrain[network.name];
 const [,redraw]=useState(0);
 useEffect(()=>{
  if(cached.has(file))return;
  const controller=new AbortController();
  fetch('/assets/elevation/'+file,{signal:controller.signal}).then(r=>r.arrayBuffer()).then(bytes=>{
   if(!controller.signal.aborted){cached.set(file,shadedRelief(bytes));cached.set(file+"-night",shadedRelief(bytes,true));redraw(n=>n+1)}
  }).catch(()=>{}); // Station selection still works if the elevation layer is unavailable.
  return ()=>controller.abort();
 },[file]);
 return <g className="relief" key={network.name} transform="translate(356 148) scale(1.02)">
   <defs><clipPath id="land-mask"><rect width="384" height="250" rx="21"/></clipPath></defs>
   <rect width="384" height="250" rx="21" fill="var(--surface)" />
   {cached.has(file)&&<image className="relief-layer" href={cached.get(file)} width="384" height="250" clipPath="url(#land-mask)"/>}
   {cached.has(file+"-night")&&<image className="night-layer" href={cached.get(file+"-night")} width="384" height="250" clipPath="url(#land-mask)"/>}
   <rect width="384" height="250" rx="21" fill="none" stroke="#d4f4ff80" strokeWidth="1.5"/>
   <g transform="translate(26 28)" fill="var(--ink)" opacity=".74" aria-hidden="true">
    <path d="M0 -11L-7 9 0 5Z"/><path d="M0 -11L7 9 0 5Z" opacity=".45"/>
    <text y="23" fontSize="11" fontWeight="700" textAnchor="middle">北</text>
   </g>
   {network.stations.map(({name,id},i)=>{
    const [x,y]=points[i],dir=placements[network.name][i],selected=site===i;
    const w=name.length*18+18;
    const cx=Math.max(w/2+8,Math.min(376-w/2,x+({L:-1,R:1}[dir]??0)*(w/2+14)));
    const cy=y+(dir==='T'?-30:dir==='B'?30:0);
    return <g key={id} className="map-site" tabIndex={0} role="button" aria-label={name} aria-pressed={selected}
      onClick={()=>onSelect(i)} onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();onSelect(i)}}}>
     <circle cx={x} cy={y} r="15" fill="transparent"/>
     {selected&&<circle cx={x} cy={y} r="12" fill="#ff973551" stroke="#e57d24"/>}
     <circle className="site-dot" cx={x} cy={y} r={selected?7:5.5} fill={selected?'#ff922c':'#087487'} stroke="#fff" strokeWidth="2.5"/>
     <rect x={cx-w/2} y={cy-15} width={w} height="30" rx="10"/>
     <text x={cx} y={cy+6} textAnchor="middle" fontSize="18" fontWeight={selected?700:550}>{name}</text>
    </g>
   })}
 </g>
}
