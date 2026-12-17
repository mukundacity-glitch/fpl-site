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
 const body='<html data-theme="dark"><head><style>body{background:#071522;color:white;font:16px Arial} .homeMatrix{width:570px;height:280px;display:flex;flex-direction:column;background:#102434}.sectionHead{display:flex}.teamTable{height:200px;overflow:auto}.teamTable table{width:1000px;border-spacing:2px}.teamTable td{height:35px;white-space:nowrap}'+css+'</style></head><body><main id="pitch"><section class="homeSquad" style="width:500px"><div class="sectionHead"><h2>MY PITCH</h2></div><div class="pitchWrap" style="height:140px;background:green"><img src="/logo.png" style="width:48px;height:48px"></div></section><section class="homeMatrix"><div class="sectionHead vxMatrixHeading"><h3>FIXTURE DIFFICULTY RATING TABLE</h3></div><div id="teamMatrix" style="height:0;flex:1;display:flex;flex-direction:column"><div class="matrixModes"><button class="matrixMode active">FDR</button></div><div class="teamTable"><table>'+rows+'</table></div></div></section></main><script>'+js+'</script></body></html>';
 await page.route('https://vortex.test/**',r=>r.fulfill(r.request().url().endsWith('/logo.png')?{body:logo,contentType:'image/png'}:{body,contentType:'text/html'}));
 await page.route('https://cdn.jsdelivr.net/**',r=>r.fulfill({body:renderer,contentType:'application/javascript',headers:{'access-control-allow-origin':'*'}}));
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
 await page.locator('.homeSquad .pitchWrap > .vxPitchShare').click();
 assert.equal(await page.locator('.homeSquad .sectionHead .vxShareButton').count(),0);
 await page.locator('#vxShareStatus').filter({hasText:'PNG ready'}).waitFor({timeout:45000});
 console.log('PNG export passed: full fixture matrix, pitch, PNG download',dimensions);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
