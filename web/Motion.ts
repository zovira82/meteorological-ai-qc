import {useLayoutEffect} from "react";
import {flushSync} from "react-dom";
const ease="cubic-bezier(.18,.78,.22,1)";
export const reduced=()=>matchMedia("(prefers-reduced-motion: reduce)").matches;

// Keep the selector stationary while the new atmosphere spreads out from the swatch.
let transition:ViewTransition|undefined;
export function reveal(el:HTMLElement,change:()=>void){
 const rect=el.getBoundingClientRect();
 if(!document.startViewTransition||reduced()){change();return}
 transition?.skipTransition();
 const x=rect.left+rect.width/2,y=rect.top+rect.height/2;
 const radius=Math.hypot(Math.max(x,innerWidth-x),Math.max(y,innerHeight-y));
 const current=document.startViewTransition(()=>flushSync(change));
 transition=current;
 current.ready.then(()=>{
   document.documentElement.animate({clipPath:["circle(0px at "+x+"px "+y+"px)","circle("+radius+"px at "+x+"px "+y+"px)"]},
    {duration:540,easing:ease,pseudoElement:"::view-transition-new(root)"});
 }).catch(()=>{});
}
const strips=".period,.two-way,.method-navigation,.analysis-tabs,.switch-station,.readout-modes,.signal-modes,.segmented,.stage-head nav,.sky-tabs nav";
const chartNodes=".site-readings path,.atlas-detail path,.sync-layout>div>svg>g>path[stroke-linejoin],.readout svg path[stroke-linejoin],.signal-plot path.signal-data";
export function useFieldMotion(route:string){
 useLayoutEffect(()=>{
  const node=document.querySelector<HTMLElement>("main .page");
  if(!node||reduced())return;
  const page=node;
  const media=matchMedia("(prefers-reduced-motion: reduce)");
  let next=0;
  const move=(el:Element,dx=0,dy=7,delay=0)=>{
   el.animate([{opacity:.36,transform:"translate("+dx+"px,"+dy+"px)"},{opacity:1,transform:"translate(0,0)"}],{easing:ease,duration:330,delay});
  };
  function press(e:MouseEvent){
   if(media.matches||!(e.target instanceof Element))return;
   const btn=e.target.closest("button");
   if(!btn||btn.disabled||btn.closest(".sky-tabs"))return;
   const group=btn.closest(strips);
   const selected=group?.querySelector('[aria-pressed="true"],[aria-selected="true"],button.active');
   const a=selected?.getBoundingClientRect(),b=btn.getBoundingClientRect();
   const item=btn.closest(".event-item,.mail-row,.site-readings button,.region-pin,.map-site");
   if(!group&&!item)return;
   cancelAnimationFrame(next);
   next=requestAnimationFrame(()=>{
    if(!page.isConnected||media.matches)return;
    if(group&&a&&selected!==btn&&btn.isConnected&&btn.matches('[aria-pressed=true],[aria-selected=true],.active')){
     // Animate the fill separately: no stretching or moving the label.
     const style=getComputedStyle(btn),pill=document.createElement("span");
     Object.assign(pill.style,{position:"fixed",left:b.left+"px",top:b.top+"px",width:b.width+"px",height:b.height+"px",
      borderRadius:style.borderRadius,background:style.backgroundColor,boxShadow:style.boxShadow,pointerEvents:"none",zIndex:50,transformOrigin:"left center"});
     document.body.appendChild(pill);
     pill.animate([{transform:"translate("+(a.left-b.left)+"px,"+(a.top-b.top)+"px) scaleX("+a.width/b.width+")",opacity:.78},
       {transform:"none",opacity:0}],{easing:ease,duration:300}).finished.finally(()=>pill.remove());
    }
    if(btn.closest(".period,.two-way,.signal-modes,.readout-modes")){
     page.querySelectorAll<SVGPathElement>(chartNodes).forEach((p,i)=>{
      if(!p.getClientRects().length||!p.getAttribute("d"))return;
      const length=p.getTotalLength();
      p.animate([{strokeDasharray:length+" "+length,strokeDashoffset:length},{strokeDasharray:length+" "+length,strokeDashoffset:0}],{duration:475,delay:Math.min(3,i)*36,easing:ease})
     });
    }
    if(btn.closest(".site-readings")||item?.matches(".region-pin"))page.querySelectorAll(".atlas-detail").forEach(el=>move(el,0,10));
    if(group&&a&&selected!==btn){
     const selector=group.matches(".method-navigation")?".method-navigation ~ section,.method-navigation ~ .panel":
     group.matches(".analysis-tabs,.switch-station")?".analysis-output .glass-sheet,.analysis-output .plot-panel":
     group.matches(".segmented")?".ai-content":null;
     if(selector)page.querySelectorAll(selector).forEach(el=>move(el,b.left>a.left?14:-14,0))
    }
   });
  }
  function keys(e:KeyboardEvent){
   if(!(e.target instanceof HTMLButtonElement)||!e.target.parentElement?.matches(strips)||!["ArrowLeft","ArrowRight"].includes(e.key))return;
   const options=[...e.target.parentElement.querySelectorAll<HTMLButtonElement>(":scope > button:not(:disabled)")];
   const i=options.indexOf(e.target);
   if(i<0)return;
   e.preventDefault();
   const t=options[(i+options.length+(e.key==="ArrowLeft"?-1:1))%options.length];t.focus();t.click();
  }
  function highlight(e:PointerEvent){
   if(e.pointerType!=="mouse"||media.matches)return;
   const surface=(e.target as Element).closest<HTMLElement>(".home-task-grid article,.station-insight,.review-stat,.station-mast");
   if(!surface)return;
   const box=surface.getBoundingClientRect();
   surface.style.setProperty("--lx",(e.clientX-box.x)+"px");surface.style.setProperty("--ly",(e.clientY-box.y)+"px")
  }
  page.addEventListener("click",press,true);page.addEventListener("pointermove",highlight);page.addEventListener("keydown",keys);
  return ()=>{cancelAnimationFrame(next);page.removeEventListener("click",press,true);page.removeEventListener("pointermove",highlight);page.removeEventListener("keydown",keys)};
 },[route]);
}
