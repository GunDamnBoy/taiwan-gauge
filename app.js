'use strict';
const $=i=>document.getElementById(i),E=(t,a={},...c)=>{const e=document.createElement(t);for(const k in a)k=='text'?e.textContent=a[k]:e.setAttribute(k,a[k]);e.append(...c.filter(x=>x!=null));return e},
f=(v,d=2)=>v==null?'—':v.toFixed(d),ym=m=>m.replace('-','/'),N={jr:'有效求供倍數',lvn:'實際實施人數',cpi:'CPI',core:'核心 CPI',trim:'截尾平均',med:'中位數（扣房租）',sticky:'黏性物價',flex:'彈性物價',wide:'漲價廣度',ai:'AI',non:'非 AI',all:'總指數',diff:'成長的細業占比',level:'水準',mom:'動能',prod:'製造業生產',emp:'製造業僱用',wage:'經常性薪資',cpi3:'CPI',bi:'行業',bc:'縣市',gdp:'GDP 年增率',act:'實際',now:'季底前十天的估計',final:'公布前一週的估計',stress:'壓力指數',fci:'金融情勢指數',est:'即時預測',pol:'重貼現率',eff:'有效利率',rule:'標準泰勒規則',lo:'一成下檔',mid:'中位數',hi:'一成上檔',pnow:'已在收縮',pyear:'一年內開始收縮（模型原始值）'};
const S=(t,a)=>{const e=document.createElementNS('http://www.w3.org/2000/svg',t);for(const k in a)k=='text'?e.textContent=a[k]:e.setAttribute(k,a[k]);return e};
const obs=[];
function line(id,D,keys,cols,n,opt={}){
  const box=$(id);
  const draw=()=>{
    box.replaceChildren();const ms=D.months.slice(-n),ser=keys.map(k=>D.series[k].slice(-n)),W=box.clientWidth,H=opt.h||280,L=30,R=opt.r||46,T=14,B=26;
    const all=ser.flat().concat(opt.ref!=null?[opt.ref]:[]);let lo=Math.floor(Math.min(...all)),hi=Math.ceil(Math.max(...all));if(opt.zero)lo=0;
    const st=opt.step||(hi-lo>8?2:1);if(st<1){lo=opt.zero?0:Math.min(...all);hi=Math.max(...all)}hi=Math.ceil(hi/st)*st;lo=Math.floor(lo/st)*st;
    const x=i=>L+i*(W-L-R)/(ms.length-1),y=v=>T+(hi-v)*(H-T-B)/(hi-lo),g=S('svg',{viewBox:`0 0 ${W} ${H}`,height:H,role:'img','aria-label':opt.aria});
    (opt.shade||[]).forEach(([a,z])=>{const i=ms.findIndex(m=>m>=a),j=ms.findLastIndex(m=>m<=z);if(i>=0&&j>i)g.append(S('rect',{x:x(i),y:T,width:x(j)-x(i),height:H-T-B,fill:'var(--shade)'}))});
    for(let v=lo;v<=hi;v+=st){g.append(S('line',{x1:L,x2:W-R,y1:y(v),y2:y(v),stroke:'var(--line)'}),S('text',{x:L-6,y:y(v)+4,'text-anchor':'end',text:+v.toFixed(4)}))}
    const yrs=[...new Set(ms.map(m=>m.slice(0,4)))],every=Math.ceil(yrs.length/(W/62));ms.forEach((m,i)=>{if((i?m.slice(0,4)!=ms[i-1].slice(0,4):m.endsWith('-01'))&&(+m.slice(0,4)-+yrs[0])%every==0&&x(i)<W-R-8)g.append(S('text',{x:x(i),y:H-6,'text-anchor':'middle',text:m.slice(0,4)}))});
    if(opt.ref!=null){g.append(S('line',{x1:L,x2:W-R,y1:y(opt.ref),y2:y(opt.ref),stroke:'var(--mute)','stroke-width':1.5,'stroke-dasharray':'6 4'}))}
    const lst=ser.map(s=>{let i=s.length-1;while(i>0&&s[i]==null)i--;return i}),ends=ser.map((s,j)=>({j,v:s[lst[j]],y:y(s[lst[j]])})).sort((a,b)=>a.y-b.y);for(let i=1;i<ends.length;i++)if(ends[i].y-ends[i-1].y<15)ends[i].y=ends[i-1].y+15;
    ser.forEach((s,j)=>{g.append(S('path',{d:s.map((v,i)=>v==null?'':(i&&s[i-1]!=null?'L':'M')+x(i).toFixed(1)+' '+y(v).toFixed(1)).join(''),fill:'none',stroke:cols[j],'stroke-width':2,'stroke-linejoin':'round','stroke-linecap':'round'}),S('circle',{cx:x(lst[j]),cy:y(s[lst[j]]),r:4.5,fill:cols[j],stroke:'var(--bg)','stroke-width':2}))});
    ends.forEach(e=>g.append(S('text',{class:'v',x:W-R+9,y:e.y+4,text:f(e.v,opt.d??2)})));
    const cur=S('line',{y1:T,y2:H-B,stroke:'var(--ink)',visibility:'hidden'}),tip=E('div',{class:'tip'});g.append(cur);
    const mv=e=>{const r=g.getBoundingClientRect(),i=Math.max(0,Math.min(ms.length-1,Math.round((e.clientX-r.left-L)/(W-L-R)*(ms.length-1))));cur.setAttribute('x1',x(i));cur.setAttribute('x2',x(i));cur.setAttribute('visibility','visible');tip.replaceChildren(E('div',{text:(opt.lab||ym)(ms[i])}),...keys.map((k,j)=>E('div',{text:`${N[k]} ${f(ser[j][i],opt.d??2)}${opt.unit??'%'}`})));tip.style.display='block';tip.style.left=Math.min(Math.max(0,x(i)-tip.offsetWidth/2),W-tip.offsetWidth)+'px'};
    g.addEventListener('pointermove',mv);g.addEventListener('pointerdown',mv);g.addEventListener('pointerleave',()=>{tip.style.display='none';cur.setAttribute('visibility','hidden')});
    box.append(g,tip)};
  draw();let w=box.clientWidth;const o=new ResizeObserver(()=>{if(box.clientWidth!=w){w=box.clientWidth;draw()}});o.observe(box);obs.push(o);return o}
