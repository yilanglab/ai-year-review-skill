// Offline browser validation, anonymous PNG export and a static reading copy.
const fs=require('node:fs'),path=require('node:path')
const {pathToFileURL}=require('node:url')
const {chromium}=require('playwright')
process.umask(0o077)
if(!process.argv[2])throw Error('请指定本次构建生成的输出目录')
const out=path.resolve(process.argv[2])
for(const file of ['review','poster.png','mobile.pdf']){
 if(fs.lstatSync(path.join(out,file),{throwIfNoEntry:false}))throw Error('检测到已有成品或校样。请重新构建到新目录。')
}
const url=pathToFileURL(path.join(out,'index.html')).href
async function finish(){
 let browser
 for(const channel of [process.env.CHANNEL||'chrome',undefined]){
  try{browser=await chromium.launch({channel});break}catch(e){if(!channel)throw e}
 }
 const errors=[]
 try{
  const p=await browser.newPage({offline:true,viewport:{width:390,height:844},isMobile:true,hasTouch:true,deviceScaleFactor:2,reducedMotion:'reduce'})
  p.on('pageerror',e=>errors.push(e.message))
  p.on('request',r=>{if(!/^(file|data|blob):/.test(r.url()))errors.push('unexpected network request')})
  await p.goto(url)
  await p.waitForSelector('#book.ready',{timeout:5000})
  await p.locator('#poster').evaluate(i=>i.decode())
  const count=await p.locator('section').count()
  const dir=path.join(out,'review')
  fs.mkdirSync(dir,{mode:0o700})
  for(const [width,height] of [[320,568],[390,844]]){
   await p.setViewportSize({width,height})
   for(let i=0;i<count;i++){
    await p.evaluate(i=>goto(i),i)
    await p.waitForFunction(i=>index===i,i,{timeout:3000})
    const issue=await p.evaluate(()=>{
      const s=sections[index],rect=e=>e.getBoundingClientRect()
      const a=rect(s),top=rect(document.querySelector('header')).bottom,bottom=rect(document.querySelector('footer')).top
      const problems=[]
      for(const n of s.querySelectorAll('h1,h2,h3,p,blockquote,small,.eyebrow,.flip,.air,svg,.actions,.bubbles,.story,.num,.minor,.rows,.ledger,.dots,.say,canvas,img')){
        const v=rect(n)
        if(v.left<a.left-1||v.right>a.right+1||v.top<top-1||v.bottom>bottom+1||v.height<=0)problems.push(n.className||n.tagName)
      }
      for(const parent of s.querySelectorAll('.air')){
        const v=rect(parent)
        for(const n of parent.children)if(getComputedStyle(n).position!=='absolute'&&rect(n).height>v.height+2)problems.push('graphic overlaps text')
      }
      return problems
    })
    if(issue.length)errors.push([width,i+1,issue])
    if(width===390)await p.screenshot({path:path.join(dir,String(i+1).padStart(2,'0')+'.png')})
   }
  }
  await p.tap('#replay')
  await p.tap('#key')
  await p.keyboard.press('ArrowDown')
  await p.waitForFunction(()=>index===1,null,{timeout:3000})
  await p.keyboard.press('End')
  await p.waitForFunction(()=>index===sections.length-1,null,{timeout:3000})
  await p.tap('#save')
  if(!await p.locator('#full').isVisible())errors.push('poster dialog')
  await p.tap('#close')
  const png=await p.locator('#poster').getAttribute('src')
  fs.writeFileSync(path.join(out,'poster.png'),Buffer.from(png.split(',')[1],'base64'))
  await p.evaluate(()=>{
   document.querySelectorAll('section').forEach(s=>{s.classList.add('seen');s.inert=false})
   document.querySelector('#story').scrollTop=0
   document.querySelectorAll('button.flip').forEach(b=>b.setAttribute('aria-pressed','false'))
   document.querySelectorAll('button.month').forEach((b,i)=>{
    const n=DATA.months[i],e=document.createElement('b')
    e.style.fontSize='11px'
    if(n>=1000)e.style.writingMode='vertical-rl'
    e.textContent=n?String(n):'';b.prepend(e)
   })
  })
  await p.addStyleTag({content:`
    @page{size:390px 844px;margin:0}
    *{print-color-adjust:exact;-webkit-print-color-adjust:exact;animation:none!important}
    body,html{height:auto;width:390px;display:block;background:white}
    #book{width:390px;height:844px;max-height:none;overflow:visible;border-radius:0;box-shadow:none}
    #story{position:static;overflow:visible;height:auto;scroll-snap-type:none}
    header,footer,#key,#hint,#echo,#posterpage .actions,#months>small{display:none}
    section{height:844px;break-after:page;break-inside:avoid;padding-block:52px}
    section:last-child{break-after:auto}
    .flip .back,.flip .front{display:block!important}.flip .back{margin-top:16px;font-size:19px}
    #posterpage{padding:0}#posterpage .air{margin:0}
    #posterpage img{width:100%;height:100%;object-fit:contain}
  `})
  await p.pdf({path:path.join(out,'mobile.pdf'),preferCSSPageSize:true,printBackground:true})
  if(errors.length)throw Error(JSON.stringify(errors))
  console.log('checked '+count+' screens; inspect review/ and mobile.pdf before delivery')
 }finally{await browser.close()}
}
finish().catch(e=>{console.error(e);process.exitCode=1})
