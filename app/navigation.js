// Navigation feedback belongs to this app; it never sends or repeats an action.
(() => {
  if (window.qxNavigationReady) return;
  window.qxNavigationReady = true;
  const routes = {'首页':'首页','智能质检':'智能质检','异常复核':'案例复核',
    '站点对比':'四站空间实验','使用指南':'使用指南','统计分析':'多维分析',
    '项目总览':'项目总览','历史案例':'历史案例','技术机制':'技术机制',
    '实验评估':'实验评估','数据溯源':'数据溯源'};
  const notice = document.createElement('div');
  notice.id = 'qx-navigation-status';
  notice.setAttribute('role','status');
  notice.setAttribute('aria-live','polite');
  notice.hidden = true;
  const label = document.createElement('span');
  const reconnect = document.createElement('button');
  reconnect.type='button'; reconnect.textContent='重新连接'; reconnect.hidden=true;
  reconnect.addEventListener('click',()=>location.reload());
  notice.append(label,reconnect); document.body.append(notice);
  let pending=null, deadline=null;
  function finish() {
    if (!pending) return;
    if (document.querySelector('#qx-current-route')?.dataset.view === pending) {
      pending=null; clearTimeout(deadline); notice.hidden=true;
    }
  }
  new MutationObserver(finish).observe(document.body,{subtree:true,childList:true,attributes:true,attributeFilter:['data-view']});
  document.addEventListener('click', event => {
    const button=event.target.closest?.('[data-testid="stSidebar"] [data-testid="stButton"] button');
    if (!button || button.disabled) return;
    const text=button.querySelector('p')?.textContent.trim();
    const target=routes[text];
    if (!target) return;
    // On a narrow viewport the drawer otherwise continues covering the new page.
    if (matchMedia('(max-width: 768px)').matches) {
      setTimeout(()=>{
        const sidebar=document.querySelector('[data-testid="stSidebar"][aria-expanded="true"]');
        sidebar?.querySelector('[data-testid="stSidebarHeader"] button')?.click();
      },0);
    }
    clearTimeout(deadline);
    if (document.querySelector('#qx-current-route')?.dataset.view===target) {
      pending=null; notice.hidden=true; return;
    }
    pending=target; label.textContent='正在打开'+text+'…'; reconnect.hidden=true; notice.hidden=false;
    deadline=setTimeout(()=>{
      if (!pending) return;
      label.textContent='页面尚未响应，可重新连接后再试。'; reconnect.hidden=false;
    },12000);
  },true);
})();