const legend=(id,ks,cs,ref)=>$(id).replaceChildren(...ks.map((k,j)=>E('span',{},E('i',{style:'background:'+cs[j]}),N[k])),...(ref?[E('span',{},E('i',{style:'background:repeating-linear-gradient(90deg,var(--mute) 0 5px,transparent 5px 8px)'}),ref)]:[]));

const NAV=[['總覽',[['index','總覽'],['native','自編指數']]],['景氣',[['growth','活動指數'],['gdp','GDP 預估'],['daily','高頻'],['early','即時估計'],['cycle','循環'],['outlook','展望'],['world','全球']]],['就業',[['labor','就業狀況'],['jobs','緊俏與生產力']]],['物價',[['inflation','通膨'],['price','物價結構']]],['金融',[['finance','金融情勢'],['policy','政策利率'],['rates','利率'],['mix','政策鬆緊'],['credit','信用'],['housing','房市']]],['產業',[['revenue','企業營收'],['food','餐飲']]],['預期',[['mood','預期與情緒']]],['圖冊',[['atlas','圖冊'],['twmd','資料集']]]];
const hrf=k=>k=='index'?'./':k+'.html';
/* 內頁頁首的稜線背景：和首頁同一份資料 */
const ridgeBg=()=>{const t=document.querySelector('.top');if(!t||!document.querySelector('link[href^="app.css"]'))return;const c=E('canvas',{class:'ridge','aria-hidden':'true'});t.prepend(c);fetch('data/ridge.json').then(r=>r.json()).then(D=>{const draw=()=>{const W=t.clientWidth,H=t.clientHeight,p=Math.min(devicePixelRatio||1,2),x=c.getContext('2d');c.width=W*p;c.height=H*p;x.scale(p,p);const R=[...D.rows].reverse(),n=D.months.length,L=Math.min(R.length,Math.ceil(H/17)),a=x.createLinearGradient(0,0,0,H);a.addColorStop(0,'#0c2283');a.addColorStop(1,'#1a3cc0');
    for(let i=0;i<L;i++){const y=H*.34+i*(H*.72/L),v=R[i].v;x.beginPath();x.moveTo(0,H+9);for(let m=0;m<n;m++)x.lineTo(m/(n-1)*W,y-Math.max(-46,Math.min(146,v[m]||0))*H/620);x.lineTo(W,H+9);x.closePath();x.fillStyle=a;x.fill();x.strokeStyle=`rgba(210,222,255,${R[i].ai?.95:.5})`;x.lineWidth=R[i].ai?1.6:1;x.stroke()}};draw();let w=t.clientWidth,h=t.clientHeight;new ResizeObserver(()=>{if(Math.abs(t.clientWidth-w)>1||Math.abs(t.clientHeight-h)>1){w=t.clientWidth;h=t.clientHeight;draw()}}).observe(t)}).catch(()=>c.remove())};
