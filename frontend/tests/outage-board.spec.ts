import {test,expect} from '@playwright/test';
test('operator notice board filters schedules and reports by division',async({page})=>{
 let available=true;
 const notice={id:'sample',division:'East',scope:'division',start:new Date(Date.now()+86400000).toISOString(),end:new Date(Date.now()+93600000).toISOString(),reason:'Scheduled East maintenance'};
 await page.route('**/api/**',route=>{
  const path=new URL(route.request().url()).pathname;
  const bodies:Record<string,any>={'/api/auth/me':{id:'preview',name:'Operator Preview',role:'operator'},'/api/health':{mode:'databricks'},'/api/data/status':{latest_reading_date:'2026-09-30',interval_forecast_available:false},'/api/operator/overview':{consumers:[],system:[],dr:[],tickets:[],counts:{consumers:0,anomalies:0,high_risk:0}},'/api/tickets':[],'/api/operator/network-locations':[],'/api/operator/planned-outages':[],'/api/operator/location-demand':{locations:[]},'/api/operator/outage-notices':{planned:[notice],recent:available?[{division:'West',feeder_name:'West feeder',transformer_name:'T1',count:2,unconfirmed:1,latest_start:'2026-12-10T09:00:00'}]:[],recent_available:available}};
  return route.fulfill({json:bodies[path]||{}});
 });
 await page.goto('/');
 const board=page.getByRole('region',{name:'Outage notice board'});
 await expect(board).toContainText('Scheduled East maintenance');
 await expect(board).toContainText('Restoration unconfirmed');
 await expect(page.getByText(/Live source.*latest readings/)).toHaveCount(0);
 await board.getByRole('combobox',{name:'Notice board division',exact:true}).selectOption('East');
 await expect(board).toContainText('Scheduled East maintenance');
 await expect(board).not.toContainText('West feeder');
 await board.getByRole('combobox',{name:'Notice board division',exact:true}).selectOption('West');
 await expect(board).toContainText('West feeder');
 await expect(board).not.toContainText('Scheduled East maintenance');
 await board.getByRole('combobox',{name:'Notice board division',exact:true}).selectOption('all');
 available=false;
 await board.getByRole('button',{name:'Refresh outage notices'}).click();
 await expect(board).toContainText('Recent interruption reports are temporarily unavailable.');
 await expect(board).toContainText('Scheduled East maintenance');
 await page.getByLabel('Color theme').selectOption('dark');
 await page.setViewportSize({width:390,height:844});
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();
});
