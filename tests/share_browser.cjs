// Real Chromium export smoke test. Use locally installed pinned dependencies.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {createHash} = require('node:crypto');
const {execFileSync} = require('node:child_process');
(async()=>{
 const renderer=readFileSync(require.resolve('html2canvas/dist/html2canvas.min.js'));
 assert.equal(createHash('sha256').update(renderer).digest('hex'),'e87e550794322e574a1fda0c1549a3c70dae5a93d9113417a429016838eab8cb');
 const js=execFileSync('python3',['-c','import graphic_share; print(graphic_share.SHARE_JS)'],{encoding:'utf8'});
 const css=execFileSync('python3',['-c','import graphic_share; print(graphic_share.SHARE_CSS)'],{encoding:'utf8'});
 const logo=execFileSync('python3',['-c','import FPL_VORTEX_9_1_0 as v; import sys; sys.stdout.buffer.write(v.LOGO_PNG)']);
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--no-sandbox']});
 try {
 const page=await browser.newPage({viewport:{width:850,height:650},acceptDownloads:true});
 const rows=Array.from({length:20},(_,i)=>'<tr><td>TEAM '+(i+1)+'</td>'+Array.from({length:10},(_,j)=>'<td style="background:#47df81;color:#000;width:82px">GW'+(j+15)+'<br>2.5</td>').join('')+'</tr>').join('');
 const body='<html data-theme="dark"><head><style>body{background:#071522;color:white;font:16px Arial} .homeMatrix{width:570px;height:280px;display:flex;flex-direction:column;background:#102434}.sectionHead{display:flex}.teamTable{height:200px;overflow:auto}.teamTable table{width:1000px;border-spacing:2px}.teamTable td{height:35px;white-space:nowrap}'+css+'</style></head><body><main id="pitch"><div class="vxHomeTop" style="width:100%;background:#172a3e"><h2 id="vxDashGw">Gameweek 15</h2><div class="vxHomeActions"><button class="vxHomeFuture">Plan weeks</button></div><div class="vxHomeMetrics"><div class="scorebar" style="display:grid;grid-template-columns:repeat(5,minmax(0,1fr));background:#ff00aa;height:40px"><div class="miniK"><b>45</b><span>LIVE NET</span></div></div></div></div><section class="homeSquad" style="width:min(500px,100%);box-sizing:border-box"><div class="sectionHead"><h2>MY PITCH</h2></div><div class="pitchWrap" style="height:350px;background:#228844;position:relative"><img src="/logo.png" style="width:48px;height:48px"><div class="pitchRows" style="position:absolute;inset:5px;display:grid;grid-template-columns:repeat(4,1fr);gap:4px">'+Array.from({length:11},(_,i)=>'<div class="pCard" style="background:#e1c357;margin:3px">P'+(i+1)+'</div>').join('')+'</div></div><div class="benchBox" style="background:#00aaff;height:80px;display:flex;justify-content:space-around">'+Array.from({length:4},(_,i)=>'<div class="pCard">SUB '+(i+1)+'</div>').join('')+'</div></section><section class="homeMatrix"><div class="sectionHead vxMatrixHeading"><h3>FIXTURE DIFFICULTY RATING TABLE</h3></div><div id="teamMatrix" style="height:0;flex:1;display:flex;flex-direction:column"><div class="matrixModes"><button class="matrixMode active">FDR</button></div><div class="teamTable"><table>'+rows+'</table></div></div></section></main><script>'+js+'</script></body></html>';
 await page.route('https://vortex.test/**',r=>r.fulfill(r.request().url().endsWith('/logo.png')?{body:logo,contentType:'image/png'}:{body,contentType:'text/html'}));
 await page.route('https://cdn.jsdelivr.net/**',r=>r.fulfill({body:renderer,contentType:'application/javascript',headers:{'access-control-allow-origin':'*'}}));
 // Test the download fallback first, even on systems with native sharing.
 await page.addInitScript(()=>Object.defineProperty(navigator,'canShare',{configurable:true,value:()=>false}));
 await page.goto('https://vortex.test/');
 const button=page.locator('.homeMatrix .vxShareButton');
 await button.click();
 await page.locator('#vxShareStatus').filter({hasText:'PNG ready'}).waitFor({timeout:45000});
 const dimensions=await page.locator('#vxSharePreview').evaluate(async img=>{await img.decode();const c=document.createElement('canvas');c.width=img.naturalWidth;c.height=img.naturalHeight;const x=c.getContext('2d');x.drawImage(img,0,0);const data=x.getImageData(0,0,c.width,c.height).data;let green=0,minY=c.height,maxY=0,maxX=0;for(let i=0;i<data.length;i+=4){if(data[i]===71&&data[i+1]===223&&data[i+2]===129){green++;const y=Math.floor((i/4)/c.width);minY=Math.min(minY,y);maxY=Math.max(maxY,y);maxX=Math.max(maxX,(i/4)%c.width)}}return {width:c.width,height:c.height,green,span:maxY-minY,maxX}});
 assert(dimensions.width>=1000,JSON.stringify(dimensions));
 assert(dimensions.height>=800,JSON.stringify(dimensions));
 assert(dimensions.green>10000&&dimensions.span>=dimensions.height*.55&&dimensions.maxX>=dimensions.width*.65,JSON.stringify(dimensions));
 const [download]=await Promise.all([page.waitForEvent('download'),page.getByRole('button',{name:'Download PNG'}).click()]);
 assert(download.suggestedFilename().endsWith('.png'));
 const bytes=readFileSync(await download.path());assert.equal(bytes.subarray(0,8).toString('hex'),'89504e470d0a1a0a');
 await page.locator('#vxShareDialog .vxShareClose').click();
 await page.locator('#pitch .vxHomeActions .vxHomeShare').click();
 assert.equal(await page.locator('.homeSquad .sectionHead .vxShareButton').count(),0);
 await page.locator('#vxShareStatus').filter({hasText:'PNG ready'}).waitFor({timeout:45000});
 async function checkHomePNG(){
  const result=await page.locator('#vxSharePreview').evaluate(async img=>{await img.decode();const c=document.createElement('canvas');c.width=img.naturalWidth;c.height=img.naturalHeight;const x=c.getContext('2d');x.drawImage(img,0,0);const d=x.getImageData(0,0,c.width,c.height).data;const zones=[[255,0,170],[34,136,68],[0,170,255]].map(()=>({n:0,minX:c.width,maxX:0,minY:c.height,maxY:0}));for(let i=0;i<d.length;i+=4){const j=[[255,0,170],[34,136,68],[0,170,255]].findIndex(rgb=>rgb[0]===d[i]&&rgb[1]===d[i+1]&&rgb[2]===d[i+2]);if(j<0)continue;const z=zones[j],px=i/4%c.width,py=Math.floor(i/4/c.width);z.n++;z.minX=Math.min(z.minX,px);z.maxX=Math.max(z.maxX,px);z.minY=Math.min(z.minY,py);z.maxY=Math.max(z.maxY,py)}return {width:c.width,height:c.height,zones}});
  assert(Math.abs(Math.max(result.width,result.height)-3840)<=1,JSON.stringify(result));
  assert(result.zones.every(z=>z.n>1000&&z.maxX-z.minX>result.width*.60),JSON.stringify(result));
  assert(result.zones[0].maxY<result.zones[1].minY&&result.zones[1].maxY<result.zones[2].minY&&result.zones[2].maxY<result.height,JSON.stringify(result));
  return result;
 }
 const desktop=await checkHomePNG();
 await page.locator('#vxShareDialog .vxShareClose').click();
 await page.setViewportSize({width:360,height:480});
 await page.evaluate(()=>{window.scrollTo(0,300);window.rejectNative=true;window.nativeAttempts=0;Object.defineProperty(navigator,'canShare',{configurable:true,value:d=>d.files?.length===1&&d.files[0].type==='image/png'});Object.defineProperty(navigator,'share',{configurable:true,value:async d=>{window.nativeAttempts++;if(window.rejectNative)throw new DOMException('Activation expired','NotAllowedError');window.nativeFile={name:d.files[0].name,type:d.files[0].type,size:d.files[0].size,text:d.text}}})});
 await page.locator('#pitch .vxHomeActions .vxHomeShare').click();
 await page.locator('#vxShareStatus').filter({hasText:'PNG ready'}).waitFor({timeout:45000});
 const mobile=await checkHomePNG();
 const caption=await page.locator('#vxShareCaption').inputValue();
 assert(caption.includes('Gameweek 15')&&caption.includes('45 net live pts')&&caption.includes('#FPL'),caption);assert.equal((caption.match(/#[\w]+/g)||[]).length,3);assert(caption.length<=280);
 await page.locator('#vxShareDialog [data-action=native]').click();
 await page.locator('#vxShareStatus').filter({hasText:'NotAllowedError'}).waitFor();
 await page.evaluate(()=>window.rejectNative=false);
 await page.locator('#vxShareDialog [data-action=native]').click();
 await page.waitForFunction(()=>window.nativeFile?.size>10000);
 assert.equal(await page.evaluate(()=>window.nativeFile.type),'image/png');
 assert.equal(await page.evaluate(()=>window.nativeFile.text),caption);
 await page.locator('#vxShareDialog').waitFor({state:'hidden'});
 // One-tap native path when capture completes within the browser activation.
 await page.evaluate(()=>{window.nativeFile=null});
 await page.locator('#pitch .vxHomeActions .vxHomeShare').click();
 await page.waitForFunction(()=>window.nativeFile?.size>10000,{},{timeout:45000});
 assert.equal(await page.evaluate(()=>window.nativeFile.text),caption);
 assert.equal(await page.locator('#vxShareDialog').evaluate(d=>d.open),false);
 // Exercise real Android-compatible MIME/filename path with the same 4K canvas.
 await page.evaluate(()=>{window.nativeFile=null;Object.defineProperty(navigator,'canShare',{configurable:true,value:d=>d.files?.length===1&&d.files[0].type==='image/jpeg'})});
 await page.locator('#pitch .vxHomeActions .vxHomeShare').click();
 await page.waitForFunction(()=>window.nativeFile?.type==='image/jpeg',{},{timeout:45000});
 assert(await page.evaluate(()=>window.nativeFile.name.endsWith('.jpg')&&window.nativeFile.text.includes('#FPLVortex')&&window.nativeFile.size>1000));
 console.log('4K uncropped Home PNG, share rejection recovery, JPEG and native caption handoff passed',desktop,mobile);
 console.log('PNG export passed: full fixture matrix, pitch, PNG download',dimensions);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
