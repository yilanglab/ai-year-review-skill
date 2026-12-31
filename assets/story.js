const sections=$$('section'),story=$('#story'),reduce=matchMedia('(prefers-reduced-motion: reduce)')
const art=fitCanvas($('#ac'),390,367,keyArt)
let index=-1, anim, press=0, target=0,sequence=0,lastPress=-1000,resetEcho
function animateArt(t){
 if(document.hidden||index!==0)return
 press+=(target-press)*(target>.5?.46:.16)
 art(press,reduce.matches?0:t*.00095)
 if(!reduce.matches||Math.abs(target-press)>.001)anim=requestAnimationFrame(animateArt)
}
function renderKey(){
 cancelAnimationFrame(anim)
 anim=requestAnimationFrame(animateArt)
}
const key=$('#key')
key.addEventListener('pointerdown',e=>{
 if(e.button!==0)return
 target=1;key.setPointerCapture(e.pointerId);renderKey()
})
;['pointerup','pointercancel','lostpointercapture'].forEach(event=>key.addEventListener(event,()=>{target=0;renderKey()}))
key.addEventListener('click',()=>{
 const t=performance.now()
 sequence=(t-lastPress<760)?Math.min(sequence+1,6):1
 lastPress=t
 if(press<.28){press=.8;target=0;renderKey()}
 $('#hint').hidden=true
 const el=$('#echo');el.textContent='✦'.repeat(sequence)
 if(!reduce.matches)el.animate([{scale:'.72'},{scale:'1.14',offset:.52},{scale:'1'}],{duration:275})
 clearTimeout(resetEcho)
 resetEcho=setTimeout(()=>{el.textContent='';$('#hint').hidden=false},1200)
})
function count(el){
 const n=Number(el.dataset.num),d=n%1?1:0
 const t0=performance.now()
 const step=t=>{
  const f=Math.max(0,Math.min((t-t0)/840,1))
  el.textContent=num(n*(1-Math.pow(1-f,4)),d)
  if(f<1)requestAnimationFrame(step)
 }
 if(!reduce.matches)requestAnimationFrame(step)
}
function activate(i){
 if(index===i||!sections[i])return
 const s=sections[i],old=index
 index=i

 if(i>0)cancelAnimationFrame(anim)
 const fg=getComputedStyle(s).color
 $('#book').style.setProperty('--ink2',fg)
 $('#label').textContent=s.dataset.label
 $('#meter').style.transform='scaleX('+((i+1)/sections.length)+')'
 $('#counter').textContent=String(i+1).padStart(2,'0')+' / '+sections.length
 $('#prev').disabled=i===0;$('#next').disabled=i===sections.length-1
 sections.forEach((a,k)=>{a.inert=i!==k})
 if(!s.classList.contains('seen')){
   s.classList.add('seen')
   s.querySelectorAll('[data-num]').forEach(count)
 }
 if(i===0)renderKey()
}
const goto=i=>{
 const target=sections[Math.min(sections.length-1,Math.max(0,i))]
 story.scrollTo({top:target.offsetTop,behavior:reduce.matches?'instant':'smooth'})
}
let ticking=false
story.addEventListener('scroll',()=>{
 if(ticking)return
 ticking=true
 requestAnimationFrame(()=>{
  const mid=story.scrollTop+story.clientHeight*.5
  let near=sections.findIndex(s=>s.offsetTop+s.offsetHeight>mid)
  activate(near<0?index:near)
  ticking=false
 })
},{passive:true})
let lastWheel=-900,accum=0,lastMotion=0
window.addEventListener('wheel',e=>{
 if($('dialog[open]')||e.ctrlKey||innerHeight<=535||Math.abs(e.deltaY)<Math.abs(e.deltaX))return
 e.preventDefault()
 const now=performance.now()
 if(now-lastMotion>160||Math.sign(accum)!==Math.sign(e.deltaY))accum=0
 const coast=now-lastMotion<75&&now-lastWheel<930
 lastMotion=now
 if(now-lastWheel<480||coast)return
 accum+=e.deltaY*(e.deltaMode?32:1)
 if(Math.abs(accum)>24){goto(index+Math.sign(accum));accum=0;lastWheel=now}
},{passive:false})
$('#prev').onclick=()=>goto(index-1)
$('#next').onclick=()=>goto(index+1)
window.addEventListener('keydown',e=>{
 if($('dialog[open]')||e.ctrlKey||e.metaKey||e.altKey)return
 if(e.key===' '&&e.target.closest('button,a'))return
 const k={ArrowDown:1,ArrowRight:1,PageDown:1,' ':e.shiftKey?-1:1,ArrowUp:-1,ArrowLeft:-1,PageUp:-1}[e.key]
 if(k||e.key==='Home'||e.key==='End'){
   e.preventDefault();goto(k?index+k:e.key==='Home'?0:sections.length-1)
 }
})
function start(){
 index=-1;story.scrollTo({top:0,behavior:'instant'})
 sections.forEach(s=>s.classList.remove('seen'))
 drawCharts();activate(0)
 $('#book').classList.add('ready')
}
$('#replay').onclick=start
$('#save').onclick=$('#poster').onclick=()=>{
 $('#get').href=$('#full').src=$('#poster').src
 $('#savebox').showModal()
}
$('#close').onclick=()=>$('#savebox').close()
$('#savebox').onclick=e=>{if(e.target===$('#savebox'))$('#savebox').close()}
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&index===0)renderKey()})
const paper=document.createElement('canvas');paper.width=paper.height=105
const grain=paper.getContext('2d'),pixels=grain.createImageData(105,105)
let seed=DATA.year
for(let k=0;k<pixels.data.length;k+=4){
 seed=(seed*16807)%2147483647
 pixels.data[k]=pixels.data[k+1]=pixels.data[k+2]=seed%256;pixels.data[k+3]=255
}
grain.putImageData(pixels,0,0)
document.documentElement.style.setProperty('--grain','url('+paper.toDataURL()+')')
start()
// Native scrolling keeps its momentum. A short, deliberate flick can turn a page
// even on browsers that otherwise snap back below half a viewport.
let finger
story.addEventListener('touchstart',e=>{
 const t=e.touches[0]
 finger=e.touches.length===1&&innerHeight>535&&(!visualViewport||visualViewport.scale===1)
  ?{i:index,y:t.clientY,x:t.clientX,start:performance.now()}:null
},{passive:true})
story.addEventListener('touchcancel',()=>{finger=null},{passive:true})
story.addEventListener('touchend',e=>{
 if(!finger||e.touches.length)return
 const {i,y,x,start}=finger,t=e.changedTouches[0],dy=y-t.clientY
 finger=null
 const d=Math.abs(dy)
 if(d>Math.abs(x-t.clientX)*1.2 && (d>story.clientHeight*.17||d>42&&d/(performance.now()-start)>.36)){
   requestAnimationFrame(()=>goto(i+Math.sign(dy)))
 }
},{passive:true})
