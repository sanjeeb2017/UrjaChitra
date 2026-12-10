import {test,expect} from '@playwright/test';
test.use({baseURL:'http://127.0.0.1:8001'});

test('theme selection persists, follows system, and styles both workspaces',async({page})=>{
 const errors:string[]=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.emulateMedia({colorScheme:'light'});
 await page.goto('/');
 const picker=page.getByLabel('Color theme',{exact:true});
 await expect(picker).toHaveValue('system');
 await expect(page.locator('html')).toHaveAttribute('data-theme','light');
 await picker.selectOption('dark');
 await expect(page.locator('html')).toHaveAttribute('data-theme','dark');
 await expect(page.locator('.login-logo')).toHaveAttribute('src','/Urjachitra-dark.png');
 await page.screenshot({path:'test-results/theme-login-dark.png',fullPage:true});
 await page.reload();
 await expect(picker).toHaveValue('dark');
 await expect(page.locator('html')).toHaveAttribute('data-theme','dark');
 await page.getByRole('button',{name:'Explore consumer demo'}).click();
 await expect(page.getByRole('heading',{name:'Your daily energy rhythm'})).toBeVisible();
 await expect(page.locator('.panel').first()).toHaveCSS('background-color','rgb(24, 38, 50)');
 await expect(page.locator('.sidebar-brand img')).toHaveAttribute('src','/Urjachitra-dark.png');
 await page.screenshot({path:'test-results/theme-consumer-dark.png',fullPage:true});
 for(const tab of ['My Usage','Bills & Forecast','Alerts & Recommendations','Bijili assistant']){
   await page.getByRole('button',{name:tab,exact:tab!=='Alerts & Recommendations'}).first().click();
   await expect(page.locator('.panel').first()).toHaveCSS('background-color','rgb(24, 38, 50)');
 }
 await page.getByRole('button',{name:'Sign out',exact:true}).click();
 await expect(picker).toHaveValue('dark');
 await page.getByRole('button',{name:'Operator',exact:true}).click();
 await page.getByRole('button',{name:'Explore operator demo'}).click();
 await expect(page.getByRole('heading',{name:'Network demand',exact:true})).toBeVisible();
 await page.getByRole('button',{name:'Demand & Grid Insights',exact:true}).click();
 await expect(page.locator('.location-demand .recharts-surface')).toBeVisible();
 await page.screenshot({path:'test-results/theme-operator-dark.png',fullPage:true});
 await picker.selectOption('light');
 await expect(page.locator('.panel').first()).toHaveCSS('background-color','rgb(255, 255, 255)');
 await expect(page.locator('.sidebar-brand img')).toHaveAttribute('src','/Urjachitra-transparent.png');
 await page.screenshot({path:'test-results/theme-operator-light.png',fullPage:true});
 await picker.selectOption('system');
 await page.emulateMedia({colorScheme:'dark'});
 await expect(page.locator('html')).toHaveAttribute('data-theme','dark');
 await page.emulateMedia({colorScheme:'light'});
 await expect(page.locator('html')).toHaveAttribute('data-theme','light');
 await picker.selectOption('dark');
 await page.emulateMedia({colorScheme:'light'});
 await expect(page.locator('html')).toHaveAttribute('data-theme','dark');
 await page.setViewportSize({width:390,height:844});
 await expect(picker).toBeVisible();
 await expect.poll(()=>page.locator('.sidebar').evaluate(el=>el.getBoundingClientRect().right)).toBeLessThanOrEqual(0);
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();
 await page.screenshot({path:'test-results/theme-mobile-dark.png',fullPage:true});
 expect(errors).toEqual([]);
});

test('unavailable local storage does not prevent theme selection',async({page})=>{
 await page.addInitScript(()=>{Object.defineProperty(window,'localStorage',{get(){throw new DOMException('Unavailable','SecurityError')}})});
 await page.goto('/');
 await page.getByLabel('Color theme',{exact:true}).selectOption('dark');
 await expect(page.locator('html')).toHaveAttribute('data-theme','dark');
 await page.getByLabel('Color theme',{exact:true}).selectOption('light');
 await expect(page.locator('html')).toHaveAttribute('data-theme','light');
});
