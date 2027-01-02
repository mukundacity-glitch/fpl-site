// Synthetic test-only FPL fixtures: validate the real hosted tab in Chromium.
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');
(async()=>{
 const html=execFileSync('python3',['-c','from vortex_web import web_html; print(web_html())'],{encoding:'utf8',maxBuffer:4*1024*1024});
 const rotationFixture=(start,count)=>JSON.parse(execFileSync('python3',['-c',"import json, sys\nfrom fpl_fdr.render import insights_table\nteams = [dict(id=i, name=name) for i, name in enumerate((\"Arsenal\", \"Liverpool\", \"Long Club Name Test\"), 1)]\nstart, count = map(int, sys.argv[1:3])\nweeks = list(range(start, min(start+count, 39)))\nrows = [dict(team_id=i, gameweek=w, team=teams[i-1][\"name\"], opponent=\"TOT\", venue=\"H\",\n             overall_fdr=rating, attack_fdr=rating, defence_fdr=rating, projected_goals=goals,\n             projected_goals_against=1.1, cs_probability=cs, win_probability=.5,\n             draw_probability=.25, loss_probability=.25, status=\"test fixture\", kickoff=None)\n        for w in weeks for i, rating, goals, cs in ((1, 2, 1.4, .4), (2, 3, 1.9, .5))]\nprint(json.dumps(dict(weeks=weeks, source=\"FPL Data\", source_ref=\"a\"*40,\n                      html=insights_table(dict(teams=teams, rows=rows), weeks, {\"badges\": {}}))))\n",String(start),String(count)],{encoding:'utf8'}));
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--no-sandbox']});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:900}});
  const types=[1,2,2,2,3,3,3,3,3,4,4,1,2,2,4];
  const marketTeams=Array.from({length:20},(_,i)=>({id:i+1,name:i===0?'Arsenal':i===1?'Liverpool':'Club '+(i+1),short_name:i===0?'ARS':i===1?'LIV':'T'+(i+1),code:i+1}));
  const marketMatches=Array.from({length:10},(_,i)=>({id:i+2,home:i*2+1,away:i*2+2,score:[2,0]}));
  const fixture=id=>({id,manager:id===123?'Test Owner':'Test Rival '+id,team:'Fixture '+id,gw:14,pick_gw:14,next_gw:15,bank:4,value:1042,squad_value:1038,hits:4,next_ft:2,ft_gw:15,official_rank:id,rank_gw:14,gw_rank:397581,rank_change:id===123?10:-10,season_count:9,season_avg:318483,season_avg_n:3,live_gross:id===123?49:44,live_net:id===123?45:40,in_play:{count:1,denominator:11,player_ids:[1]},live_total:id===123?800:795,fresh:true,transfers:[{gw:14,in:'Fixture in',out:'Fixture out',in_player:{id:21,name:'Fixture in',team:'TST',has_temporary_code:true,badge_urls:['https://resources.premierleague.com/test-in.png']},out_player:{id:22,name:'Fixture out',team:'TST',has_temporary_code:true,badge_urls:['https://resources.premierleague.com/test-out.png']}}],chips:[{name:'bboost',gw:1},{name:'3xc',gw:4}],past:[{season:'2025/26',rank:100,points:2000}],players:types.map((type,i)=>({id:i+1+(id!==123&&i===10?100:0),name:'Player '+(i+1),team:'TST',type,position:i+1,contribution:i<11?4:0,playing_now:i===0,minutes:i===0?45:0,points:i===0?3:0,mult:i<11?(i===4?2:1):0,price_tenths:55,team_id:Math.floor(i/3)+1,is_captain:i===4,is_vice:i===5,has_temporary_code:true}))});
  await page.route('https://vortex.test/**',async route=>{
   const url=new URL(route.request().url()),m=url.pathname.match(/^\/api\/rivals\/(\d+)$/);
   if(m)return route.fulfill({json:fixture(+m[1])});
   const hist=url.pathname.match(/^\/api\/rivals\/(\d+)\/gw\/(\d+)$/);
   if(hist)return route.fulfill({json:{...fixture(+hist[1]),pick_gw:+hist[2],chip:'bboost',final:true}});
   const tx=url.pathname.match(/^\/api\/rivals\/(\d+)\/transfers\/(\d+)$/);
   if(tx){const gw=+tx[2],id=+tx[1];return route.fulfill({json:{id,gw,count:1,hits:4,delta:gw===14?5:-2,complete:true,final:gw!==14,rows:[{type:3,matched:true,out:{id:22,name:gw===14?'Fixture out':'Earlier out',type:3,points:gw===14?3:6,has_temporary_code:true},in:{id:21,name:gw===14?'Fixture in':'Earlier in',type:3,points:gw===14?12:8,has_temporary_code:true}}]}})}

   const rank=url.pathname.match(/^\/api\/rivals\/(\d+)\/rank-insights\/(10000|100000)$/);
   if(rank)return route.fulfill({json:{gw:14,limit:+rank[2],target:100,sample:100,transfer_sample:100,near_sample:100,above_sample:50,below_sample:50,anchor_rank:123,history_sample:100,incoming_history:{'12':[{player:{id:1,name:'Player 1',has_temporary_code:true},count:34,percent:34}]},archive:{gw:12,date:'2026-12-01',sample:100,incoming:[{player:{id:5,name:'Player 5',has_temporary_code:true},count:32,percent:32}]},transfers:[{out:{id:1,name:'Player 1',points:3,has_temporary_code:true},in:{id:5,name:'Player 5',points:8,has_temporary_code:true},percent:15,delta:5}],threats:[{player:{id:111,name:'Unowned player',points:3,has_temporary_code:true},near_eo:50,elite_eo:60,lost:1.5,elite_loss:1.8,status:'played',price_tenths:70,price_change_tenths:1}]}});
   if(url.pathname==='/api/mini-leagues/123')return route.fulfill({json:{id:123,team:'Fixture 123',leagues:[{id:7,kind:'classic',name:'Fixture League',rank:2,size:2},{id:9,kind:'h2h',name:'Fixture H2H',rank:1,size:2}]}});
   const ml=url.pathname.match(/^\/api\/mini-leagues\/123\/(classic|h2h)\/(7|9)\/(\d+)\/(\d+)$/);
   if(ml){const kind=ml[1],id=+ml[2];return route.fulfill({json:{league:{id,kind,name:kind==='classic'?'Fixture League':'Fixture H2H'},gw:14,page:+ml[3],window:+ml[4],page_count:2,has_next:false,live_rank_complete:kind==='classic',live_available:true,rows:[{id:123,team:'Fixture 123',manager:'Test Owner',rank:1,total:800,live_net:45,live_total:805,live_rank:1,h2h_points:12,won:4,drawn:0,lost:0,captain:{id:1,name:'Calvert-Lewin',has_temporary_code:true},captain_points:4,in_play:{count:1,denominator:11},recent:[{gw:13,points:50}],chips:[{name:'bboost',gw:1}],history:[{gw:1,rank:200},{gw:2,rank:100}]},{id:179777,team:'Fixture 179777',manager:'Test Rival',rank:2,total:795,live_net:40,live_total:795,live_rank:2,h2h_points:6,won:2,drawn:0,lost:2,captain:{id:5,name:'B.Fernandes',has_temporary_code:true},captain_points:32,history:[{gw:1,rank:100},{gw:2,rank:200}],chips:[]}],matches:kind==='h2h'?[{home:'Fixture 123',away:'Fixture 179777',home_points:45,away_points:40}]:null}})}
   if(url.pathname==='/api/rivals-market')return route.fulfill({json:{source_time:1760000000,gw:14,next_gw:15,players:[{id:111,name:'Fixture outgoing',element_type:4,team_id:4,price_tenths:55,transfers_out_event:1000,transfers_in_event:20,status:'a'},{id:1001,name:'Fixture incoming',element_type:4,team_id:20,price_tenths:50,transfers_in_event:2500,transfers_out_event:100,status:'a'},{id:1002,name:'Wrong position',element_type:3,team_id:20,price_tenths:50,transfers_in_event:9000,transfers_out_event:0,status:'a'}]}});
   if(url.pathname.startsWith('/api/manual-plan/profile/'))return route.fulfill({json:{history:[],totals:{},ranks:{}}});
   if(url.pathname.startsWith('/api/home-safety/')){const [id,gw]=url.pathname.split('/').slice(-2).map(Number);return route.fulfill({json:gw===15||gw===16?{id,gw,final:false,safety_verified:false}:{id,gw,final:true,net:45,rank:100,previous_rank:gw===10?90:110,rank_change:gw===10?-10:10,safety:gw===11?42:null,margin:gw===11?3:null,safety_verified:gw===11,reason:gw===11?null:'Historical cutoff unavailable'}})}
   if(url.pathname.startsWith('/api/home-live-tracker/'))return route.fulfill({json:{id:+url.pathname.split('/').at(-1),gw:15,net:66,rank:12345,rank_gw:14,rank_kind:'published',live:true,final:false,fresh:true,source_time:Date.now()/1000,server_time:Date.now()/1000}});
   if(url.pathname==='/api/fantasy-deadlines')return route.fulfill({json:{source:'Official FPL',fetched_at:Date.now()/1000,events:[{id:15,deadline_time:new Date(Date.now()-100000).toISOString()},{id:16,deadline_time:new Date(Date.now()+172800000).toISOString()},{id:17,deadline_time:new Date(Date.now()+777600000).toISOString()}]}});
   if(url.pathname==='/api/home-rotation-fdr'){
     const gameweek=Number(url.searchParams.get('gw'));
     if(url.searchParams.get('view')==='market'){
       const rows=marketTeams.map(t=>({team:t.id,goals:t.id===1?'2.26':'1.30',goals_band:t.id===1?'green':'cyan',cs:'41%',cs_band:'green',delta:'+1.74'}));
       return route.fulfill({json:{source:'FPL FDR',gameweek,published_at:'2026-12-19T16:59:02Z',comparison_gameweek:14,rows,matches:marketMatches}});
     }
     return route.fulfill({json:rotationFixture(gameweek,Number(url.searchParams.get('weeks')||10))});
   }
   if(url.pathname==='/api/youtube-latest'){
     const videos=Array.from({length:5},(_,i)=>({video_id:String(i+1).padStart(11,'0'),title:'Fixture upload '+(i+1)}));
     return route.fulfill({json:{...videos[0],videos}});
   }

   if(url.pathname==='/api/home-fixtures'){
     const gw=Number(url.searchParams.get('gw')||15);
     const fixtures=gw===15?[{id:1,event:15,team_h:1,team_a:2,kickoff_time:'2026-12-15T20:00:00Z',started:true,finished:true,team_h_score:2,team_a_score:1},
       {id:2,event:15,team_h:3,team_a:4,kickoff_time:'2026-12-16T20:00:00Z',started:false,finished:false}]:
       gw===16?marketMatches.map(m=>({id:m.id,event:16,team_h:m.home,team_a:m.away,kickoff_time:'2026-12-19T20:00:00Z',started:false,finished:false})):[];
     return route.fulfill({json:{gameweek:gw,current_gameweek:15,next_gameweek:16,source:'Official FPL',stale:false,fixtures,
       teams:marketTeams}});
   }
   if(url.pathname==='/api/raw/fixtures')return route.fulfill({json:[{id:1,event:15,team_h:1,team_a:2,kickoff_time:'2026-12-15T20:00:00Z',started:true,finished:true,team_h_score:2,team_a_score:1}]});
   if(/^\/assets\/chips\/(WC|BB|TC|FH)(?:-display)?\.png$/.test(url.pathname))return route.fulfill({path:'.'+url.pathname,contentType:'image/png'});
   if(url.pathname==='/1.png')return route.fulfill({path:'1.png',contentType:'image/png'});
   if(url.pathname==='/')return route.fulfill({body:html,contentType:'text/html'});
   if(url.pathname==='/silhouette.svg')return route.fulfill({body:'<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20"><rect width="20" height="20" fill="#336699"/></svg>',contentType:'image/svg+xml'});
   return route.fulfill({status:404,body:'{}',contentType:'application/json'});
  });
  await page.addInitScript(()=>{if(!localStorage.getItem('vortex_manager'))localStorage.setItem('vortex_manager','123')});
  await page.route('https://resources.premierleague.com/**',r=>r.fulfill({body:'<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20"><rect width="20" height="20" fill="#aaa"/></svg>',contentType:'image/svg+xml'}));
  await page.goto('https://vortex.test/');
  // Shared design tokens are applied to the real hosted document in either theme.
  const colors=await page.evaluate(()=>{const s=getComputedStyle(document.documentElement);return ['--vx-surface','--vx-control','--vx-accent','--vx-action'].map(k=>s.getPropertyValue(k).trim())});
  assert.deepEqual(colors,['#091723','#142b3e','#5ddce7','#087d60']);
  const luminance=h=>{let c=h.slice(1).match(/../g).map(x=>parseInt(x,16)/255).map(x=>x<=.04045?x/12.92:((x+.055)/1.055)**2.4);return c[0]*.2126+c[1]*.7152+c[2]*.0722};
  for(const [fg,bg] of [['#f8fafc','#091723'],['#f8fafc','#142b3e'],['#5ddce7','#091723'],['#ffffff','#087d60'],['#a7bacb','#102333']]){
    let a=luminance(fg),b=luminance(bg);assert((Math.max(a,b)+.05)/(Math.min(a,b)+.05)>=4.5,'theme contrast '+fg+' '+bg)
  }
  assert.equal(await page.locator('header.top').evaluate(e=>getComputedStyle(e).backgroundColor),'rgb(9, 23, 35)');
  assert.equal(await page.locator('header.top .brandLogo').getAttribute('src'),'/1.png');
  assert.equal(await page.locator('header.top .wordmark').count(),0);
  assert.equal(await page.locator('header.top .vxBrandTagline').textContent(),'LIVE SQUAD INTELLIGENCE');
  assert.equal(await page.locator('header.top .vxBrandPurpose').count(),0);
  for (const theme of ['dark','light']){
    await page.evaluate(t=>document.documentElement.dataset.theme=t,theme);
    assert(await page.locator('header.top .vxBrandTagline').evaluate(e=>{const s=getComputedStyle(e);const probe=document.createElement('span');probe.style.color='var(--muted)';e.append(probe);const expected=getComputedStyle(probe).color;probe.remove();return s.backgroundColor==='rgba(0, 0, 0, 0)'&&s.color===expected}));
    for(const width of [320,375,768,1024,1440,1920]){
      await page.setViewportSize({width,height:900});
      const layout=await page.locator('header.top').evaluate(async h=>{
        const logo=h.querySelector('.brandLogo'),tag=h.querySelector('.vxBrandTagline'),actions=h.querySelector('.topActions');
        await logo.decode();
        const hr=h.getBoundingClientRect(),lr=logo.getBoundingClientRect(),tr=tag.getBoundingClientRect(),ar=actions.getBoundingClientRect();
        const overlap=(a,b)=>a.left<b.right-.5&&a.right>b.left+.5&&a.top<b.bottom-.5&&a.bottom>b.top+.5;
        return {left:Math.abs(lr.left-hr.left)<=2,ratio:Math.abs(lr.width/lr.height-logo.naturalWidth/logo.naturalHeight)<.02,size:lr.width,height:hr.height,home:document.querySelector('#pitch').classList.contains('active'),inside:[lr,tr,ar].every(r=>r.left>=hr.left-1&&r.right<=hr.right+1&&r.top>=hr.top-1&&r.bottom<=hr.bottom+1),overlap:overlap(lr,tr)||overlap(lr,ar)||overlap(tr,ar)};
      });
      assert(layout.left&&layout.ratio&&layout.inside&&!layout.overlap,'header geometry '+theme+' '+width+' '+JSON.stringify(layout));
      assert(layout.height<=(width<=650?68:80)+1,'header grew '+width);
      assert(layout.size>(width<=650&&layout.home?110:width<=350?125:width<=650?132:180),'logo not enlarged '+width);
    }
  }
  await page.setViewportSize({width:1440,height:900});
  await page.evaluate(()=>document.documentElement.dataset.theme='dark');
  const community=page.locator('#vxCommunityStrip');
  await community.waitFor();
  assert.equal(await community.locator('a svg').count(),5);
  assert.equal((await community.textContent()).trim(),'');
  assert.deepEqual(await community.locator('a').evaluateAll(els=>els.map(e=>[e.getAttribute('aria-label'),e.getAttribute('href')])),[
    ['YouTube','https://youtube.com/@fplvortex?si=EuDK4OY9_J8zduD1'],['Discord','https://discord.gg/b2npa8EgH'],['Telegram','https://t.me/FPLVortexDailyBot'],['X','https://x.com/FPLVORTEXM'],['TikTok','https://www.tiktok.com/@fpl_vortex']]);
  assert(await community.evaluate(e=>e.getBoundingClientRect().height<=55));
  assert.equal(await page.locator('#pitch .hxSoc').count(),0);
  assert(await community.evaluate(e=>e.parentElement.tagName==='MAIN'&&e===e.parentElement.lastElementChild));
  assert(await page.locator('#pitch').evaluate(e=>!e.textContent.includes('Actual official FPL statistics. AVG = earlier played gameweeks')));

  assert.deepEqual(await page.locator('#tabsBottom [data-tab]').evaluateAll(es=>es.map(e=>e.dataset.tab)),['pitch','fixtureinsights','manualplan','rivals','playerinsights','planner']);
  assert.equal(await page.locator('#moreMenu [data-tab=rivals]').count(),0);
  await page.locator('#tabsBottom [data-tab=rivals]').click();
  assert.equal(await page.locator('.mp-top-title').isVisible(),false);
  await page.locator('#rivals').getByText('Test Owner',{exact:false}).first().waitFor();
  await page.locator('#rvId').fill('179777');
  await page.getByRole('button',{name:'ADD MANAGER',exact:true}).click();
  await page.locator('#rivals').getByText('Test Rival 179777',{exact:false}).first().waitFor();
  await page.waitForFunction(()=>!RV.busy);
  assert.equal(await page.locator('#rivals .rv-watch-table th').count(),11);
  assert.equal(await page.locator('#rivals .rv-watch-table a').first().getAttribute('href'),'https://fantasy.premierleague.com/entry/123/event/14');
  assert.equal(await page.locator('#rivals .rv-watch-table .rv-watch-identity a').nth(1).getAttribute('href'),'https://fantasy.premierleague.com/entry/179777/event/14');
  assert.equal(await page.locator('#rivals').getByText('Your own manager:',{exact:false}).count(),0);
  assert.equal(await page.locator('#rivals .rv-live-col strong').first().textContent(),'45');
  assert.equal(await page.locator('#rivals .rv-gw-badge').first().textContent(),'GW 14');
  assert(await page.locator('#rivals .rv-watch-table').getByText('£104.2m',{exact:true}).first().isVisible());
  assert(await page.locator('#rivals .rv-watch-table').getByText('£103.8m + £0.4m bank',{exact:true}).first().isVisible());
  assert(await page.locator('#rivals .rv-watch-table').getByText('Last 3 avg.: 318,483',{exact:true}).first().isVisible());
  assert.equal(await page.locator('#rivals .rv-season-link').first().getAttribute('href'),'https://fantasy.premierleague.com/entry/123/history');
  assert.equal(await page.locator('#rivals td[data-label="CHANGE"] .rv-rank-up').count(),1);
  assert.equal(await page.locator('#rivals td[data-label="CHANGE"] .rv-rank-down').count(),1);
  assert.equal(await page.locator('#rivals .rv-playing-btn').first().textContent(),'1/11');
  await page.getByRole('button',{name:'View players in play for Test Owner',exact:true}).click();
  await page.locator('#rvPlayingDialog .rv-playing-row').first().waitFor();
  assert.equal(await page.locator('#rvPlayingDialog .rv-playing-row').count(),1);
  assert(await page.locator('#rvPlayingDialog').getByText('45 MIN',{exact:true}).isVisible());
  assert(await page.locator('#rvPlayingDialog').getByText('3 PTS',{exact:true}).isVisible());
  const pic=page.locator('#rvPlayingDialog .rv-history-photo').first();
  await pic.evaluate(i=>i.decode());
  const rgb=async()=>{const shot=await pic.screenshot();return page.evaluate(async src=>{const i=new Image();i.src=src;await i.decode();const c=document.createElement('canvas');c.width=i.width;c.height=i.height;const x=c.getContext('2d');x.drawImage(i,0,0);return [...x.getImageData(Math.floor(i.width/2),Math.floor(i.height/2),1,1).data]},'data:image/png;base64,'+shot.toString('base64'))};
  const dark=await rgb();
  await page.evaluate(()=>document.documentElement.dataset.theme='light');
  assert.equal(await pic.evaluate(i=>getComputedStyle(i).filter),'none');
  const sun=await rgb();
  assert(dark.slice(0,3).every((v,i)=>Math.abs(v-sun[i])<=5),'Native dialog portrait color changed in Sun mode: '+dark+' vs '+sun);
  await page.evaluate(()=>document.documentElement.dataset.theme='dark');

  await page.keyboard.press('Escape');
  assert.equal(await page.locator('#rvPlayingDialog').evaluate(e=>e.open),false);
  await page.getByRole('button',{name:'View players in play for Test Owner',exact:true}).click();
  await page.getByRole('button',{name:'Close in play',exact:true}).click();
  assert.equal(await page.locator('#rvPlayingDialog').evaluate(e=>e.open),false);
  assert(await page.locator('#rivals .rv-watch').evaluate(e=>e.scrollWidth<=e.clientWidth+1));
  assert.equal(await page.locator('#rivals .rv-pitch').count(),2);
  assert.equal(await page.locator('#rivals .rv-bench .rv-player').count(),8);
  assert.equal(await page.locator('#rivals .rv-pitch .rv-player').count(),22);
  assert.equal(await page.locator('#rivals .rv-photo').count(),30);
  assert.equal(await page.locator('#rivals .rv-arm').count(),4);
  await page.locator('#rivals .rv-gw-transfers').first().waitFor();
  await page.waitForFunction(()=>document.querySelectorAll('#rivals .rv-gw-transfers').length===2);
  assert.equal(await page.locator('#rivals .rv-gw-transfers .rv-history-photo').count(),4);
  assert.equal(await page.locator('#rivals .rv-gw-transfers tr[data-position="3"]').count(),2);
  assert.equal(await page.locator('#rivals .rv-transfer-comparison').getByText('+5',{exact:true}).count(),2);
  assert.equal(await page.locator('#rivals .rv-transfer-comparison').getByText('Earlier in',{exact:true}).count(),0);
  await page.getByRole('spinbutton',{name:'Transfer gameweek'}).fill('7');
  await page.getByRole('spinbutton',{name:'Transfer gameweek'}).press('Tab');
  await page.locator('#rivals .rv-transfer-comparison').getByText('Earlier in',{exact:true}).first().waitFor();
  assert.equal(await page.locator('#rivals .rv-transfer-comparison').getByText('Fixture in',{exact:true}).count(),0);
  await page.getByRole('button',{name:'CURRENT GW',exact:true}).click();
  await page.locator('#rivals .rv-transfer-comparison').getByText('Fixture in',{exact:true}).first().waitFor();
  assert.equal(await page.locator('#rivals .rv-position-label').getByText('FORWARDS',{exact:true}).count(),1);
  assert.equal(await page.locator('#rivals').getByText('PUBLIC FREE TRANSFER RECONSTRUCTION',{exact:true}).count(),0);
  assert.equal(await page.locator('#rivals .rv-chip').count(),2);
  assert(await page.locator('#rivals .rv-chip').filter({hasText:'Triple Captain'}).isVisible());
  assert.equal(await page.locator('#rivals .rv-history-heading').evaluate(e=>getComputedStyle(e).textTransform),'uppercase');
  assert(await page.locator('#rivals h2').evaluate(e=>parseFloat(getComputedStyle(e).fontSize)>=29));
  assert.equal(await page.locator('#rivals').getByText('Player differential ledger').count(),0);
  assert.equal(await page.locator('#rivals .rv-diff-item').count(),2);
  assert.equal(await page.locator('#rivals .rv-diff-item .rv-history-photo').count(),2);
  assert(await page.locator('#rivals').getByText('SEASON HISTORY COMPARISON').isVisible());
  assert.equal(await page.locator('#rivals .rv-season-compare tbody tr td').count(),4);
  assert.equal(await page.locator('#rivals .rv-scoreboard .rv-metric').count(),4);
  assert(await page.locator('#rivals .rv-watch-table td[data-label="TOTAL"]').first().evaluate(e=>parseFloat(getComputedStyle(e).fontSize)>=17));
  const pair=await page.locator('#rivals .rv-action-pair').first().evaluate(e=>{const [a,b]=[...e.children].map(x=>x.getBoundingClientRect());return {inline:Math.abs(a.top-b.top)<5,compare:getComputedStyle(e.children[0]).backgroundColor,remove:getComputedStyle(e.children[1]).backgroundColor}});
  assert(pair.inline&&pair.compare!==pair.remove);
  assert(await page.locator('#rivals .rv-diff-item').first().getByText('£5.5m').isVisible());
  assert(await page.locator('#rivals .rv-diff-item').first().getByText('50.0%').isVisible());
  await page.locator('#rivals .rv-market').getByText('Fixture incoming',{exact:true}).waitFor();
  assert.equal(await page.locator('#rivals .rv-market').getByText('Wrong position',{exact:true}).count(),0);
  assert(await page.locator('#rivals .rv-market').getByText('2,500 IN',{exact:true}).isVisible());
  await page.locator('#rivals .rv-pop-row').first().waitFor();
  assert.equal(await page.locator('#rivals .rv-pop-row .rv-history-photo').count(),2);
  assert.equal(await page.locator('#rivals .rv-threat-row .rv-history-photo').count(),1);
  assert(await page.locator('#rivals .rv-threat-row').getByText('£7.0m',{exact:true}).isVisible());
  await page.getByRole('combobox',{name:'Rank transfer gameweek'}).selectOption('archive');
  assert(await page.locator('#rivals .rv-in-row').getByText('32.0%',{exact:true}).isVisible());
  await page.getByRole('combobox',{name:'Rank transfer gameweek'}).selectOption('current');
  assert.equal(await page.locator('#rivals .rv-pop-row').count(),1);
  assert.equal(await page.locator('#rivals').getByText('VORTEX · YOUR RANK IMPROVEMENT PLAN',{exact:true}).count(),0);
  await page.getByRole('combobox',{name:'Rank group'}).selectOption('100000');
  await page.locator('#rivals .rv-rank-card').getByText('POPULAR TRANSFERS · TOP 100K SAMPLE',{exact:true}).waitFor();
  await page.locator('#rivals .rv-pop-row').first().waitFor();
  await page.locator('#rivals .rv-rank-filters').getByRole('button',{name:'TO PLAY',exact:true}).click();
  assert.equal(await page.locator('#rivals .rv-threat-row').count(),0);
  await page.locator('#rivals .rv-rank-filters').getByRole('button',{name:'ALL',exact:true}).click();
  assert.equal(await page.locator('#rivals .rv-threat-row').count(),1);
  await page.getByRole('button',{name:'ANALYZE MY NEXT MOVE',exact:true}).click();
  assert(await page.locator('#manualplan').evaluate(e=>e.classList.contains('active')));
  await page.locator('#tabsBottom [data-tab=rivals]').click();
  await page.locator('#rivals .rv-pop-row').first().waitFor();

  await page.locator('#rivals .rv-chip').first().click();
  await page.locator('#rvHistorical .rv-player').first().waitFor();
  assert.equal(await page.locator('#rvHistorical .rv-player').count(),15);
  await page.keyboard.press('Escape');
  assert.equal(await page.locator('#rvHistorical').evaluate(e=>e.open),false);
  await page.locator('#rivals .rv-chip').first().click();
  await page.locator('#rvHistorical .rv-player').first().waitFor();
  await page.getByRole('button',{name:'Close historical squad'}).click();
  assert.equal(await page.locator('#rvHistorical').evaluate(e=>e.open),false);
  await page.evaluate(()=>{state.catalog={players:[{id:1,name:'Player 1',team_id:1,team:'TST',position:'GK',price_tenths:55,selected_by_percent:'1.0',weeks:[]}],teams:[{id:1,name:'Fixture club'}]};});
  await page.locator('#rivals .rv-pitch .rv-player').first().click();
  await page.locator('#mpProfile').waitFor();
  await page.evaluate(()=>mpCloseProfile());
  await page.evaluate(()=>document.documentElement.dataset.theme='light');
  assert.equal(await page.locator('#rivals .rv-pitch').first().evaluate(e=>getComputedStyle(e).filter),'none');
  await page.evaluate(()=>document.documentElement.dataset.theme='dark');
  assert.equal(await page.locator('#rivals .rv-pitches').evaluate(e=>getComputedStyle(e).gridTemplateColumns.split(' ').length),2);
  assert.deepEqual(await page.evaluate(()=>JSON.parse(localStorage.getItem('vortex_rivals_v1'))),['179777']);
  await page.getByRole('button',{name:'MINI LEAGUE',exact:true}).click();
  await page.getByRole('button',{name:'Fixture League',exact:true}).waitFor();
  await page.getByRole('button',{name:'Fixture League',exact:true}).click();
  await page.locator('#minileague .ml-table tbody tr').first().waitFor();
  assert.equal(await page.locator('#minileague .ml-table tbody tr').count(),2);
  assert(await community.isVisible());
  assert.equal(await page.locator('#minileague .ml-table.ml-reflow').count(),0);
  const assertFit=async()=>{
    const ok=await page.locator('#minileague .ml-table').evaluate(t=>{
      const p=t.parentElement,box=p.getBoundingClientRect(),style=getComputedStyle(p);
      const right=box.right-parseFloat(style.paddingRight)-parseFloat(style.borderRightWidth);
      const names=[...t.querySelectorAll('.ml-cap-name')];
      return {width:innerWidth,right,tableRight:t.getBoundingClientRect().right,scroll:t.scrollWidth,client:t.clientWidth,reflow:t.classList.contains('ml-reflow'),names:names.map(n=>{const range=document.createRange();range.selectNodeContents(n);const rs=range.getClientRects();return {text:n.textContent,lines:rs.length,space:getComputedStyle(n).whiteSpace,right:rs[0]?.right}}),images:[...t.querySelectorAll('.ml-cap img')].map(i=>i.getBoundingClientRect().height)};
    });
    assert(ok.tableRight<=ok.right+2&&ok.scroll<=ok.client+2&&ok.names.every(n=>n.lines===1&&n.space==='nowrap'&&n.right<=ok.right+2)&&ok.images.every(h=>h===48),'League table or player name overflow: '+JSON.stringify(ok));
  };
  await assertFit();
  await page.getByRole('button',{name:'COLUMNS',exact:true}).click();
  const options=page.locator('#minileague .ml-columns input');
  for(let i=0;i<await options.count();i++)if(!await options.nth(i).isChecked())await options.nth(i).check();
  for(const w of [1920,1440,1280,1024,768,375,320]){
    await page.setViewportSize({width:w,height:900});
    await page.evaluate(()=>mlFitTables());
    await assertFit();
    assert(await community.isVisible());
  }
  await page.setViewportSize({width:1440,height:900});
  await page.getByRole('button',{name:'COLUMNS',exact:true}).click();

  await page.getByRole('button',{name:'Fixture 123',exact:true}).click();
  await page.locator('#rvHistorical .rv-player').first().waitFor();
  assert.equal(await page.locator('#rvHistorical .rv-player').count(),15);
  await page.locator('#rvHistorical .ml-team-transfer').first().waitFor();
  await page.keyboard.press('Escape');
  await page.getByRole('button',{name:'GW STATS',exact:true}).click();
  assert(await page.locator('#minileague').getByText('GAMEWEEK 14 · CURRENT PAGE',{exact:true}).isVisible());
  await page.getByRole('button',{name:'SEASON STATS',exact:true}).click();
  assert(await page.locator('#minileague .ml-chip').first().isVisible());
  await page.locator('#minileague .ml-chip .vx-chip-mark[data-chip="BB"]').first().waitFor();
  assert.equal(await page.locator('#minileague .ml-chip .vx-chip-mark[data-chip="BB"]').first().getAttribute('aria-hidden'),'true');
  assert(await community.evaluate(e=>e===e.parentElement.lastElementChild));
  await page.getByRole('button',{name:'HISTORY',exact:true}).click();
  assert.equal(await page.locator('#minileague .ml-chart').count(),1);
  await page.getByRole('button',{name:'ALL LEAGUES',exact:true}).click();
  await page.getByRole('button',{name:'Fixture H2H',exact:true}).click();
  await page.locator('#minileague .ml-table tbody tr').first().waitFor();
  await page.getByRole('button',{name:'GW STATS',exact:true}).click();
  assert.equal(await page.locator('#minileague .ml-match').count(),1);
  await page.setViewportSize({width:320,height:700});
  assert(await page.locator('#minileague').evaluate(e=>e.scrollWidth<=e.clientWidth+1));
  await page.setViewportSize({width:1440,height:900});
  await page.getByRole('button',{name:'ALL LEAGUES',exact:true}).click();
  await page.locator('#minileague').getByRole('button',{name:'RIVAL TRACKER',exact:true}).click();
  await page.locator('#rivals .rv-pitch').first().waitFor();

  await page.setViewportSize({width:375,height:812});
  assert.equal(await page.locator('#rivals .rv-pitches').evaluate(e=>getComputedStyle(e).gridTemplateColumns.split(' ').length),1);
  assert(await page.locator('#rivals .rv-watch').evaluate(e=>e.scrollWidth<=e.clientWidth+1));
  assert(await page.locator('#rivals .rv-diff-grid').evaluate(e=>e.scrollWidth<=e.clientWidth+1));
  assert(await page.locator('#rivals .rv-gw-grid').evaluate(e=>e.scrollWidth<=e.clientWidth+1));
  assert(await page.locator('#rivals .rv-season-compare').evaluate(e=>e.scrollWidth<=e.clientWidth+1));
  assert(await page.locator('#tabsBottom').evaluate(e=>e.scrollWidth<=e.clientWidth+1));
  await page.setViewportSize({width:320,height:700});
  assert(await page.locator('#rivals .rv-rank-grid').evaluate(e=>e.scrollWidth<=e.clientWidth+1));
  assert(await page.locator('#rivals .rv-watch').evaluate(e=>e.scrollWidth<=e.clientWidth+1));
  assert(await page.locator('#tabsBottom').evaluate(e=>e.scrollWidth<=e.clientWidth+1));
  await page.reload();
  await page.locator('#tabsBottom [data-tab=rivals]').click();
  await page.locator('#rivals').getByText('Test Rival 179777',{exact:false}).first().waitFor();
  await page.getByRole('button',{name:'Remove manager 179777'}).click();
  assert.deepEqual(await page.evaluate(()=>JSON.parse(localStorage.getItem('vortex_rivals_v1'))),[]);

  await page.setViewportSize({width:1440,height:900});
  await page.evaluate(()=>{
    const ps=['GK','DEF','DEF','DEF','MID','MID','MID','MID','MID','FWD','FWD','GK','DEF','DEF','FWD'];
    const players=ps.map((position,i)=>({id:i+1,name:'Plan '+(i+1),position,team_id:Math.floor(i/3)+1,team_short:'TST',price_tenths:55,selling_price_tenths:52,selected_by_percent:10,xmins:85,has_temporary_code:true,weeks:Array.from({length:10},(_,j)=>({gw:15+j,xpts:4,fixtures:[{opp_short:'BOU',home:true,fdr:2.5}]}))}));
    const extras=[21,22,23].map((id,i)=>({...players[1],id,name:'New '+id,team_id:10+i,price_tenths:60+i,selling_price_tenths:60+i,status:i===0?'i':'a',news:i===0?'Test injury':'',transfers_in_event:10000*(i+1),transfers_out_event:10000*(3-i),price_pressure:{cost_change_event:i===0?-.1:i===2?.1:0,label:i===0?'HOT FALL':i===2?'HOT RISE':'STABLE'},weeks:players[1].weeks.map((v,j)=>({...v,xpts:2+i*3+j/5}))}));
    MP.data={gw:15,horizon:10,candidates:players.concat(extras),model:{source:{}},paths:[{weeks:[{all_players:players,starters:players.slice(0,11),bench:players.slice(11),captain_id:5,vice_id:6}]}]};
    MP.draft={gw:15,steps:{},bank:20,ft:2};MP.key='test_plan_pitch';MP.wi=0;MP.out=0;MP.subId=0;MP.pitchList=false;MP.error='';MP.undo=[];MP.redo=[];
    // Isolate fixture lineup from Home's separate API state.
    mpInitial=()=>null;
    MP.weeks=mpRecalc(MP.draft);
    // Deterministic, test-only season matrix with single, double and blank GWs.
    mpFxReset();
    mpFxView.data={gw:15,horizon:24,source:'VORTEX canonical FDR',teams:Array.from({length:20},(_,i)=>({id:i+1,name:'Test club '+(i+1),short_name:'T'+(i+1),weeks:Array.from({length:24},(_,j)=>({gw:15+j,fixtures:j===0&&i===1?[]:j===0&&i===0?[{fdr:1,xg:2.2,cs_pct:45,opp_short:'A',home:true},{fdr:3,xg:1.4,cs_pct:25,opp_short:'B',home:false}]:[{fdr:i===0?2:i===1?4:3,xg:1.7,cs_pct:35,opp_short:'TST',home:true}]}))}))};
    document.querySelectorAll('.page').forEach(e=>e.classList.remove('active'));
    document.querySelector('#manualplan').classList.add('active');
    renderManualPlan();
  });
  assert.deepEqual(await page.evaluate(()=>{
    const w=mpReplay(MP.data,{...MP.draft,steps:{15:{actions:[{out:2,in:21}]}}},null)[0];
    const sold=MP.data.candidates.find(p=>p.id===2);
    return [w.bank,mpCanBuy(w,w.players[1],sold,new Set(),new Set(w.moves.map(m=>m.out_id)),new Map())]
  }),[12,false]);
  const scope=page.getByLabel('Filter clubs',{exact:true});
  for(const [value,count] of [['squad',5],['other',15],['all',20]]){
    await scope.selectOption(value);
    assert.equal(await page.locator('[data-mp-fx-team]').count(),count);
  }
  assert.equal(await page.locator('.mp-horizon strong').textContent(),'480.0');
  assert.deepEqual(await page.evaluate(()=>{
    const data=structuredClone(MP.data);
    data.paths[0].weeks[0].all_players[0].weeks.splice(1,1);
    const weeks=mpReplay(data,MP.draft,null);
    return [weeks[1].net,weeks[2].net,mpRestoreDraft({...MP.draft,bank:999}).bank===state.bank]
  }),[null,48,true]);
  assert.equal(await page.locator('#manualplan').getByText('Hide 10-GW xPts columns',{exact:true}).count(),0);
  assert.equal(await page.locator('#manualplan .matrixSwipe').count(),0);
  assert.equal(await page.locator('#manualplan').getByText('Tap a player on the pitch to replace, swap or assign captaincy.',{exact:true}).count(),0);
  assert.equal(await page.locator('#manualplan .mp-fixturepanel').evaluate(e=>e.parentElement.classList.contains('mp-grid')),true);
  assert.equal(await page.locator('#manualplan .mp-fixturepanel h3').textContent(),'Fixture Table');
  assert.equal(await page.locator('#manualplan .mp-fixturepanel table').first().locator('tbody tr').count(),20);
  // Existing metric fill/text colors are unchanged by the new visual layer.
  const palette=await page.evaluate(()=>{
    const style=[...document.querySelectorAll('style')].find(e=>e.textContent.includes('VORTEX_PREMIUM_BEGIN')),raw=style.textContent;
    const capture=()=>[...document.querySelectorAll('#manualplan .mp-fixturewrap .matrixCell:not(.blank),#manualplan .mp-cardweek .mp-fx:not(.blank)')].map(e=>{const s=getComputedStyle(e);return [s.backgroundColor,s.color,e.textContent]});
    const after=capture();
    style.textContent=raw.replace(/\/\* VORTEX_PREMIUM_BEGIN \*\/[\s\S]*?\/\* VORTEX_PREMIUM_END \*\//,'');
    const before=capture();style.textContent=raw;
    return {equal:JSON.stringify(after)===JSON.stringify(before),count:after.length}
  });
  assert(palette.equal&&palette.count>100,'canonical fixture palette or text changed');

  assert.equal(await page.locator('#manualplan .mp-pitch .mp-xp').count(),0);
  assert.equal(await page.locator('#manualplan .mp-pitch [data-mpid="2"] .mp-cardweek').count(),1);
  assert.deepEqual(await page.locator('#manualplan .mp-pitch [data-mpid="2"] .mp-card-xpts').allTextContents(),['4.0']);
  assert(await page.locator('#manualplan .mp-pitch [data-mpid="2"] .mp-fx').first().textContent().then(x=>x.includes('(H)')));
  assert(await page.locator('#manualplan .mp-fixturepanel .matrixCell small').first().textContent().then(x=>x.includes('[H]')));
  assert.equal(await page.locator('#manualplan #mpTeamId').inputValue(),'123');
  const pitchCards=page.locator('#manualplan .mp-pitch [data-mpid]');
  assert.equal(await pitchCards.locator('.mp-cardweek').count(),15);
  assert.equal(await pitchCards.locator('.mp-portrait .mp-card-xpts').count(),15);
  assert.deepEqual(await pitchCards.first().locator('.mp-fx').evaluateAll(es=>es.map(e=>getComputedStyle(e).backgroundColor)),['rgb(9, 252, 122)','rgb(231, 231, 231)']);
  await page.evaluate(()=>mpWeek(1));
  assert.equal(await pitchCards.first().locator('.mp-fx').count(),1);
  assert.equal(await page.locator('#manualplan [data-mpid="4"] .mp-fx').first().evaluate(e=>getComputedStyle(e).backgroundColor),'rgb(255, 22, 81)');
  await page.evaluate(()=>mpWeek(0));
  // Plan market: 8 GW columns only, one shared FDR block with its xPts underneath.
  const marketHead=page.locator('#mpMarketHead');
  const marketRows=page.locator('#mpRows');
  assert.equal(await marketHead.locator('button[data-mp-sort^="gw:"]').count(),8);
  assert.equal(await marketHead.locator('th').last().locator('button').getAttribute('data-mp-sort'),'avg');
  assert.equal(await marketRows.locator('tr[data-mp-market-id="2"] .mp-gwcell').count(),9);
  assert.equal(await marketRows.locator('tr[data-mp-market-id="2"] .mp-gwcell').first().locator('.mp-inline-xpts').textContent(),'4.0');
  assert(await marketRows.locator('tr[data-mp-market-id="2"] .mp-gwcell').first().evaluate(e=>e.querySelector('.matrixCell').getBoundingClientRect().bottom<=e.querySelector('.mp-inline-xpts').getBoundingClientRect().top+1));
  assert.equal(await marketRows.locator('tr').first().getAttribute('data-mp-market-id'),'23');
  await marketHead.locator('button[data-mp-sort="gw:15"]').click();
  assert.equal(await marketRows.locator('tr').first().getAttribute('data-mp-market-id'),'21');
  await marketHead.locator('button[data-mp-sort="avg"]').click();
  assert.equal(await marketRows.locator('tr').first().getAttribute('data-mp-market-id'),'23');
  assert.equal(await marketRows.locator('tr[data-mp-market-id="23"] .mp-gwcell').last().locator('.mp-inline-xpts').textContent(),'8.7');
  await page.evaluate(()=>mpWeek(8));
  assert.equal(await marketHead.locator('button[data-mp-sort^="gw:"]').count(),2);
  await page.evaluate(()=>mpWeek(0));
  assert.equal(await marketHead.locator('button[data-mp-sort^="gw:"]').count(),8);
  assert(await page.locator('#manualplan .mp-fixturepanel').evaluate(e=>e.previousElementSibling.id==='mpMarket'&&e.parentElement.querySelector('.mp-transfer-summary').previousElementSibling.classList.contains('mp-pitch')));
  // Actual price delta, separate transfer counts, shared photo/badge/fixture and flags.
  await page.locator('#mpMarket').getByRole('button',{name:'Price changes',exact:true}).click();
  assert.equal(await marketHead.locator('th').count(),4);
  assert.equal(await marketRows.locator('tr').first().getAttribute('data-mp-market-id'),'23');
  await marketHead.locator('button[data-mp-sort="out"]').click();
  assert.equal(await marketRows.locator('tr').first().getAttribute('data-mp-market-id'),'21');
  await marketHead.locator('button[data-mp-sort="change"]').click();
  assert.equal(await marketRows.locator('tr').first().getAttribute('data-mp-market-id'),'23');
  await marketHead.locator('button[data-mp-sort="change"]').click();
  assert.equal(await marketRows.locator('tr').first().getAttribute('data-mp-market-id'),'21');
  const falling=marketRows.locator('tr[data-mp-market-id="21"]');
  assert(await falling.locator('.mp-price-move').textContent().then(s=>s.includes('−£0.1m')&&s.includes('HOT FALL')));
  assert.equal(await falling.locator('.mp-mini').count(),1);
  assert.equal(await falling.locator('.badge').count(),1);
  assert.equal(await falling.locator('.mp-injury').count(),1);
  assert.equal(await falling.locator('.mp-price-fixture .mp-fx').count(),1);
  await page.setViewportSize({width:375,height:700});
  assert(await page.locator('#mpMarket .mp-market-wrap').evaluate(e=>e.scrollWidth<=e.clientWidth+2));
  await page.setViewportSize({width:1440,height:900});
  await page.locator('#mpMarket').getByRole('button',{name:'Players',exact:true}).click();
  assert.equal(await marketHead.locator('button[data-mp-sort^="gw:"]').count(),8);

  await page.locator('#manualplan [data-mp-fx-key="to"]').selectOption('38');
  const allWeeks=()=>page.locator('#manualplan .mp-fixturepanel th button[data-mp-fx-key]').evaluateAll(es=>es.map(e=>e.dataset.mpFxKey).filter(k=>k!=='avg'));
  assert.equal(await page.locator('#manualplan .mp-fixturepanel table').count(),1);
  assert.equal(await page.locator('#manualplan .mp-fixturepanel .mp-fx-block-label').count(),0);
  assert.equal(await page.locator('#manualplan .mp-fixturepanel .mp-sectionbar small').count(),0);
  assert.equal(await page.locator('#manualplan .mp-fixturepanel .mp-range .tiny').count(),0);
  assert(await page.locator('#manualplan .mp-fixturepanel .mp-range label').evaluateAll(es=>es.every(e=>getComputedStyle(e).color==='rgb(255, 255, 255)'&&getComputedStyle(e).backgroundColor==='rgb(184, 32, 56)')));
  await page.locator('#manualplan [data-mp-fx-key="mode:XG"]').click();
  assert.equal(await page.locator('#manualplan [data-mp-fx-key="mode:XG"]').getAttribute('aria-pressed'),'true');
  assert.equal(await page.locator('#manualplan [data-mp-fx-team="1"] .matrixCell b').first().textContent(),'2.20');
  assert.equal(await page.locator('#manualplan [data-mp-fx-team="1"] .mp-fx-average').textContent(),await page.evaluate(()=>avgText(mpFxTeam(1,Array.from({length:24},(_,i)=>15+i)),'XG')));
  await page.locator('#manualplan [data-mp-fx-key="mode:CS"]').click();
  assert.equal(await page.locator('#manualplan [data-mp-fx-team="1"] .matrixCell b').first().textContent(),'45%');
  assert.equal(await page.locator('#manualplan [data-mp-fx-team="1"] .mp-fx-average').textContent(),await page.evaluate(()=>avgText(mpFxTeam(1,Array.from({length:24},(_,i)=>15+i)),'CS')));
  await page.locator('#manualplan [data-mp-fx-key="mode:FDR"]').click();
  assert.equal(await page.locator('#manualplan [data-mp-fx-key="mode:FDR"]').getAttribute('aria-pressed'),'true');
  assert.deepEqual(await allWeeks(),Array.from({length:24},(_,i)=>String(15+i)));
  const avg=await page.locator('#manualplan .mp-fixturepanel tbody tr[data-mp-fx-team="1"]').first().locator('.mp-fx-average').textContent();
  assert.equal(avg,'2.00');
  await page.locator('#manualplan [data-mp-fx-key="to"]').selectOption('15');
  assert.deepEqual(await allWeeks(),['15']);
  assert.equal(await page.locator('#manualplan .mp-fixturepanel tbody tr[data-mp-fx-team="2"]').first().locator('.mp-fx-average').textContent(),'—');
  const gwHeader=page.locator('#manualplan [data-mp-fx-key="15"]').first();
  await gwHeader.focus();await page.keyboard.press('Enter');
  assert.equal(await gwHeader.evaluate(e=>e.parentElement.getAttribute('aria-sort')),'ascending');
  assert.equal(await page.locator('#manualplan .mp-fixturepanel tbody tr').first().getAttribute('data-mp-fx-team'),'1');
  await page.keyboard.press('Space');
  assert.equal(await gwHeader.evaluate(e=>e.parentElement.getAttribute('aria-sort')),'descending');
  assert.equal(await page.locator('#manualplan .mp-fixturepanel tbody tr').first().getAttribute('data-mp-fx-team'),'3');
  const avgHeader=page.locator('#manualplan [data-mp-fx-key="avg"]').first();
  await avgHeader.click();assert.equal(await avgHeader.evaluate(e=>e.parentElement.getAttribute('aria-sort')),'ascending');
  await page.locator('#manualplan [data-mp-fx-key="to"]').selectOption('38');
  await page.locator('#manualplan [data-mp-fx-key="from"]').selectOption('38');
  assert.deepEqual(await allWeeks(),['38']);
  await page.locator('#manualplan [data-mp-fx-key="from"]').selectOption('15');
  for(const width of [320,375,768,1024,1440,1920]){
    await page.setViewportSize({width,height:900});
    await page.evaluate(()=>{mpFxRedraw();mpAlignMarket()});
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'page overflow at '+width);
    assert(await page.locator('#tabsBottom button').evaluateAll(es=>es.every(e=>e.scrollWidth<=e.clientWidth+1)),'navigation overflow at '+width);
    assert.deepEqual(await allWeeks(),Array.from({length:24},(_,i)=>String(15+i)));
    assert.equal(await page.locator('#manualplan .mp-fixturepanel table').count(),1);
    assert(await page.locator('#manualplan .mp-fixturepanel').evaluate(e=>{const r=e.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth+1}), 'fixture panel outside viewport at '+width);
    if(width>=1440)assert(await page.locator('#manualplan .mp-fixturewrap').evaluate(e=>e.scrollWidth<=e.clientWidth+2),'desktop fixture overflow at '+width);
    if(width>850)assert(await page.locator('#manualplan .mp-fixturepanel').evaluate(e=>Math.abs(e.getBoundingClientRect().width-e.parentElement.clientWidth)<=2),'fixture does not span grid at '+width);
    assert(await page.locator('#manualplan .mp-fixturewrap .matrixCell').evaluateAll(es=>es.every(e=>e.scrollWidth<=e.clientWidth+1)), 'fixture cell overflow at '+width);
    assert(await page.locator('#manualplan .mp-fixturepanel table').evaluateAll(es=>es.every(t=>t.querySelectorAll('tbody tr').length===20)), 'missing clubs at '+width);
    assert(await page.locator('#manualplan .mp-pitch .mp-cardweek .mp-fx').evaluateAll(es=>es.every(e=>e.scrollWidth<=e.clientWidth+1)), 'pitch fixture overflow at '+width);
  }
  await page.setViewportSize({width:1440,height:900});
  await page.locator('#manualplan [data-mp-fx-key="to"]').selectOption('24');
  await page.evaluate(()=>{mpFxView.sort=null;mpFxRedraw();mpAlignMarket()});
  assert(await page.locator('#mpMarket').evaluate(e=>Math.abs(e.getBoundingClientRect().bottom-document.querySelector('#manualplan .mp-pitch').getBoundingClientRect().bottom)<=6),'market bottom does not align with pitch');
  await page.locator('#manualplan .mp-pitch button[data-mpid="2"]').click();
  await page.locator('#mpPopover.mp-pitch-pop').waitFor();
  assert.equal(await page.locator('#mpPopover .mp-eight > div').count(),8);
  assert(await page.locator('#mpPopover .mp-transfer-badge').isVisible());
  assert(await page.locator('#mpPopover .mp-switch-badge').isVisible());
  await page.locator('#mpPopover .mp-transfer-badge').click();
  await page.locator('#mpRows tr[data-mp-buy="21"] .mp-rowname').click();
  assert.deepEqual(await page.evaluate(()=>[MP.out,MP.weeks[0].remainingFt,MP.weeks[0].n,MP.weeks[0].nextFt,MP.weeks[0].players.some(p=>p.id===21)]),[0,1,1,2,true]);
  assert.equal(await page.locator('.mp-top-title').textContent(),'Gameweek Planner');
  assert(await page.locator('.mp-top-title').isVisible());
  assert.equal(await page.locator('#manualplan .mp-head').count(),0);
  assert(await page.locator('#manualplan .mp-week-controls').evaluate(e=>e.children[0].tagName==='B'&&e.children[1].classList.contains('mp-plan-actions')&&e.children[2].classList.contains('mp-chip-controls')));
  const plan=page.locator('#manualplan'),more=plan.locator('.mp-more summary');
  const undo=plan.getByRole('button',{name:'Undo',exact:true}),redo=plan.getByRole('button',{name:'Redo',exact:true});
  assert.equal(await undo.evaluate(e=>getComputedStyle(e).backgroundColor),'rgb(32, 95, 183)');
  await undo.click();
  assert.equal(await page.evaluate(()=>MP.weeks[0].n),0);
  await redo.click();
  assert.equal(await page.evaluate(()=>MP.weeks[0].n),1);
  await plan.getByRole('button',{name:'✓ Save',exact:true}).click();
  assert.equal(await page.evaluate(()=>JSON.parse(localStorage.getItem(MP.key)).steps[15].actions.length),1);
  await more.click();
  await plan.getByRole('button',{name:'Reset plan',exact:true}).click();
  const reset=page.locator('#mpResetDialog');
  assert(await reset.isVisible());
  assert.equal(await reset.getByRole('button',{name:'Cancel',exact:true}).evaluate(e=>getComputedStyle(e).backgroundColor),'rgb(190, 35, 64)');
  assert.equal(await reset.getByRole('button',{name:'OK',exact:true}).evaluate(e=>getComputedStyle(e).backgroundColor),'rgb(67, 223, 140)');
  assert.equal(await reset.getByRole('button',{name:'Cancel',exact:true}).evaluate(e=>getComputedStyle(e).color),'rgb(255, 255, 255)');
  assert.equal(await reset.getByRole('button',{name:'OK',exact:true}).evaluate(e=>getComputedStyle(e).color),'rgb(0, 0, 0)');
  assert.equal(await reset.locator('button').count(),2);
  assert(!await reset.textContent().then(s=>s.includes('vercel.app')));
  assert(await undo.evaluate(e=>parseFloat(getComputedStyle(e).fontSize)>=12));
  await reset.getByRole('button',{name:'Cancel',exact:true}).click();
  assert.equal(await page.evaluate(()=>MP.weeks[0].n),1);
  await more.click();
  await plan.getByRole('button',{name:'Reset plan',exact:true}).click();
  await page.keyboard.press('Escape');
  assert.equal(await page.evaluate(()=>MP.weeks[0].n),1);
  await more.click();
  await plan.getByRole('button',{name:'Reset plan',exact:true}).click();
  await reset.getByRole('button',{name:'OK',exact:true}).click();
  await page.waitForFunction(()=>MP.weeks[0].n===0);
  assert.deepEqual(await page.evaluate(()=>MP.draft.steps),{});
  await undo.click();
  assert.equal(await page.evaluate(()=>MP.weeks[0].n),1);
  await page.evaluate(()=>mpWeek(1));
  await more.click();
  await plan.getByRole('button',{name:'Clear this and later',exact:true}).click();
  await reset.getByRole('button',{name:'OK',exact:true}).click();
  await page.waitForFunction(()=>!document.querySelector('#mpResetDialog').open);
  assert.equal(await page.evaluate(()=>MP.weeks[0].n),1);
  await page.evaluate(()=>mpWeek(0));
  await more.click();
  await plan.getByLabel('Initial free transfers').selectOption('3');
  assert.equal(await page.evaluate(()=>MP.weeks[0].remainingFt),2);
  await undo.click();
  assert.equal(await page.evaluate(()=>MP.weeks[0].remainingFt),1);
  assert.equal(await page.locator('#manualplan .mp-transfer-reset').count(),1);
  assert(await page.locator('#manualplan .mp-transfer-row').first().textContent().then(s=>s.includes('Plan 2')&&s.includes('£5.2m')&&s.includes('New 21')&&s.includes('£6.0m')));
  // Complete transfer pills must remain on one line at desktop width.
  await page.evaluate(()=>{
    const w=MP.weeks[0],fixture={...w,moves:[
      {out:'Muharemović',out_id:2,out_price:52,in:'Gabriel',in_id:21,in_price:82},
      {out:'Tavernier',out_id:3,out_price:66,in:'B. Fernandes',in_id:23,in_price:116}
    ]};
    document.querySelector('#manualplan .mp-transfer-summary').outerHTML=mpTransferSummary(fixture);
    mpFitTransferRows();
  });
  assert.equal(await page.locator('#manualplan .mp-transfer-row').count(),2);
  assert(await page.locator('#manualplan .mp-transfer-row').evaluateAll(rows=>rows.every(row=>{
    const children=[...row.children].map(e=>e.getBoundingClientRect());
    const first=children[0];
    return !row.classList.contains('mp-transfer-narrow')&&row.scrollWidth<=row.clientWidth+1&&children.every(r=>Math.abs((r.top+r.bottom)/2-(first.top+first.bottom)/2)<3)&&children.every((r,i)=>!i||r.left>=children[i-1].right-1);
  })));
  await page.setViewportSize({width:375,height:700});
  await page.evaluate(()=>mpFitTransferRows());
  assert(await page.locator('#manualplan .mp-transfer-row').evaluateAll(rows=>rows.every(row=>row.scrollWidth<=row.clientWidth+1)));
  await page.setViewportSize({width:1440,height:900});
  await page.evaluate(()=>renderManualPlan());
  await page.evaluate(()=>mpReplace(21));
  await page.locator('#mpRows tr[data-mp-buy="22"] td').nth(1).click();
  assert.deepEqual(await page.evaluate(()=>[MP.out,MP.weeks[0].remainingFt,MP.weeks[0].n,MP.weeks[0].players.some(p=>p.id===22)]),[0,1,1,true]);
  assert.equal(await page.locator('#manualplan .mp-transfer-reset').count(),1);
  await page.locator('#manualplan .mp-transfer-reset').first().click();
  assert.deepEqual(await page.evaluate(()=>[MP.weeks[0].bank,MP.weeks[0].n,MP.weeks[0].nextFt,MP.weeks[0].players.some(p=>p.id===2)]),[20,0,3,true]);
  await page.locator('#manualplan .mp-pitchslot').filter({has:page.locator('button[data-mpid="2"]')}).hover();
  await page.getByRole('button',{name:'Switch Plan 2',exact:true}).click();
  assert.equal(await page.evaluate(()=>MP.subId),2);
  await page.locator('#manualplan .mp-pitch button[data-mpid="13"]').click();
  assert.deepEqual(await page.evaluate(()=>[MP.weeks[0].star.includes(13),MP.weeks[0].bench.includes(2),MP.weeks[0].n,MP.weeks[0].remainingFt]),[true,true,0,2]);
  const switchRow=page.locator('#manualplan .mp-transfer-row[data-mp-move="switch"]');
  assert.equal(await switchRow.count(),1);
  assert(await switchRow.textContent().then(s=>s.includes('Plan 2')&&s.includes('→')&&s.includes('Plan 13')));
  await switchRow.locator('.mp-transfer-reset').click();
  assert.equal(await switchRow.count(),0);
  assert.deepEqual(await page.evaluate(()=>[MP.weeks[0].star.includes(2),MP.weeks[0].bench.includes(13),MP.weeks[0].remainingFt]),[true,true,2]);
  // Real hosted refresh request; verify the existing API is called and updates the model.
  const original=await page.evaluate(()=>({squad:state.squad,bank:state.bank,data:MP.data,key:MP.key,draft:MP.draft,weeks:MP.weeks}));
  const fresh=structuredClone(original.data);fresh.model.source.refresh_test='updated';
  let refreshed=0;
  await page.route('https://vortex.test/api/planner-paths',route=>{refreshed++;assert.equal(route.request().method(),'POST');return route.fulfill({json:fresh})});
  await page.evaluate(()=>{state.squad=MP.weeks[0].players;state.bank=MP.draft.bank});
  await more.click();
  await plan.getByRole('button',{name:'Refresh data',exact:true}).click();
  await page.waitForFunction(()=>!MP.loading&&MP.data?.model?.source?.refresh_test==='updated');
  assert.equal(refreshed,1);
  await page.evaluate(o=>{state.squad=o.squad;state.bank=o.bank;MP.data=o.data;MP.key=o.key;MP.draft=o.draft;MP.weeks=o.weeks;MP.wi=0;renderManualPlan()},original);
  await page.setViewportSize({width:375,height:700});
  await page.locator('#manualplan .mp-pitch button[data-mpid="2"]').click();
  assert(await page.locator('#mpPopover').evaluate(e=>{const r=e.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth&&r.top>=0&&r.bottom<=innerHeight+1}));
  await page.locator('#mpPopover .mp-close').click();
  assert.equal(await page.locator('#mpRivalId').count(),0);
  assert.equal(await page.locator('#manualplan .mp-plan-ids input').count(),1);
  assert(await page.locator('#mpTeamId').evaluate(e=>parseFloat(getComputedStyle(e).fontSize)>=16&&e.getBoundingClientRect().height>=44&&e.getBoundingClientRect().right<=innerWidth+1));
  assert.equal(await page.locator('#manualplan .mp-id-title').textContent(),'Team ID');
  // Rival management remains on the dedicated Rival Tracker, not Plan.
  await page.locator('#tabsBottom [data-tab=rivals]').click();
  await page.locator('#rvId').fill('179777');
  await page.getByRole('button',{name:'ADD MANAGER',exact:true}).click();
  await page.waitForFunction(()=>JSON.parse(localStorage.getItem('vortex_rivals_v1')||'[]').includes('179777'));
  await page.locator('#tabsBottom [data-tab=manualplan]').click();
  assert.equal(await page.locator('#mpRivalId').count(),0);
  await page.waitForFunction(()=>!managerSyncPending);
  await page.locator('#mpTeamId').fill('123456');
  await page.locator('#mpTeamId').press('Enter');
  await page.waitForFunction(()=>localStorage.getItem('vortex_manager')==='123456');
  await page.reload();
  await page.locator('#tabsBottom [data-tab=manualplan]').click();
  assert.equal(await page.locator('#mpTeamId').inputValue(),'123456');
  await page.evaluate(()=>showTab('pitch'));
  assert.equal(await page.locator('#pitchManager').inputValue(),'123456');
  assert.equal(await page.locator('#pitch #pitchManager').count(),1);
  assert.equal(await page.locator('#pitch .pitchHead #pitchManager').count(),1);
  await page.locator('#pitchManager').fill('');
  await page.locator('#pitchManager').press('Enter');
  assert.equal(await page.locator('#pitchManager').inputValue(),'123456');
  assert.equal(await page.evaluate(()=>localStorage.getItem('vortex_manager')),'123456');
  await page.locator('#pitchManager').fill('123457');
  await page.locator('#pitchManager').press('Enter');
  await page.waitForFunction(()=>localStorage.getItem('vortex_manager')==='123457');
  assert.equal((await page.context().cookies('https://vortex.test')).find(c=>c.name==='vortex_manager')?.value,'123457');
  await page.reload();
  await page.evaluate(()=>showTab('pitch'));
  assert.equal(await page.locator('#pitchManager').inputValue(),'123457');
   assert(await page.getByRole('img',{name:'Manager ID saved on this browser'}).isVisible());
  await page.locator('#pitchManager').fill('123456');
  await page.locator('#pitchManager').press('Enter');
  await page.waitForFunction(()=>localStorage.getItem('vortex_manager')==='123456');
  await page.evaluate(()=>showTab('settings'));
  assert.equal(await page.locator('#manager').inputValue(),'123456');
  assert.equal(await page.evaluate(()=>localStorage.getItem('vortex_manager')),'123456');
  await page.evaluate(()=>showTab('manualplan'));
  assert.equal(await page.locator('#mpRivalId').count(),0);
  assert(await page.evaluate(()=>JSON.parse(localStorage.getItem('vortex_rivals_v1')||'[]').includes('179777')));
  // Exercise every existing page navigation, including secondary tabs.
  const pages=await page.locator('main > section.page').evaluateAll(es=>es.map(e=>e.id));
  assert(pages.length>=14);
  for(const width of [375,1440]){
    await page.setViewportSize({width,height:900});
    for(const id of pages){
      await page.evaluate(id=>showTab(id),id);
      assert.equal(await page.locator('main > section.page.active').getAttribute('id'),id);
      assert(await page.locator('header.top').evaluate(e=>{const r=e.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth+1}),'header overflow '+id+' '+width);
      assert(await page.locator('header.top .vxBrandTagline').evaluate(e=>e.scrollWidth<=e.clientWidth+1),'brand tagline overflow '+id+' '+width);
      assert(await page.locator('#tabsBottom').evaluate(e=>e.scrollWidth<=e.clientWidth+1),'footer overflow '+id+' '+width);
    }
  }
  await page.setViewportSize({width:320,height:740});
  const chipMenu=page.locator('#moreBtn'),chipLink=page.locator('#moreMenu [data-tab=chips]');
  await chipMenu.focus();
  await page.keyboard.press('Enter');
  assert.equal(await chipMenu.getAttribute('aria-expanded'),'true');
  assert(await page.locator('#moreMenu').evaluate(p=>p.contains(document.activeElement)));
  await page.keyboard.press('Escape');
  assert.equal(await chipMenu.getAttribute('aria-expanded'),'false');
  await page.keyboard.press('Enter');
  await chipLink.focus();
  await page.keyboard.press('Enter');
  assert.equal(await chipLink.getAttribute('aria-current'),'page');
  assert(await chipMenu.evaluate(e=>document.activeElement===e));
  const chips=page.locator('#chips');
  assert(await chips.getByRole('heading',{name:'CHIP STRATEGY'}).isVisible());
  assert.equal(await chips.locator('#strategyRisk').count(),0);
  assert.match(await chips.textContent(),/Recommendations use expected points/);
  assert(await chips.locator('.strategyControls').evaluate(e=>e.scrollWidth<=e.clientWidth+1));
  await page.setViewportSize({width:1440,height:900});
  await page.evaluate(()=>showTab('settings'));
  const settingsButton=page.locator('#settings .btn.primary').first();
  assert.equal(await settingsButton.evaluate(e=>getComputedStyle(e).backgroundColor),'rgb(8, 125, 96)');
  assert.equal(await page.locator('#settings .card').first().evaluate(e=>getComputedStyle(e).backgroundColor),'rgb(16, 35, 51)');
  await settingsButton.focus();await page.keyboard.press('Tab');
  assert(await page.evaluate(()=>document.activeElement.matches(':focus-visible')&&getComputedStyle(document.activeElement).outlineStyle!=='none'));
  await page.locator('#vxDeadlineTitle').filter({hasText:'GW 16 DEADLINE'}).waitFor();
  assert.match(await page.locator('#vxDeadlineClock').textContent(),/^\d{2,}:\d{2}:\d{2}$/);
  assert.equal(await page.locator('#liveBadge').isVisible(),false);
  const totalHours=await page.evaluate(()=>{
    const oldEvents=vxDeadlineEvents,oldFetched=vxDeadlineFetched;
    try {
      const now=Date.parse('2026-12-17T18:05:00Z');
      vxDeadlineEvents=[{id:16,deadline_time:'2026-12-19T11:00:00Z'}];
      vxDeadlineFetched=now;
      vxDeadlineTick(now);
      return {label:document.getElementById('vxDeadlineTitle').textContent,clock:document.getElementById('vxDeadlineClock').textContent};
    } finally {vxDeadlineEvents=oldEvents;vxDeadlineFetched=oldFetched;vxDeadlineTick()}
  });
  assert.deepEqual(totalHours,{label:'GW 16 DEADLINE',clock:'40:55:00'});
  assert.equal(await page.evaluate(()=>vxDeadlineNext([{id:16,deadline_time:'2026-12-19T11:00:00Z'},{id:17,deadline_time:'2026-12-26T11:00:00Z'}],Date.parse('2026-12-19T11:00:00Z')).id),17);
  const themeToggle=page.locator('#themeToggle');
  assert.equal(await page.locator('#themeSw button').count(),1);
  assert.equal(await page.locator('#themeSw i').count(),0);
  assert.equal(await themeToggle.getAttribute('aria-label'),'Switch to light mode');
  assert(await themeToggle.evaluate(e=>e.querySelectorAll('svg').length===2&&getComputedStyle(e,'::before').content==='none'&&e.getBoundingClientRect().width>=36));
  assert(await themeToggle.locator('.vx-theme-sun').isVisible());
  assert.equal(await themeToggle.locator('.vx-theme-moon').isVisible(),false);
  await themeToggle.click();
  assert.equal(await page.locator('html').getAttribute('data-theme'),'light');
  assert.equal(await themeToggle.getAttribute('aria-label'),'Switch to dark mode');
  assert.equal(await themeToggle.locator('.vx-theme-sun').isVisible(),false);
  assert(await themeToggle.locator('.vx-theme-moon').isVisible());
  assert.equal(await page.evaluate(()=>localStorage.getItem('vortex_theme')),'light');
  await themeToggle.click();
  assert.equal(await page.locator('html').getAttribute('data-theme'),'dark');
  assert.equal(await themeToggle.getAttribute('aria-label'),'Switch to light mode');
  assert(await themeToggle.locator('.vx-theme-sun').isVisible());
  assert.equal(await themeToggle.locator('.vx-theme-moon').isVisible(),false);
  assert.equal(await page.evaluate(()=>localStorage.getItem('vortex_theme')),'dark');
  // Home forecast reads the existing per-GW xPts without substituting actual points or old forecasts.
  const netCheck=await page.evaluate(()=>{
    const old={source:state.source,managerId:state.managerId,entry:state.entry,history:state.history,homeHit:state.homeHit,gw:state.gw,squad:state.squad,liveMap:state.liveMap,pBonus:state.pBonus,liveStarted:state.liveStarted};
    try{
      Object.assign(state,{source:'manager',managerId:'123',entry:{id:123,summary_overall_points:900},history:{current:[{event:13,event_transfers_cost:8},{event:14,event_transfers_cost:4}]},homeHit:null,gw:14,squad:[{id:99901,multiplier:1,price_tenths:50}],liveMap:{99901:{stats:{minutes:90,total_points:72,bonus:3}}},pBonus:{}});
      const hit=vxHomeNetScore(),markup=topSummary();
      state.history={current:[{event:13,event_transfers_cost:8}]};const unknown=vxHomeNetScore();
      state.homeHit={manager:'123',gw:14,cost:0};const nohit=vxHomeNetScore();
      state.homeHit={manager:'123',gw:14,cost:4};const pick=vxHomeNetScore();
      return {net:hit.value,display:hit.display,detail:hit.detail,markup,unknown:unknown.label,nohit:nohit.value,pick:pick.value}
    }finally{Object.assign(state,old)}
  });
  assert.equal(netCheck.net,68);assert.equal(netCheck.display,'68');
  assert(netCheck.detail.includes('72 − 4 = 68')&&netCheck.markup.includes('72 − 4 = 68'));
  assert.equal(netCheck.unknown,'LIVE GROSS');assert.equal(netCheck.nohit,72);assert.equal(netCheck.pick,68);
  const forecastCheck=await page.evaluate(()=>{
    const old={matrix:state.teamMatrix,pool:state.playerDb,metric:vxHistoryMetric};
    const weeks=Array.from({length:6},(_,i)=>({gw:15+i,xpts:4.6+i,fixtures:[{opp_short:'TOT',home:true,fdr:2.1}]}));
    const player={id:99001,web_name:'Forecast Test',team:1,element_type:3,has_temporary_code:true};
    try{
      state.teamMatrix={gw:15,teams:[{id:1,short_name:'ARS',weeks}]};
      state.playerDb=[{...player,team_id:1,weeks:[{gw:14,xpts:0,fixtures:[]},...weeks]}];vxHistoryMetric='xpts';
      vxRenderForecast([player],new Map([[1,{id:1,short_name:'ARS'}]]));
      const root=document.querySelector('#homeHistory'),table=root.querySelector('.vxTable-forecast');
      const cols=[...table.querySelectorAll('th')].map(e=>e.textContent.trim().replace(/[↑↓↕]/g,'').trim());
      const cells=[...table.querySelectorAll('.vxForecastPoints')].map(e=>Number(e.textContent));
      const chip=table.querySelector('.vxForecastFixture');
      return {cols,cells,past:table.querySelector('.vxForecastPast').textContent,fixture:chip.textContent,band:chip.classList.contains(fdrClassVal(2.1)),historyNote:root.textContent.includes('Historical VORTEX xPts archive unavailable')};
    }finally{state.teamMatrix=old.matrix;state.playerDb=old.pool;vxHistoryMetric=old.metric}
  });
  assert.deepEqual(forecastCheck.cols,['PLAYER','AVG xPts GW1–14','GW15','GW16','GW17','GW18','GW19']);
  assert.deepEqual(forecastCheck.cells,[4.6,5.6,6.6,7.6,8.6]);
  assert.equal(forecastCheck.past,'—');
  assert.equal(forecastCheck.fixture,'TOT[H]');
  assert(forecastCheck.band&&forecastCheck.historyNote);

  // Home: actual hosted pitch rendering with 15 test players, no live API writes.
  await page.evaluate(()=>{
    const positions=['GK','DEF','DEF','DEF','MID','MID','MID','MID','FWD','FWD','FWD','GK','DEF','DEF','MID'];
    const players=positions.map((position,i)=>({id:99010+i,name:i===2?'Calvert-Lewin':'Home Player '+(i+1),position,team_id:Math.floor(i/3)+1,team_short:'TST',price_tenths:55,xmins:90,next_xpts:4.6,has_temporary_code:true,weeks:[{gw:15,xpts:4.6,fixtures:[{opp_short:'ARS',home:false,fdr:4}]},{gw:16,xpts:5.6,fixtures:[{opp_short:'TOT',home:true,fdr:2}]}]}));
    state.squad=players;state.manualStarterIds=players.slice(0,11).map(p=>p.id);state.manualBenchIds=players.slice(11).map(p=>p.id);state.captainId=players[4].id;state.viceId=players[5].id;state.liveStarted=false;state.gw=15;state.bank=20;state.liveMap={};state.pBonus={};state.teamMatrix=null;
    document.querySelectorAll('.page').forEach(e=>e.classList.remove('active'));document.querySelector('#pitch').classList.add('active');
    // Suppress unrelated network refresh in this isolated layout fixture.
    homeAfter=()=>{};saveSnapshot=()=>{};renderPitchInner();vxEnhancePlayers();
  });
  await page.evaluate(()=>{state.managerId='123';state.homeFt={manager:'123',gw:15,value:3};renderPitchInner()});
  assert.equal(await page.locator('#pitch .scorebar .miniK').last().locator('b').textContent(),'3');
  await page.evaluate(()=>{state.homeFt={manager:'different',gw:15,value:5};renderPitchInner()});
  assert.equal(await page.locator('#pitch .scorebar .miniK').last().locator('b').textContent(),'—');
  await page.evaluate(()=>{state.homeFt={manager:'123',gw:15,value:2};renderPitchInner()});
  const home=page.locator('#pitch .homeSquad');
  // Floating scrolling tools must be absent from the entire document, while native
  // vertical scrolling and gameweek controls remain available.
  assert.equal(await page.locator('.vxPageNav,.vxRail,[aria-label="Scroll up"],[aria-label="Scroll down"]').count(),0);
  for(const width of [320,375,768,1440]){
    await page.setViewportSize({width,height:600});
    assert(await page.evaluate(()=>document.scrollingElement.scrollHeight>innerHeight),'Page remains scrollable '+width);
    await page.evaluate(()=>window.scrollTo(0,0));
    await page.mouse.move(120,450);
    await page.mouse.wheel(0,500);
    await page.waitForFunction(()=>window.scrollY>0);
    assert.equal(await page.locator('.vxPageNav,.vxRail').count(),0);
    await page.evaluate(()=>window.scrollTo(0,0));
  }
  assert.equal(await page.locator('#pitch [data-vx-gw-step]').count(),2);
  console.log('No floating scroll tools; native wheel scrolling and GW navigation preserved');
  const tracker=home.locator(':scope > .pitchWrap > .vxLiveTracker');
  await tracker.locator('[data-net]').filter({hasText:'66'}).waitFor();
  assert.match(await tracker.getAttribute('aria-label'),/published rank 12,345/);
  assert.equal(await tracker.locator('[data-safety]').textContent(),'—');
  assert.equal(await tracker.getAttribute('data-tone'),'unknown');
  const trackerCheck=await page.evaluate(()=>{
   const ctx=vxTrackContext(),card=ctx.pitch.querySelector('.pCard'),share=ctx.share,box=ctx.pitch.querySelector('.vxLiveTracker'),saved=vxTrack.data;
   const check=(net)=>{vxTrack.data={...saved,net,safety:67,margin:net-67,previous_rank:saved.rank+(net<67?-10:net===67?0:10),rank_change:net<67?-10:net===67?0:10,safety_verified:true};vxTrackPaint(ctx);const upper=box.querySelector('.vxTrackNet'),lower=box.querySelector('.vxTrackSafety');return {tone:box.dataset.tone,upper:getComputedStyle(upper).backgroundColor,upperText:getComputedStyle(upper).color,color:getComputedStyle(lower).color,bg:getComputedStyle(lower).backgroundColor,text:lower.textContent}};
   const negative=check(66),zero=check(67),positive=check(72);vxTrack.data={...saved,fresh:false,safety:67,safety_verified:true};vxTrackPaint(ctx);const unknown=box.dataset.tone;vxTrack.data=saved;vxTrackPaint(ctx);
   return {negative,zero,positive,unknown,unchanged:card===ctx.pitch.querySelector('.pCard')&&share===document.querySelector('#pitch .vxHomeActions .vxHomeShare')&&box===ctx.pitch.querySelector('.vxLiveTracker')}
  });
  const liveSafetyCheck=await page.evaluate(()=>{
   const ctx=vxTrackContext(),box=ctx.pitch.querySelector('.vxLiveTracker'),saved=vxTrack.data,old=vxLiveSafety.get(ctx.key),now=Date.now();
   try{
    const fresh={id:+ctx.mid,gw:ctx.gw,net:66,rank:saved.rank,live:true,final:false,safety:67,margin:-1,safety_verified:true,previous_rank:saved.rank-10,rank_change:-10,source_time:now/1000,server_time:now/1000};
    vxLiveSafety.set(ctx.key,{data:fresh,received:now});vxTrackPaint(ctx,now);const exact=box.querySelector('[data-safety]').textContent;
    vxTrack.data={...saved,net:67};vxTrackPaint(ctx,now);const changed=box.querySelector('[data-safety]').textContent;
    vxTrack.data=saved;vxTrackPaint(ctx,now+121000);const stale=box.querySelector('[data-safety]').textContent;
    return {exact,changed,stale}
   } finally{vxTrack.data=saved;if(old)vxLiveSafety.set(ctx.key,old);else vxLiveSafety.delete(ctx.key);vxTrackPaint(ctx)}
  });
  assert.deepEqual(liveSafetyCheck,{exact:'67 (-1)',changed:'—',stale:'—'});
  const archiveCheck=await page.evaluate(()=>{
    const ctx=vxTrackContext(),old=vxDeadlineEvents;
    try{
      const season='2026-08-21T17:30:00Z';
      vxDeadlineEvents=[{id:1,deadline_time:season}];
      const key=vxSafetyArchiveKey(ctx);
      const final={id:+ctx.mid,gw:ctx.gw,season_key:season,net:66,safety:67,margin:-1,rank:12000,previous_rank:10000,rank_change:-2000,final:true,safety_verified:true};
      vxSafetyArchiveWrite(ctx,final);
      const saved=vxSafetyArchiveRead(ctx)?.safety;
      vxSafetyArchiveWrite(ctx,{...final,safety:64,margin:2});
      const rejected=vxSafetyArchiveRead(ctx)?.safety;
      const box=ctx.pitch.querySelector('.vxLiveTracker');
      const previous=vxFinalSafety.get(ctx.key);vxFinalSafety.delete(ctx.key);vxTrackPaint(ctx);
      const notPainted=box.querySelector('[data-safety]').textContent;
      if(previous)vxFinalSafety.set(ctx.key,previous);
      const other=vxSafetyArchiveRead({...ctx,mid:'987654',key:'987654:'+ctx.gw});
      vxDeadlineEvents=[{id:1,deadline_time:'2027-08-21T17:30:00Z'}];
      const nextSeason=vxSafetyArchiveRead(ctx);
      localStorage.removeItem(key);
      return {saved,rejected,notPainted,other,nextSeason};
    }finally{vxDeadlineEvents=old}
  });
  assert.deepEqual(archiveCheck,{saved:67,rejected:67,notPainted:'—',other:null,nextSeason:null});
  const white={upper:'rgb(255, 255, 255)',upperText:'rgb(0, 0, 0)'};
  assert.deepEqual(trackerCheck,{negative:{tone:'negative',...white,color:'rgb(255, 255, 255)',bg:'rgb(208, 0, 50)',text:'67 (-1)'},zero:{tone:'positive',...white,color:'rgb(0, 0, 0)',bg:'rgb(66, 232, 120)',text:'67 (0)'},positive:{tone:'positive',...white,color:'rgb(0, 0, 0)',bg:'rgb(66, 232, 120)',text:'67 (+5)'},unknown:'unknown',unchanged:true});
  // Reproduce a mutable entry rank differing from the finalized GW history.
  const steady=await page.evaluate(async()=>{
    const ctx=vxTrackContext(),box=ctx.pitch.querySelector('.vxLiveTracker'),old={...vxTrack},oldFinal=vxFinalSafety.get(ctx.key),oldRetry=vxFinalRetry.get(ctx.key),now=Date.now();
    try{
      vxFinalSafety.set(ctx.key,{id:+ctx.mid,gw:ctx.gw,net:66,rank:164130,previous_rank:161499,rank_change:-2631,safety:67,margin:-1,safety_verified:true,final:true});
      vxFinalRetry.set(ctx.key,now+300000);
      const seen=[];
      for(let i=0;i<12;i++){
        vxTrack.key=ctx.key;vxTrack.received=now;vxTrack.data={id:+ctx.mid,gw:ctx.gw,net:66,rank:164129,rank_kind:'published',rank_gw:null,final:true,started:true,live:false,fresh:true,source_time:now/1000,server_time:now/1000};
        await vxTrackTick(now+i*1000);
        seen.push({net:box.querySelector('[data-net]').textContent,safety:box.querySelector('[data-safety]').textContent,tone:box.dataset.tone,retry:vxFinalRetry.get(ctx.key),same:box===ctx.pitch.querySelector('.vxLiveTracker')});
      }
      return seen.every(x=>x.net==='66'&&x.safety==='67 (-1)'&&x.tone==='negative'&&x.retry===now+300000&&x.same);
    }finally{
      Object.assign(vxTrack,old);if(oldFinal)vxFinalSafety.set(ctx.key,oldFinal);else vxFinalSafety.delete(ctx.key);
      if(oldRetry!==undefined)vxFinalRetry.set(ctx.key,oldRetry);else vxFinalRetry.delete(ctx.key);
      vxTrackPaint(ctx);
    }
  });
  assert.equal(steady,true,'Finalized safety must survive a conflicting entry rank and repeated ticks without resetting retry');
  for(const width of [320,375,412,768,1024,1440,1920]){
   await page.setViewportSize({width,height:900});
   const geometry=await tracker.evaluate(e=>{
    const p=e.parentElement,rows=p.querySelector('.pitchRows'),r=e.getBoundingClientRect(),share=document.querySelector('#pitch .vxHomeActions .vxHomeShare').getBoundingClientRect(),css=getComputedStyle(rows);
    const home=p.closest('.homeSquad'),bench=home.querySelector('.benchBox'),rect=n=>{const q=n.getBoundingClientRect();return [q.x,q.y,q.width,q.height]};
    const measure=()=>[rect(p),rect(rows),...Array.from(rows.querySelectorAll('.pCard'),rect),...(bench?[rect(bench)]:[])];
    const before=measure(),height=parseFloat(getComputedStyle(p).height),cardHeight=parseFloat(getComputedStyle(rows.querySelector('.pCard')).height);
    e.style.setProperty('display','none','important');const after=measure();e.style.removeProperty('display');
    const mobile=matchMedia('(max-width:650px)').matches,pr=p.getBoundingClientRect(),overlap=(a,b)=>a.left<b.right-.5&&a.right>b.left+.5&&a.top<b.bottom-.5&&a.bottom>b.top+.5,inside=a=>a.left>=pr.left&&a.right<=pr.right&&a.top>=pr.top&&a.bottom<=pr.bottom;
    const players=[...rows.querySelectorAll('.pCard')].map(n=>n.getBoundingClientRect());
    const gap=mobile?20:matchMedia('(min-width:850px)').matches?24:34;
    return {compact:Math.abs(height-(4*cardHeight+gap))<=4&&css.top===(mobile?'5px':'8px'),same:JSON.stringify(before)===JSON.stringify(after),corners:inside(r)&&!inside(share)&&r.top-pr.top<=10&&r.left-pr.left<=10&&!overlap(r,share)&&players.every(a=>!overlap(a,r)&&!overlap(a,share))}
   });
   assert.deepEqual(geometry,{compact:true,same:true,corners:true},'Compact pitch and bench geometry '+width);
  }
  console.log('Live tracker: isolated updates, contrast, stale-data guard, seven widths passed');
  assert.equal(await home.locator('.pitchRows .pCard').count(),11);
  assert.equal(await home.locator('.benchRow .pCard').count(),4);
  assert.equal(await home.locator('.pCard .vxHomeFixture').first().textContent(),'ARS (A)');
  assert.equal(await home.locator('.pCard .vxHomePortrait .stat').first().textContent(),'4.6');
  // Reproduce original grey screen: no Plan data has been loaded.
  await page.evaluate(()=>{MP.data=null;MP.weeks=[];MP.profileCache={}});
  const profile=page.locator('#mpProfile');
  const profileErrors=[];const onProfileError=e=>profileErrors.push(e.message);page.on('pageerror',onProfileError);
  for(const card of await home.locator(':scope > .pitchWrap .pCard,:scope > .benchBox .pCard').all()){
   await card.click();
   await profile.locator('.mp-profhero h2').waitFor();
   assert.equal(await profile.locator('.mp-profile-actions').count(),0);
   assert((await profile.locator('.mp-profidentity').textContent()).includes('GW15'));
   assert((await profile.locator('.mp-profidentity').textContent()).includes('4.6 xPts'));
   await profile.getByRole('button',{name:'Close profile'}).click();
   assert.equal(await profile.count(),0);
   assert(await card.evaluate(e=>document.activeElement===e));
  }
  await home.locator(':scope > .pitchWrap .pCard').first().click();
  await profile.getByRole('button',{name:'Fixtures',exact:true}).click();
  assert((await profile.locator('#mpProfileDetail').textContent()).includes('GW16'));
  await page.keyboard.press('Escape');
  assert.equal(await profile.count(),0);
  assert.deepEqual(profileErrors,[]);
  page.off('pageerror',onProfileError);
  for(const width of [320,375,412,768,1024,1440,1920]){
    await page.setViewportSize({width,height:900});
    const geo=await home.evaluate(e=>{
      const pitch=e.querySelector('.pitchWrap').getBoundingClientRect(),cards=[...e.querySelectorAll('.pitchRows .pCard')].map(c=>c.getBoundingClientRect());
      const rows=[...e.querySelectorAll('.pitchRow')].map(r=>[...r.querySelectorAll('.pCard')].map(c=>c.getBoundingClientRect()));
      return {inside:cards.every(c=>c.left>=pitch.left-1&&c.right<=pitch.right+1&&c.top>=pitch.top-1&&c.bottom<=pitch.bottom+1),noOverlap:rows.every(r=>r.every((c,i)=>!i||c.left>=r[i-1].right-1)),width:pitch.width,height:pitch.height,header:document.querySelector('header.top').getBoundingClientRect().right<=innerWidth+1};
    });
    assert(geo.inside&&geo.noOverlap&&geo.header&&geo.width<=width,'Home pitch layout '+width+' '+JSON.stringify(geo));
    const summary=await page.locator('#pitch .vxHomeTop').evaluate(e=>{
      const h=e.querySelector('.vxHomeHeadline').getBoundingClientRect(),m=e.querySelector('.scorebar').getBoundingClientRect(),a=e.querySelector('.vxHomeFuture').getBoundingClientRect();
      const cards=[...e.querySelectorAll('.scorebar .miniK')].map(n=>n.getBoundingClientRect());
      const modes=e.querySelector('.vxHomeModes').getBoundingClientRect(),chips=e.querySelector('.vxHomeChipStrip').getBoundingClientRect(),cc=[...e.querySelectorAll('.vxHomeChipStrip .homeChip')].map(n=>n.getBoundingClientRect());
      return {heading:e.querySelector('h2').textContent,labels:[...e.querySelectorAll('.scorebar .miniK span')].map(n=>n.textContent),count:cards.length,inside:cards.every(c=>c.left>=m.left-1&&c.right<=m.right+1&&c.top>=m.top-1&&c.bottom<=m.bottom+1),oneRow:cards.every(c=>Math.abs(c.top-cards[0].top)<2),toolbar:h.right<=modes.left+1&&modes.right<=a.left+1&&a.top<h.bottom&&h.top<a.bottom,below:m.top>=h.bottom-1&&m.top>=a.bottom-1,chipRow:cc.length===4&&cc.every(c=>Math.abs(c.top-cc[0].top)<2&&c.left>=chips.left-1&&c.right<=chips.right+1),chipRight:chips.left>=m.right-1&&Math.abs(chips.top-m.top)<2&&chips.right<=e.getBoundingClientRect().right+1};
    });
    assert.equal(summary.heading,'Gameweek 15');
    assert.equal(summary.count,5);
    assert.equal(summary.labels.at(-1),'FT');
    assert(!summary.labels.includes('GW'),'Redundant GW metric must be absent');
    assert(summary.toolbar&&summary.below&&summary.chipRow&&summary.chipRight&&summary.inside&&summary.oneRow,'Home summary layout '+width+' '+JSON.stringify(summary));
    const reset=await home.locator('.pitchHead').evaluate(e=>{const h=e.querySelector('h2'),b=e.querySelector('.vxHomeReset'),id=e.querySelector('#pitchManager'),r=h.getBoundingClientRect(),q=b.getBoundingClientRect(),m=id.getBoundingClientRect(),p=e.getBoundingClientRect(),tools=[...e.querySelectorAll('.vxHomeLineupTool')],boxes=tools.map(x=>x.getBoundingClientRect()),inside=x=>x.left>=p.left-1&&x.right<=p.right+1&&x.top>=p.top-1&&x.bottom<=p.bottom+1,overlap=(a,c)=>a.left<c.right-1&&c.left<a.right-1&&a.top<c.bottom-1&&c.top<a.bottom-1;return {label:b.textContent,ok:inside(r)&&inside(m)&&r.right<=m.left+1&&r.top<m.bottom&&m.top<r.bottom&&boxes.at(-1).right<=q.left+1&&inside(q)&&!overlap(q,r)&&!overlap(q,m)&&h.scrollWidth<=h.clientWidth+1&&q.height>=24&&boxes.every((x,i)=>inside(x)&&x.height>=24&&x.width>=24&&!overlap(x,r)&&!overlap(x,m)&&(!i||boxes[i-1].right<=x.left+1)),tools:tools.length}});
    assert.deepEqual(reset,{label:'Reset',ok:true,tools:3},'Compact manual controls '+width);
    assert.equal(await page.locator('#pitch #pitchManager').count(),1);
    assert.equal(await page.locator('#pitch .vxHomeAccount,#pitch .idBar').count(),0);
    assert.equal(await home.locator('.manualDetails').count(),0);
    const share=page.locator('#pitch .vxHomeActions .vxHomeShare');
    await share.waitFor({state:'visible'});
    assert.equal(await page.locator('#pitch .vxHomeActions .vxHomeShare').count(),1);
    assert.equal(await home.locator('.pitchHead .vxShareButton').count(),0);
    assert(await share.evaluate(b=>{const r=b.getBoundingClientRect(),p=b.parentElement.getBoundingClientRect();return r.width>=26&&r.height>=26&&r.left>=p.left-1&&r.right<=p.right+1&&r.top>=p.top-1&&r.bottom<=p.bottom+1&&b.nextElementSibling?.classList.contains('vxHomeFuture')&&!document.querySelector('#pitch .homeSquad .pitchWrap .vxShareButton')}),'Share must not cover players at '+width);
  }
  // Existing action handlers remain accessible from the compact heading.
  await page.setViewportSize({width:375,height:812});
  await page.evaluate(()=>{state.catalog={...(state.catalog||{}),players:state.squad.map(p=>({...p,team:p.team_short}))}});
  await home.locator('.pitchHead .manualBtn').click();
  await page.locator('#modal.show #manual_14').waitFor();
  assert.equal(await page.locator('#modal .manualSlot').count(),15);
  const manualBefore=await page.evaluate(()=>JSON.stringify(state.manualStarterIds));
  await page.locator('#manual_0').fill('Unsaved change');
  await page.getByRole('button',{name:'Close manual editor'}).click();
  assert.equal(await page.locator('#modal.show').count(),0);
  assert.equal(await page.evaluate(()=>JSON.stringify(state.manualStarterIds)),manualBefore);
  await home.locator('.pitchHead .manualBtn').click();
  assert.notEqual(await page.locator('#manual_0').inputValue(),'Unsaved change');
  await page.evaluate(()=>{window.manualSaveCalls=0;window.oldManualSave=saveManualLineup;saveManualLineup=async()=>{window.manualSaveCalls++;vxManualCommitting=true;closeModal();vxManualCommitting=false}});
  await page.getByRole('button',{name:'Save manual team',exact:true}).first().click();
  assert.equal(await page.evaluate(()=>window.manualSaveCalls),1);
  assert.equal(await page.locator('#modal.show').count(),0);
  await page.evaluate(()=>saveManualLineup=window.oldManualSave);
  await home.locator('.pitchHead .swapBtn').click();
  assert(await page.locator('#players').evaluate(e=>e.classList.contains('active')));
  await page.evaluate(()=>{showTab('pitch');window.loadToolCalls=0;window.savedLoadTool=loadAndRefresh;loadAndRefresh=()=>{window.loadToolCalls++}});
  await home.locator('.pitchHead #loadBtn').click();
  assert.equal(await page.evaluate(()=>window.loadToolCalls),1);
  await page.evaluate(()=>{loadAndRefresh=window.savedLoadTool;state.preTransferSnapshot={test:true};renderPitchInner()});
  assert(await home.locator('.pitchHead .vxHomeUndo').isVisible());
  await page.evaluate(()=>{state.preTransferSnapshot=null;localStorage.removeItem('vortex_pre_transfer_snapshot');renderPitchInner()});
  const chipCheck=await page.evaluate(()=>{const old=state.homeChipHistory;try{state.homeChipHistory={manager:String(state.managerId),chips:[{name:'wildcard',event:4},{name:'bboost',event:19},{name:'3xc',event:21}],active:'',gw:19};return [vxHomeChipStatus('WC',19),vxHomeChipStatus('BB',19),vxHomeChipStatus('WC',20),vxHomeChipStatus('BB',20),vxHomeChipStatus('TC',20),vxHomeChipStatus('TC',21),vxHomeChipStatus('FH',21)]}finally{state.homeChipHistory=old}});
  assert.deepEqual(chipCheck,['used','used','unused','unused','unused','used','unused']);
  assert.equal(await page.locator('#pitch .vxHomeChipStrip').count(),1);
  assert.equal(await page.locator('#pitch .vxHomeChipStrip .homeChip').count(),4);
  const chipImages=page.locator('#pitch .vxHomeChipStrip img');
  assert.equal(await chipImages.count(),4);
  assert.deepEqual(await chipImages.evaluateAll(imgs=>imgs.map(i=>i.getAttribute('alt'))),['WC','BB','TC','FH']);
  await page.waitForFunction(()=>[...document.querySelectorAll('#pitch .vxHomeChipStrip img')].every(i=>i.complete&&i.naturalWidth===144&&i.naturalHeight===144));
  assert.equal(await page.locator('#pitch .vxHomeChipCode').count(),0);
  for(const theme of ['light','dark']){
    await page.evaluate(t=>document.documentElement.dataset.theme=t,theme);
    assert(await chipImages.evaluateAll(imgs=>imgs.every(i=>getComputedStyle(i).objectFit==='contain'&&getComputedStyle(i).opacity==='1'&&i.getBoundingClientRect().width>0)));
  }
  await page.setViewportSize({width:375,height:812});
  await page.locator('#pitch .vxHomeTop').getByRole('button',{name:'List',exact:true}).click();
  assert.equal(await page.locator('#pitch [data-home-mode=list]').getAttribute('aria-pressed'),'true');
  assert.equal(await home.getAttribute('data-home-view'),'list');
  assert.equal(await home.locator('.pCard').count(),15);
  await page.locator('#pitch .vxHomeActions .vxHomeShare').waitFor({state:'visible'});
  await page.locator('#pitch .vxHomeTop').getByRole('button',{name:'Pitch',exact:true}).click();
  assert.equal(await page.locator('#pitch [data-home-mode=pitch]').getAttribute('aria-pressed'),'true');
  assert.equal(await home.getAttribute('data-home-view'),'pitch');
  await page.setViewportSize({width:1440,height:900});
  await page.evaluate(()=>vxDashPaint());
  await page.locator('#vxDashMatches').getByText('2 – 1',{exact:true}).waitFor();
  const matches=page.locator('#vxDashMatches');
  assert.deepEqual(await matches.locator('.vxDashFixtureGroup').allTextContents(),['Results','Still to play']);
  assert.equal(await matches.locator('time').getAttribute('datetime'),'2026-12-16T20:00:00Z');
  await page.setViewportSize({width:1366,height:768});
  await page.evaluate(()=>window.scrollTo(0,0));
  assert(await page.locator('#pitch .homeHero').evaluate(hero=>{
    const bench=hero.querySelector('.benchBox').getBoundingClientRect(),matches=hero.querySelector('#vxDashMatches').getBoundingClientRect();
    return bench.bottom<=innerHeight&&matches.bottom<=innerHeight&&matches.left>=bench.right;
  }),'Home logo, pitch, bench and fixtures fit on desktop');
  const videos=page.locator('#pitch .homeVideoGrid .ytCard');
  await page.locator('#homeVideo').scrollIntoViewIfNeeded();
  await videos.nth(4).waitFor();
  assert.equal(await videos.count(),5);
  assert(await videos.evaluateAll(cards=>{
    const bounds=cards.map(card=>card.getBoundingClientRect());
    return bounds.every((r,i)=>Math.abs(r.top-bounds[0].top)<1&&(!i||r.left>=bounds[i-1].right));
  }),'All five thumbnails share one desktop row');
  await page.setViewportSize({width:1440,height:900});
   const savedPitch=await page.evaluate(()=>{
     const saved={squad:state.squad,lineup:state.lineup,managerId:state.managerId,gw:state.gw};
     Object.assign(state,{squad:[],lineup:null,managerId:'',gw:15});
     vxDashWeek=null;renderPitchInner();vxDashPaint();return saved
   });
   await page.getByRole('button',{name:'Next gameweek',exact:true}).click();
   assert.equal(await page.locator('#vxDashGw').textContent(),'Gameweek 16');
   const marketPanel=page.locator('#vxDashMatches');
   const marketTable=marketPanel.locator('.vxMarketTeams');
   await marketTable.getByText('2.26',{exact:true}).waitFor();
   assert.equal(await marketPanel.locator('h3').textContent(),'Market odds');
   assert.equal(await marketTable.locator('tbody tr').count(),20);
   assert.equal(await marketPanel.locator('.vxMarketScores tbody tr').count(),10);
   assert.equal(await marketTable.locator('.green').first().evaluate(e=>getComputedStyle(e).backgroundColor),'rgb(71, 223, 129)');
   for(const width of [320,390,1366]){
     await page.setViewportSize({width,height:768});
     await page.evaluate(()=>window.scrollTo(0,0));
     const size=await marketPanel.evaluate(panel=>{
       const title=panel.querySelector('h3'),board=panel.querySelector('.vxHomeMarket'),bounds=panel.getBoundingClientRect();
       const opponents=[...board.querySelectorAll('.vxMarketOpponent')];
       const opponentClips=opponents.filter(opponent=>{
         const range=document.createRange();
         range.selectNodeContents(opponent);
         const text=range.getBoundingClientRect(),cell=opponent.closest('th').getBoundingClientRect();
         return text.width===0||text.left<cell.left-1||text.right>cell.right+1;
       }).length;
       const second=opponents[1],club=second.previousElementSibling.getBoundingClientRect();
       return {nowrap:getComputedStyle(title).whiteSpace==='nowrap',title:[title.scrollWidth,title.clientWidth],
         board:[board.scrollWidth,board.clientWidth],bottom:bounds.bottom,
         viewport:document.querySelector('.footer')?.getBoundingClientRect().top??innerHeight,
         opponentClips,secondLine:second.getBoundingClientRect().top>=club.bottom-1};
     });
     assert(size.nowrap&&size.title[0]<=size.title[1]+1&&size.board[0]<=size.board[1]+1&&
       size.opponentClips===0&&(width>390||size.secondLine)&&
       (width<850||size.bottom<=size.viewport),'Home market board fits at '+width+' '+JSON.stringify(size));
   }
   await page.setViewportSize({width:1440,height:900});
   await page.getByRole('button',{name:'Previous gameweek',exact:true}).click();
   await page.getByRole('button',{name:'Previous gameweek',exact:true}).click();
   assert.equal(await page.locator('#vxDashGw').textContent(),'Gameweek 14');
   assert(await page.locator('#vxDashOther').getByText('Enter your Manager ID to see past squads.').isVisible());
   await page.evaluate(saved=>{Object.assign(state,saved);vxDashWeek=null;renderPitchInner();vxDashPaint()},savedPitch);
   assert(await page.locator('#vxDashMatches .vxDashMatchList').evaluate(e=>e.scrollHeight<=e.clientHeight+1&&getComputedStyle(e).overflowY==='visible'));
   assert(await page.locator('#vxDashMatches').evaluate(e=>new Set([...e.querySelectorAll('.vxDashMatch .vxDashClub,.vxDashScore b')].map(n=>getComputedStyle(n).fontSize)).size===1));
  const before=await page.evaluate(()=>JSON.stringify({gw:state.gw,ids:state.squad.map(p=>p.id),bank:state.bank}));
  await page.getByRole('button',{name:'Next gameweek',exact:true}).click();
  assert.equal(await page.locator('#vxDashGw').textContent(),'Gameweek 16');
  assert.equal(await page.locator('#vxDashOther .pCard').count(),15);
  assert.equal(await page.locator('#vxDashOther .stat').first().textContent(),'5.6');
  assert.equal(await page.locator('#vxDashOther .vxFuturePoints b').textContent(),'67.2');
  await page.locator('#vxDashOther .pitchRows .pCard').first().click();
  await profile.locator('.mp-profhero h2').waitFor();
  assert((await profile.locator('.mp-profidentity').textContent()).includes('GW16'));
  assert((await profile.locator('.mp-profidentity').textContent()).includes('5.6 xPts'));
  assert.equal(await profile.locator('.mp-profile-actions').count(),0);
  await profile.getByRole('button',{name:'Close profile'}).click();
  const futureTracker=page.locator('#vxDashOther .pitchWrap>.vxLiveTracker');
  await futureTracker.waitFor({state:'visible'});
  assert.equal(await futureTracker.locator('[data-net]').textContent(),'—');
  assert.equal(await futureTracker.locator('[data-safety]').textContent(),'—');
  assert.equal(await futureTracker.getAttribute('data-tone'),'unknown');
  const transition=await page.evaluate(()=>{
   const ctx=vxTrackContext(),old={...vxTrack},box=ctx.pitch.querySelector('.vxLiveTracker');
   vxTrack.key=ctx.key;vxTrack.received=Date.now();
   const d={id:+ctx.mid,gw:16,net:0,rank:12345,rank_kind:'published',fresh:true,source_time:Date.now()/1000,server_time:Date.now()/1000};
   vxTrack.data={...d,started:false};vxTrackPaint(ctx);const before=box.querySelector('[data-net]').textContent;
   vxTrack.data={...d,started:true,live:true,net:4};vxTrackPaint(ctx);const after=box.querySelector('[data-net]').textContent;
   const same=box===ctx.pitch.querySelector('.vxLiveTracker');
   Object.assign(vxTrack,old);vxTrackPaint(ctx);return {before,after,same}
  });
  assert.deepEqual(transition,{before:'—',after:'4',same:true});
  const originalFuture=await page.locator('#vxDashOther .pitchRows .pCard img[data-vortex-player]').evaluateAll(es=>es.map(e=>e.dataset.vortexPlayer));
  const optTest=await page.evaluate(()=>{
   const original=JSON.stringify({squad:state.squad,star:state.manualStarterIds,bench:state.manualBenchIds,cap:state.captainId,vice:state.viceId});
   const values=[2,1,2,3,4,5,6,7,8,9,10,12,11,13,14];
   state.squad.forEach((p,i)=>p.weeks.find(w=>w.gw===16).xpts=values[i]);
   vxDashPaint();
   const base=vxDashFuture(16),opt=vxDashOptimizeXi(base.ps,16),best={score:-Infinity};
   for(let mask=0;mask<(1<<15);mask++){
    const ids=base.ps.filter((_,i)=>mask&(1<<i)).map(p=>p.id);if(ids.length!==11||!tpLegalXi(ids,base.ps))continue;
    const v=ids.map(id=>values[base.ps.findIndex(p=>p.id===id)]),score=v.reduce((a,b)=>a+b,0)+Math.max(...v);
    best.score=Math.max(best.score,score);
   }
   const chipTC=vxDashOptimizeXi(base.ps,16,'TC'),chipBB=vxDashOptimizeXi(base.ps,16,'BB');
   const incomplete=base.ps.map((p,i)=>i===0?{...p,weeks:[]}:p);
   const after=JSON.stringify({squad:state.squad,star:state.manualStarterIds,bench:state.manualBenchIds,cap:state.captainId,vice:state.viceId});
   return {opt,best:best.score,chipTC:chipTC.score,chipBB:chipBB.score,missing:vxDashOptimizeXi(incomplete,16),original,after,baseScore:vxDashTotal(base.ps,base.star,base.bench,base.cap,'',16)};
  });
  assert.equal(optTest.opt.score,optTest.best);
  assert.equal(optTest.chipTC,optTest.best+14);
  assert.equal(optTest.chipBB,valuesSum([2,1,2,3,4,5,6,7,8,9,10,12,11,13,14])+14);
  assert.equal(optTest.missing,null);
  function valuesSum(a){return a.reduce((x,y)=>x+y,0)}
  const stateBeforeOptimize=await page.evaluate(()=>JSON.stringify({squad:state.squad,star:state.manualStarterIds,bench:state.manualBenchIds,cap:state.captainId,vice:state.viceId}));
  await page.locator('#vxDashOther .vxFutureOptimize').click();
  assert.equal(await page.locator('#vxDashOther .vxFuturePoints b').textContent(),optTest.best.toFixed(1));
  assert.equal(await page.locator('#pitch .scorebar .miniK').first().locator('b').textContent(),optTest.best.toFixed(1));
  assert.equal(await page.locator('#vxDashOther .vxFutureOptimize').getAttribute('aria-pressed'),'true');
  assert.deepEqual(await page.locator('#vxDashOther .benchRow .stat').allTextContents(),await page.evaluate(()=>vxDashOptimizeXi(state.squad,16).bench.map(id=>mpFmt(mpProjected(state.squad.find(p=>p.id===id),16)))));
  assert.equal(await page.locator('#vxDashOther .pitchRows .pCard').count(),11);
  assert.equal(await page.locator('#vxDashOther .benchRow .pCard').count(),4);
  for(const width of [320,375,412,768,1024,1440,1920]){
   await page.setViewportSize({width,height:900});
   assert(await page.locator('#vxDashOther .vxFutureHeading').evaluate(e=>{const r=e.getBoundingClientRect(),h=e.querySelector('h2').getBoundingClientRect(),o=e.querySelector('.vxFutureOptimize').getBoundingClientRect(),b=e.querySelector('.vxFutureReset').getBoundingClientRect();const modes=e.querySelector('.vxHomeModes').getBoundingClientRect(),inside=a=>a.left>=r.left-1&&a.right<=r.right+1&&a.top>=r.top-1&&a.bottom<=r.bottom+1;return [h,modes,o,b].every(inside)&&modes.right<=o.left+1&&o.right<=b.left+1&&modes.top<o.bottom&&o.top<b.bottom&&(h.right<=modes.left+1||h.bottom<=modes.top+1)}),'Future controls '+width);
   assert(await page.locator('#vxDashOther .vxFuturePoints').evaluate(e=>{const r=e.getBoundingClientRect(),p=e.parentElement.getBoundingClientRect();return r.right<=p.right&&r.top>=p.top&&[...e.parentElement.querySelectorAll('.pCard')].every(c=>{const a=c.getBoundingClientRect();return r.right<=a.left||r.left>=a.right||r.bottom<=a.top||r.top>=a.bottom})}),'Future total overlaps player '+width);
   await page.locator('#vxDashOther .pitchWrap>.vxLiveTracker').waitFor({state:'visible'});
   assert(await page.locator('#vxDashOther .pitchWrap').evaluate(p=>{const overlays=[...p.querySelectorAll(':scope > .vxLiveTracker,:scope > .vxFuturePoints')].map(n=>n.getBoundingClientRect()),cards=[...p.querySelectorAll('.pCard')].map(n=>n.getBoundingClientRect()),overlap=(a,b)=>a.left<b.right-.5&&a.right>b.left+.5&&a.top<b.bottom-.5&&a.bottom>b.top+.5;return overlays.length===2&&overlays.every((a,i)=>cards.every(b=>!overlap(a,b))&&overlays.every((b,j)=>i===j||!overlap(a,b)))}),'Future overlays must not cover players or each other '+width);
  }
  await page.locator('#vxDashOther .vxFutureReset').click();
  assert.equal(await page.locator('#vxDashOther .vxFuturePoints b').textContent(),optTest.baseScore.toFixed(1));
  assert.deepEqual(await page.locator('#vxDashOther .pitchRows .pCard img[data-vortex-player]').evaluateAll(es=>es.map(e=>e.dataset.vortexPlayer)),originalFuture);
  assert.equal(await page.evaluate(()=>JSON.stringify({squad:state.squad,star:state.manualStarterIds,bench:state.manualBenchIds,cap:state.captainId,vice:state.viceId})),stateBeforeOptimize);
  await page.evaluate(()=>{state.squad.forEach(p=>p.weeks.find(w=>w.gw===16).xpts=5.6);vxDashPaint()});
  console.log('Future GW Optimize: brute-force maximum, chip scoring, bench order, reset and responsive layout passed');
   // Open the board through Home and verify the three dashboard cards above it.
   await page.evaluate(()=>{
     HOME.data={events:[{id:16,is_next:true}],teams:[],elements:[
       {id:1,web_name:'Price and transfer leader',element_type:3,cost_change_event:2,now_cost:56,transfers_in_event:639,transfers_out_event:24,total_points:53,minutes:720,goals_scored:1},
       {id:2,web_name:'Goals leader',element_type:4,cost_change_event:-1,now_cost:70,transfers_in_event:82,transfers_out_event:11,total_points:40,minutes:550,goals_scored:4}]};
   });
   await page.setViewportSize({width:1440,height:900});
   await page.getByRole('button',{name:'Open fixture difficulty ratings'}).click();
   const insights=page.locator('#fixtureinsights');
   const rotation=insights.locator('.vxTenWeekGrid');
   await rotation.waitFor();
   const view=insights.getByLabel('View',{exact:true});
   assert.equal(await view.inputValue(),'all');
   assert.equal(await page.locator('#pitch .rolling-grid').count(),0);
   assert.deepEqual(await insights.locator('.vxInsightCards > section').evaluateAll(es=>es.map(e=>e.id)),
      ['homePrice','homeTop','homeTr']);
   assert(await insights.evaluate(e=>{
      const cards=e.querySelector('.vxInsightCards'),bounds=[...cards.children].map(c=>c.getBoundingClientRect());
      return bounds.every(b=>Math.abs(b.top-bounds[0].top)<1)&&bounds[0].right<bounds[1].left&&bounds[1].right<bounds[2].left&&
        e.querySelector('#vxInsightsFdr').getBoundingClientRect().bottom<=cards.getBoundingClientRect().top;
   }));
   assert.equal(await insights.locator('#homeProj,#vxDashLeagues').count(),0);
   const prices=insights.locator('#homePrice');
   assert.match(await prices.locator('tbody tr').first().innerText(),/Price and transfer leader/);
   assert.match(await prices.innerText(),/Goals leader/);
   await prices.getByRole('button',{name:/^Change/}).click();
   assert.equal(await prices.locator('th[aria-sort]').getAttribute('aria-sort'),'ascending');
   assert.match(await prices.locator('tbody tr').first().innerText(),/Goals leader/);
   assert.match(await prices.locator('tbody tr').first().innerText(),/−£0.1m/);
   assert.equal(await insights.locator('#homeTr tbody .vxInsightBar').count(),2);
   assert.equal(await rotation.locator('.team').first().evaluate(e=>getComputedStyle(e).textAlign),'center');
   assert.match(await insights.locator('#homeTr tbody tr').first().innerText(),/Price and transfer leader/);
   await insights.locator('#homeTop').getByRole('button',{name:'Goals',exact:true}).click();
   assert.match(await insights.locator('#homeTop .vxInsightRanked li').first().innerText(),/Goals leader/);
   const order=()=>rotation.locator('tbody tr').evaluateAll(es=>es.map(e=>e.dataset.team));
   assert.deepEqual(await order(),['1','2','3']);
   await rotation.locator('button[data-sort="fdr"]').click();
   assert.deepEqual(await order(),['2','1','3']);
   await rotation.locator('button[data-sort="fdr16"]').click();
   assert.deepEqual(await order(),['1','2','3']);
   await rotation.locator('button[data-sort="goals"]').click();
   assert.deepEqual(await order(),['2','1','3']);
   const scroll=insights.locator('.vxDashCalendarScroll');
   const fullWidth=await scroll.evaluate(e=>({scroll:e.scrollWidth,client:e.clientWidth,table:e.querySelector('table').getBoundingClientRect().width}));
   assert(fullWidth.scroll<=fullWidth.client+1,'All ten weeks should fit at 1440px '+JSON.stringify(fullWidth));
   for(const width of [320,390,768,1024,1440,1920]){
     await page.setViewportSize({width,height:900});
     if(width===390){
       await insights.getByRole('button',{name:'Transfers',exact:true}).click();
       assert(await insights.locator('#homeTr').isVisible());
       assert.equal(await insights.locator('#homePrice').isVisible(),false);
       await insights.getByRole('button',{name:'Top',exact:true}).click();
       assert(await insights.locator('#homeTop').isVisible());
     }
     await view.selectOption('17');
     assert.equal(await rotation.locator('thead button:visible').count(),4);
     assert.equal(await rotation.locator('thead [data-rotation-group="16"]:visible').count(),0);
     assert.equal(await rotation.locator('thead [data-rotation-group="summary"]:visible').count(),1);
     assert.deepEqual(await order(),['1','2','3']);
     const geometry=await scroll.evaluate(e=>({scroll:e.scrollWidth,client:e.clientWidth,table:e.querySelector('table').getBoundingClientRect().width}));
     assert(geometry.scroll<=geometry.client+1,'Single-week table overflows at '+width+' '+JSON.stringify(geometry));
     assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'Insights page overflows at '+width);
     assert(await rotation.locator('.vxBoardMetrics span:visible').first().evaluate(e=>parseFloat(getComputedStyle(e).fontSize)>=13),'Numbers are too small at '+width);
     await view.selectOption('summary');
     assert.equal(await rotation.locator('thead button:visible').count(),3);
   }
   await view.selectOption('all');
   assert.equal(await rotation.locator('thead button[data-sort^="fdr"]:visible').count(),11);
   await view.selectOption('17');
   const rotationRefresh=page.waitForResponse(r=>{const u=new URL(r.url());return u.pathname==='/api/home-rotation-fdr'&&u.searchParams.get('gw')==='16'&&u.searchParams.get('view')==='insights'});
   await insights.getByRole('button',{name:'Refresh',exact:true}).click();
   assert.equal((await rotationRefresh).status(),200);
   assert.equal(await view.inputValue(),'17');
   await insights.getByLabel('Number of weeks',{exact:true}).selectOption('4');
   await rotation.locator('thead [data-rotation-group="19"]').waitFor();
   assert.equal(await rotation.locator('thead [data-rotation-group="20"]').count(),0);
   await insights.getByLabel('Start gameweek',{exact:true}).selectOption('18');
   await rotation.locator('thead [data-rotation-group="21"]').waitFor();
   assert.equal(await rotation.locator('thead [data-rotation-group="17"]').count(),0);
   assert.equal(await rotation.locator('thead [data-rotation-group="22"]').count(),0);
   assert.equal(await rotation.locator('thead [data-rotation-group="summary"]').count(),1);
   await page.locator('#tabsBottom [data-tab=pitch]').click();
   assert.equal(await page.locator('#vxDashGw').textContent(),'Gameweek 16');
  await page.getByRole('button',{name:'Previous gameweek',exact:true}).click();
  assert.equal(await page.locator('#vxDashGw').textContent(),'Gameweek 15');
  await page.getByRole('button',{name:'Previous gameweek',exact:true}).click();
  await page.locator('#vxDashOther .pCard').first().waitFor();
  assert.equal(await page.locator('#vxDashOther .pCard').count(),15);
  await page.getByRole('button',{name:'Next gameweek',exact:true}).click();
  assert.equal(await page.evaluate(()=>JSON.stringify({gw:state.gw,ids:state.squad.map(p=>p.id),bank:state.bank})),before);
  // All four chips open their actual published GW without editing the current squad.
  await page.evaluate(()=>{state.entry={...state.entry,id:123,started_event:1};state.homeChipHistory={manager:'123',chips:[{name:'wildcard',event:10},{name:'bboost',event:11},{name:'3xc',event:12},{name:'freehit',event:13}],active:'',gw:15};vxDashPaint()});
  for(const [code,gw] of [['WC',10],['FH',13],['BB',11],['TC',12]]){
    const chip=page.locator('#pitch .vxHomeChipStrip [data-chip='+code+']');
    assert.equal(await chip.getAttribute('data-chip-gw'),String(gw));
    await chip.click();
    assert.equal(await page.locator('#vxDashGw').textContent(),'Gameweek '+gw);
    await page.locator('#vxDashOther .pCard').first().waitFor();
    assert.equal(await page.locator('#vxDashOther .pitchRows .pCard').count(),11);
    assert.equal(await page.locator('#vxDashOther .benchRow .pCard').count(),4);
    assert.equal(await page.locator('#vxDashOther .stat').first().textContent(),'3');
    await page.locator('#vxDashOther .pitchRows .pCard').first().click();
    await profile.locator('.mp-profhero h2').waitFor();
    assert((await profile.locator('.mp-profidentity').textContent()).includes('GW'+gw));
    assert.equal(await profile.locator('.mp-profile-actions').count(),0);
    await profile.getByRole('button',{name:'Close profile'}).click();
    assert.equal(await page.locator('#pitch .scorebar .miniK').first().locator('b').textContent(),'45');
    const historyShare=page.locator('#pitch .vxHomeActions .vxHomeShare');
    await historyShare.waitFor({state:'visible'});
    const historicalTracker=page.locator('#vxDashOther .pitchWrap>.vxLiveTracker');
    await historicalTracker.waitFor({state:'visible'});
    assert.equal(await historicalTracker.locator('[data-net]').textContent(),'45');
    await historicalTracker.locator('[data-safety]').filter({hasText:gw===11?'42 (+3)':gw===10?'≥46 (≤-1)':'≤45 (≥0)'}).waitFor();
    assert.equal(await historicalTracker.getAttribute('data-tone'),gw===10?'negative':'positive');
    const stableHistory=await historicalTracker.evaluate(e=>{
      const before=e.querySelector('[data-safety]').textContent,pitch=e.parentElement,card=pitch.querySelector('.pCard');
      for(let n=0;n<5;n++)vxDashPaint();
      return e.isConnected&&pitch===document.querySelector('#vxDashOther .pitchWrap')&&card===pitch.querySelector('.pCard')&&e.querySelector('[data-safety]').textContent===before;
    });
    assert.equal(stableHistory,true,'Historical pitch and safety must survive unchanged repaints');
    if(gw===11){
      await historicalTracker.locator('[data-safety]').click();
      const calc=page.locator('#vxSafetyCalc');
      await calc.waitFor({state:'visible'});
      assert((await calc.textContent()).includes('Safety score42'));
      await calc.getByRole('button',{name:'Close safety calculation'}).click();
      await calc.waitFor({state:'detached'});
    }
    assert.equal(await historicalTracker.locator('.vxTrackNet').evaluate(e=>getComputedStyle(e).backgroundColor),'rgb(255, 255, 255)');
    assert.equal(await page.locator('#pitch .vxHomeActions .vxHomeShare').count(),1);
    const close=page.locator('#vxDashOther .pitchWrap .vxChipClose');
    assert.equal(await close.count(),1);
    for(const width of [320,375,768,1440]){
      await page.setViewportSize({width,height:900});
      assert(await close.evaluate(b=>{const r=b.getBoundingClientRect(),p=b.parentElement.getBoundingClientRect();return r.width>=36&&r.height>=36&&r.left>=p.left&&r.right<=p.right&&r.top>=p.top&&r.bottom<=p.bottom&&[...b.parentElement.querySelectorAll('.pCard')].every(c=>{const a=c.getBoundingClientRect();return r.right<=a.left||r.left>=a.right||r.bottom<=a.top||r.top>=a.bottom})}),'Close must not cover players at '+width);
      assert(await historicalTracker.evaluate(e=>{const p=e.parentElement,overlays=[...p.querySelectorAll(':scope > .vxLiveTracker,:scope > .vxChipClose')].map(n=>n.getBoundingClientRect()),cards=[...p.querySelectorAll('.pCard')].map(n=>n.getBoundingClientRect()),overlap=(a,b)=>a.left<b.right-.5&&a.right>b.left+.5&&a.top<b.bottom-.5&&a.bottom>b.top+.5;return overlays.length===2&&overlays.every((a,i)=>cards.every(b=>!overlap(a,b))&&overlays.every((b,j)=>i===j||!overlap(a,b)))}),'Historical overlays must not cover players or each other '+width);
    }
    await close.click();
    assert.equal(await page.locator('#vxDashGw').textContent(),'Gameweek 15');
    assert.equal(await page.locator('#pitch .vxChipClose').count(),0);
    assert.equal(await page.locator('#vxDashOther .pCard').count(),0);
    await page.locator('#pitch .vxHomeActions .vxHomeShare').waitFor({state:'visible'});
    assert.equal(await page.locator('#pitch .vxHomeActions .vxHomeShare').count(),1);
    assert.equal(await page.evaluate(()=>JSON.stringify({gw:state.gw,ids:state.squad.map(p=>p.id),bank:state.bank})),before);
  }
  await page.evaluate(()=>{state.homeChipHistory={manager:'123',chips:[],active:'3xc',gw:15};vxDashWeek=null;vxDashPaint()});
  assert.equal(await page.locator('#pitch [data-chip=TC]').getAttribute('data-chip-gw'),'15');
  await page.locator('#pitch [data-chip=TC]').click();
  await page.locator('#pitch .vxChipClose').click();
  assert.equal(await page.locator('#pitch .vxChipClose').count(),0);
  assert.equal(await page.locator('#vxDashGw').textContent(),'Gameweek 15');
  assert(await page.locator('#pitch [data-chip=WC]').isDisabled());
  await page.evaluate(()=>{state.homeChipHistory.manager='other';vxDashPaint()});
  assert(await page.locator('#pitch [data-chip=TC]').isDisabled());
  // Real reset path with a published-manager API fixture; no real account writes.
  const official=await page.evaluate(()=>{state.homeChipHistory=null;const players=state.squad.map((p,i)=>({...p,id:p.id+1000,multiplier:i<11?(i===4?2:1):0,pick_position:i+1,is_captain:i===4,is_vice:i===5}));return {public_picks_available:true,entry:{id:123,started_event:1},history:{current:[],chips:[]},players,lineup:null,gw:15,bank:35,active_chip:null,entry_history:{event_transfers_cost:0},home_next_ft:2}});
  await page.route('**/api/manager/123?*',route=>route.fulfill({json:official}));
  await page.evaluate(()=>{managerSyncPending=false;state.source='manual';state.preTransferSnapshot={test:true};localStorage.setItem('vortex_pre_transfer_snapshot','{}');window.resetPlannerCalls=0;applyDuePlannerPlan=async()=>{window.resetPlannerCalls++;return false};refreshLive=async()=>{};renderPitchInner()});
  await page.locator('#pitch .pitchHead').getByRole('button',{name:'Reset',exact:true}).click();
  await page.waitForFunction(()=>!managerSyncPending&&state.source==='manager'&&state.bank===35);
  assert.deepEqual(await page.evaluate(()=>state.squad.map(p=>p.id)),official.players.map(p=>p.id));
  assert.deepEqual(await page.evaluate(()=>state.manualStarterIds),official.players.slice(0,11).map(p=>p.id));
  assert.deepEqual(await page.evaluate(()=>state.manualBenchIds),official.players.slice(11).map(p=>p.id));
  assert.equal(await page.evaluate(()=>state.captainId),official.players[4].id);
  assert.equal(await page.evaluate(()=>state.viceId),official.players[5].id);
  assert.equal(await page.evaluate(()=>window.resetPlannerCalls),0);
  assert.equal(await page.evaluate(()=>localStorage.getItem('vortex_pre_transfer_snapshot')),null);
  // The production stylesheet used to override the safety-aware corner logic.
  // Load the real layer (not the mock 404) and inspect its actual geometry.
  await page.addStyleTag({path:'ui_upgrade/design-system.css'});
  await page.addScriptTag({path:'ui_upgrade/enhancements.js'});
  await page.evaluate(()=>{vxDashWeek=null;vxDashPaint();const c=vxTrackContext();if(c)vxTrackPaint(c)});
  for(const width of [320,375,768,1440]){
    await page.setViewportSize({width,height:900});
    await page.locator('#pitch.active .vxHomeActions .vxHomeShare').waitFor({state:'visible'});
    assert(await page.locator('#pitch.active .homeSquad > .pitchWrap').evaluate(p=>{
      const a=document.querySelector('#pitch .vxHomeActions .vxHomeShare')?.getBoundingClientRect(),b=p.querySelector('.vxLiveTracker')?.getBoundingClientRect();
      return a&&b&&!p.querySelector('.vxShareButton')&&(a.right<=b.left||a.left>=b.right||a.bottom<=b.top||a.top>=b.bottom)
    }),'Production stylesheet: Share and Safety do not overlap at '+width);
    assert(await page.locator('#pitch .vxHomeHeadline').evaluate(e=>{
      const a=e.querySelector('small').getBoundingClientRect(),b=e.querySelector('h2').getBoundingClientRect();
      return a.top<b.bottom&&b.top<a.bottom&&a.right<=b.left
    }),'Gameweek and My Squad same row at '+width);
    assert(await page.locator('#pitch .vxHomeTop').evaluate(e=>{
      const r=e.getBoundingClientRect(),n=e.querySelector('.vxDashNav').getBoundingClientRect();
      return innerWidth<900||Math.abs((n.left+n.right-r.left-r.right)/2)<=3
    }),'Centered GW navigation at '+width);
    assert(await page.locator('#pitch .vxHomeMetrics .scorebar').evaluate(e=>[...e.querySelectorAll('.miniK')].every(k=>{
      const r=k.getBoundingClientRect(),b=k.querySelector('b').getBoundingClientRect(),l=k.querySelector('span').getBoundingClientRect();
      return Math.abs((r.left+r.right-b.left-b.right)/2)<=2&&Math.abs((r.top+r.bottom-b.top-l.bottom)/2)<=3
    })),'KPI values centered at '+width);
    assert(await page.locator('#pitch .homeSquad > .pitchWrap').evaluate(p=>{
      const r=p.getBoundingClientRect();
      return [...p.querySelectorAll('.pCard')].every(c=>{const a=c.getBoundingClientRect();return a.top>=r.top-1&&a.bottom<=r.bottom+1&&a.left>=r.left-1&&a.right<=r.right+1})
    }),'All eleven players fit in the pitch at '+width);
  }
  console.log('Production stylesheet: compact navigation and distinct pitch safety/share overlays passed.');
  await page.setViewportSize({width:1440,height:900});
  await page.evaluate(()=>{
    const positions=['GK','DEF','DEF','DEF','DEF','DEF','MID','MID','MID','MID','MID','FWD','FWD','FWD','GK'];
    state.squad=positions.map((position,i)=>({id:i+1,name:'Opt '+(i+1),position,team:'Test',verdict:'START',element_type:position==='GK'?1:position==='DEF'?2:position==='MID'?3:4,team_id:(i%6)+1,team_short:'TST',price_tenths:50,selling_price_tenths:50,xmins:80,status:'a',chance:100,news:'',weeks:[{gw:20,xpts:4,fixtures:[]}] }));
    state.bank=10;
    state.entry={summary_overall_rank:18000,summary_overall_points:400};
    state.managerId='123';
    state.tp90Entered=false;
    state.tpRun=null;
    state.teamPlanner=null;
    state.chipPlan=null;
  });
  await page.evaluate(()=>showTab('planner'));
  assert.equal(await page.locator('#planner h2').first().textContent(),'Optimize the next ten.');
  assert(await page.locator('#planner').getByText('Not a rank model.',{exact:false}).isVisible());
  const week=(transfers)=>({gw:20,score_net:40,hits:0,ft_before:1,ft_after:2,bank:10,transfers,all_players:[],starters:[],bench:[],captain_id:5,vice_id:6});
  await page.evaluate(()=>{
    const positions=['GK','DEF','DEF','DEF','DEF','DEF','MID','MID','MID','MID','MID','FWD','FWD','FWD','GK'];
    const players=positions.map((position,i)=>({id:i+1,name:'Opt '+(i+1),position,element_type:position==='GK'?1:position==='DEF'?2:position==='MID'?3:4,team_id:(i%6)+1,team_short:'TST',price_tenths:50,selling_price_tenths:50,xmins:80,has_temporary_code:true,weeks:[{gw:20,xpts:4,fixtures:[{opp_short:'BOU',home:true}]}]}));
    const starters=players.slice(0,11),bench=players.slice(11);
    const blank={gw:20,score_net:40,hits:0,ft_before:1,ft_after:2,bank:10,transfers:[],all_players:players,starters,bench,captain_id:5,vice_id:6};
    const moved={...blank,gw:21,transfers:[{out:'Opt 2',in:'New 21',out_id:2,in_id:21}]};
    const board=[
      {gw:20,action:'ROLL',transfers:[],free_transfers_before:1,hits:0,hit_cost:0,score_net:40,delta_vs_hold:0},
      {gw:21,action:'TRANSFER',transfers:moved.transfers,free_transfers_before:2,hits:0,hit_cost:0,score_net:46,delta_vs_hold:6},
      {gw:22,action:'ROLL',transfers:[],free_transfers_before:2,hits:0,hit_cost:0,score_net:20,delta_vs_hold:0}
    ];
    const path={id:'suggested',label:'Suggested',total_transfers:1,hits:0,delta_baseline:6,weeks:[blank,{...moved},{...blank,gw:22}],three_gameweeks:board};
    state.tp90Entered=true;
    if(typeof MP!=='undefined')MP.draft={gw:20,steps:{},ft:1,bank:10};
    state.teamPlanner={draftKey:tpDraftKey(),selected:'suggested',wi:0,manual:{},undo:[],redo:[],visible:8,replaceOutId:0,data:{gw:20,recommended_path_id:'suggested',paths:[path],candidates:[],model:{source:{status:'test',fdr_source:'test',advanced_count:1,forecast_at:'2027-01-02T12:00:00Z'},method:'existing search',limits:'bounded'}}};
    renderPlanner();
  });
  assert(await page.locator('#planner').getByText('Next three gameweeks',{exact:true}).isVisible());
  assert(await page.locator('#planner').getByText('Not a rank forecast',{exact:false}).isVisible());
  assert(await page.locator('#planner').getByText(/published places outside 5,000/).isVisible());
  assert(await page.locator('#planner').getByText('Top 5K, Top 10K and winning a mini-league are not separate optimizers',{exact:false}).isVisible());
  await page.getByRole('button',{name:'Use this route in Plan',exact:true}).click();
  assert.deepEqual(await page.evaluate(()=>JSON.parse(localStorage.getItem(planStorageKey())).steps['21'].actions),[{out:2,in:21}]);
  assert.equal(await page.evaluate(()=>planRoutePrevious().moves[0].moves[0].out_id),2);
  for(const width of [375,1440]){
    await page.setViewportSize({width,height:900});
    await page.evaluate(()=>renderPlanner());
    assert(await page.locator('#planner').evaluate(e=>e.scrollWidth<=e.clientWidth+2),'Optimize overflow at '+width);
    const title=await page.locator('#planner .tp90Head h2').evaluate(e=>parseFloat(getComputedStyle(e).fontSize));
    assert(title>=22,'Optimize title too small at '+width+' '+title);
  }
  for(const id of ['press','prices','injuries','solver','chips','settings']){
    await page.evaluate(id=>showTab(id),id);
    const size=await page.locator('#'+id+' .sectionHead h2').evaluate(e=>parseFloat(getComputedStyle(e).fontSize));
    assert(size>=22,id+' heading '+size);
    assert(await page.locator('#'+id).evaluate(e=>e.scrollWidth<=e.clientWidth+2),id+' overflow');
  }
  console.log('Optimize shared route, 5,000 rank gap and More page headings passed.');
  console.log('Compact Reset layout and actual published squad restoration passed.');
  console.log('Chip history navigation, points and read-only squad checks passed.');
  console.log('Gameweek navigation and official fixtures passed.');
  console.log('Home compact pitch and list passed across seven viewport widths.');
  console.log('Premium theme checks passed: unchanged canonical fixture palette, contrast, navigation across '+pages.length+' pages and keyboard focus.');
  console.log('Plan browser checks passed: actual replacement clicks, switch undo, replay FT, 20 clubs, range and responsive fixture layout, manager/rival persistence.');
  console.log('Rival Tracker browser smoke passed: saved IDs, add/remove, real tab, dual pitch, bench, captain, compact mobile layout and differential comparison.');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
