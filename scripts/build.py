"""Build a private, self-contained report from aggregate statistics and reviewed narrative."""
import argparse,html,json,calendar,os,re,datetime as dt
from pathlib import Path
os.umask(0o077)
ap=argparse.ArgumentParser()
ap.add_argument('metrics',type=Path)
ap.add_argument('edition',type=Path)
ap.add_argument('output',type=Path)
args=ap.parse_args()
assets=Path(__file__).resolve().parents[1]/'assets'
read=lambda p:(assets/p).read_text(encoding='utf8')
m,e=(json.loads(path.read_text(encoding='utf-8-sig')) for path in [args.metrics,args.edition])
year=int(m['year'])
num=int(m['messages'])
if not 3 <= len(e['chapters']) <= 9:raise ValueError('需要 3 至 9 个叙事章节')
if not num:raise ValueError('没有可核实的主动输入，请先确认来源。')
for key,size in [('months',12),('hours',24),('week',7)]:
 if len(m[key])!=size or sum(m[key])!=num:raise ValueError(key+' 与总输入数不一致')
if sum(m['dates'].values())!=num or sum(v>0 for v in m['dates'].values())!=m['days']:raise ValueError('日期合计不一致')
if not 1<=len(e['persona'])<=7:raise ValueError('年度人格应为 1 至 7 个字')
def esc(x):return html.escape(str(x),quote=True).replace('\n','<br>')
def tag(name,x,cls=''):return f'<{name} class="{cls}">{esc(x)}</{name}>'
def intro(x):return tag('div',x,'eyebrow')
def title(x):return tag('h2',x)
def story(*parts):return '<div class="story">'+''.join(parts)+'</div>'
def metric(v,u):
 return f'<div><span class="num" data-num="{v}">{v:,}</span><span class="minor">{esc(u)}</span></div>'
def svg(id,w,h,label=''):
 return f'<div class="air"><svg id="{id}" role="img" aria-label="{esc(label)}" viewBox="0 0 {w} {h}"></svg></div>'
pages=[]
def page(i,cls,name,body):
 pages.append(f'<section id="{i}" class="{cls}" data-label="{esc(name)}">{body}</section>')
page('cover','','上滑翻页',f'<div><div class="year">{year}</div><h1>我的 AI 年度回顾</h1></div>'+
 '<div class="air keyzone"><canvas id="ac" aria-hidden="true"></canvas><button aria-label="按下 AI 键" id="key"></button><span id="echo"></span><span id="hint">按一下 AI</span></div>'+
 story(tag('blockquote',e['intro'],'quote'),tag('small',e['origin'])))
dots=''
for i in range(365+calendar.isleap(year)):
 d=dt.date(year,1,1)+dt.timedelta(i)
 v=m['dates'].get(d.strftime('%m-%d'),0)
 dots+=f'<i class="{"busy" if v>10 else "on" if v else "gap"}" style="--d:{i*2}ms"></i>'
page('days','','使用足迹',intro('这一年，有记录的日子')+metric(m['days'],'天')+
 tag('p',f'你在 {m["threads"]:,} 个对话里，发来 {num:,} 条消息。')+
 '<div class="air"><div style="width:100%"><div class="dots">'+dots+'</div><div class="mini"><span>1 月</span><span>蓝点代表有输入的一天</span><span>12 月</span></div></div></div>'+
 story(tag('p',e['summary']),tag('small',f'可见输入共 {m["chars"]:,} 个非空白字符。空心点表示未读到输入。')))
peak=max(m['months']); pm=m['months'].index(peak)+1
page('months','blue','每月来往',intro('单月输入峰值')+title(f'{pm} 月，发了')+metric(peak,'条')+
 '<div class="air"><div id="monthchart"></div></div><div class="under" id="monthdetail" aria-live="polite"></div><small>点月份看读数。空白月份没有可核实的输入。</small>')
hours=m['hours'];wk=m['week'];hp=hours.index(max(hours))
page('hours','black','作息与节奏',intro('按输入的钟点统计 · 北京时间')+
 title(f'{hp:02d} 点这一小时，\n共 {hours[hp]:,} 条。')+svg('timeChart',340,300,'每小时主动输入数量')+
 story(tag('p',e['rhythm']),tag('p','按星期统计，周'+'一二三四五六日'[wk.index(max(wk))]+'有 '+format(max(wk),',')+' 条。'),'<div class="mini under" id="week"></div>'))
busiest=max(m['dates'],key=m['dates'].get)
page('peak','mint','留在这一天',intro('输入最多的一天 · '+busiest.replace('-',' 月 ')+' 日')+
 metric(m['dates'][busiest],'条')+svg('timeline',338,166,'每一天的消息条数')+
 story(tag('p',e['highlight']),tag('small',f'全年最长连续活跃 {m["streak"]} 天。')))