const signed=t=>{t=String(t).replace(/^-/,'−');return/^[+−]/.test(t)?[E('i',{class:'sg',text:t[0]}),t.slice(1)]:[t]};
const nav=id=>{ridgeBg();document.body.append(E('footer',{class:'foot'},E('div',{class:'wrap',text:'僅供內部研究參考，非商業用途。資料版權屬各原始機構，請勿轉載。'})));const g=NAV.find(g=>g[1].some(p=>p[0]==id)),n=$('nav');n.replaceChildren(...NAV.map(x=>E('a',Object.assign({href:hrf(x[1][0][0]),text:x[0]},x==g?{'aria-current':x[1].length>1&&x[1][0][0]!=id?'true':'page'}:{}))));
  if(g&&g[1].length>1){const s=E('div',{class:'nav2','aria-label':g[0]+'分頁',role:'navigation'},...g[1].map(([k,t])=>E('a',Object.assign({href:hrf(k),text:t},k==id?{'aria-current':'page'}:{}))));n.after(s);s.querySelector('[aria-current]')?.scrollIntoView({inline:'center',block:'nearest'})}};
const kpi=R=>$('kpi').replaceChildren(...R.map(([t,v,s])=>E('div',{},E('small',{text:t}),E('b',{class:/\d/.test(v)?'num':'zh'},...signed(v)),E('em',{text:s}))));
const views=(V,T)=>$('view').replaceChildren(...V.map((t,i)=>E('li',{},E('b',{text:T[i]}),t)));
const sg=(v,d=2)=>{if(v==null)return '—';const t=Math.abs(v).toFixed(d);return (+t==0?'':v>0?'+':'−')+t};
const pill=(ok,n)=>{$('pill').textContent=ok==n?'資料正常':`${n-ok} 個來源異常`;$('pill').className='chip '+(ok==n?'ok':'bad')};
const seg=(id,run)=>{let o=run(+$(id).querySelector('[aria-pressed=true]').dataset.n);$(id).addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;o.disconnect();[...$(id).children].forEach(x=>x.setAttribute('aria-pressed',x==b));o=run(+b.dataset.n)})};
const dbt=D=>{const ok=D.filter(d=>d.ok&&!d.stale).length;$('dsum').textContent=`${ok}／${D.length} 個來源正常，查看明細`;$('db').replaceChildren(...D.map(d=>E('tr',{},E('td',{},d.name,E('small',{text:d.org})),E('td',{class:'num',text:d.last||'—'}),E('td',{class:'num hs',text:d.first||'—'}),E('td',{class:'n hs',text:d.series??'—'}),E('td',{class:d.ok&&!d.late&&!d.stale?'':'bad',text:!d.ok?'異常，沿用舊值':d.late?'久未更新':d.stale?'舊快取，可能不是最新':d.last&&Date.now()-Date.parse(d.last.slice(0,7).replace(/Q(\d)/,(m,q)=>'-'+String(q*3).padStart(2,'0'))+'-28')>2e10?'正常，來源公布較慢':'正常'}))))};
const load=(u,fn)=>fetch(u,{cache:'no-cache'}).then(r=>{if(!r.ok)throw Error(r.status);return r.json()}).then(fn).catch(e=>{$('h1').textContent='資料讀取失敗，請重新整理';$('pill').textContent='異常';$('pill').className='chip bad';console.error(e)});
const qq=m=>m.slice(0,4)+' 年第 '+((+m.slice(5)+2)/3)+' 季';

