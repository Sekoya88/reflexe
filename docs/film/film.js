/* The film: one world, ten poses, and everything in between. A pose is plain numbers, so any two of them can be mixed.
   people: the checks of each one. fixed: for each side of the last scene, the sessions where the bug is gone. */
function Film(canvas,people,fixed){
const R=Renderer(canvas);if(!R)return null;
const N=10,W=2.4,H=.617,PITCH=2.82,FLAT=Math.PI/2,TILT=Math.asin(.42),AT=[6.9,3.1],BASE=1.5,OPEN=[3,2,1,0].map(k=>BASE+k*PITCH);
const mix=(a,b,k)=>typeof a==='number'?a+(b-a)*k:a.map((x,i)=>mix(x,b[i],k));
const clamp=(x,a=0,b=1)=>Math.min(b,Math.max(a,x)),part=(u,a,b)=>clamp((u-a)/(b-a));
const inout=u=>u<.5?8*u**4:1-8*(1-u)**4,out=u=>1-(1-u)**4,soft=u=>u*u*(3-2*u),inout2=u=>u<.5?2*u*u:1-2*(1-u)**2;
const bump=u=>u<=0||u>=1?0:Math.sin(Math.PI*u);

/* ---- materials: top, left face, right face */
const hex=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16)/255);
const M={ground:0,session:1,reflex:2,proof:3,past:4,onSession:5,onReflex:6,onProof:7,onPast:8,brick:9,white:10,stone:11,stoneDim:12,dim:13,
 reflexDim:14,dotSession:15,dotReflex:16,dotProof:17,dotPast:18,rod:19};
const BRICK=['#dd4a2f','#c8371e','#8e2412'];
const THEMES={
dark:{bg:'#171513',shade:[.36,.34,.33],pool:[.05,.045,.04],shadow:.92,occlusion:.62,ink:['#171513','#ffffff','#ffffff','#f1eee9'],
 m:[['#171513'],['#f1eee9','#cbc5bc','#a39c92'],BRICK,['#8d867c','#6a635b','#4c463f'],['#46403a','#35302b','#292420'],
 ['#57514a','#3b3631','#24211e'],['#ffffff','#f3d9d2','#d9a99e'],['#f1eee9','#cbc5bc','#a39c92'],['#d9d4cc','#b5aea4','#8d867c'],BRICK,
 ['#ffffff','#d9d4cc','#a39c92'],['#d9d3ca','#a79f94','#6f675e'],['#8a8278','#645d55','#443e38'],['#2b2723','#231f1c','#1e1b18'],
 ['#6b2a1d','#552016','#431810'],['#57514a'],['#ffd9d0'],['#e7e4df'],['#b8b1a7'],['#ff8a6e']]},
light:{bg:'#e7e4df',shade:[.6,.57,.55],pool:[.05,.05,.05],shadow:.62,occlusion:.42,ink:['#f1eee9','#ffffff','#ffffff','#171513'],
 m:[['#e7e4df'],['#3a3530','#171513','#000000'],BRICK,['#8d867c','#6a635b','#57514a'],['#f3f1ed','#d6d1c9','#bdb7ad'],
 ['#f1eee9','#cbc5bc','#a39c92'],['#ffffff','#f3d9d2','#d9a99e'],['#ffffff','#e3dfd8','#bdb7ad'],['#57514a','#3b3631','#24211e'],BRICK,
 ['#ffffff','#d9d4cc','#a39c92'],['#ffffff','#e0dbd3','#b7b0a5'],['#fbfaf8','#d2ccc2','#a29a8e'],['#dad5cd','#cbc5bc','#bdb7ad'],
 ['#e9b8ab','#dfa293','#cc8b7c'],['#b8b1a7'],['#ffd9d0'],['#e7e4df'],['#6a635b'],['#ff8a6e']]}};
let theme,palette,ink;
function setTheme(name){theme=THEMES[name];palette=new Float32Array(180);ink=theme.ink.map(hex);
 theme.m.forEach((t,i)=>[0,1,2].forEach(k=>palette.set(hex(t[k]??t[0]),i*9+k*3)))}

