const { chromium } = require('../../../provider/node_modules/playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
(async () => {
 const browser = await chromium.launch({channel:'chrome',headless:true});
 const ctx = await browser.newContext({viewport:{width:1366,height:900}});
 const page = await ctx.newPage();
 try {
  await page.setContent('<details><summary>Help</summary><p>Fixture</p></details>');
  await page.getByText('Help',{exact:true}).click();
  assert(await page.getByText('Fixture').isVisible());
  const surfaces=[], entries=[];
  for (const path of ['/','/flatpack','/docs/api','/docs/architecture','/docs/updating','/security','/webinar?from=flatpack','/leadstack-vs-gohighlevel']) {
   const start=new Date().toISOString(), epoch=Date.now();
   const response=await page.goto('https://www.leadstack.dev'+path,{waitUntil:'domcontentloaded',timeout:20000});
   const url=new URL(response.url()); url.search=''; url.hash='';
   const time=Date.now()-epoch;
   entries.push({startedDateTime:start,time,request:{method:'GET',url:url.href,httpVersion:'',cookies:[],headers:[],queryString:[],headersSize:-1,bodySize:0},response:{status:response.status(),statusText:response.statusText(),httpVersion:'',cookies:[],headers:[],content:{size:0,mimeType:(await response.headerValue('content-type')||'').split(';')[0]},redirectURL:'',headersSize:-1,bodySize:-1},cache:{},timings:{send:-1,wait:time,receive:-1}});
   const item=await page.evaluate(() => ({title:document.title,headings:[...document.querySelectorAll('h1,h2,h3')].map(e=>e.innerText),forms:document.forms.length,faq:document.querySelectorAll('details').length,viewport:[innerWidth,innerHeight],font:getComputedStyle(document.querySelector('h1')||document.body).fontFamily}));
   Object.assign(item,{path,url:url.href,status:response.status(),utc:start});
   if(path==='/flatpack') {
    const detail=page.locator('details').first();
    await detail.locator('summary').click();
    assert(await detail.evaluate(e=>e.open));
    await detail.locator('summary').press('Enter');
    assert.equal(await detail.evaluate(e=>e.open),false);
    item.disclosureClickAndKeyboard=true;
    item.webinarCTA=await page.getByRole('link',{name:'Show me how it fits together'}).first().getAttribute('href');
    item.pricingCTA=await page.getByRole('link',{name:'Skip to pricing'}).getAttribute('href');
    item.videoControl=await page.getByRole('button',{name:'Watch with sound'}).count();
    await page.setViewportSize({width:390,height:844});
    item.mobile=await page.evaluate(()=>({viewport:innerWidth,document:document.documentElement.scrollWidth}));
    await page.setViewportSize({width:1366,height:900});
   }
   if(path==='/') {
    await page.getByRole('link',{name:'Features',exact:true}).first().click();
    await page.waitForURL('**/#features');
    item.featuresAnchor=await page.locator('#features').count();
    item.themeButtons=await page.getByRole('button',{name:'Toggle theme'}).count();
   }
   surfaces.push(item);
  }
  fs.writeFileSync('public-observation.json',JSON.stringify({scope:'Public GETs and local presentation controls',browser:browser.version(),initial:{forms:[],fields:[],text:[]},surfaces},null,2));
  fs.writeFileSync('public-documents.har',JSON.stringify({log:{version:'1.2',creator:{name:'Codex sanitized Playwright document observation',version:'1'},entries}},null,2));
  console.log(surfaces.map(({path,status})=>[path,status]));
 } finally {await browser.close();}
})().catch(err=>{console.error(err.message);process.exitCode=1;});