/* 扇形圖：past=[{q,v}]，fan=[{q,v:[5,10,25,50,75,90,95 分位]}] */
function fan(id,past,F,opt={}){
  const box=$(id),draw=()=>{const W=box.clientWidth,H=opt.h||300,L=30,R=46,T=14,B=26,all=[...past.map(p=>p.v),...F.flatMap(f=>[f.v[1],f.v[5]])],st=opt.step||4,lo=Math.floor(Math.min(0,...all)/st)*st,hi=Math.ceil(Math.max(...all)/st)*st,n=past.length+F.length,x=i=>L+i*(W-L-R)/(n-1),y=v=>T+(hi-v)*(H-T-B)/(hi-lo),g=S('svg',{viewBox:`0 0 ${W} ${H}`,height:H,role:'img','aria-label':opt.aria||'預測區間'}),k=past.length-1,Z=past[k].v;
    for(let v=lo;v<=hi;v+=st)g.append(S('line',{x1:L,x2:W-R,y1:y(v),y2:y(v),stroke:v==0?'var(--mute)':'var(--line)'}),S('text',{x:L-6,y:y(v)+4,'text-anchor':'end',text:v}));
    [...past,...F].forEach((p,i)=>{if(p.q.endsWith('1')&&(W>600||+p.q.slice(0,4)%2==1))g.append(S('text',{x:x(i),y:H-6,'text-anchor':'middle',text:p.q.slice(0,4)}))});
    const band=(a,b,o)=>g.append(S('path',{d:`M${x(k)} ${y(Z)}`+F.map((f,i)=>`L${x(k+1+i)} ${y(f.v[b])}`).join('')+[...F].reverse().map((f,i)=>`L${x(k+F.length-i)} ${y(f.v[a])}`).join('')+'Z',fill:'var(--s1)','fill-opacity':o}));band(1,5,.18);band(2,4,.28);
    g.append(S('path',{d:past.map((p,i)=>(i?'L':'M')+x(i)+' '+y(p.v)).join(''),fill:'none',stroke:'var(--s0)','stroke-width':2}),S('path',{d:`M${x(k)} ${y(Z)}`+F.map((f,i)=>`L${x(k+1+i)} ${y(f.v[3])}`).join(''),fill:'none',stroke:'var(--s1)','stroke-width':2}));
    const e=F.at(-1).v;[[5,e[5]],[3,e[3]],[1,e[1]]].forEach(([i,v])=>g.append(S('text',{class:'v',x:W-R+6,y:y(v)+4,text:f(v,1)})));box.replaceChildren(g)};
  draw();let w=box.clientWidth;new ResizeObserver(()=>{if(box.clientWidth!=w){w=box.clientWidth;draw()}}).observe(box)}
const fanLg=id=>$(id).replaceChildren(E('span',{},E('i',{style:'background:var(--s0)'}),'實際與本季估計'),E('span',{},E('i',{style:'background:var(--s1)'}),'中位數'),E('span',{},E('i',{style:'background:var(--s1);opacity:.45;height:10px'}),'五成區間'),E('span',{},E('i',{style:'background:var(--s1);opacity:.18;height:10px'}),'八成區間'));