/* ---- cubes: one per check, six places to be. A tower is a count: the place of a cube in it is drawn at random */
const CELL=.2,FOOT=4,SIDE=13,TOWER=(FOOT+1.2)*CELL,total=people.reduce((n,p)=>n+p.checks.length,0);
let r0=7;const rand=()=>(r0=(r0*16807)%2147483647)/2147483647;
const shuffled=a=>{a=a.slice();for(let i=a.length;i>1;){const j=Math.floor(rand()*i--);[a[i],a[j]]=[a[j],a[i]]}return a};
const cells=[],slots=[];
for(let i=0;i<SIDE;i++)for(let j=0;j<SIDE;j++)cells.push([i,j]);
for(let i=0;i<FOOT;i++)for(let j=0;j<FOOT;j++)slots.push([i,j]);
cells.sort((a,b)=>a[0]+a[1]-b[0]-b[1]||Math.abs(a[0]-a[1])-Math.abs(b[0]-b[1]));
const L=n=>new Float32Array(total*n),lay={home:L(4),city:L(4),piles:L(4),line:L(4),tiles:L(4),fixed:L(4)},seed=L(4),lost=[[],[],[],[],[],[]],kept=[],towers=[];
const set=(a,i,x,y,z,s)=>{a[i*4]=x;a[i*4+1]=y;a[i*4+2]=z;a[i*4+3]=s};
const inL=()=>{for(;;){const x=rand()*N,y=rand()*N;if(y<W||x>N-W)return[x,y]}};
const HIGH=Math.ceil(people[0].checks.length/slots.length);
{let i=0;people.forEach(({agent,checks},s)=>{
 const n=checks.length,[gx,gy]=cells[s],ox=AT[0]+(gx-SIDE/2)*TOWER+CELL/2,oy=AT[1]+(gy-SIDE/2)*TOWER+CELL/2,floors=Math.ceil(n/slots.length);
 towers.push({n,agent,lost:checks.filter(Boolean).length,x:ox,y:oy,h:floors*CELL});
 shuffled(checks).forEach((why,k)=>{const f=Math.floor(k/slots.length),[a,b]=slots[k%slots.length],x=ox+(a+.5)*CELL,y=oy+(b+.5)*CELL,z=(f+.5)*CELL;
  const sunk=z-floors*CELL-.3,[hx,hy]=inL(),delay=clamp(f/HIGH*.8+rand()*.2);
  set(lay.home,i,hx,hy,BASE+1.5*PITCH+rand()*H,0);set(lay.city,i,x,y,z,CELL*.985);
  set(lay.piles,i,x,y,sunk,CELL*.985);set(lay.line,i,x,y,sunk,0);set(lay.tiles,i,x,y,sunk,0);set(lay.fixed,i,x,y,sunk,0);
  seed.set([delay,rand(),why?1:0,f/Math.max(1,floors-1)],i*4);(why?lost[why-1]:kept).push([delay,i]);i++})})}
[...lost,kept].forEach(f=>f.sort((a,b)=>a[0]-b[0]));

/* piles stand on a line that is horizontal on screen */
const PILE=.25,PF=6,GAP=2.5,piles=lost.map((f,k)=>{
 const c=(k-(lost.length-1)/2)*GAP/Math.SQRT2,x=AT[0]+c+.9,y=AT[1]-c+.9;
 f.forEach(([,i],j)=>{const q=j%(PF*PF),a=q%PF,b=Math.floor(q/PF),z=(Math.floor(j/(PF*PF))+.5)*PILE;
  set(lay.piles,i,x+(a-(PF-1)/2)*PILE,y+(b-(PF-1)/2)*PILE,z,PILE*.985)});
 return{n:f.length,x,y,h:Math.ceil(f.length/(PF*PF))*PILE}});

/* the last scene: one cube per session, four on a floor. The last tower is the one of Reflexe, and only its cubes are bricks */
const BLOCK=.8,APART=3.7,ends=fixed.map((n,k)=>{
 const from=k===fixed.length-1?lost[0]:kept.filter((_,j)=>j%fixed.length===k),c=(k-(fixed.length-1)/2)*APART/Math.SQRT2,x=AT[0]+c+.9,y=AT[1]-c+.9;
 for(let j=0;j<n;j++)set(lay.fixed,from[Math.floor(j*from.length/n)][1],x+(j%2-.5)*BLOCK,y+((j>>1)%2-.5)*BLOCK,((j>>2)+.5)*BLOCK,BLOCK*.985);
 return{x,y,h:Math.ceil(n/4)*BLOCK}});

