const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const script=fs.readFileSync(path.join(__dirname,'../app/navigation.js'),'utf8');

function setup(narrow=true) {
  const nodes=[];const timers=new Map();let eventHandler,observer,next=0,collapsed=0,reloads=0;
  const marker={dataset:{view:'首页'}};
  const document={
    body:{append(node){nodes.push(node);}},
    createElement(){return {children:[],events:{},hidden:false,setAttribute(){},
      append(...children){this.children.push(...children);},addEventListener(name,fn){this.events[name]=fn;}};},
    querySelector(selector){
      if(selector==='#qx-current-route')return marker;
      if(selector.includes('stSidebar'))return {querySelector(){return {click(){collapsed++;}};}};
    },
    addEventListener(name,fn){eventHandler=fn;},
  };
  vm.runInNewContext(script,{window:{},document,matchMedia:()=>({matches:narrow}),
    MutationObserver:class{constructor(fn){observer=fn;}observe(){}},
    setTimeout(fn,delay){timers.set(++next,{fn,delay});return next;},
    clearTimeout(id){timers.delete(id);},location:{reload(){reloads++;}}});
  return {notice:nodes[0],marker,ack(){observer();},get collapsed(){return collapsed;},get reloads(){return reloads;},
    click(label){eventHandler({target:{closest(){return {disabled:false,querySelector(){return {textContent:label};}};}}});},
    tick(delay){for(const [id,t] of [...timers])if(t.delay===delay){timers.delete(id);t.fn();}},
  };
}

test('narrow navigation collapses drawer, and server acknowledgement clears notice',()=>{
  const ui=setup();ui.click('智能质检');assert.equal(ui.notice.hidden,false);
  ui.tick(0);assert.equal(ui.collapsed,1);
  ui.marker.dataset.view='智能质检';ui.ack();ui.tick(12000);
  assert.equal(ui.notice.hidden,true);assert.equal(ui.reloads,0);
});
test('unanswered navigation offers reconnect but never reloads or replays automatically',()=>{
  const ui=setup();ui.click('使用指南');ui.tick(12000);
  assert.equal(ui.notice.children[1].hidden,false);assert.equal(ui.reloads,0);
  ui.notice.children[1].events.click();assert.equal(ui.reloads,1);
});
test('returning to current page cancels an older pending request indicator',()=>{
  const ui=setup();ui.click('智能质检');ui.click('首页');ui.tick(12000);
  assert.equal(ui.notice.hidden,true);assert.equal(ui.reloads,0);
});
test('desktop navigation keeps sidebar open',()=>{
  const ui=setup(false);ui.click('异常复核');ui.tick(0);
  assert.equal(ui.collapsed,0);ui.marker.dataset.view='案例复核';ui.ack();
  assert.equal(ui.notice.hidden,true);
});
