const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});const p=await b.newPage({viewport:{width:1080,height:1920}});
p.on('pageerror',e=>console.log('ERR',e.message));p.on('console',m=>{if(m.type()=='error')console.log('CON',m.text())});
await p.goto('http://localhost:8765/tour_long.html');await p.waitForFunction(()=>window.ready,null,{timeout:60000});
const ts=process.argv.slice(2).map(Number);const t0=Date.now();
for(const t of ts){await p.evaluate(t=>render(t),t);await p.screenshot({path:`shot_${t}.jpg`,type:'jpeg',quality:70});}
console.log('ms/frame',(Date.now()-t0)/ts.length);await b.close();})();