/* the line that the agent reads, five pixels wide, nine high, two cubes thick, made of the checks that `tail` hid */
const FONT={n:'0,0,22,25,17,17,17,0,0',p:'0,0,30,17,17,17,30,16,16',m:'0,0,26,21,21,21,21,0,0',t:'8,8,30,8,8,9,6,0,0',
 e:'0,0,14,17,31,16,15,0,0',s:'0,0,15,16,14,1,30,0,0',i:'4,0,12,4,4,4,14,0,0',d:'1,1,13,19,17,17,15,0,0',
 f:'6,8,30,8,8,8,8,0,0',a:'0,0,14,1,15,17,15,0,0',l:'12,4,4,4,4,4,14,0,0','"':'10,10,0,0,0,0,0,0,0'};
const PIXEL=1.9,LINE='"npm test" failed',START=11,pixels=[],END=LINE.length*6;
[...LINE].forEach((ch,k)=>FONT[ch]?.split(',').forEach((bits,row)=>{for(let c=0;c<5;c++)if(bits>>(4-c)&1)pixels.push([k*6+c,row,2])}));
for(let c=0;c<5;c++)for(let row=-1;row<9;row++)pixels.push([END+c+.4,row,3]);
pixels.sort((a,b)=>a[0]-b[0]||a[1]-b[1]);
const LINE_W=START+(END+6)*PIXEL;
/* on screen: X right, D down. Back to the world by the same 45 degrees */
const world=(X,D)=>[(X+D)/Math.SQRT2,(D-X)/Math.SQRT2],D0=N/Math.SQRT2;
{const cubes=lost[0].slice().reverse(),spots=[];for(const[c,row,n]of pixels)for(let q=0;q<n;q++)spots.push([c,row,q]);
 cubes.forEach(([,i],k)=>{const last=pixels[pixels.length-1-(k-spots.length)%50],[c,row,q]=spots[k]??[last[0],last[1],3];
  const[x,y]=world(START+(c+.5)*PIXEL,D0+(row-3.9)*PIXEL);set(lay.line,i,x,y,(q+.5)*PIXEL,PIXEL*.985)})}
/* the brick layer, tiled: 36 cells along each arm, 9 across */
{const c=N/36,t=[];for(let a=0;a<36;a++)for(let b=0;b<36;b++)if(b<9||a>=27)t.push([a,b]);
 t.sort((p,q)=>Math.max(35-p[0],p[1])-Math.max(35-q[0],q[1]));
 lost[0].slice().reverse().forEach(([,i],k)=>{const[a,b]=t[k%t.length];set(lay.tiles,i,(a+.5)*c,(b+.5)*c*W/2.5,OPEN[1]+H/2,c*(k<t.length?1.002:.9))})}
for(const k in lay)R.layout(k,lay[k]);R.seed(seed);

/* ---- what stands on each plate: x, y, width, depth, height, base (heights in px at 50 px per unit), material */
const PX=1/45.4,on=(k,g,...q)=>({k,g,q}),SOCKETS=[[1.075,.95],[3.575,.95],[6.075,.95],[8.575,.95],[8.575,5.3]],G=M.brick;
const range=(n,f)=>Array.from({length:n},(_,i)=>f(i));
const THINGS=[...range(5,i=>on(0,0,.45,.35,1.25,1.15,4,i*9)),on(0,.15,3,.4,1.1,1.05,56,0),on(0,.3,5.65,.55,.8,.75,20,0),on(0,.45,7.95,.35,1.2,1.15,34,0),
 on(0,.6,8.1,4.9,1,.16,46,0),on(0,.65,8.1,5.35,1,.16,46,0),...SOCKETS.map(([x,y],i)=>on(1,i*.15,x-.575,y-.55,1.15,1.1,15,0)),
 ...range(4,i=>on(2,i*.04,.45+i*.32,.4,.16,1.05,34,0)),on(2,.15,2.5,.35,1.4,1.15,36,0),on(2,.2,2.75,.5,.45,.45,26,36),on(2,.3,5.35,.3,.34,.3,44,0),
 on(2,.3,5.35,1.75,.34,.3,44,0),on(2,.34,5.35,.3,.34,1.75,13,44),on(2,.45,7.85,.35,.52,1.15,46,0),on(2,.5,8.65,.35,.52,1.15,46,0),
 ...range(4,i=>on(2,.55+i*.03,7.95,3.9,1.15,1.15,9,i*13)),on(2,.7,7.75,7.55,.3,.34,50,0,G),on(2,.7,9.55,7.55,.3,.34,50,0,G),
 on(2,.74,7.75,7.55,2.1,.34,13,50,G),on(3,0,.6,.45,.16,1.05,42,0),on(3,.15,2.7,.4,.55,1.05,20,0),on(3,.18,3.45,.4,.55,1.05,44,0),
 ...range(3,i=>on(3,.28+i*.03,5.1+i*.62,.65,.42,.55,16,0)),on(3,.45,7.95,.35,1.2,1.15,42,0),...range(6,i=>on(3,.55+i*.025,7.9,3.75,1.25,1.3,7,i*10)),
 on(3,.72,8,7.5,1,.3,12,0),on(3,.75,8,8,1,.3,22,0),on(3,.78,8,8.5,1,.3,12,0)];
