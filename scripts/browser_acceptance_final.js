async (page) => {
 await page.goto('http://127.0.0.1:18541/');
 await page.evaluate(()=>{if(location.port!=='18541')throw Error('not isolated test');for(const k of Object.keys(localStorage))if(k.startsWith('observatory:review:'))localStorage.removeItem(k)});
 await page.getByRole('button',{name:'体验示例',exact:true}).click();
 await page.getByRole('textbox',{name:'判断依据',exact:true}).waitFor();
 await page.getByRole('checkbox',{name:'OBS 事件原始观测与统计',exact:true}).check();
 await page.getByRole('checkbox',{name:'TREND 整段趋势与邻站对照',exact:true}).check();
 await page.getByRole('textbox',{name:'判断依据',exact:true}).fill('隔离验收测试：核对原始观测和整段趋势，仅验证保存流程。');
 await page.getByRole('textbox',{name:'复核人',exact:true}).fill('验收测试员');
 await page.getByRole('textbox',{name:'核查负责人',exact:true}).fill('测试负责人');
 await page.getByRole('textbox',{name:'计划复核日期',exact:true}).fill('2026-11-15');
 await page.reload();
 await page.getByRole('button',{name:'智能质检',exact:true}).click();
 await page.getByRole('textbox',{name:'判断依据',exact:true}).waitFor();
 if(!(await page.getByRole('textbox',{name:'判断依据',exact:true}).inputValue()).includes('隔离验收测试'))throw Error('draft lost');
 await page.getByRole('button',{name:'确认并保存',exact:true}).click();
 await page.getByRole('status').filter({hasText:'第 1 版复核已保存'}).waitFor();
 await page.getByRole('combobox',{name:'后续核查状态',exact:true}).selectOption('closed');
 await page.getByRole('textbox',{name:'核查结果',exact:true}).fill('隔离验收：原始读数未修改，证据及修订链已核对。');
 await page.getByRole('button',{name:'保存修订',exact:true}).click();
 await page.getByRole('status').filter({hasText:'第 2 版复核已保存'}).waitFor();
 await page.screenshot({path:'output/playwright/weatherqc-review.png',fullPage:true});
 const navigation=[];
 for(const title of ['首页','异常复核','站点对比','统计分析','方法与验证','智能质检']){
   const start=Date.now();await page.getByRole('button',{name:title,exact:true}).click();
   await page.getByRole('heading',{name:title,level:1,exact:true}).waitFor();navigation.push({title,ms:Date.now()-start});
 }
 await page.getByRole('button',{name:'整段分析',exact:true}).click();
 await page.getByRole('heading',{name:'补充算法证据',exact:true}).waitFor();
 await page.screenshot({path:'output/playwright/weatherqc-algorithms.png',fullPage:true});
 await page.getByRole('button',{name:'曲线对照',exact:true}).click();
 await page.getByRole('button',{name:'依据 8',exact:true}).click();
 if(await page.locator('.report-claim').count()!==8)throw Error('truncated claims');
 await page.getByRole('button',{name:'完整分析',exact:true}).click();
 await page.evaluate(()=>scrollTo(0,0));await page.screenshot({path:'output/playwright/weatherqc-work.png'});
 const dimensions=[];
 for(const width of [900,390]){await page.setViewportSize({width,height:900});await page.waitForFunction(()=>document.documentElement.scrollWidth<=innerWidth+2);const overflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+2);dimensions.push({width,overflow});if(overflow)throw Error('horizontal overflow '+width);await page.screenshot({path:'output/playwright/weatherqc-'+width+'.png'});}
 await page.setViewportSize({width:1600,height:1000});
 await page.getByRole('button',{name:'多算法补充筛查',exact:true}).click();
 await page.getByRole('button',{name:'补充筛查已完成',exact:true}).waitFor({timeout:30000});
 return {draft_reload:true,save:true,revision_closed:true,all_claims:8,navigation,dimensions,supplemental_scan:true,title:await page.title()};
}
