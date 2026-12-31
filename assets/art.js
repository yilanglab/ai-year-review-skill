/* 原创图形。几何按 390 单位画布设计，海报和页面共用。 */
const TAU = Math.PI * 2
const mix=(a,b,u)=>a+(b-a)*u
function tone(a,b,u){
 const rgb=h=>h.startsWith('rgb')?h.match(/[0-9]+/g).map(Number):[1,3,5].map(i=>parseInt(h.slice(i,i+2),16))
 return 'rgb('+rgb(a).map((n,i)=>Math.round(mix(n,rgb(b)[i],u))).join(',')+')'
}
function ramp(stops,t){
 t=Math.max(0,Math.min(.99999,t))*(stops.length-1)
 const i=Math.floor(t)
 return tone(stops[i],stops[i+1],t-i)
}
function gradient(c,x,y,u,v,stops) {
 const g=c.createLinearGradient(x,y,u,v)
 stops.forEach((s,i)=>g.addColorStop(i/(stops.length-1),s))
 return g
}
function ellipse(c,x,y,w,h,color,angle=0){
 c.beginPath();c.ellipse(x,y,w,h,angle,0,TAU);c.fillStyle=color;c.fill()
}
function stamp(c,txt,x,y,size,weight=600,color='#121719',align='left',font='"Helvetica Neue",Arial,"PingFang SC",sans-serif'){
 c.fillStyle=color;c.textAlign=align;c.textBaseline='alphabetic';c.font=weight+' '+size+'px '+font;c.fillText(txt,x,y)
}
function keyArt(c,press=0,phase=0){
 // One elastic stack. The top follows a tilted plane and compresses towards a fixed foot.
 c.save()
 const spring=1-press*.81
 const bend=Math.sin(phase)*.045
 c.save();c.translate(187,322);c.scale(1,.23)
 const shadow=c.createRadialGradient(0,0,10,0,0,154)
 shadow.addColorStop(0,'#08174d48');shadow.addColorStop(1,'#355ad200')
 ellipse(c,0,0,158,158,shadow);c.restore()
 for(let i=0;i<44;i++){
   const t=i/43
   c.save()
   c.translate(162+spring*(59*t-15*Math.sin(TAU*t)+Math.sin(phase)*4*t),
               286-spring*(178+Math.cos(phase)*4)*t-press*12*t)
   c.rotate(-.21+t*spring*(.37+bend))
   c.scale(1,.47+.04*t)
   c.rotate(-.47+.47*Math.sin(t*Math.PI)*spring)
   const size=209-20*Math.sin(t*Math.PI)*spring
   const shell=()=>{c.beginPath();c.roundRect(-size/2,-size/2,size,size,55)}
   const col=ramp(['#20a780','#6aebbf','#72d9fe','#618bff','#3359ef'],t)
   if(i===43){
     for(let j=0;j<=28;j+=2){
       c.save();c.translate(-j*.45,-j*.89);shell()
       c.fillStyle=gradient(c,-122,0,130,20,['#132fbe','#4461ef','#274ecb','#122da6','#3153ca'])
       c.fill();c.restore()
     }
     c.translate(-12.6,-24.92);shell()
     c.fillStyle=gradient(c,-90,-106,80,88,['#8fbaff','#608bfc','#3861ef']);c.fill()
     c.lineWidth=2;c.strokeStyle='#cbe9ff';c.stroke()
     c.save();c.translate(-5,0);c.rotate(.10)
     stamp(c,'AI',0,29,82,600,'#fff','center');c.restore()
   }else{
     shell();c.fillStyle=gradient(c,-112,-46,95,62,[tone(col,'#0824ae',.38),col,tone(col,'#fafaff',.18),tone(col,'#0625b4',.54)])
     c.fill();c.lineWidth=1.1;c.strokeStyle=tone(col,'#041970',.54);c.stroke()
     c.translate(0,-1);shell();c.lineWidth=1.15;c.strokeStyle='#ffffff83';c.stroke()
   }
   c.restore()
 }
 c.restore()
}
function fitCanvas(canvas,width,height,fn){
 const ratio=Math.min(3,window.devicePixelRatio||1)
 canvas.width=width*ratio;canvas.height=height*ratio
 const c=canvas.getContext('2d');c.scale(ratio,ratio)
 return (...args)=>{c.clearRect(0,0,width,height);fn(c,...args)}
}