const LANE=1.95,FAR=9.35,DOTS=[];for(let x=.2;x<9.3;x+=.27)DOTS.push([x,LANE]);for(let y=2.15;y<9.9;y+=.27)DOTS.push([FAR,y]);

/* ---- journeys: layer, x, y, ms to get there, step of the text, share of brick on arrival */
const SIDEWAY=7.12,TURN_Y=3.4,END_Y=10.45,JOURNEYS={
day:[[0,.3,LANE,0,0,0],[0,6.07,LANE,1500,0,0],[0,FAR,LANE,900,1,0],[0,FAR,TURN_Y,420,1,0],[0,SIDEWAY,TURN_Y,560,2,0],[1,SIDEWAY,TURN_Y,560,2,0],
 [1,FAR,TURN_Y,560,2,0],[1,FAR,5.3,560,2,0],[1,FAR,5.3,900,2,1],[1,FAR,TURN_Y,500,3,1],[1,SIDEWAY,TURN_Y,560,3,1],[0,SIDEWAY,TURN_Y,560,3,1],
 [0,FAR,TURN_Y,560,3,1],[0,FAR,END_Y,1900,3,1],[3,FAR,END_Y,820,4,1],[3,FAR,5.3,1300,4,1]],
night:[[3,FAR,8,0,0,0],[3,FAR,LANE,1500,0,0],[3,-.75,LANE,2500,0,0],[2,-.75,LANE,640,1,0],[2,6.3,LANE,1850,1,0],[2,FAR,LANE,800,2,0],
 [2,FAR,6.4,1160,3,0],[2,FAR,6.4,900,3,0],[2,FAR,9.3,900,4,1],[2,FAR,END_Y,300,4,1],[1,FAR,END_Y,640,5,1],[1,FAR,LANE,2150,5,1],
 [1,6.07,LANE,860,5,1],[1,6.07,.95,380,5,1]]};
for(const n in JOURNEYS){let t=0;JOURNEYS[n]=JOURNEYS[n].map((w,i,a)=>({from:a[i-1]??w,to:w,start:t,end:t+=w[3]}));JOURNEYS[n].length_ms=t}
const REST=1500,CUBE=.36;
/* where a packet is: `t` in ms since it left */
function journey(name,t){const J=JOURNEYS[name],q=t%(J.length_ms+REST),w=J.find(w=>q<w.end)??J.at(-1),u=w.end>w.start?clamp((q-w.start)/(w.end-w.start)):1;
 return{from:w.from,to:w.to,u,hop:w.from[0]!==w.to[0],step:q>J.length_ms+REST*.72?-1:w.to[4],
  size:Math.min(out(part(q,0,260)),1-part(q,J.length_ms+REST*.6,J.length_ms+REST*.85))}}
function place({from:a,to:b,u,hop,size},Z){const e=hop?inout2(u):u,z=k=>Z[k]+H+CUBE+.02,still=!hop&&a[1]===b[1]&&a[2]===b[2];
 return{k:(hop?e:1)<.5?a[0]:b[0],x:mix(a[1],b[1],e),y:mix(a[2],b[2],e),z:mix(z(a[0]),z(b[0]),e)+(still&&a[5]!==b[5]?.35*bump(u):0),
  brick:soft(clamp(mix(a[5],b[5],u))),tall:hop?1+.35*bump(u):1,size}}

