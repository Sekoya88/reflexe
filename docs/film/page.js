/* The page: scrolling drives the film, a drag turns it, and the rest of the page only listens. */
const $=(s,r=document)=>r.querySelector(s),$$=(s,r=document)=>[...r.querySelectorAll(s)],root=document.documentElement;
const calm=matchMedia('(prefers-reduced-motion:reduce)'),dusk=matchMedia('(prefers-color-scheme:dark)');
const PILES=3,CLOSE=6,DAY=7,NIGHT=8,ENDS=9;

/* The five parts of the layer: name, role, then the line that leads to it (x, y, height in px), up or to the left, extra length. */
const PARTS=[['Pattern','is there a pipe?',1.075,.95,16,'up',21],['Judge','is it a check?',3.575,.95,16,'up',14],
 ['Keep','the whole output',6.075,.95,16,'up',7],['Read','each exit code',8.575,.95,16,'up',0],['Say','one line',8,5.3,10,'left',16]];
/* The counts of a scene are in its table. The film reads them there, and writes them above the piles. */
const counts=beat=>$$('.readers tr',beat).map(({cells:[many,who]})=>[+many.textContent,who.innerHTML]);

function film(){
const stage=$('.stage'),canvas=$('canvas',stage),beats=$$('.beat'),LAST=beats.length-1,hint=$('.hint'),pause=$('.pause'),h1=$('h1'),box=$('.film');
let F=null;try{F=Film(canvas,CHECKS,counts(beats[ENDS]).map(([many])=>many))}catch(e){console.error(e)}
if(!F){root.classList.add('flat');root.classList.remove('typo','fly');return}
const{clamp,mix,part,inout}=F,HOLD=.1,WIDE=960,scrolled=()=>parseFloat(getComputedStyle(stage).top)-box.getBoundingClientRect().top;

/* ---- size and theme */
let W=0,H=0,view,stops=[],dirty=true,ratio=Math.min(2,devicePixelRatio||1),background,spot=null;
if(innerWidth<WIDE)F.R.quality=1;
const hex=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16)/255);
function size(){W=stage.clientWidth;H=stage.clientHeight;
 if(innerWidth>=WIDE){const a=Math.max(W*.05,W/2-620)+470,b=W-Math.max(20,W/2-700);view={x:(a+b)/2,y:H*.5,w:b-a,h:H-58}}
 else view={x:W/2,y:H*.255,w:W-16,h:H*.5-34};
 hint.style.left=view.x+'px';F.R.resize(W,H,ratio);
 stops=beats.map(b=>[b.offsetTop,Math.max(b.offsetTop,b.offsetTop+b.offsetHeight-H)]);spot=null;dirty=true}
function paint(){F.setTheme(dusk.matches?'dark':'light');background=hex(F.theme.bg);dirty=true}
const sizes=new ResizeObserver(size);sizes.observe(stage);sizes.observe(box);
dusk.addEventListener('change',paint);paint();size();

/* ---- names beside the parts, counts above the piles */
const tags=$('.tags'),tip=document.createElement('div'),sets={};
const put=(cls,html)=>{const s=document.createElement('span');s.className=cls;s.innerHTML=html;return s};
const group=(i,items)=>{const g=document.createElement('div');items.forEach(q=>g.append(...q.nodes));sets[i]={g,items};tags.append(g)};
group(CLOSE,PARTS.map(([name,role,x,y,h,way,more])=>{const line=document.createElement('i'),text=put(way,`<b>${name}</b>${role}`);
 return{x,y,h,way,more,line,text,nodes:[line,text]}}));
for(const[i,feet]of[[PILES,F.piles],[ENDS,F.ends]])group(i,counts(beats[i]).map(([many,who],k)=>{
 const n=put('mid',`<b>${many}</b>`),t=put('mid',who);return{p:feet[k],n,t,nodes:[n,t]}}));
tip.className='tip';tags.append(tip);
const at=(el,x,y,more='')=>{el.style.transform=`translate(${x.toFixed(1)}px,${y.toFixed(1)}px)${more}`};
function names(i,cam,Z){
 if(i===PILES||i===ENDS){const[{p:o},{p:q}]=sets[i].items,wide=Math.min(i===ENDS?150:104,cam.scale*Math.hypot(q.x-o.x,q.y-o.y)-6);
  for(const{p,n,t}of sets[i].items){const[a,b]=F.project(cam,[p.x,p.y,p.h]),[c,d]=F.project(cam,[p.x+.8,p.y+.8,0]);
   at(n,a-52,b-46);t.style.width=wide+'px';at(t,c-wide/2,d+14)}return}
 const top=Z[1]+F.H;for(const{x,y,h,way,more,line,text}of sets[i].items){const[a,b]=F.project(cam,[x,y,top+h*F.PX]);
  if(way==='up'){const c=F.project(cam,[x,y,top+(104+more)*F.PX])[1];at(line,a,c,` scale(1.4,${Math.max(1,b-c).toFixed(1)})`);at(text,a+8,c-4)}
  else{const c=F.project(cam,[F.N-F.W,y,top+h*F.PX])[0]-14-more;at(line,c,b,` scale(${Math.max(1,a-c).toFixed(1)},1.4)`);at(text,c-8,b-12,' translateX(-100%)')}}}

