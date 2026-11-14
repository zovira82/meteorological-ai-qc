async page=>{
 const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.setViewportSize({width:1600,height:1000});await page.goto('http://127.0.0.1:18538/');
 await page.getByRole('heading',{name:'气象智核',exact:true}).waitFor();
 await page.getByRole('button',{name:'查看天津滨海历史观测'}).click();
 const station=await page.locator('#atlas-site-name').textContent();if(station!=='天津滨海')throw Error(station);
 await page.screenshot({path:'output/playwright/home-globe-restored.png',fullPage:true});
 await page.getByRole('button',{name:'打开站点对比 →',exact:true}).click();
 await page.getByRole('heading',{name:'站点对比',exact:true}).waitFor();
 await page.getByRole('button',{name:'首页',exact:true}).click();
 await page.getByRole('button',{name:'体验示例',exact:true}).last().click();
 await page.getByRole('heading',{name:'智能质检',exact:true}).waitFor();
 await page.getByRole('button',{name:'首页',exact:true}).click();
 await page.setViewportSize({width:390,height:844});
 await page.screenshot({path:'output/playwright/home-globe-mobile.png',fullPage:true});
 const overflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth);if(overflow)throw Error('Mobile overflow');
 await page.setViewportSize({width:1600,height:1000});return {station,overflow,errors};
}