/* ---- poses */
const none=[0,0,0,0],one=[1,1,1,1],SHUT=[2.46,1.64,.82,0].map(z=>z+BASE+4);
const pose=o=>({at:[...AT,BASE+1.5*PITCH+.45],phi:TILT,spin:0,fit:[10.2,15.9],z:OPEN,up:0,arm:1,grow:one,say:one,dim:none,rods:1,fail:0,quiet:0,
 line:-.2,focus:[...AT,11.5,13],reach:2.6,far:[1.1,4.3,1,3.7],dots:1,pace:[1,0,0,0],...o});
const layer=k=>{const only=OPEN.map((_,i)=>+(i===k));
 return pose({at:[...AT,OPEN[k]+.95],fit:[9.6,9.4],z:OPEN.map((z,i)=>i<k?z+11:z),dim:only.map(x=>1-x),say:only,pace:only,grow:only,rods:0})};
const GONE={z:SHUT,up:34,grow:none,say:none,rods:0,dots:0},CITY={...GONE,at:[...AT,3.6],phi:.5,fit:[20.4,16.6],focus:[...AT,11.5,13],far:[40,60,40,60],reach:3.4};
const[lx,ly]=world((LINE_W-1.7)/2,D0);
const POSES=[pose({}),pose({...CITY,spin:.1}),pose({...CITY,spin:-.22,fail:1.25,quiet:1}),
 pose({...CITY,at:[AT[0]+.9,AT[1]+.9,1.9],phi:.44,fit:[16.6,9.6],focus:[...AT,12.5,13],fail:1.25,quiet:1,line:-.24}),
 pose({z:SHUT,grow:none,say:none,rods:0,dots:0,arm:0,at:[lx,ly,0],phi:FLAT,fit:[LINE_W+5,60],focus:[lx,ly,LINE_W/2+8,16],far:[5,10,4,8],fail:1.25,line:-.16}),
 pose({fail:1.25,line:0}),layer(1),pose({z:[10.4,6.1,3.7,1.5],dim:[0,0,1,0],grow:[1,1,0,1],say:[1,1,0,1],rods:0}),
 pose({at:[...AT,6.8],phi:Math.asin(.28),z:[24,11.1,6.3,1.5],rods:0,pace:none}),
 pose({...CITY,at:[AT[0]+.9,AT[1]+.9,3.4],phi:.44,fit:[16.6,11.4],focus:[...AT,12.5,13],fail:1.25,line:-.24})];
const CUBES=['home','city','city','piles','line','tiles',null,null,'home','fixed'];
/* when each part of a pose moves, inside a transition */
const DEFAULT={cam:[0,1],z:[0,1],up:[0,1],arm:[0,1],grow:[.45,1],say:[.6,1],cubes:[0,1],fail:[0,1]};
const RISE={say:[0,.14],grow:[0,.26],z:[.08,.42],up:[.34,1],cam:[.16,1],cubes:[.24,1],fail:[0,.2]};
const PLAN=[RISE,{},{},{up:[.55,1],arm:[0,.1]},
 {cam:[0,.82],z:[.3,.86],cubes:[.06,.94],arm:[.985,1],grow:[.84,1],say:[.86,1]},{grow:[0,1],say:[.1,.9]},{grow:[.1,.9]},{grow:[0,.5],say:[0,.5]},RISE];
const KEYS={cam:['phi','spin','fit','focus','reach','far','line'],z:['z','dim'],up:['up'],arm:['arm'],grow:['grow','rods','dots'],say:['say','pace'],fail:['fail','quiet']};
function between(i,u){const a=POSES[i],b=POSES[i+1];if(!b||u<=0)return{...a,cam:0,i,u:0};
 const plan={...DEFAULT,...PLAN[i]},s={i,u,at0:a.at,at1:b.at,fit0:a.fit,fit1:b.fit};
 for(const g in KEYS){const k=soft(part(u,...plan[g]));if(g==='cam')s.cam=k;for(const n of KEYS[g])s[n]=mix(a[n],b[n],k)}
 s.cubes=part(u,...plan.cubes);return s}

/* ---- opening: a flat prompt tilts and turns out to be a stack, and the text cursor lands in its gap */
const bezier=(a,b,c,d)=>x=>{if(x<=0)return 0;if(x>=1)return 1;let l=0,h=1;
 for(let i=0;i<24;i++){const m=(l+h)/2;3*a*m*(1-m)**2+3*c*m*m*(1-m)+m**3<x?l=m:h=m}return 3*b*l*(1-l)**2+3*d*l*l*(1-l)+l**3};
