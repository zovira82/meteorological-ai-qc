import {reveal} from "./Motion";
import {useEffect,useRef,useState,type CSSProperties} from "react";
import {Check,Moon,Sun,Monitor,SlidersHorizontal,X} from "lucide-react";

const themes=[
 ["晨曦","#e2f3f6","#087a7b","#85dfd0"],
 ["海湾","#e0eefc","#245db4","#8dcaff"],
 ["松石","#d3f5ed","#05695d","#58deca"],
 ["远山","#e6ebe7","#49675c","#a0ceb9"],
 ["青竹","#e4f1da","#3a7131","#a5df86"],
 ["银杏","#fdf0c7","#856400","#f3d46d"],
 ["杏桃","#ffe7d2","#a04f12","#ffb074"],
 ["赤陶","#f9ded7","#a34734","#ffa897"],
 ["蔷薇","#fae1ed","#9c3d64","#ffa6c7"],
 ["紫藤","#eee5ff","#7046a8","#c8a8fe"],
 ["岩灰","#e3e9ef","#4b6074","#b3cce0"]
];
const modes=["晨光","夜航","设备"];
type Choice={mode:number;index:number;color:string};
const initial:Choice={mode:0,index:0,color:"#459bba"};
function saved():Choice{
 try{
   const p=JSON.parse(localStorage.getItem("observatory-appearance")||"null");
   if(p && Number.isInteger(p.mode)&&modes[p.mode]&&Number.isInteger(p.index)&&p.index>=0&&p.index<=themes.length&&/^#[a-f0-9]{6}$/i.test(p.color))return p;
 }catch{}
 return initial;
}
export function useAppearance(){
 const [choice,set]=useState(saved);
 const [dark,device]=useState(()=>matchMedia("(prefers-color-scheme:dark)").matches);
 const light=choice.mode===0||(choice.mode===2&&!dark);
 useEffect(()=>{
   const media=matchMedia("(prefers-color-scheme:dark)");
   const update=()=>device(media.matches);
   media.addEventListener("change",update);return()=>media.removeEventListener("change",update)
 },[]);
 useEffect(()=>{
   document.documentElement.style.colorScheme=light?"light":"dark";
   try{localStorage.setItem("observatory-appearance",JSON.stringify(choice))}catch{}
 },[light,choice]);
 const swatch=themes[choice.index];
 const color=swatch?.[light?2:3]??("color-mix(in srgb,"+choice.color+(light?" 56%,#122538)":" 54%,white)"));
 const hue=swatch?.[1]??choice.color;
 return {choice,set,light,name:swatch?.[0]??"自定义",style:{"--tone":color,"--pale-tone":swatch?.[3]??choice.color,"--tint":hue,"--tint-dark":swatch?.[2]??choice.color} as CSSProperties};
}
export default function Appearance({appearance:a}:{appearance:ReturnType<typeof useAppearance>}){
 const [open,toggle]=useState(false),ref=useRef<HTMLDivElement>(null),trigger=useRef<HTMLButtonElement>(null);
 useEffect(()=>{
   if(!open)return;
   const outside=(e:Event)=>{if(!ref.current?.contains(e.target as Node))toggle(false)};
   const escape=(e:KeyboardEvent)=>{if(e.key==="Escape"){toggle(false);trigger.current?.focus()}};
   document.addEventListener("pointerdown",outside);document.addEventListener("focusin",outside);document.addEventListener("keydown",escape);
   return()=>{document.removeEventListener("pointerdown",outside);document.removeEventListener("focusin",outside);document.removeEventListener("keydown",escape)};
 },[open]);
 return <div className="appearance" ref={ref}>
   <button className="switch-theme" aria-label="外观与配色" title="外观与配色" ref={trigger} aria-expanded={open} onClick={()=>toggle(!open)}><svg aria-hidden="true" width="25" height="25" viewBox="0 0 28 28" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round">
     <path d="M8 15a6 6 0 0 1 12 0" fill="var(--tone)" fillOpacity=".32"/>
     <path d="M14 3v2.5M6 6l1.7 1.9M22 6l-1.7 1.9M2.5 12l2 .7M25.5 12l-2 .7"/>
     <path d="M2.5 18Q8 15.5 14 18T25.5 18M6 22Q10 20.5 14 22T22 22"/>
   </svg></button>
   {open&&<section role="dialog" aria-label="外观与配色" className="palette-panel">
    <div className="palette-top"><strong>外观</strong><span>{a.name}</span><button aria-label="关闭外观" onClick={()=>{toggle(false);trigger.current?.focus()}}><X size={18}/></button></div>
    <div className="modes">{[Sun,Moon,Monitor].map((Icon,mode)=><button key={mode} onClick={e=>reveal(e.currentTarget,()=>a.set({...a.choice,mode}))} aria-pressed={a.choice.mode===mode}><Icon size={16}/>{modes[mode]}</button>)}</div>
    <div className="swatches">{themes.map(([name,hue,c,l],index)=><button key={name} aria-label={name} aria-pressed={a.choice.index===index} onClick={e=>reveal(e.currentTarget,()=>a.set({...a.choice,index}))}>
      <svg viewBox="0 0 46 30" width="46" height="30" aria-hidden="true">
        <rect width="46" height="30" fill={hue}/>
        <circle cx="32" cy="10" r="5.5" fill={name==="晨曦"?"#ffb97d":"white"}/>
        <path d="M0 16 Q10 5 24 16 T46 11 V30H0Z" fill={l}/>
        <path d="M0 23 Q10 26 22 20 T46 20 V30H0Z" fill={c}/>
      </svg>
      <span>{name}</span>{a.choice.index===index&&<Check size={15}/>}
    </button>)}
    <label title="自定义颜色" className={a.choice.index===themes.length?"chosen":""}>
      <span style={{background:a.choice.color}}><SlidersHorizontal size={17}/></span>自定义
      <input type="color" aria-label="自定义颜色" value={a.choice.color} onChange={e=>a.set({...a.choice,index:themes.length,color:e.target.value})}/>
    </label></div>
    <button className="theme-reset" onClick={()=>a.set(initial)}>恢复默认外观</button>
   </section>}
 </div>
}