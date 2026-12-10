import {test,expect} from '@playwright/test';
test('network demand scopes sub-divisions and resets them on division change',async({page})=>{
 await page.route('**/api/**',route=>{
 const url=new URL(route.request().url());
 if(url.pathname==='/api/operator/network-demand')return route.fulfill({json:{date:'2026-09-30',locations:[{division:'East',sub_division:'Central'},{division:'West',sub_division:'North'}],intervals:[{interval_start_ts:'2026-09-30T12:00:00',system_kwh_15min:url.searchParams.has('sub_division')?3:10}]}});
 const bodies:Record<string,any>={'/api/auth/me':{id:'preview',name:'Preview',role:'operator'},'/api/health':{mode:'demo'},'/api/operator/overview':{consumers:[],system:[],dr:[],tickets:[],counts:{}},'/api/tickets':[],'/api/operator/network-locations':[],'/api/operator/planned-outages':[]};
 return route.fulfill({json:bodies[url.pathname]||{}});
 });
 await page.goto('/');
 const chart=page.getByRole('region',{name:'Network demand',exact:true});
 const division=chart.getByLabel('Network demand division'),sub=chart.getByLabel('Network demand sub-division');
 await expect(chart).toContainText('40 kW');
 await expect(sub).toBeDisabled();
 await division.selectOption('East');
 await expect(sub.locator('option')).toHaveText(['All sub-divisions','Central']);
 await sub.selectOption('Central');
 await expect(chart).toContainText('12 kW');
 await division.selectOption('West');
 await expect(sub).toHaveValue('');
 await expect(sub.locator('option')).toHaveText(['All sub-divisions','North']);
 await expect(chart).toContainText('40 kW');
 await page.setViewportSize({width:390,height:844});
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();
});
