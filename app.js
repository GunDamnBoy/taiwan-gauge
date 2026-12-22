'use strict';
const $=i=>document.getElementById(i),E=(t,a={},...c)=>{const e=document.createElement(t);for(const k in a)k=='text'?e.textContent=a[k]:e.setAttribute(k,a[k]);e.append(...c);return e},
f=(v,d=2)=>v==null?'—':v.toFixed(d),ym=m=>m.replace('-','/'),N={cpi:'CPI',core:'核心 CPI',trim:'截尾平均',med:'中位數（扣房租）',sticky:'黏性物價',flex:'彈性物價',wide:'漲價廣度',ai:'AI',non:'非 AI',all:'總指數',diff:'成長的細業占比',level:'水準',mom:'動能',prod:'製造業生產',emp:'製造業僱用',wage:'經常性薪資',cpi3:'CPI',bi:'行業',bc:'縣市',gdp:'GDP 年增率',act:'實際',now:'季底前十天的估計',final:'公布前一週的估計',stress:'壓力指數',fci:'金融情勢指數',est:'即時預測',pol:'重貼現率',eff:'有效利率',rule:'標準泰勒規則',lo:'一成下檔',mid:'中位數',hi:'一成上檔',pnow:'已在收縮',pyear:'一年內開始收縮（模型原始值）'};
const S=(t,a)=>{const e=document.createElementNS('http://www.w3.org/2000/svg',t);for(const k in a)k=='text'?e.textContent=a[k]:e.setAttribute(k,a[k]);return e};
const obs=[];
function line(id,D,keys,cols,n,opt={}){
  const box=$(id);
  const draw=()=>{
    box.replaceChildren();const ms=D.months.slice(-n),ser=keys.map(k=>D.series[k].slice(-n)),W=box.clientWidth,H=opt.h||280,L=30,R=opt.r||46,T=14,B=26;
    const all=ser.flat().concat(opt.ref!=null?[opt.ref]:[]);let lo=Math.floor(Math.min(...all)),hi=Math.ceil(Math.max(...all));if(opt.zero)lo=0;
    const st=opt.step||(hi-lo>8?2:1);hi=Math.ceil(hi/st)*st;lo=Math.floor(lo/st)*st;
    const x=i=>L+i*(W-L-R)/(ms.length-1),y=v=>T+(hi-v)*(H-T-B)/(hi-lo),g=S('svg',{viewBox:`0 0 ${W} ${H}`,height:H,role:'img','aria-label':opt.aria});
    (opt.shade||[]).forEach(([a,z])=>{const i=ms.findIndex(m=>m>=a),j=ms.findLastIndex(m=>m<=z);if(i>=0&&j>i)g.append(S('rect',{x:x(i),y:T,width:x(j)-x(i),height:H-T-B,fill:'var(--shade)'}))});
    for(let v=lo;v<=hi;v+=st){g.append(S('line',{x1:L,x2:W-R,y1:y(v),y2:y(v),stroke:'var(--line)'}),S('text',{x:L-6,y:y(v)+4,'text-anchor':'end',text:v}))}
    const yrs=[...new Set(ms.map(m=>m.slice(0,4)))],every=Math.ceil(yrs.length/(W/62));ms.forEach((m,i)=>{if(m.endsWith('-01')&&(+m.slice(0,4)-+yrs[0])%every==0&&x(i)<W-R-8)g.append(S('text',{x:x(i),y:H-6,'text-anchor':'middle',text:m.slice(0,4)}))});
    if(opt.ref!=null){g.append(S('line',{x1:L,x2:W-R,y1:y(opt.ref),y2:y(opt.ref),stroke:'var(--mute)','stroke-width':1.5,'stroke-dasharray':'6 4'}))}
    const ends=ser.map((s,j)=>({j,v:s.at(-1),y:y(s.at(-1))})).sort((a,b)=>a.y-b.y);for(let i=1;i<ends.length;i++)if(ends[i].y-ends[i-1].y<15)ends[i].y=ends[i-1].y+15;
    ser.forEach((s,j)=>{g.append(S('path',{d:s.map((v,i)=>v==null?'':(i&&s[i-1]!=null?'L':'M')+x(i).toFixed(1)+' '+y(v).toFixed(1)).join(''),fill:'none',stroke:cols[j],'stroke-width':2,'stroke-linejoin':'round','stroke-linecap':'round'}),S('circle',{cx:x(s.length-1),cy:y(s.at(-1)),r:4.5,fill:cols[j],stroke:'var(--bg)','stroke-width':2}))});
    ends.forEach(e=>g.append(S('text',{class:'v',x:W-R+9,y:e.y+4,text:f(e.v,opt.d??2)})));
    const cur=S('line',{y1:T,y2:H-B,stroke:'var(--ink)',visibility:'hidden'}),tip=E('div',{class:'tip'});g.append(cur);
    const mv=e=>{const r=g.getBoundingClientRect(),i=Math.max(0,Math.min(ms.length-1,Math.round((e.clientX-r.left-L)/(W-L-R)*(ms.length-1))));cur.setAttribute('x1',x(i));cur.setAttribute('x2',x(i));cur.setAttribute('visibility','visible');tip.replaceChildren(E('div',{text:(opt.lab||ym)(ms[i])}),...keys.map((k,j)=>E('div',{text:`${N[k]} ${f(ser[j][i],opt.d??2)}${opt.unit??'%'}`})));tip.style.display='block';tip.style.left=Math.min(Math.max(0,x(i)-tip.offsetWidth/2),W-tip.offsetWidth)+'px'};
    g.addEventListener('pointermove',mv);g.addEventListener('pointerdown',mv);g.addEventListener('pointerleave',()=>{tip.style.display='none';cur.setAttribute('visibility','hidden')});
    box.append(g,tip)};
  draw();let w=box.clientWidth;const o=new ResizeObserver(()=>{if(box.clientWidth!=w){w=box.clientWidth;draw()}});o.observe(box);obs.push(o);return o}