/* ---- the scenes, as a stack of plates: where you are, and a way to jump */
const rail=document.createElement('div');rail.className='rail plates';rail.setAttribute('role','navigation');rail.setAttribute('aria-label','Scenes');
rail.innerHTML='<a><svg aria-hidden="true"><use href="#plate"/></svg><span></span></a>'.repeat(beats.length);stage.after(rail);
beats.forEach((b,k)=>{const a=rail.children[k];a.href='#'+b.id;a.lastChild.textContent=b.dataset.name});
let scene=-1;const here=n=>{if(n===scene)return;const[off,on]=[rail.children[scene],rail.children[scene=n]];
 off?.classList.remove('here');off?.removeAttribute('aria-current');on.classList.add('here');on.setAttribute('aria-current','true')};

/* ---- the opening: the text cursor of the title fixes a typo, then leaves the page */
const title={t:$('.lt'),w:$('.lw')},cursor=document.createElement('i');cursor.className='cur';
let opening=root.classList.contains('typo')&&scrollY<60?0:Infinity,from=null;
if(opening===Infinity)root.classList.remove('typo','fly');
function places(){const base=h1.getBoundingClientRect(),f=parseFloat(getComputedStyle(h1).fontSize),r=document.createRange(),words=cursor.previousSibling;
 const rel=q=>({l:q.left-base.left,r:q.right-base.left,m:(q.top+q.bottom)/2-base.top});
 r.setStart(words,words.length-1);r.setEnd(words,words.length);
 const e=rel(r.getBoundingClientRect()),a=rel(title.t.getBoundingClientRect()),b=rel(title.w.getBoundingClientRect());
 return{f,end:{l:e.r+f*.09,r:e.r+f*.6,m:e.m},typo:{l:Math.min(a.l,b.l)-f*.05,r:Math.max(a.r,b.r)+f*.05,m:a.m}}}
function act(t){spot??=places();const{f,end,typo}=spot,go=(a,b)=>inout(part(t,a,b)),hop=F.bump(part(t,900,1300)),k=go(900,1290);
 const l=mix(end.l,typo.l,go(560,820)),r=mix(end.r,typo.r,go(610,870)),m=mix(end.m,typo.m,go(560,840)),tall=f*(.98+.16*hop);
 cursor.style.transform=`translate(${l}px,${m-tall/2}px) scale(${(r-l)/100},${tall/100})`;cursor.style.opacity=t>240&&t<430?0:1;
 title.t.style.transform=`translate(${.882*(1-k)}em,${-.07*hop}em)`;title.w.style.transform=`translate(${-.371*(1-k)}em,${.07*hop}em)`;
 const b=h1.getBoundingClientRect(),s=stage.getBoundingClientRect();return{x:b.left-s.left+(l+r)/2,y:b.top-s.top+m,w:r-l,h:tall}}
function settle(){cursor.remove();title.t.style.transform=title.w.style.transform='';root.classList.remove('typo')}
if(opening===0)h1.append(cursor);

/* ---- springs: critically damped unless a throw gave it speed */
const spring=(x=0)=>({x,v:0}),step=(s,to,response,damping,dt)=>{const w=2*Math.PI/response;
 for(let n=Math.ceil(dt/.004),h=dt/n;n-->0;){s.v+=(w*w*(to-s.x)-2*damping*w*s.v)*h;s.x+=s.v*h}
 if(Math.abs(to-s.x)<1e-4&&Math.abs(s.v)<1e-3){s.x=to;s.v=0;return false}return true};
const place=spring(),turn=spring(),tilt=spring(),lift=[0,1,2,3].map(()=>spring());
const progress=y=>{for(let i=0;i<LAST;i++){if(y<=stops[i][1])return i;const n=stops[i+1][0];
 if(y<n){const u=(y-stops[i][1])/(n-stops[i][1]);return i+clamp((u-HOLD)/(1-2*HOLD))}}return LAST};
const rubber=(x,a,b)=>{const s=o=>o*.5/(1+o*1.1);return x>b?b+s(x-b):x<a?a-s(a-x):x};