const CUE={lift:1500,dock:2360,end:3500},TURN=bezier(.6,0,.25,1),FLY=bezier(.42,0,.62,.82);
function opening(t){const a=POSES[0],k=TURN(part(t,CUE.lift-40,CUE.dock+140)),hit=bump(part(t,CUE.dock,CUE.dock+380)),mid=BASE+1.5*PITCH;
 return{...a,i:0,u:0,phi:mix(FLAT,TILT,k),at0:a.at,at1:a.at,fit0:[23,34],fit1:a.fit,cam:k,
  z:OPEN.map((z,i)=>mix(mid+(1.5-i)*.82,z,k)+hit*[.3,-.16,-.26,-.12][i]),arm:t<CUE.dock?0:Math.max(.002,out(part(t,CUE.dock,CUE.dock+480))),
  grow:OPEN.map((_,i)=>part(t,CUE.dock+60+i*50,CUE.dock+860+i*50)),dots:part(t,CUE.dock+200,CUE.dock+700),
  rods:out(part(t,CUE.dock+620,CUE.dock+980)),say:OPEN.map((_,i)=>part(t,CUE.dock+420+i*50,CUE.dock+800+i*50))}}
/* the cursor in flight. `from` is its box on screen: centre, width, height, in px */
function flight(t,c,from){if(t>=CUE.dock)return null;const u=part(t,CUE.lift,CUE.dock),k=FLY(u);
 return Z=>{const dock=[N-W/2,W/2,Z[1]+H/2],[ex,ey]=project(c,dock),m=1-k,s=c.scale,swing=Math.min(13*s,2.8*(canvas.clientWidth-ex-W/2*s));
  const X=m**3*from.x+3*m*m*k*(from.x+60)+3*m*k*k*(ex+swing)+k**3*ex,Y=m**3*from.y+3*m*m*k*(from.y-150)+3*m*k*k*(ey-2.2*s)+k**3*ey;
  const z=mix(dock[2]+9,dock[2],soft(part(k,.64,.87))),w=pick(c,X,Y,z),fast=1+.16*bump(k);
  return[w[0],w[1],z,mix(from.w/2/s,W/2,k)*fast,mix(from.h/2/s,W/2,k),mix(.004,H/2,Math.min(1,k*2.2)),M.reflex,M.reflex,0,
   -Math.PI/4*(1-soft(part(u,.12,.94))),.16*part(k,.6,1)]}}

/* zoom at a constant rate, and pan so that the point aimed at stays on its line */
function camera(s,view){const size=f=>Math.min(view.w/f[0],view.h/f[1]),rest={phi:s.phi,theta:Math.PI/4+s.spin,ax:view.x,ay:view.y};
 if(!s.at0)return{scale:size(s.fit),at:s.at,...rest};
 const a=size(s.fit0),b=size(s.fit1),scale=a*(b/a)**s.cam,k=Math.abs(1/a-1/b)<1e-5?s.cam:(1/a-1/scale)/(1/a-1/b);return{scale,at:mix(s.at0,s.at1,k),...rest}}
function project(c,[x,y,z]){const C=Math.cos(c.theta),S=Math.sin(c.theta),X=x-c.at[0],Y=y-c.at[1];
 return[c.ax+c.scale*(C*X-S*Y),c.ay+c.scale*((S*X+C*Y)*Math.sin(c.phi)-(z-c.at[2])*Math.cos(c.phi))]}
/* the point of height z that a screen position shows */
function pick(c,sx,sy,z){const C=Math.cos(c.theta),S=Math.sin(c.theta),X=(sx-c.ax)/c.scale;
 const D=((sy-c.ay)/c.scale+(z-c.at[2])*Math.cos(c.phi))/Math.sin(c.phi);return[c.at[0]+C*X+S*D,c.at[1]-S*X+C*D]}
function plate(k,z,arm,m,m2,q){if(k===1&&arm<=0)return;const a=(N-W)*arm,h=H/2,y=z+h,rim=k===1?.16:k===0?-.1:.12;
 R.box(N-W/2,W/2,y,W/2,W/2,h,m,m2,q,0,rim,arm>0?9:0);
 if(a>0){R.box(N-W-a/2,W/2,y,a/2,W/2,h,m,m2,q,0,rim,2);R.box(N-W/2,W+a/2,y,W/2,a/2,h,m,m2,q,0,rim,4)}}