const legend=(id,ks,cs,ref)=>$(id).replaceChildren(...ks.map((k,j)=>E('span',{},E('i',{style:'background:'+cs[j]}),N[k])),...(ref?[E('span',{},E('i',{style:'background:repeating-linear-gradient(90deg,var(--mute) 0 5px,transparent 5px 8px)'}),ref)]:[]));

const NAV=[['index','總覽'],['growth','景氣'],['gdp','GDP'],['outlook','展望'],['labor','就業'],['finance','金融'],['policy','利率'],['inflation','通膨'],['cycle','循環']];
const nav=id=>$('nav').replaceChildren(...NAV.map(([k,t])=>E('a',Object.assign({href:k=='index'?'./':k+'.html',text:t},k==id?{'aria-current':'page'}:{}))));
const kpi=R=>$('kpi').replaceChildren(...R.map(([t,v,s])=>E('div',{},E('small',{text:t}),E('b',{class:'num',text:v}),E('em',{text:s}))));
const views=(V,T)=>$('view').replaceChildren(...V.map((t,i)=>E('li',{},E('b',{text:T[i]}),t)));
const sg=(v,d=2)=>{if(v==null)return '—';const t=Math.abs(v).toFixed(d);return (+t==0?'':v>0?'+':'−')+t};
const pill=(ok,n)=>{$('pill').textContent=ok==n?'資料正常':`${n-ok} 個來源異常`;$('pill').className='chip '+(ok==n?'ok':'bad')};
const seg=(id,run)=>{let o=run(+$(id).querySelector('[aria-pressed=true]').dataset.n);$(id).addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;o.disconnect();[...$(id).children].forEach(x=>x.setAttribute('aria-pressed',x==b));o=run(+b.dataset.n)})};
const dbt=D=>{const ok=D.filter(d=>d.ok).length;$('dsum').textContent=`${ok}／${D.length} 個來源正常，查看明細`;$('db').replaceChildren(...D.map(d=>E('tr',{},E('td',{},d.name,E('small',{text:d.org})),E('td',{class:'num',text:d.last||'—'}),E('td',{class:'num hs',text:d.first||'—'}),E('td',{class:'n hs',text:d.series??'—'}),E('td',{class:d.ok?'':'bad',text:d.ok?'正常':'異常，沿用舊值'}))))};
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
