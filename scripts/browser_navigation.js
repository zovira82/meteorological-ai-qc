async(page)=>{
 const results=[];
 for(const title of ['首页','异常复核','站点对比','统计分析','方法与验证','智能质检']){
  const start=Date.now();await page.getByRole('button',{name:title,exact:true}).click();
  await page.getByRole('heading',{name:title,level:1,exact:true}).waitFor();results.push({title,ms:Date.now()-start});
 }
 await page.locator('.review-panel').screenshot({path:'output/playwright/weatherqc-review-panel.png'});
 return {navigation:results,source:'real Playwright browser at isolated port 18541',reviewCount:await page.locator('.review-panel').count()};
}