/* ---- hands: a drag turns the scene, a pointer lifts a layer or names a tower */
let drag=null,mouse=null,over=-1,tower=null,used=false,now_cam=null,now_Z=null,flat=1;
const spinMax=.62,xy=e=>{const r=stage.getBoundingClientRect();return[e.clientX-r.left,e.clientY-r.top]};
stage.addEventListener('pointerdown',e=>{if(e.button||e.target===pause||!now_cam)return;
 drag={id:e.pointerId,x:e.clientX,y:e.clientY,turn:turn.x,tilt:tilt.x,far:0,past:[]};stage.setPointerCapture(e.pointerId)});
stage.addEventListener('pointermove',e=>{mouse=e.pointerType==='mouse'?xy(e):null;if(!drag||e.pointerId!==drag.id)return;
 const dx=e.clientX-drag.x,dy=e.clientY-drag.y;drag.far=Math.max(drag.far,Math.hypot(dx,dy));if(drag.far<5)return;stage.classList.add('held');
 turn.x=rubber(drag.turn-dx/430,-spinMax,spinMax);if(e.pointerType==='mouse')tilt.x=rubber(drag.tilt+dy/380,-.2,flat);
 drag.past.push([e.timeStamp,turn.x,tilt.x]);if(drag.past.length>5)drag.past.shift();turn.v=tilt.v=0;used=true;dirty=true});
const drop=e=>{if(!drag||e.pointerId!==drag.id)return;const p=drag.past,a=p[0],b=p.at(-1),t=a&&b?(b[0]-a[0])/1000:0;
 if(t>.004&&e.timeStamp-b[0]<80){turn.v=clamp((b[1]-a[1])/t,-9,9);tilt.v=clamp((b[2]-a[2])/t,-9,9)}
 if(e.type==='pointerup'&&drag.far<5&&over>=0)beats[[DAY,CLOSE,NIGHT,NIGHT][over]].scrollIntoView();drag=null;stage.classList.remove('held');dirty=true};
for(const n of['pointerup','pointercancel'])stage.addEventListener(n,drop);stage.addEventListener('pointerleave',()=>{mouse=null});
function layerAt([x,y]){for(let k=0;k<4;k++)if(now_Z[k]<18)for(let h=1;h>=0;h-=.25){const[a,b]=F.pick(now_cam,x,y,now_Z[k]+F.H*h);
 if(a>=0&&a<=F.N&&b>=0&&b<=F.N&&(b<=F.W||a>=F.N-F.W))return k}return-1}
function towerAt([x,y]){const s=F.FOOT*F.CELL;let best=null;for(const t of F.towers)for(let z=t.h;z>=0;z-=.2){const[a,b]=F.pick(now_cam,x,y,z);
 if(a>=t.x&&a<=t.x+s&&b>=t.y&&b<=t.y+s){const near=t.x+t.y+z*.9;if(!best||near>best.near)best={t,near};break}}return best?.t??null}

/* ---- loops */
let clock=0,paused=false,shown=0,stepOn=null,cutting=false;
pause.onclick=()=>{paused=!paused;pause.textContent=paused?'Play':'Pause'};
const LOOP={0:'day',[DAY]:'day',[NIGHT]:'night'},STILL={0:3000,[DAY]:2600,[NIGHT]:10900};
const lists={[DAY]:$$('.steps li',beats[DAY]),[NIGHT]:$$('.steps li',beats[NIGHT])};
const light=(i,n)=>{const key=i+':'+n;if(key===stepOn)return;stepOn=key;for(const k in lists)lists[k].forEach((l,j)=>l.classList.toggle('on',+k===i&&j===n))};

/* ---- slower machines get fewer pixels, then simpler shadows */
let slow=0,seen=0;
function pace(ms){if(++seen<12)return;slow=ms>25?slow+1:Math.max(0,slow-.5);if(slow<24)return;slow=0;seen=0;
 if(ratio>1){ratio=Math.max(1,ratio-.5);size()}else if(F.R.quality>0){F.R.quality--;dirty=true}}

let raf=0,last=0,visible=true,ready=false,rendered=false;
const wake=()=>{if(!raf&&visible&&!document.hidden){last=performance.now();rendered=false;raf=requestAnimationFrame(frame)}};
const rest=()=>{cancelAnimationFrame(raf);raf=0};
/* a jump of more than one shot fades out, moves and fades in */
const cut=to=>{if(cutting)return;cutting=true;stage.classList.add('cut');
 setTimeout(()=>{place.x=to(progress(scrolled()));place.v=0;cutting=false;dirty=true;stage.classList.remove('cut')},130)};
