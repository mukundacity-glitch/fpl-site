// Synthetic test-only FPL fixtures: validate the real hosted tab in Chromium.
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');
(async()=>{
 const html=execFileSync('python3',['-c','from vortex_web import web_html; print(web_html())'],{encoding:'utf8',maxBuffer:4*1024*1024});
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--no-sandbox']});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:900}});
  const types=[1,2,2,2,3,3,3,3,3,4,4,1,2,2,4];
  const fixture=id=>({id,manager:id===123?'Test Owner':'Test Rival '+id,team:'Fixture '+id,gw:14,pick_gw:14,next_gw:15,bank:5,value:1000,hits:0,next_ft:2,official_rank:id,rank_change:10,live_net:id===123?45:40,live_total:id===123?800:795,fresh:true,transfers:[{gw:14,in:'Fixture in',out:'Fixture out',in_player:{id:21,name:'Fixture in',team:'TST',has_temporary_code:true,badge_urls:['https://resources.premierleague.com/test-in.png']},out_player:{id:22,name:'Fixture out',team:'TST',has_temporary_code:true,badge_urls:['https://resources.premierleague.com/test-out.png']}}],chips:[{name:'bboost',gw:1},{name:'3xc',gw:4}],past:[{season:'2025/26',rank:100,points:2000}],players:types.map((type,i)=>({id:i+1+(id!==123&&i===10?100:0),name:'Player '+(i+1),team:'TST',type,position:i+1,contribution:i<11?4:0,is_captain:i===4,is_vice:i===5,has_temporary_code:true}))});
  await page.route('https://vortex.test/**',async route=>{
   const url=new URL(route.request().url()),m=url.pathname.match(/^\/api\/rivals\/(\d+)$/);
   if(m)return route.fulfill({json:fixture(+m[1])});
   if(url.pathname==='/')return route.fulfill({body:html,contentType:'text/html'});
   if(url.pathname==='/silhouette.svg')return route.fulfill({body:'<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20"><rect width="20" height="20" fill="#aaa"/></svg>',contentType:'image/svg+xml'});
   return route.fulfill({status:404,body:'{}',contentType:'application/json'});
  });
  await page.addInitScript(()=>localStorage.setItem('vortex_manager','123'));
  await page.route('https://resources.premierleague.com/**',r=>r.fulfill({body:'<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20"><rect width="20" height="20" fill="#aaa"/></svg>',contentType:'image/svg+xml'}));
  await page.goto('https://vortex.test/');
  assert.deepEqual(await page.locator('#tabsBottom [data-tab]').evaluateAll(es=>es.map(e=>e.dataset.tab)),['pitch','manualplan','rivals','players','planner']);
  assert.equal(await page.locator('#moreMenu [data-tab=rivals]').count(),0);
  await page.locator('#tabsBottom [data-tab=rivals]').click();
  await page.locator('#rivals').getByText('Test Owner',{exact:false}).first().waitFor();
  await page.locator('#rvId').fill('179777');
  await page.getByRole('button',{name:'ADD MANAGER',exact:true}).click();
  await page.locator('#rivals').getByText('Test Rival 179777',{exact:false}).first().waitFor();
  await page.waitForFunction(()=>!RV.busy);
  assert.equal(await page.locator('#rivals .rv-pitch').count(),2);
  assert.equal(await page.locator('#rivals .rv-bench .rv-player').count(),8);
  assert.equal(await page.locator('#rivals .rv-pitch .rv-player').count(),22);
  assert.equal(await page.locator('#rivals .rv-photo').count(),30);
  assert.equal(await page.locator('#rivals .rv-arm').count(),4);
  assert.equal(await page.locator('#rivals .rv-transfer-table .rv-history-photo').count(),2);
  assert.equal(await page.locator('#rivals .rv-transfer-table .rv-club').count(),2);
  await page.waitForFunction(()=>[...document.querySelectorAll('#rivals .rv-transfer-table .rv-club')].every(i=>i.complete&&i.naturalWidth>0));
  assert.equal(await page.locator('#rivals .rv-chip').count(),2);
  assert(await page.locator('#rivals .rv-chip').filter({hasText:'Triple Captain'}).isVisible());
  assert.equal(await page.locator('#rivals .rv-history-heading').evaluate(e=>getComputedStyle(e).textTransform),'uppercase');
  assert(await page.locator('#rivals h2').evaluate(e=>parseFloat(getComputedStyle(e).fontSize)>=29));
  assert(await page.locator('#rivals').getByText('Player differential ledger').isVisible());
  assert.equal(await page.locator('#rivals .rv-pitches').evaluate(e=>getComputedStyle(e).gridTemplateColumns.split(' ').length),2);
  assert.deepEqual(await page.evaluate(()=>JSON.parse(localStorage.getItem('vortex_rivals_v1'))),['179777']);
  await page.setViewportSize({width:375,height:812});
  assert.equal(await page.locator('#rivals .rv-pitches').evaluate(e=>getComputedStyle(e).gridTemplateColumns.split(' ').length),1);
  assert(await page.locator('#rivals .rv-scroll').first().evaluate(e=>e.scrollWidth>e.clientWidth));
  assert(await page.locator('#tabsBottom').evaluate(e=>e.scrollWidth<=e.clientWidth+1));
  await page.setViewportSize({width:320,height:700});
  assert(await page.locator('#tabsBottom').evaluate(e=>e.scrollWidth<=e.clientWidth+1));
  await page.reload();
  await page.locator('#tabsBottom [data-tab=rivals]').click();
  await page.locator('#rivals').getByText('Test Rival 179777',{exact:false}).first().waitFor();
  await page.getByRole('button',{name:'Remove manager 179777'}).click();
  assert.deepEqual(await page.evaluate(()=>JSON.parse(localStorage.getItem('vortex_rivals_v1'))),[]);
  console.log('Rival Tracker browser smoke passed: saved IDs, add/remove, real tab, dual pitch, bench, captain, mobile scrolling.');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
