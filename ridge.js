/* 景氣稜線：一條稜線是一個製造業，左到右是 2008 年到現在，高低是生產年增率。資料來自 data/ridge.json */
"use strict";
function Ridge(cv,view,D,opt){
const T=THREE,calm=opt.calm,rd=new T.WebGLRenderer({canvas:cv,antialias:true,powerPreference:'high-performance'}),sc=new T.Scene(),cam=new T.PerspectiveCamera(30,1,.1,200),n=D.months.length,R=D.rows.length;
const X0=-10,XL=20,SP=.5,K=.031,Z=i=>(R/2-i)*SP,X=m=>X0+m/(n-1)*XL,Y=v=>Math.max(-46,Math.min(146,v))*K;
{const c=document.createElement('canvas');c.width=4;c.height=512;const x=c.getContext('2d'),g=x.createLinearGradient(0,0,0,512);[[0,'#081a63'],[.42,'#1a3cc0'],[.72,'#1431a8'],[1,'#0a1c6e']].forEach(a=>g.addColorStop(...a));x.fillStyle=g;x.fillRect(0,0,4,512);sc.background=new T.CanvasTexture(c)}
const cons=[];for(let i=0;i<5;i++){const c=D.con[i];if(!c){cons.push(new T.Vector2(99,99));continue}const a=D.months.indexOf(c[0]),b=D.months.indexOf(c[1]);cons.push(new T.Vector2(X(Math.max(0,a)),X(b<0?n-1:b)))}
const com={g:{value:0},mx:{value:X(n-1)},ma:{value:0},con:{value:cons},ca:{value:0},fz:{value:0}};
const VS=`attribute float top;varying float d,x,h;uniform float zz,g,k;void main(){float e=clamp(g*1.9-k*.9,0.,1.);e=1.-pow(1.-e,3.);h=top*e;x=position.x;float y=position.y>0.?h:-7.;d=h-y;gl_Position=projectionMatrix*modelViewMatrix*vec4(position.x,y,zz,1.);}`;
const FS=`varying float d,x,h;uniform float k,ai,mx,ma,ca,px,hot;uniform vec2 con[5];
void main(){vec2 G=vec2(dFdx(d),dFdy(d));float q=d/max(length(G),1e-5)/px;float w=mix(1.25,2.,hot);float ln=1.-smoothstep(w-.5,w+.6,q);
 float t=clamp((h+.9)/2.6,0.,1.);vec3 f=mix(vec3(.085,.20,.72),vec3(.045,.115,.47),k);f=mix(f,vec3(.03,.075,.34),smoothstep(0.,3.2,d));
 float c=0.;for(int i=0;i<5;i++)c+=smoothstep(con[i].x-.06,con[i].x+.06,x)*(1.-smoothstep(con[i].y-.06,con[i].y+.06,x));f*=1.-c*ca*.45;
 vec3 l=mix(vec3(.38,.53,1.),vec3(1.),pow(t,.8));l=mix(l,vec3(1.),hot);
 float m=exp(-pow((x-mx)/.045,2.))*ma,mg=exp(-pow((x-mx)/.5,2.))*ma;f+=vec3(.5,.6,1.)*mg*.10*exp(-d*.9);l=mix(l,vec3(1.,.83,.42),clamp(mg*1.3,0.,1.));f=mix(f,vec3(1.,.80,.36),m*.75*exp(-d*1.6));
 gl_FragColor=vec4(mix(f,l,ln),1.);}`;
const us=D.rows.map((r,i)=>{const p=[],t=[],ix=[];let last=0;const v=r.v.map(a=>a==null?last:last=a);for(let m=0;m<n;m++){for(const s of[1,0]){p.push(X(m),s,0);t.push(Y(v[m]))}if(m){const b=m*2;ix.push(b-2,b-1,b,b,b-1,b+1)}}
 const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(p,3));g.setAttribute('top',new T.Float32BufferAttribute(t,1));g.setIndex(ix);const u={...com,zz:{value:Z(i)},k:{value:i/(R-1)},ai:{value:r.ai?1:0},hot:{value:r.ai?1:0},px:{value:1}};
 const m=new T.Mesh(g,new T.ShaderMaterial({uniforms:u,vertexShader:VS,fragmentShader:FS,side:T.DoubleSide,extensions:{derivatives:true}}));m.frustumCulled=false;sc.add(m);return u});
