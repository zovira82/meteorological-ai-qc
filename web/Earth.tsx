import {useEffect,useRef,useState} from "react";
import {networks} from "./networks";
import earth from "./assets/earth_atmos_2048.jpg";
import clouds from "./assets/earth_clouds_1024.png";
import water from "./assets/earth_specular_2048.jpg";

// Static cartography from https://threejs.org/examples/textures/planets/.
// Clouds are illustrative. They do not represent the date of the station readings.
async function raster(url:string) {
  const image=new Image();
  image.src=url;
  await image.decode();
  const canvas=document.createElement("canvas");
  canvas.width=2048;canvas.height=1024;
  const ctx=canvas.getContext("2d")!;
  ctx.drawImage(image,0,0,2048,1024);
  return ctx.getImageData(0,0,2048,1024).data;
}
let layers:Promise<Uint8ClampedArray[]>|undefined;
const rad=Math.PI/180;
const tilt=27*rad;
const sin=Math.sin(tilt),cos=Math.cos(tilt);

export default function Earth({station,change}:{station:{lon:number;lat:number};change:(i:number)=>void}) {
 const [zoom,setZoom]=useState(1);
 const ref=useRef<HTMLCanvasElement>(null);
 const anchors=useRef<HTMLButtonElement[]>([]);
 const pin=useRef<HTMLSpanElement>(null);
 const site=useRef(station);
 const center=useRef<()=>void>(()=>{});
 useEffect(()=>{site.current=station;center.current()},[station]);
 useEffect(()=>{
   const el=ref.current!, marker=pin.current!;
   let disposed=false,frame=0,reset=0,down:number|null=null,longitude=station.lon-10,base=longitude;
   const reduce=matchMedia("(prefers-reduced-motion: reduce)").matches;
   const size=el.width,ctx=el.getContext("2d");
   if(!ctx)return;
   const pixels=ctx.createImageData(size,size);
   const target=pixels.data;
   let draw=()=>{};
   layers??=Promise.all([raster(earth),raster(clouds),raster(water)]);
   layers.then(([land,vapor,mask])=>{
     if(disposed)return;
     // Cache inverse orthographic projection and illumination. Only longitude changes on drag.
     const count=size*size;
     const ice=new Uint8Array(2048*1024),frost=new Uint8Array(2048*1024);
     // The water mask includes sea ice. Fade out specular blue on bright polar texels.
     for(let j=0;j<1024;j++){
       const polar=Math.min(1,Math.max(0,(Math.abs(j-512)-330)/75));
       if(!polar)continue;
       for(let i=j*2048;i<(j+1)*2048;i++){
         const t=Math.max(0,Math.min(1,(Math.min(land[i*4],land[i*4+1],land[i*4+2])-130)/110));
         if(!t)continue;
         ice[i]=255*t*t*(3-2*t)*polar;
         // The polar cap is blank white in the atlas. Sample the illustrative
         // cloud layer in a polar plane so it stays continuous across the seam.
         const angle=(i&2047)*Math.PI/1024,radius=Math.min(j,1023-j)*1.6;
         const u=Math.round(540+radius*Math.cos(angle)),v=Math.round(300+radius*Math.sin(angle));
         frost[i]=vapor[(v*2048+u)*4+3];
       }
     }
     const uv=new Int32Array(count), light=new Float32Array(count), edge=new Float32Array(count), spec=new Float32Array(count);
     for(let j=0;j<size;j++)for(let i=0;i<size;i++){
       const k=j*size+i,x=(i+.5)*2/size-1,y=1-(j+.5)*2/size;
       const z2=1-x*x-y*y;
       if(z2<0){uv[k]=-1;continue}
       const z=Math.sqrt(z2),lat=Math.asin(Math.min(1,y*cos+z*sin)),lon=Math.atan2(x,z*cos-y*sin);
       uv[k]=Math.max(0,Math.min(1023,Math.floor(512-lat*1024/Math.PI)))*2048+((1024+lon*1024/Math.PI)&2047);
       light[k]=.38+Math.pow(Math.max(0,.39*x+.57*y+.73*z),.62)*.91;
       edge[k]=Math.pow(1-z,2.55);
       spec[k]=Math.pow(Math.max(0,x*.22+y*.31+z*.924),38);
       target[k*4+3]=255;
     }
     draw=()=>{
       const off=Math.round(longitude*2048/360);
       for(let k=0;k<count;k++){
         const q=uv[k];if(q<0)continue;
         const s=((q&~2047)+((q+off)&2047))*4;
         const snow=ice[s>>2]/255,ocean=mask[s]/255*(1-snow);
         const lum=light[k]*(1-.18*Math.max(0,(land[s]-166)/89)), haze=edge[k], sun=spec[k]*ocean;
         const cloud=Math.min(.97,vapor[s+3]/209);
         const f=(1-cloud)*lum;
         const rgb=k*4;
         // Preserve green vegetation and dry terrain while lifting turquoise shelves and deeper seas.
         const r=land[s],g=land[s+1],b=land[s+2];
         const leaf=Math.max(0,Math.min(1,(g-b)/21))*Math.max(0,Math.min(1,(g-r+13)/22))*(1-ocean);
         const white=cloud*(138+lum*100);
         const red=(r*(1.17-ocean*.78)-leaf*7)*f+white+sun*114+haze*114;
         const green=(g*1.19+ocean*25+leaf*21)*f+white+sun*129+haze*186;
         const blue=(b*1.1+ocean*68-leaf*15)*f+white+sun*124+haze*245+11;
         // Diffuse light and cloud cover retain shading on near-white ice.
         const diffuse=80+light[k]*88+haze*55;
         const value=diffuse+(249-diffuse)*Math.min(1,cloud*.8+frost[s>>2]/235);
         target[rgb]=red+snow*(value-17-red);
         target[rgb+1]=green+snow*(value+4-green);
         target[rgb+2]=blue+snow*(value+30-blue);
       }
       ctx.putImageData(pixels,0,0);
       const a=site.current.lat*rad,d=(site.current.lon-longitude)*rad;
       const p=Math.cos(a)*Math.cos(d);
       marker.style.left=(50+50*Math.cos(a)*Math.sin(d))+"%";
       marker.style.top=(50-50*(Math.sin(a)*cos-p*sin))+"%";
       marker.hidden=p*cos+Math.sin(a)*sin<0;
       const drawn=[{x:Math.cos(a)*Math.sin(d),y:Math.sin(a)*cos-p*sin}];
       anchors.current.forEach((node,index)=>{
         const region=networks[index],s=region.stations[0];
         const lat=s.lat*rad,delta=(s.lon-longitude)*rad,front=Math.cos(lat)*Math.cos(delta);
         const x=Math.cos(lat)*Math.sin(delta),y=Math.sin(lat)*cos-front*sin;
         node.hidden=region.stations.some(st=>st===site.current)||front*cos+Math.sin(lat)*sin<.12||drawn.some(pos=>Math.hypot(pos.x-x,pos.y-y)<.097);
         if(node.hidden)return;
         drawn.push({x,y});
         node.style.left=(50+50*x)+"%";node.style.top=(50-50*y)+"%";
       });
       el.style.opacity="1";
     };
     draw();
   }).catch(()=>{layers=undefined;if(!disposed) el.setAttribute("aria-label","地球纹理未载入，仍可选择右侧站点")});
   function home(){
     clearTimeout(reset);cancelAnimationFrame(frame);
     const start=performance.now(),from=longitude,to=site.current.lon-10;
     const distance=(((to-from)%360)+540)%360-180;
     if(reduce||Math.abs(distance)<.3){longitude=to;draw();return}
     function animate(now:number){
       const t=Math.min(1,(now-start)/760);
       longitude=from+distance*(1-Math.pow(1-t,3));draw();
       if(t<1)frame=requestAnimationFrame(animate);
     }
     frame=requestAnimationFrame(animate);
   }
   center.current=home;
   function begin(e:PointerEvent){
     if(!e.isPrimary)return;
     clearTimeout(reset);cancelAnimationFrame(frame);
     el.setPointerCapture(e.pointerId);down=e.clientX;base=longitude;
   }
   function move(e:PointerEvent){
     if(down===null||!el.hasPointerCapture(e.pointerId))return;
     longitude=base-(e.clientX-down)/el.clientWidth*145;
     cancelAnimationFrame(frame);frame=requestAnimationFrame(draw);
   }
   function release(){down=null;if(!reduce)reset=window.setTimeout(home,2300)}
   function key(e:KeyboardEvent){
     if(e.key==="Home"){home();return}
     if(!["ArrowLeft","ArrowRight"].includes(e.key))return;
     e.preventDefault();clearTimeout(reset);cancelAnimationFrame(frame);
     longitude+=e.key==="ArrowRight"?12:-12;draw();
   }
   el.addEventListener("pointerdown",begin);el.addEventListener("pointermove",move);el.addEventListener("lostpointercapture",release);el.addEventListener("keydown",key);el.addEventListener("dblclick",home);
   return ()=>{disposed=true;cancelAnimationFrame(frame);clearTimeout(reset);el.removeEventListener("pointerdown",begin);el.removeEventListener("pointermove",move);el.removeEventListener("lostpointercapture",release);el.removeEventListener("keydown",key);el.removeEventListener("dblclick",home)};
 },[]);
 const adjust=(n:number)=>setZoom(z=>Math.max(1,Math.min(2.2,+(z+n).toFixed(1))));
 return <><div className="planet" style={{overflow:"hidden"}}><div className="earth-zoom" style={{transform:"scale("+zoom+")"}}><canvas onDoubleClick={()=>setZoom(1)} onKeyDown={e=>{if(e.key==="+"||e.key==="=")adjust(.3);if(e.key==="-")adjust(-.3);if(e.key==="Home")setZoom(1)}} width={768} height={768} tabIndex={0} role="img" aria-label="彩色地球，拖动或按左右键旋转，双击或按 Home 键归位" title="拖动旋转 · 双击归位" ref={ref}/>{networks.map((r,i)=><button className="region-pin" key={r.name} ref={node=>{if(node)anchors.current[i]=node}} aria-label={"切换到"+r.name} title={r.name} hidden onClick={()=>change(i)}/>)}<span className="earth-active" ref={pin} hidden/></div></div>
 <div className="globe-tools">
  <button aria-label="缩小地球" disabled={zoom<=1} onClick={()=>adjust(-.3)}>−</button>
  <button aria-label="地球归位" onClick={()=>{setZoom(1);center.current()}}>{Math.round(zoom*100)}%</button>
  <button aria-label="放大地球" disabled={zoom>=2.2} onClick={()=>adjust(.3)}>+</button>
 </div></>
}