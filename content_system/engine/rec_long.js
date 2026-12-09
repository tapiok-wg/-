const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});const p=await b.newPage({viewport:{width:1080,height:1920}});
p.on('pageerror',e=>console.log('ERR',e.message));
await p.goto('http://localhost:8765/tour_long.html');await p.waitForFunction(()=>window.ready,null,{timeout:60000});
const dur=await p.evaluate(()=>window.DUR);const n=Math.round(dur*30);
for(let i=0;i<n;i++){await p.evaluate(t=>render(t),i/30);await p.screenshot({path:`frames/f${String(i).padStart(4,'0')}.jpg`,type:'jpeg',quality:90});}
console.log('frames',n);await b.close();})();
