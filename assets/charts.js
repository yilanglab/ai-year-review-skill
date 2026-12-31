const $=s=>document.querySelector(s)
const $$=s=>[...document.querySelectorAll(s)]
const num=(x,d=0)=>Number(x).toLocaleString('en-US',{minimumFractionDigits:d,maximumFractionDigits:d})
const xy=(x,y,txt,size=13,anchor='start',attrs='')=>`<text x="${x}" y="${y}" font-size="${size}" text-anchor="${anchor}" ${attrs}>${txt}</text>`
const rail=(x,y,u,v,color,w=1,add='')=>`<line x1="${x}" y1="${y}" x2="${u}" y2="${v}" stroke="${color}" stroke-width="${w}" stroke-linecap="round" ${add}/>`
const circle=(x,y,r,color,add='')=>`<circle cx="${x}" cy="${y}" r="${r}" fill="${color}" ${add}/>`
const repeat=(n,fn)=>Array.from({length:n},(_,i)=>fn(i)).join('')
const blue='#4673fb',mint='#99e8c8',ink='#141619'
function drawCharts(){
 const peak=Math.max(...DATA.hours)
 $('#timeChart').innerHTML=repeat(24,h=>{
   const a=(h/12-.5)*Math.PI,v=DATA.hours[h],r=53+v/peak*70,co=Math.cos(a),si=Math.sin(a)
   const active=h===DATA.hours.indexOf(peak)
   return rail(170+co*53,150+si*53,170+co*r,150+si*r,active?mint:v?'#f7f9fc':'#48505b',7,`pathLength="1" class="trace" style="animation-delay:${h*.014}s"`)+(h%6===0?xy(170+co*142,155+si*142,String(h).padStart(2,'0'),14,'middle'):active?xy(170+co*142,155+si*142,h,14,'middle',`style="fill:${mint}"`):'')
 })+xy(170,148,'24',35,'middle')+xy(170,169,'小时',13,'middle')
 $('#week').innerHTML=DATA.week.map((n,i)=>`<span style="text-align:center;color:${n===Math.max(...DATA.week)?mint:'inherit'}">周${'一二三四五六日'[i]}<br>${n}</span>`).join('')
 $('#stamp').innerHTML=repeat(27,i=>`<rect x="${69+i*.8}" y="${32+i*.8}" width="${203-i*1.6}" height="${203-i*1.6}" rx="${36+i*1.1}" transform="rotate(${-21+i*4} 170 134)" fill="none" stroke="${ramp(['#141a1b','#16503e','#345bea'],i/26)}" stroke-width="1.45" pathLength="1" class="trace" style="animation-delay:${.02*i}s"/>`)+
 `<g transform="rotate(-12 170 135)">${rail(150,108,150,137,ink,12)}${rail(190,108,190,137,ink,12)}<path d="M144 164 Q170 185 196 164" stroke="${ink}" stroke-linecap="round" stroke-width="8" fill="none"/></g>`
 $('#line').innerHTML=repeat(17,i=>`<path d="M1 ${70+i} C83 ${-102+i*21} 98 ${243-i*16} 171 ${90-i*1.4} S265 ${-45+i*13} 336 ${74+i*.45}" fill="none" stroke="${tone('#77a7ff',mint,i/16)}" stroke-width="1.45" pathLength="1" class="trace" style="animation-delay:${i*.026}s"/>`)
 const months=DATA.months
 $('#monthchart').innerHTML=months.map((n,i)=>`<button class="month" aria-label="${i+1} 月，${n} 条"><i style="height:${n?Math.max(1,n*78/Math.max(...months)):0}%;--d:${i*.04}s"></i>${i+1}</button>`).join('')
 const show=i=>{
  $$('.month').forEach((b,j)=>b.setAttribute('aria-pressed',String(j===i)))
  $('#monthdetail').replaceChildren()
  const h=document.createElement('strong'),p=document.createElement('p')
  h.textContent=(i+1)+' 月 · '+(months[i]?num(months[i])+' 条输入':'无可核实的输入')
  p.textContent=DATA.notes[i+1]||''
  $('#monthdetail').append(h)
  if(p.textContent)$('#monthdetail').append(p)
 }
 $$('.month').forEach((e,i)=>e.onclick=()=>show(i));show(months.indexOf(Math.max(...months)))
 const days=Array.from({length:Date.UTC(DATA.year+1,0,1)-Date.UTC(DATA.year,0,1)>365*864e5?366:365},
  (_,i)=>DATA.dates[new Date(Date.UTC(DATA.year,0,i+1)).toISOString().slice(5,10)]||0)
 const max=Math.max(...days)
 $('#timeline').innerHTML=days.map((d,i)=>{let x=i*332/(days.length-1)+3
  return rail(x,136,x,136-126*d/max,d===max?blue:ink,d===max?3:.8,'class="trace" pathLength="1"')
 }).join('')+xy(2,161,'1 月')+xy(336,161,'12 月',13,'end')
 $$('.flip').forEach(b=>{b.onclick=()=>b.setAttribute('aria-pressed',String(b.getAttribute('aria-pressed')!=='true'));b.setAttribute('aria-pressed','false')})
 $$('[data-art]').forEach(el=>{
  const kind=el.dataset.art
  const colors=el.closest('.black,.royal')?['#ffffff',mint]:[ink,blue]
  const palette=i=>tone(...colors,i/38)
  if(kind==='ribbon')el.innerHTML=repeat(19,i=>`<path d="M1 ${86+i} C85 ${-80+i*19} 90 ${240-i*12} 171 ${106-i*1.4} S265 ${-35+i*13} 336 ${90+i*.45}" fill="none" stroke="${palette(i*2)}" stroke-width="1.45" pathLength="1" class="trace" style="animation-delay:${i*.026}s"/>`)
  if(kind==='wave')el.innerHTML=repeat(93,i=>{let h=6+72*Math.abs(Math.sin(i*.31)*Math.cos(i*.057))
   return rail(i*3.6+3,94-h,i*3.6+3,94+h,palette(i*.4),2.6,'class="trace" pathLength="1"')})
  if(kind==='orbit')el.innerHTML=repeat(38,i=>`<ellipse cx="${90+i*4}" cy="95" rx="48" ry="78" transform="rotate(${i*5} ${90+i*4} 95)" fill="none" stroke="${palette(i)}" pathLength="1" class="trace"/>`)
  if(kind==='bloom')el.innerHTML=repeat(360,i=>{let t=i*2.39996
   return circle(169+4.9*Math.sqrt(i)*Math.cos(t),95+4.9*Math.sqrt(i)*Math.sin(t),1.7+1.3*i/360,palette(i/10),'class="dot" style="--d:'+i*1.8+'ms"')})
 })
}
$('#poster').src='data:image/png;base64,'+renderPoster({year:DATA.year,persona:DATA.persona,days:DATA.days,messages:DATA.messages,threads:DATA.threads})