colors=['','royal','blue','','peach','black','mint','blue','']
for j,s in enumerate(e['chapters']):
 kind=s['kind']
 if kind=='dialog':
  if not isinstance(s['lines'],list) or not 2 <= len(s['lines']) <= 4:raise ValueError('对话应有 2 至 4 句')
  center='<div class="air"><div class="bubbles">'+''.join(tag('div',x,'say me' if k%2==0 else 'say') for k,x in enumerate(s['lines']))+'</div></div>'
 elif kind=='bars':
  vals=s['items']
  if not 1<=len(vals)<=5 or not all(type(n)==int and n>=0 for _,n in vals):raise ValueError('图表需使用 1 至 5 对标签与真实计数')
  top=max(1,max(n for _,n in vals))
  center='<div class="air"><div class="rows">'+''.join(f'<div><div class="split"><span>{esc(k)}</span><span>{n:,}</span></div><div class="track"><i style="width:{n/top*100:.2f}%"></i></div></div>' for k,n in vals)+'</div></div>'
 elif kind=='flip':
  center='<div class="air"><button class="flip" aria-pressed="false">'+tag('span',s['front'],'front')+tag('span',s['back'],'back')+'</button></div>'
 elif kind in ('wave','orbit','ribbon','bloom'):
  center=svg('motif'+str(j),338,190,'章节插画').replace('<svg ',f'<svg data-art="{kind}" ')
 elif kind=='quote':
  center='<div class="air">'+tag('blockquote',s['quote'],'bigquote')+'</div>'
 else:raise ValueError('未知章节构图 '+str(kind))
 color=s.get('color',colors[j%len(colors)])
 if color not in ('','royal','blue','peach','mint','black'):raise ValueError('配色不可用')
 page('chapter'+str(j),color+' chapter',s['label'],intro(s['when'])+title(s['title'])+center+story(tag('p',s['text']),tag('small',s['note'])))
page('persona','mint','AI 眼中的你',intro('我的观察 · 你的年度 AI 人格')+title(e['persona'])+svg('stamp',338,278,'年度人格插画')+story(tag('p',e['portrait']),tag('p',e['tension'])))
page('letter','black','写给明年',intro('年终来信')+tag('blockquote',e['echo'],'quote')+svg('line',338,152,'流线插画')+story(tag('h3',f'致 {year+1} 年的你','acc'),tag('p',e['letter'])))
table='<div class="ledger"><span>可读来源</span><span>对话</span><span>输入</span>'+''.join(f'<span>{esc(x["name"])}</span><span>{x["threads"]:,}</span><span>{x["messages"]:,}</span>' for x in m['sources'])+'</div>'
page('method','','数据与边界','<div class="desk"><div>'+intro(str(year)+' · 北京时间')+title('统计范围')+'</div>'+table+
 tag('p',f'按可见的主动输入日期统计。另识别 {m["replies"]:,} 个 AI 回复片段。系统指令、工具事件及已识别的自动任务不计入主动输入。','under')+tag('p',e['coverage'],'under')+tag('small','关键词归类与人格为编辑解读。详见随附的数据说明。')+'</div>')
page('posterpage','blue','仅海报适合分享','<div class="air"><img id="poster" alt="年度总结海报"></div><div class="actions"><button class="pill light" id="replay">重新播放</button><button class="pill" id="save">保存海报</button></div>')
data={k:m[k] for k in ['year','days','messages','threads','hours','week','months','dates']}
data.update(persona=e['persona'],notes=e.get('months',{}))
values={'CSS':read('style.css'),'NAME':esc(e.get('name','AI 年度回顾')),'YEAR':str(year),'PAGES':'\n'.join(pages),
 'DATA':json.dumps(data,ensure_ascii=False).replace('<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026'),
 'JS':';\n'.join(read(n+'.js') for n in ('art','poster','charts','story'))}
doc=re.sub('@@([A-Z]+)@@',lambda z:values[z[1]],read('index.html'))
try:
 args.output.mkdir(mode=0o700,parents=True,exist_ok=False)
except FileExistsError:
 ap.error('输出目录已存在。请指定新的私有目录，避免混入旧报告。')
(args.output/'index.html').write_text(doc,encoding='utf8')
note=['# 数据来源与统计口径',e['coverage'],e['method'],f'北京时区 · {year} 年 · {m["days"]} 个活跃日 · {num} 条主动输入']
note.extend(f'- {x["name"]}　{x["threads"]} 个对话，{x["messages"]} 条输入，{x["replies"]} 个 AI 回复片段' for x in m['sources'])
note.extend(str(z) for z in m.get('warnings',[]))
(args.output/'数据说明.md').write_text('\n\n'.join(note)+'\n',encoding='utf8')
print(f'离线网页已生成，共 {len(pages)} 屏。')
