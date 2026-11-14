async(page)=>{
 const dimensions=[];
 for(const width of [900,390]){await page.setViewportSize({width,height:900});await page.waitForFunction(()=>document.documentElement.scrollWidth<=innerWidth+2);dimensions.push({width,documentWidth:await page.evaluate(()=>document.documentElement.scrollWidth)});await page.screenshot({path:'output/playwright/weatherqc-'+width+'.png'});}
 await page.setViewportSize({width:1600,height:1000});await page.waitForFunction(()=>document.documentElement.scrollWidth<=innerWidth+2);
 await page.getByRole('button',{name:'多算法补充筛查',exact:true}).click();
 await page.getByRole('button',{name:'补充筛查已完成',exact:true}).waitFor({timeout:30000});
 return {dimensions,supplemental_scan:true,title:await page.title()};
}