const V=new T.Vector3(),cur={};let W=1,H=1,mob=false,tgt=null,first=true,grow=calm?1:0,t0=performance.now(),vis=true,dirty=true,ptr=[0,0],pp=[0,0],ma=0,ca=0;
const P={hero:m=>m?{p:[-9,9.6,24],t:[2.2,.2,0],s:[.5,.36],f:33,ma:0,ca:0}:{p:[-9.5,7.6,23.5],t:[.6,.5,0],s:[.57,.46],f:30,ma:0,ca:0},
 time:m=>m?{p:[-1,10.5,21],t:[1.2,0,0],s:[.5,.32],f:36,ma:1,ca:1}:{p:[1.5,9.6,20.5],t:[0,-.2,0],s:[.62,.46],f:31,ma:1,ca:1},
 now:m=>m?{p:[21.5,7.2,13],t:[8.6,.4,-.4],s:[.5,.3],f:32,ma:1,ca:0}:{p:[23.5,6.2,11.5],t:[8.2,.5,-.2],s:[.64,.5],f:30,ma:1,ca:0},
 ai:m=>m?{p:[1.5,3.4,12],t:[8.4,1.2,-5.4],s:[.55,.32],f:32,ma:0,ca:0}:{p:[-1.5,2.7,11],t:[7.4,1.5,-5.2],s:[.68,.52],f:32,ma:0,ca:0}};
if(matchMedia('(hover:hover)').matches)addEventListener('pointermove',e=>{ptr=[e.clientX/innerWidth-.5,e.clientY/innerHeight-.5]},{passive:true});
const mix=(a,b,u)=>a+(b-a)*u,arr=(a,b,u)=>a.map((v,i)=>mix(v,b[i],u));
function size(){W=view.clientWidth;H=view.clientHeight;mob=W<900;const pr=Math.min(devicePixelRatio||1,mob?2:1.75);rd.setPixelRatio(pr);rd.setSize(W,H,false);cam.aspect=W/H;us.forEach(u=>u.px.value=Math.max(1,pr*.85));dirty=true}
function frame(now){requestAnimationFrame(frame);if(!vis||!tgt)return;const dt=Math.min(.05,(now-t0)/1000);t0=now;const e=calm||first?1:1-Math.exp(-dt*4.6);
 pp[0]+=(ptr[0]-pp[0])*.05;pp[1]+=(ptr[1]-pp[1])*.05;if(calm&&!dirty)return;dirty=false;if(grow<1){g0=g0||now;grow=Math.min(1,(now-g0)/2400);dirty=true}
 if(first){Object.assign(cur,{p:[...tgt.p],t:[...tgt.t],s:[...tgt.s],f:tgt.f});first=false}else{cur.p=arr(cur.p,tgt.p,e);cur.t=arr(cur.t,tgt.t,e);cur.s=arr(cur.s,tgt.s,e);cur.f=mix(cur.f,tgt.f,e)}
 ma+=(tgt.ma-ma)*e;ca+=(tgt.ca-ca)*e;com.ma.value=ma;com.ca.value=ca;com.g.value=grow;com.mx.value+=(mxT-com.mx.value)*(calm?1:1-Math.exp(-dt*14));
 const w=mob?1:Math.max(1,1.5/(W/H));cam.fov=cur.f*Math.min(1.35,w);cam.position.set(cur.p[0]+(calm?0:pp[0]*1.1),cur.p[1]-(calm?0:pp[1]*.8),cur.p[2]);V.set(...cur.t);cam.lookAt(V);cam.setViewOffset(W,H,(.5-cur.s[0])*W,(.5-cur.s[1])*H,W,H);cam.updateMatrixWorld();rd.render(sc,cam);opt.onFrame&&opt.onFrame()}
let mxT=X(n-1),g0=0;
new IntersectionObserver(e=>{vis=e[0].isIntersecting;t0=performance.now()}).observe(view);addEventListener('resize',size);size();requestAnimationFrame(frame);
return{go(a,b,u){a=P[a](mob);b=P[b](mob);u=u*u*(3-2*u);tgt={p:arr(a.p,b.p,u),t:arr(a.t,b.t,u),s:arr(a.s,b.s,u),f:mix(a.f,b.f,u),ma:mix(a.ma,b.ma,u),ca:mix(a.ca,b.ca,u)};dirty=true},month(m){mxT=X(m);dirty=true},
 at(i,m,dy){const q=D.rows[i].v,v=m>=n-1?Math.max(...q.slice(-14)):q[m]||0;V.set(X(m),Y(v)+(dy||0),Z(i));V.project(cam);return[(V.x+1)/2*W,(1-V.y)/2*H]},axis(m){V.set(X(m),-1.25,Z(-.6));V.project(cam);return[(V.x+1)/2*W,(1-V.y)/2*H]},W:()=>W,mob:()=>mob}
}
