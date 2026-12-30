/* 首頁：把 data/index.json 與 data/ridge.json 放上稜線與各段落。$、E、f、sg、hrf、NAV、dbt 來自 app.js */
"use strict";
{
const calm=matchMedia('(prefers-reduced-motion:reduce)').matches,mz=t=>`${t.slice(0,4)}.${+t.slice(5)}`,neg=v=>(v<0?'−':'')+Math.abs(v).toFixed(Math.abs(v)<100?1:0);let ob=null,R=null,mi=0,k0='hero';
$('tn').replaceChildren(...NAV.slice(1).map(g=>E('a',{href:hrf(g[1][0][0]),text:g[0]})));
 MTabs($('tn'),document.querySelector('.stage'),{k:'8,26,99'});
const get=u=>fetch(u,{cache:'no-cache'}).then(r=>{if(!r.ok)throw Error(r.status);return r.json()});
const sign=t=>{t=String(t).replace('-','−');return/^[+−]/.test(t)?[E('i',{class:'sg',text:t[0]}),t.slice(1)]:[t]},num=(t,c)=>E('b',{class:'num'+(c?' '+c:'')},...sign(t));
get('data/index.json').then(D=>{
 $('h1').replaceChildren(...D.h.map((t,i)=>E('span',{text:t+(i<D.h.length-1?'，':'。')})));if(Math.max(...D.h.map(t=>t.length))>10)$('h1').style.fontSize='clamp(32px,min(5.4vw,11vh),104px)';
 $('lead').textContent=D.lead;$('mo').textContent=`更新 ${D.updated}`;const b=D.sources-D.sources_ok;$('pill').textContent=(D.fail||[]).length?`，${D.fail.length} 頁沿用舊資料`:b>0?`，${b} 個來源沿用舊值`:'，資料來源都正常';
 const h=D.forecasts[0];if(h){$('hb').hidden=false;$('hb').children[0].textContent=h.v;$('hb').children[1].textContent=h.q}
 $('fcs').replaceChildren(...D.forecasts.map(d=>{const vis=[];if(d.kind=='p')vis.push(E('div',{class:'gt'},E('i',{style:`left:0;width:${d.p}%`}),d.base==null?null:E('u',{style:`left:${d.base}%`})),E('div',{class:'ax'},E('span',{text:'0%'}),E('span',{text:'100%'})));
  else{const[a,z]=d.ax,x=v=>Math.max(0,Math.min(100,(v-a)/(z-a)*100)),[lo,hi,m]=d.r;vis.push(E('div',{class:'gt'},E('i',{style:`left:${x(lo)}%;width:${x(hi)-x(lo)}%`}),...d.marks.map(k=>E('u',{style:`left:${x(k[1])}%`})),m==null?null:E('s',{style:`left:${x(m)}%`})),E('div',{class:'ax'},E('span',{text:String(a).replace('-','−')+'%'}),E('span',{text:z+'%'})),E('p',{class:'mk',text:'粗線是我們的估計，藍色是預測範圍。細線：'+d.marks.map(k=>`${k[0]} ${k[1]<0?'−':''}${Math.abs(k[1]).toFixed(Number.isInteger(k[1])?0:1)}%`).join('、')}))}
  return E('a',{class:'fc',href:d.id+'.html'},E('div',{},E('h3',{text:d.q}),...vis),E('div',{class:'v'},num(d.v),E('small',{text:d.vs+(d.prev&&d.prev[0]!=d.prev[2]?`，${d.prev[1].slice(5).replace('-','/')} 是 ${d.prev[0]}`:'')})),E('div',{},E('p',{class:'say',text:d.say}),E('p',{class:'fk'},E('b',{text:'可信度 '+d.grade}),d.track)))}));
 $('why').replaceChildren(...D.brief.map(x=>E('div',{},E('h3',{text:x[0]}),E('p',{text:x[1]}))));if(D.policy)$('why').lastChild.parentNode.children[1]?.append(E('p',{},E('a',{href:D.policy.url,target:'_blank',rel:'noreferrer',text:'央行決議：'+D.policy.src})));
 $('watch').replaceChildren(...D.watch.map(w=>E('li',{},E('h3',{text:w[0]}),num(w[1]),E('span',{text:w[2]}),E('span',{text:w[3]}))));
 const M={};D.topics.forEach(t=>M[t.id]={h:(D.low||{})[t.id]||t.h1,k:(D.low||{})[t.id]||!t.kpi?null:t.kpi});(D.more||[]).forEach(m=>M[m.id]={h:(D.low||{})[m.id]||m.h1,k:(D.low||{})[m.id]?null:[m.kpi[1],m.kpi[0]]});
 $('ix').replaceChildren(...NAV.flatMap(g=>g[1]).filter(p=>p[0]!='index').map(([id,t])=>{const m=M[id]||{h:id=='atlas'?'所有序列的走勢小圖':id=='twmd'?'可以下載的整理後資料':'',k:null};return E('a',{href:hrf(id)},E('h3',{text:t}),E('p',{text:m.h}),m.k?E('div',{class:'kv'+(/\d/.test(m.k[0])?'':' t')},num(m.k[0]),E('small',{text:m.k[1]})):null)}));
 $('va').replaceChildren(...sign(sg(D.ai)));$('vn').replaceChildren(...sign(sg(D.non)));$('at').textContent=(D.brief[0]||['',''])[1]+' 0 代表 2008 到 2024 年的平均。';
 dbt(D.db)}).catch(e=>{$('h1').replaceChildren(E('span',{text:'資料讀取失敗，'}),E('span',{text:'請重新整理。'}));console.error(e)});
/* ---- 捲動 ---- */
const st=[...document.querySelectorAll('.step')];
function scroll(){const y=scrollY,vh=$('view').clientHeight,c=st.map(e=>e.offsetTop+e.offsetHeight-vh);let i=0;while(i<c.length-1&&y>=c[i+1])i++;const j=Math.min(i+1,c.length-1),u=j===i?0:Math.min(1,Math.max(0,((y-c[i])/(c[j]-c[i])-.14)/.72)),k=st[u<.5?i:j].dataset.k;ob&&ob.go(st[i].dataset.k,st[j].dataset.k,u);
 if(k!==k0){k0=k;$('view').className='view '+k+(k==='hero'?'':' on')+(k==='time'||k==='now'||k==='ai'?' show':'');marks();if(k!=='time')stop();ob&&ob.month(k==='time'?mi:R.months.length-1)}}
/* ---- 月份 ---- */
let L=[],tm=0;
function marks(){if(!R)return;const m=k0==='time'?mi:R.months.length-1,o=R.rows.map((r,i)=>[i,r.v[m]]).filter(a=>a[1]!=null).sort((a,b)=>b[1]-a[1]);L=k0==='now'?[o[0]]:k0==='ai'?R.rows.map((r,i)=>[i,r.v[m]]).filter(a=>R.rows[a[0]].ai):[o[0],o[1]];L=L.map(a=>[...a,m]);
 $('lbs').replaceChildren(...L.map(a=>E('span',{class:'lb go'},R.rows[a[0]].n,E('b',{},...sign(neg(a[1])+'%')))))}
function month(m){mi=m;$('rg').value=m;$('rg').setAttribute('aria-valuetext',mz(R.months[m]));$('rm').textContent=mz(R.months[m]);$('ru').textContent=R.rows.filter(r=>r.v[m]>0).length+'／'+R.rows.length;if(k0==='time'){marks();ob&&ob.month(m)}}
const stop=()=>{clearInterval(tm);tm=0;$('play').setAttribute('aria-label','播放');$('play').firstElementChild.innerHTML='<path d="M5 3l12 7-12 7z"/>'};
$('play').addEventListener('click',()=>{if(tm)return stop();if(mi>=R.months.length-1)month(0);$('play').setAttribute('aria-label','暫停');$('play').firstElementChild.innerHTML='<path d="M4 3h4v14H4zM12 3h4v14h-4z"/>';tm=setInterval(()=>{mi<R.months.length-1?month(mi+1):stop()},90)});
$('rg').addEventListener('input',()=>{stop();month(+$('rg').value)});
function lay(){const W=ob.W();document.querySelectorAll('.lb').forEach((e,j)=>{const a=L[j];if(!a)return;const p=ob.at(a[0],a[2],.12),w=e.offsetWidth,x=Math.max(8,Math.min(W-w-8,p[0]-w/2));e._y=Math.max(ob.mob()?82:100,p[1]-24);for(let q=0;q<j;q++){const o=e.parentNode.children[q];if(Math.abs(o._y-e._y)<26&&Math.abs(o._x-x)<Math.max(w,o.offsetWidth))e._y=o._y-28<(ob.mob()?82:100)?o._y+28:o._y-28}e._x=x;e.style.transform=`translate(${x}px,${e._y-8}px)`});
 document.querySelectorAll('.yr').forEach(e=>{const p=ob.axis(+e.dataset.m);e.style.transform=`translate(${p[0]}px,${p[1]}px) translate(-50%,0)`})}
get('data/ridge.json').then(D=>{R=D;const n=D.months.length,rg=$('rg');rg.max=n-1;const s=[...D.rows].sort((a,b)=>b.v[n-1]-a.v[n-1]),li=r=>E('li',{},r.n,num(neg(r.v[n-1])+'%'));$('hi').replaceChildren(...s.slice(0,4).map(li));$('lo').replaceChildren(...s.filter(r=>r.v[n-1]<0).slice(-3).reverse().map(li));
 const up=s.filter(r=>r.v[n-1]>0).length;$('nh').innerHTML=`${s.length} 個業別，<br>${up} 個在成長。`;
 $('yrs').replaceChildren(...[2009,2012,2015,2018,2021,2024].map(y=>E('span',{class:'yr num','data-m':D.months.indexOf(y+'-01'),text:y})).filter(e=>+e.dataset.m>=0));
 try{if(!window.THREE)throw 0;ob=Ridge($('gl'),$('view'),D,{calm,onFrame:lay});window.__ob=ob}catch(e){document.documentElement.classList.add('nogl')}
 month(n-1);marks();scroll()}).catch(e=>{document.documentElement.classList.add('nogl');console.error(e)});
addEventListener('scroll',scroll,{passive:true});addEventListener('resize',scroll);
}
