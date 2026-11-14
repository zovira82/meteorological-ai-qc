async (page) => {
 const checks=[];
 await page.getByRole('checkbox',{name:'OBS 事件原始观测与统计',exact:true}).check();
 await page.getByRole('checkbox',{name:'TREND 整段趋势与邻站对照',exact:true}).check();
 await page.getByRole('textbox',{name:'判断依据',exact:true}).fill('浏览器验收测试：已核对原始观测与整段趋势；仅验证保存流程，不是业务结论。');
 await page.getByRole('textbox',{name:'复核人',exact:true}).fill('自动验收测试员');
 await page.getByRole('textbox',{name:'核查负责人',exact:true}).fill('测试负责人');
 await page.getByRole('textbox',{name:'计划复核日期',exact:true}).fill('2026-11-15');
 await page.reload();
 await page.getByRole('button',{name:'智能质检',exact:true}).click();
 await page.getByRole('textbox',{name:'判断依据',exact:true}).waitFor();
 if(!(await page.getByRole('textbox',{name:'判断依据',exact:true}).inputValue()).includes('浏览器验收测试'))throw Error('draft lost after reload');
 checks.push('draft restored after reload');
 await page.getByRole('button',{name:'确认并保存',exact:true}).click();
 await page.getByRole('status').filter({hasText:'第 1 版复核已保存'}).waitFor();
 checks.push('structured review saved');
 await page.screenshot({path:'output/playwright/web-review-accepted.png',fullPage:true});
 await page.getByRole('button',{name:'异常复核',exact:true}).click();
 await page.getByText('测试负责人 于 2026-11-15 复核',{exact:false}).waitFor();
 checks.push('follow-up visible in ledger');
 console.log(JSON.stringify(checks));
}