const PLATE=[1,2,3,4],ON=[5,6,7,8],DOT=[15,16,17,18];
/* everything but the cubes. extra: the flying block, as a box */
function compose(s,{packet,extra,hover=none,mark}={}){R.count=0;R.box(AT[0],AT[1],-.1,400,400,.1,0,0,0,0,0,0,1);
 const Z=s.z.map((z,k)=>z+s.up+hover[k]*.34),along=(x,y)=>y>LANE+.2?FAR+y-LANE:x,p=packet?place(packet,Z):null,at=p?along(p.x,p.y):0;
 for(let k=3;k>=0;k--){plate(k,Z[k],k===1?s.arm:1,PLATE[k],k===1?M.reflexDim:M.dim,s.dim[k]);const top=Z[k]+H,g=s.grow[k];
  if(s.dots>0&&g>0&&(k!==1||s.arm>=1))for(const[x,y]of DOTS){const d=at-along(x,y),lit=p&&k===p.k&&d>-.2?clamp(1-d/2.6)*p.size:0,r=(.052+.035*lit)*g*s.dots;
   R.box(x,y,top,r,r,.012+.03*lit,DOT[k],k===1?M.white:M.brick,lit,0,0)}}
 for(const{k,g,q:[x,y,w,d,h,z,m]}of THINGS){const v=out(clamp(s.grow[k]*1.8-g*.8));if(v<=0||(k===1&&s.arm<1))continue;
  R.box(x+w/2,y+d/2,Z[k]+H+z*PX*v+h*PX*v/2,w/2,d/2,h*PX*v/2,m??ON[k],m??ON[k],0,0,m?.16:.1)}
 if(s.rods>0)for(const[x,y]of SOCKETS){const a=Z[1]+H+15*PX,b=Z[0];if(b>a)R.box(x,y+.42,a+(b-a)*s.rods/2,.017,.017,(b-a)*s.rods/2,M.rod,M.rod,0,0,0)}
 if(p)R.box(p.x,p.y,p.z,CUBE*p.size,CUBE*p.size,CUBE*p.size*p.tall,p.k===0?M.onSession:M.white,M.brick,p.brick,0,.2);
 if(mark)R.box(...mark);if(extra)R.box(...extra(Z));return Z}

const NAMES=['Session','Reflexe','Proof','Past'],PACE=['nothing changes here','about 1 ms per command','in a sealed copy','read only'];
const ROLES=['the agent, the shell, its output','reads the codes of each pipe','replays old commands, then asks','your sessions, on your disk'];
function words(s,Z){const o=[],up=[0,0,1];for(let k=0;k<4;k++){const a=s.say[k];if(a<=0||(k===1&&s.arm<1))continue;const c=ink[k],z=Z[k]+.17;
 o.push({text:NAMES[k],at:[N+.004,N-.32,z-.01],u:[0,-1,0],v:up,size:.43,ink:[...c,a]},
  {text:ROLES[k],at:[N+.004,.34,z+.03],u:[0,-1,0],v:up,size:.315,right:true,ink:[...c,a*.92]},
  {text:PACE[k],at:[.3,W+.004,z+.02],u:[1,0,0],v:up,size:.33,ink:[...c,a*s.pace[k]*.92]})}return o}
const STRINGS=[...NAMES.map(t=>[t,800]),...ROLES.map(t=>[t,500]),...PACE.map(t=>[t,500])];
/* from the eighth scene to the ninth, the cubes leave home as they do from the first to the second: k is the same */
function cubes(s){const i=s.i,k=i%8,a=CUBES[i],b=CUBES[i+1]??a;if(!a||(k===0&&s.u<=0)||i===5)return null;const t=s.u>0?s.cubes:0;if(i===4&&t>=1)return null;
 return{a,b:s.u>0?b:a,t,spread:[1.1,0,1.2,-1.6,-1.1][k],lift:[.05,0,.42,.3,.12][k],turns:[1,0,1,1,1][k],
  shape:[i===4?-Math.PI/4:0,i===3?-Math.PI/4:0,1,i===4?H/(N/36):1],fail:s.fail,dim:s.quiet,line:s.line}}
return{R,M,mix,part,bump,inout,clamp,setTheme,project,pick,between,camera,compose,words,cubes,opening,flight,journey,CUE,towers,piles,ends,CELL,FOOT,
 STRINGS,N,W,H,FLAT,PX,pixels,get theme(){return theme},get palette(){return palette}}}