function frame(now){raf=requestAnimationFrame(frame);const ms=now-last,dt=clamp(ms/1000,.001,.05);last=now;if(rendered)pace(ms);
 const goal=progress(scrolled()),still=calm.matches;let busy=dirty,fly=null;dirty=false;
 if(opening<Infinity){if(ready)opening+=dt*1000*(goal>.02?5:1);busy=true;
  if(opening<F.CUE.lift)from=act(opening);
  else{if(cursor.isConnected){from=act(F.CUE.lift);settle()}if(opening<F.CUE.dock)fly=opening;
   if(opening>=F.CUE.end){opening=Infinity;clock=0;root.classList.remove('fly')}}}
 if(still){if(Math.round(goal)!==place.x)cut(Math.round)}
 else if(Math.abs(goal-place.x)>1.45)cut(x=>x);
 else if(opening===Infinity&&!cutting)busy=step(place,goal,.26,1,dt)||busy;
 const p=clamp(place.x,0,LAST),i=Math.min(LAST,Math.floor(p+1e-4)),u=p-i<2e-4?0:p-i,quiet=u===0&&opening===Infinity,near=Math.round(p);here(near);
 if(!drag){busy=step(turn,0,.62,.78,dt)||busy;busy=step(tilt,0,.62,.84,dt)||busy}
 const hands=mouse&&!drag&&now_cam&&quiet;over=hands&&(i===0||i===CLOSE-1||i>=DAY)?layerAt(mouse):-1;
 const t=hands&&(i===1||i===2)?towerAt(mouse):null;if(t!==tower){tower=t;busy=true}
 lift.forEach((s,k)=>{busy=step(s,k===over?1:0,.28,1,dt)||busy});stage.classList.toggle('over',over>=0);
 const loop=quiet?LOOP[i]:null;shown=clamp(shown+(loop&&!still?dt*6:-dt*9));if(loop&&!paused&&!still){clock+=dt*1000;busy=true}
 if(!loop&&shown<=0)clock=0;if(shown>0&&shown<1)busy=true;
 pause.hidden=!loop||still;hint.classList.toggle('on',quiet&&i===0&&!used&&!still);
 if(!busy)return void(rendered=false);
 /* draw */
 const s=opening<Infinity?F.opening(opening):F.between(i,u),cam=F.camera(s,view);flat=F.FLAT-cam.phi;cam.theta+=turn.x;
 cam.phi=clamp(cam.phi+tilt.x,.12,F.FLAT);now_cam=cam;
 let packet=null;if(LOOP[i]&&still)packet=F.journey(LOOP[i],STILL[i]);
 else if(shown>0&&LOOP[near]){packet=F.journey(LOOP[near],clock);packet.size*=shown}
 light(i,quiet&&packet&&lists[i]&&!still?packet.step:-1);
 const S=F.FOOT*F.CELL/2,mark=tower?[tower.x+S,tower.y+S,tower.h+.12,S,S,.05,F.M.session,F.M.session,0,0,.1]:null;
 const Z=now_Z=F.compose(s,{packet:packet?.size>.01?packet:null,extra:fly===null?null:F.flight(fly,cam,from),hover:lift.map(l=>l.x),mark});
 F.R.render({camera:cam,focus:s.focus,palette:F.palette,...F.theme,reach:s.reach,far:s.far,background,words:F.words(s,Z),cubes:F.cubes(s)});rendered=true;
 for(const k in sets){const on=quiet&&+k===i&&innerWidth>=(+k===CLOSE?560:1180);sets[k].g.classList.toggle('on',on);if(on)names(i,cam,Z)}
 tip.classList.toggle('on',!!tower);
 if(tower){tip.textContent=`${tower.agent}: ${tower.n} checks, ${tower.lost} lost`;const[x,y]=F.project(cam,[tower.x+S,tower.y+S,tower.h]);
  at(tip,clamp(x-80,8,W-230),Math.max(8,y-54))}}
new IntersectionObserver(([e])=>{visible=e.isIntersecting;visible?wake():rest()}).observe(stage);
document.addEventListener('visibilitychange',()=>document.hidden?rest():wake());
place.x=progress(scrolled());
const FACE='"Schibsted Grotesk"',letters=()=>{F.R.engrave(F.STRINGS,FACE+',system-ui,sans-serif');dirty=true};
const fonts=Promise.all([800,500].map(w=>document.fonts.load(`${w} 80px ${FACE}`)));
Promise.race([fonts,new Promise(r=>setTimeout(r,1500))]).then(()=>{letters();spot=null;ready=true;wake()});fonts.then(letters,()=>{});
wake()}
film();

$$('[data-copy]').forEach(b=>b.onclick=async()=>{const said=b.textContent;
 try{await navigator.clipboard.writeText($('pre',b.closest('.code')).dataset.text);b.textContent='Copied'}catch{b.textContent='Select it by hand'}
 setTimeout(()=>b.textContent=said,1600)});