/* 第二批頁面：依 JSON 的區塊清單畫出整頁 */
const ql=m=>m.slice(0,4)+' 年第 '+((+m.slice(5,7)+2)/3|0)+' 季';
function block(b,i){
  const w=E('div',{class:'blk'},E('h2',{text:b.h}));if(b.sub)w.append(E('p',{class:'sub',text:b.sub}));
  if(b.t=='text'){w.append(E('div',{class:'note'},...b.ps.map(p=>E('p',{text:p}))));return [w]}
  if(b.t=='table'){w.append(E('div',{class:'tw'},E('table',{},E('thead',{},E('tr',{},...b.head.map((h,j)=>E('th',b.num.includes(j)?{class:'n',text:h}:{text:h})))),E('tbody',{},...b.rows.map(r=>E('tr',{},...r.map((c,j)=>Array.isArray(c)?E('td',{},E('a',{href:c[1],target:'_blank',rel:'noreferrer',style:'color:inherit',text:c[0]})):E('td',b.num.includes(j)?{class:'n',text:c??'—'}:{text:c??'—'}))))))))}
  if(b.t=='atlas'){w.append(E('div',{class:'atlas'},...b.rows.map(r=>{const v=r.v,lo=Math.min(...v),hi=Math.max(...v),g=S('svg',{viewBox:'0 0 200 56',preserveAspectRatio:'none','aria-hidden':'true'}),y=x=>52-(x-lo)/((hi-lo)||1)*48,x=i=>i*196/(v.length-1)+2;if(lo<0&&hi>0)g.append(S('line',{x1:0,x2:200,y1:y(0),y2:y(0),stroke:'var(--line)','vector-effect':'non-scaling-stroke'}));g.append(S('path',{d:v.map((q,i)=>(i?'L':'M')+x(i).toFixed(1)+' '+y(q).toFixed(1)).join(''),fill:'none',stroke:'var(--s1)','stroke-width':2,'vector-effect':'non-scaling-stroke','stroke-linejoin':'round'}));const n=q=>q==null?'—':q.toLocaleString('zh-TW',{minimumFractionDigits:r.d,maximumFractionDigits:r.d}).replace('-','−')+r.u;return E('div',{},E('span',{text:r.n}),E('b',{class:'num',text:n(v.at(-1))}),g,E('small',{text:`${r.m[1].replace('-','/')}，一年前 ${n(r.p)}，第 ${r.pc} 百分位`}))})));return [w]}
  if(b.t=='bars'){const mx=Math.max(...b.rows.map(r=>r[1]||0),1e-9);w.append(E('div',{class:'bars'},...b.rows.map(r=>E('div',{class:'br'+(r[2]?' hot':'')},E('span',{text:r[0]}),E('div',{class:'t'},E('i',{style:`left:0;width:${Math.max(0,r[1])/mx*100}%`})),E('b',{class:'num',text:f(r[1],b.d)+b.unit})))))}
  if(b.t=='zb'){const mx=Math.max(...b.rows.map(r=>Math.abs(r[1]||0)),1e-9);w.append(E('div',{class:'zb wide'},...b.rows.map(r=>{const p=Math.abs(r[1])/mx*50;return E('div',{class:'zr'},E('span',{text:r[0]}),E('div',{class:'t'},E('i',r[1]<0?{class:'n',style:`right:50%;width:${p}%`}:{style:`left:50%;width:${p}%`})),E('b',{class:'num',text:sg(r[1],b.d)+b.unit}),...(r[2]?[E('small',{text:r[2]})]:[]))})))}
  let run;
  if(b.t=='line'){Object.assign(N,b.names);const ks=Object.keys(b.series),cs=b.cols.map(c=>`var(--${c})`),o={aria:b.h,...b.opt};if(o.lab=='q')o.lab=ql;if(o.lab=='d')o.lab=m=>m.replaceAll('-','/');
    if(b.seg)w.append(E('div',{class:'ctl',id:'c'+i,role:'group','aria-label':'期間'},...b.seg.map((s,j)=>E('button',{type:'button','data-n':s[1],'aria-pressed':s[1]==b.n,text:s[0]}))));
    w.append(E('div',{class:'lg',id:'g'+i}),E('div',{class:'plot',id:'q'+i}));
    run=()=>{if(ks.length>1||b.ref)legend('g'+i,ks,cs,b.ref);const go=n=>line('q'+i,b,ks,cs,Math.min(n,b.months.length),o);b.seg?seg('c'+i,go):go(Math.min(b.n,b.months.length))}}
  if(b.after)w.append(E('p',{class:'note aft',text:b.after}));return [w,run]}
const page=id=>{nav(id);load(`data/${id}.json`,D=>{
  $('mo').textContent=`資料到 ${D.date.replaceAll('-','/')}`;pill(D.ok,D.n);$('h1').textContent=D.h1;$('lead').textContent=D.lead;kpi(D.kpi);
  const m=$('main'),sec=(...c)=>E('section',{class:'band'},E('div',{class:'wrap'},...c));
  m.append(sec(E('h2',{text:D.vt||'我們的看法'}),E('p',{class:'sub',text:'文字依固定規則由數據產生。'}),E('ul',{class:'view'},...D.view.map(([a,b])=>E('li',{},E('b',{text:a}),b)))));
  const B=D.blocks.map(block);for(let i=0;i<B.length;){const wide=D.blocks[i].wide,pair=!wide&&i+1<B.length&&!D.blocks[i+1].wide;m.append(sec(pair?E('div',{class:'duo'},B[i][0],B[i+1][0]):B[i][0]));i+=pair?2:1}
  m.append(sec(E('h2',{text:'使用限制與資料來源'}),E('div',{class:'note'},...D.note.map(t=>E('p',{text:t})),E('p',{text:'資料：'+D.src.map(s=>`${s[0]}（${s[1]}）`).join('、')+`。更新 ${D.updated}。本頁為研究參考，不是投資建議。`}))));
  B.forEach(b=>b[1]&&b[1]())})};
