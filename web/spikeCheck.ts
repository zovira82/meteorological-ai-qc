// Retrospective check. Input slots are UTC hours, including nulls for missing readings.
export function spikeHours(values: (number|null)[]): number[] {
 const out:number[]=[];
 for(let i=1;i+1<values.length;i++){
  const a=values[i-1], b=values[i], c=values[i+1];
  if(a===null||b===null||c===null||Math.abs(c-a)>2) continue;
  if((b-a)*(b-c)<=0 || Math.min(Math.abs(b-a),Math.abs(b-c))<4) continue;
  const changes:number[]=[];
  for(let j=Math.max(1,i-24);j<i;j++){
   const p=values[j-1],q=values[j];
   if(p!==null&&q!==null)changes.push(Math.abs(q-p));
  }
  if(changes.length<6) continue;
  changes.sort((x,y)=>x-y);
  const usual=changes[Math.floor(changes.length/2)];
  if(Math.abs(b-(a+c)/2)>=Math.max(4.5,4*usual)) out.push(i);
 }
 return out;
}

type Station={lat:number;lon:number;elev:number};
type Series=(number|null)[];
function near(a:Station,b:Station){
 const rad=Math.PI/180;
 const h=Math.sin((a.lat-b.lat)*rad/2)**2+Math.cos(a.lat*rad)*Math.cos(b.lat*rad)*Math.sin((a.lon-b.lon)*rad/2)**2;
 return Math.abs(a.elev-b.elev)<=400&&12742*Math.asin(Math.sqrt(h))<=150;
}
function delta(s:Series,i:number,j:number){
 const x=s[i],y=s[j];
 return x==null||y==null?NaN:x-y;
}
// Look for a sustained departure followed by a reversal. Subtract the station's
// normal change at those hours and veto a synchronous change at a close peer.
export function legacyScreen(series:Series[],sites:Station[]){
 return series.map((s,k)=>{
  const peers=series.filter((_,j)=>j!==k&&near(sites[k],sites[j]));
  const shared=(i:number,j:number)=>peers.some(p=>delta(p,i,j)*Math.sign(delta(s,i,j))>=3);
  const spikes=spikeHours(s).filter(i=>!shared(i,i-1)&&!shared(i,i+1));
  const drift:number[]=[];
  for(let i=56;i+1<s.length;i++){
   const reversal=delta(s,i,i+1);
   if(!Number.isFinite(reversal)||Math.abs(reversal)<3.5||shared(i,i+1)||spikes.includes(i))continue;
   const sign=Math.sign(reversal);
   const excess=(n:number)=>{
    const d=delta(s,i-n,i-8);
    const days=[24,48,72].map(h=>delta(s,i-n-h,i-8-h)).filter(Number.isFinite).sort((a,b)=>a-b);
    if(days.length<2)return NaN;
    return sign*(d-(days.length===2?(days[0]+days[1])/2:days[1]));
   };
   const path=Array.from({length:9},(_,n)=>excess(8-n));
   if(!path.every(Number.isFinite)||path[8]<3.5||Math.abs(path[8]-Math.abs(reversal))>3)continue;
   if(path.slice(5).filter(d=>d>=1.5).length>=3&&path.slice(1).filter((v,j)=>v>=path[j]-.5).length>=6)drift.push(i);
  }
  return {spikes,drift};
 });
}

function median(v:number[]){
 const sorted=v.filter(Number.isFinite).sort((x,y)=>x-y),n=sorted.length;
 return n?(sorted[Math.floor((n-1)/2)]+sorted[Math.floor(n/2)])/2:NaN;
}
// Retrospective change-point check. Recovery can span up to three slots.
// Robust hourly variability sets the minimum change independently at each station.
export function driftWindows(s:Series,peers:Series[]){
 const hits:number[]=[];
 for(let i=54;i+1<s.length;i++){
  if(s[i]==null||s[i+1]==null||Math.abs(delta(s,i,i+1))<1.5)continue;
  const noise=median(s.slice(i-48,i).map((_,j)=>Math.abs(delta(s,i-48+j,i-49+j))));
  if(!Number.isFinite(noise))continue;
  const threshold=Math.max(3.5,3.5*noise);
  if(hits.length&&i-hits[hits.length-1]<=3)continue;
  recovery:for(const span of [1,2,3]){
   const step=delta(s,i,i+span),sign=Math.sign(step);
   if(!Number.isFinite(step)||Math.abs(step)<threshold||s.slice(i,i+span+1).some(v=>v==null))continue;
   if(peers.some(p=>sign*delta(p,i,i+span)>=Math.max(2.5,Math.abs(step)*.55)))continue;
   for(const length of [6,12,18]){
    const a=i-length;
    if(a<48||s.slice(a,i+1).some(x=>x==null))continue;
    const cross=peers.map(p=>delta(p,i,a)).filter(Number.isFinite);
    const adjusted=(j:number)=>{
     const ref=[24,48,72,96,120].map(h=>delta(s,j-h,a-h)).filter(Number.isFinite);
     return ref.length>=2?sign*(delta(s,j,a)-median(ref)):NaN;
    };
    const shift=adjusted(i);
    if(!Number.isFinite(shift)||shift<threshold||Math.abs(shift-Math.abs(step))>2.6)continue;
    if(cross.length&&sign*(delta(s,i,a)-median(cross))<2)continue;
    const path=Array.from({length:length+1},(_,j)=>adjusted(a+j));
    if(!path.every(Number.isFinite))continue;
    // Require a distributed rise, not a single large jump or a level shift.
    const slopes=path.slice(1).map((v,j)=>v-path[j]);
    const trend=median(path.slice(-3))-median(path.slice(0,3));
    if(trend<2.5||Math.max(...slopes)>shift*.73||slopes.filter(x=>x<-.6).length>length*.3)continue;
    if(span>1&&(!cross.length||slopes.filter(x=>x>0).length<length*.5))continue;
    hits.push(i);break recovery;
   }
  }
 }
 return hits;
}
export function screenStations(series:Series[],sites:Station[]){
 const previous=legacyScreen(series,sites);
 return series.map((s,k)=>{
  const peers=series.filter((_,j)=>j!==k&&near(sites[k],sites[j]));
  const {spikes,drift}=previous[k];
  const additions=driftWindows(s,peers).filter(i=>![...spikes,...drift].some(t=>Math.abs(i-t)<=2));
  return {spikes,drift:[...drift,...additions].sort((a,b)=>a-b)};
 });
}
