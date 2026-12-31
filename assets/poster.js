// 只传合计数据和年度人格。无项目名、账号、时间、个人原文。
function renderPoster({year,days,messages,threads,persona}){
 const a=document.createElement('canvas')
 a.width=1170;a.height=2080
 const g=a.getContext('2d');g.scale(3,3)
 g.fillStyle='#e7f0ff';g.fillRect(0,0,390,694)
 g.save();g.translate(24,29);g.strokeStyle='#121719';g.lineWidth=1.6
 for(let i=0;i<3;i++){g.beginPath();g.ellipse(9,5+i*4.6,9,4,0,0,TAU);g.stroke()}
 g.restore()
 stamp(g,'我的 AI 年度回顾',52,42,14)
 stamp(g,'YEAR IN REVIEW',365,41,11,500,'#121719','right','Menlo,monospace')
 g.save();g.translate(15,171);g.scale(1.025,1)
 g.letterSpacing='-10px';stamp(g,String(year),0,0,163,500);g.restore()
 g.save();g.translate(-7,156);g.scale(1.03,.98);keyArt(g,0,0);g.restore()
 stamp(g,'年度人格',26,521,13,500,'#3f5265')
 stamp(g,persona,23,569,42,600)
 g.fillStyle='#10161c';g.fillRect(26,593,338,1)
 ;[[days,'活跃天数',26],[threads,'对话',144],[messages.toLocaleString('en-US'),'主动输入',260]].forEach(([n,s,x])=>{
   stamp(g,String(n),x-1,638,Math.min(34,172/String(n).length),500);stamp(g,s,x,663,14,500)
 })
 // Subtle monochrome print grain.
 const p=g.getImageData(0,0,a.width,a.height);let seed=year
 for(let i=0;i<p.data.length;i+=4){
   seed=seed*16807%2147483647;const t=seed%3-1
   for(let j=0;j<3;j++)p.data[i+j]+=t
 }
 g.putImageData(p,0,0)
 return a.toDataURL('image/png').split(',')[1]
}
