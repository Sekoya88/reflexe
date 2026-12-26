/* A box renderer in plain WebGL2: one key light with contact-hardening shadows, occlusion from a blurred height map, and text engraved
   on walls. Everything on screen is a box, so 3,907 cubes and one plate go through the same shading. */
function Renderer(canvas){
const gl=canvas.getContext('webgl2',{alpha:false,antialias:true,powerPreference:'high-performance'});if(!gl)return null;
const SHADOW=2048,TOP=256,STRIDE=16,OBJECTS_MAX=900,DEPTH=60;
const LIGHT=(v=>v.map(x=>x/Math.hypot(...v)))([-.46,.3,1]);

const HEAD='#version 300 es\nprecision highp float;precision highp int;\n';
const VARY=q=>`${q} vec3 vW,vL;flat ${q} vec3 vN,vF,vH,vC;flat ${q} vec4 vE;flat ${q} vec2 vX;`;
const VERTEX=HEAD+`layout(location=0) in vec3 aP;layout(location=1) in vec3 aN;uniform mat4 uVP;uniform vec3 uMat[60];${VARY('out')}
vec3 tone(int m,vec3 n){vec3 p=max(n,0.),q=max(-n,0.);p*=p;q*=q;return uMat[m*3]*p.z+uMat[m*3+1]*(p.y+q.x)+uMat[m*3+2]*(p.x+q.y+q.z);}`;
const OBJECT=VERTEX+`layout(location=2) in vec3 iC;layout(location=3) in vec3 iH;layout(location=4) in vec4 iM;
layout(location=5) in vec4 iE;layout(location=6) in vec2 iX;
void main(){float c=cos(iM.w),s=sin(iM.w);mat3 r=mat3(c,s,0,-s,c,0,0,0,1);
vL=aP*iH;vH=iH;vF=aN;vN=r*aN;vW=iC+r*vL;vE=iE;vX=iX;
vC=mix(tone(int(iM.x),vN),tone(int(iM.y),vN),iM.z);gl_Position=uVP*vec4(vW,1);}`;
/* A cube travels from layout A to layout B: its own delay, an arc, and whole turns so that it lands square. */
const CUBE=VERTEX+`layout(location=2) in vec4 iA;layout(location=3) in vec4 iB;layout(location=4) in vec4 iS;
uniform vec4 uMove,uShape,uFail;uniform vec2 uLine;
void main(){float wait=uMove.y<0.?1.-iS.x:iS.x,run=abs(uMove.y),u=clamp(uMove.x*(1.+run)-wait*run,0.,1.);
float e=u*u*u*(u*(u*6.-15.)+10.),away=distance(iA.xyz,iB.xyz),size=mix(iA.w,iB.w,e);
if(size<.001){gl_Position=vec4(2,2,2,1);return;}
float a=away>.6?uMove.w*6.28318*(iS.y<.5?1.:2.)*e:0.,y=mix(uShape.x,uShape.y,e),c=cos(y),s=sin(y);
vec3 k=normalize(vec3(sin(iS.y*43.),cos(iS.y*71.),.5)),p;vH=vec3(size,size,size*mix(uShape.z,uShape.w,e))*.5;vL=aP*vH;
mat3 yaw=mat3(c,s,0,-s,c,0,0,0,1),K=mat3(0,k.z,-k.y,-k.z,0,k.x,k.y,-k.x,0),r=(mat3(1)+sin(a)*K+(1.-cos(a))*K*K)*yaw;
vF=aN;vN=r*aN;p=mix(iA.xyz,iB.xyz,e);p.z+=uMove.z*4.*e*(1.-e)*min(away,8.)*(.6+.8*iS.y);vW=p+r*vL;vE=vec4(0);vX=uLine;
float f=iS.z*smoothstep(0.,1.,(uFail.x*1.25-iS.w)*4.);
vC=mix(mix(tone(11,vN),tone(12,vN),uFail.y),tone(9,vN),f);gl_Position=uVP*vec4(vW,1);}`;
const HEIGHT=HEAD+VARY('in')+`uniform float uTall;out vec4 o;void main(){o=vec4(clamp(vW.z/uTall,0.,1.),vW.z>.01?1.:0.,0,1);}`;
const SHADE=HEAD+VARY('in')+`uniform highp sampler2DShadow uSoft;uniform highp sampler2D uRaw;uniform sampler2D uTop;uniform mat4 uSun;
uniform vec3 uLight,uShade,uPool;uniform vec4 uFocus,uLook,uFar;uniform float uDeep;uniform int uTaps;out vec4 o;
float noise(vec2 p){return fract(52.9829189*fract(dot(p,vec2(.06711056,.00583715))));}
vec2 spot(int i,int n,float turn){float r=sqrt((float(i)+.5)/float(n)),a=turn*6.28318+float(i)*2.39996;return vec2(cos(a),sin(a))*r;}
void main(){float facing=dot(vN,uLight),lit=1.,n=noise(gl_FragCoord.xy),unit=.5/uFocus.z;vec3 c=vC;
vec3 q=(uSun*vec4(vW+vN*.03,1)).xyz*.5+.5;vec2 rim=abs(q.xy-.5);
if(facing>.02&&uTaps>0&&max(rim.x,rim.y)<.497){float z=q.z-.0003,sum=0.,hit=0.;
 /* depth of the surface itself around this point */
 vec2 plane=(uSun*vec4(vN,0)).xy*uFocus.z*uFocus.z*2./(uDeep*max(facing,.2)),tap;
 for(int i=0;i<18;i++){tap=spot(i,18,n)*.5*unit;float d=texture(uRaw,q.xy+tap).r;
  if(d<z+dot(tap,plane)-.0003){sum+=d-dot(tap,plane);hit+=1.;}}
 if(hit>0.){float gap=(z-sum/hit)*uDeep,w=clamp(gap*.13,.016,.5)*unit,s=0.;
  for(int i=0;i<uTaps;i++){tap=spot(i,uTaps,n)*w;s+=texture(uSoft,vec3(q.xy+tap,z+dot(tap,plane)));}
  lit=mix(s/float(uTaps),1.,smoothstep(uFar.x,uFar.y,gap));}}
vec2 t=(vW.xy+vN.xy*.34-uFocus.xy)*unit+.5,top=texture(uTop,t).rg;
float over=top.r/max(top.g,.004)*uFocus.w-vW.z,close=top.g*(1.-exp(-max(over,0.)/uLook.z))*(1.-smoothstep(uFar.z,uFar.w,over));
if(any(lessThan(t,vec2(0)))||any(greaterThan(t,vec2(1))))close=0.;
if(vX.y>.5)c+=uPool*(1.-smoothstep(.15,1.,length((vW.xy-uFocus.xy)/uFocus.z)));
c=mix(c,c*uShade,clamp((1.-lit)*clamp(facing*1.6,0.,1.)*uLook.x+close*uLook.y,0.,1.));
vec3 d=vH-abs(vL)+abs(vF)*1e3;d.x+=(vL.x<0.?vE.x:vE.y)*1e3;d.y+=(vL.y<0.?vE.z:vE.w)*1e3;
float edge=1.-smoothstep(.35,1.35,min(d.x,min(d.y,d.z))*uLook.w);c+=vX.x>0.?edge*vX.x*(1.-c):edge*vX.x*c;
o=vec4(c+(n-.5)/170.,1);}`;
const FULL=HEAD+`out vec2 vT;void main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);vT=p;gl_Position=vec4(p*2.-1.,0,1);}`;
const BLUR=HEAD+`in vec2 vT;uniform sampler2D uSrc;uniform vec2 uStep;out vec4 o;void main(){vec2 s=vec2(0);float w=0.;
for(int i=-7;i<=7;i++){float k=exp(-float(i*i)/22.);s+=texture(uSrc,vT+uStep*float(i)).rg*k;w+=k;}o=vec4(s/w,0,1);}`;
const WORDS=HEAD+`layout(location=0) in vec3 aP;uniform mat4 uVP;uniform vec3 uO,uU,uV;uniform vec4 uRect;out vec2 vT;
void main(){vec2 q=aP.xy;vT=uRect.xy+uRect.zw*vec2(q.x,1.-q.y);gl_Position=uVP*vec4(uO+uU*q.x+uV*q.y,1);gl_Position.z-=.0004;}`;
const INK=HEAD+`in vec2 vT;uniform sampler2D uAtlas;uniform vec4 uInk;out vec4 o;
void main(){float a=texture(uAtlas,vT).a*uInk.a;if(a<.01)discard;o=vec4(uInk.rgb*a,a);}`;

function program(vs,fs){const p=gl.createProgram();
 for(const[t,s]of[[gl.VERTEX_SHADER,vs],[gl.FRAGMENT_SHADER,fs]]){const h=gl.createShader(t);gl.shaderSource(h,s);gl.compileShader(h);
  if(!gl.getShaderParameter(h,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(h));gl.attachShader(p,h)}
 gl.linkProgram(p);if(!gl.getProgramParameter(p,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(p));
 const u={};for(let i=0,n=gl.getProgramParameter(p,gl.ACTIVE_UNIFORMS);i<n;i++){
  const a=gl.getActiveUniform(p,i).name.replace('[0]','');u[a]=gl.getUniformLocation(p,a)}
 return{p,u}}
const PRG={objShade:program(OBJECT,SHADE),objDepth:program(OBJECT,HEIGHT),cubeShade:program(CUBE,SHADE),cubeDepth:program(CUBE,HEIGHT),
 blur:program(FULL,BLUR),words:program(WORDS,INK)};

/* geometry: 24 corners with a normal, 36 indices */
const V=[],I=[],SIDES=[[[0,0,1],[1,0,0],[0,1,0]],[[0,0,-1],[0,1,0],[1,0,0]],[[1,0,0],[0,1,0],[0,0,1]],[[-1,0,0],[0,0,1],[0,1,0]],
 [[0,1,0],[0,0,1],[1,0,0]],[[0,-1,0],[1,0,0],[0,0,1]]];
for(const[n,a,b]of SIDES){const o=V.length/6;for(const[i,j]of[[-1,-1],[1,-1],[1,1],[-1,1]])V.push(...n.map((x,k)=>x+a[k]*i+b[k]*j),...n);
 I.push(o,o+1,o+2,o,o+2,o+3)}
const buffer=(target,data,use=gl.STATIC_DRAW)=>{const b=gl.createBuffer();gl.bindBuffer(target,b);gl.bufferData(target,data,use);return b};
const corners=buffer(gl.ARRAY_BUFFER,new Float32Array(V)),indices=buffer(gl.ELEMENT_ARRAY_BUFFER,new Uint16Array(I));
function mesh(){const v=gl.createVertexArray();gl.bindVertexArray(v);gl.bindBuffer(gl.ARRAY_BUFFER,corners);
 for(const[l,o]of[[0,0],[1,12]]){gl.enableVertexAttribArray(l);gl.vertexAttribPointer(l,3,gl.FLOAT,false,24,o)}
 gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,indices);return v}
const attribute=(l,n,stride,off)=>{gl.enableVertexAttribArray(l);gl.vertexAttribPointer(l,n,gl.FLOAT,false,stride,off);gl.vertexAttribDivisor(l,1)};
const objects=new Float32Array(OBJECTS_MAX*STRIDE),objectVAO=mesh(),objectBuffer=buffer(gl.ARRAY_BUFFER,objects.byteLength,gl.DYNAMIC_DRAW);
let o=0;[[2,3],[3,3],[4,4],[5,4],[6,2]].forEach(([l,n])=>{attribute(l,n,STRIDE*4,o*4);o+=n});
const cubeVAO=mesh(),seeds=gl.createBuffer(),layouts={};let cubes=0;
const quadVAO=gl.createVertexArray();gl.bindVertexArray(quadVAO);buffer(gl.ARRAY_BUFFER,new Float32Array([0,0,0,1,0,0,0,1,0,1,1,0]));
gl.enableVertexAttribArray(0);gl.vertexAttribPointer(0,3,gl.FLOAT,false,0,0);
const emptyVAO=gl.createVertexArray();gl.bindVertexArray(null);

/* targets */
const WRAP=[[gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE],[gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE]];
function texture(w,h,inner,format,type,filter){const t=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,t);
 gl.texImage2D(gl.TEXTURE_2D,0,inner,w,h,0,format,type,null);
 for(const[k,v]of[[gl.TEXTURE_MIN_FILTER,filter],[gl.TEXTURE_MAG_FILTER,filter],...WRAP])gl.texParameteri(gl.TEXTURE_2D,k,v);return t}
const target=(point,t)=>{const f=gl.createFramebuffer();gl.bindFramebuffer(gl.FRAMEBUFFER,f);
 gl.framebufferTexture2D(gl.FRAMEBUFFER,point,gl.TEXTURE_2D,t,0);return f};
const sunDepth=texture(SHADOW,SHADOW,gl.DEPTH_COMPONENT24,gl.DEPTH_COMPONENT,gl.UNSIGNED_INT,gl.NEAREST),sunTarget=target(gl.DEPTH_ATTACHMENT,sunDepth);
gl.drawBuffers([gl.NONE]);gl.readBuffer(gl.NONE);
const tops=[0,1].map(()=>{const t=texture(TOP,TOP,gl.RGBA8,gl.RGBA,gl.UNSIGNED_BYTE,gl.LINEAR);return{t,f:target(gl.COLOR_ATTACHMENT0,t)}});
const topDepth=gl.createRenderbuffer();gl.bindRenderbuffer(gl.RENDERBUFFER,topDepth);gl.renderbufferStorage(gl.RENDERBUFFER,gl.DEPTH_COMPONENT16,TOP,TOP);
gl.bindFramebuffer(gl.FRAMEBUFFER,tops[0].f);gl.framebufferRenderbuffer(gl.FRAMEBUFFER,gl.DEPTH_ATTACHMENT,gl.RENDERBUFFER,topDepth);
gl.bindFramebuffer(gl.FRAMEBUFFER,null);
const compare=gl.createSampler();for(const[k,v]of[[gl.TEXTURE_COMPARE_MODE,gl.COMPARE_REF_TO_TEXTURE],[gl.TEXTURE_COMPARE_FUNC,gl.LEQUAL],
 [gl.TEXTURE_MIN_FILTER,gl.LINEAR],[gl.TEXTURE_MAG_FILTER,gl.LINEAR],...WRAP])gl.samplerParameteri(compare,k,v);

/* text: every string is drawn once in an atlas, then placed on a wall */
const atlas=gl.createTexture(),entries={};
function engrave(strings,font){const c=document.createElement('canvas'),g=c.getContext('2d'),F=88;c.width=2048;c.height=1024;let y=0,x=0;
 for(const[text,weight]of strings){g.font=`${weight} ${F}px ${font}`;const w=Math.ceil(g.measureText(text).width)+8;if(x+w>c.width){x=0;y+=112}
  g.fillText(text,x+4,y+84);entries[text]={rect:[x/c.width,y/c.height,w/c.width,112/c.height],w:w/F,h:112/F,base:28/F};x+=w+8}
 gl.bindTexture(gl.TEXTURE_2D,atlas);gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,false);
 gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,c);gl.generateMipmap(gl.TEXTURE_2D);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);
 const a=gl.getExtension('EXT_texture_filter_anisotropic');if(a)gl.texParameterf(gl.TEXTURE_2D,a.TEXTURE_MAX_ANISOTROPY_EXT,8)}

/* matrices, column by column */
function sunMatrix([x,y,r]){const D=Math.max(DEPTH,r),[a,b,c]=LIGHT,k=Math.hypot(a,b),U=[-b/k,a/k,0],W=[-c*U[1],c*U[0],a*U[1]-b*U[0]],at=[x,y,2];
 const dot=v=>v[0]*at[0]+v[1]*at[1]+v[2]*at[2];
 return new Float32Array([U[0]/r,W[0]/r,-a/D,0,U[1]/r,W[1]/r,-b/D,0,U[2]/r,W[2]/r,-c/D,0,-dot(U)/r,-dot(W)/r,dot(LIGHT)/D,1])}
const topMatrix=([x,y,r,tall])=>new Float32Array([1/r,0,0,0,0,1/r,0,0,0,0,-2/(tall*1.02),0,-x/r,-y/r,1,1]);
function viewMatrix({theta,phi,scale,at,ax,ay},w,h){const c=Math.cos(theta),s=Math.sin(theta),f=Math.sin(phi),g=Math.cos(phi);
 const X=c*at[0]-s*at[1],D=s*at[0]+c*at[1],i=2*scale/w,j=2*scale/h;
 return new Float32Array([i*c,-j*f*s,-g*s/DEPTH,0,-i*s,-j*f*c,-g*c/DEPTH,0,0,j*g,-f/DEPTH,0,
  2*(ax-scale*X)/w-1,1-2*(ay-scale*D*f+scale*at[2]*g)/h,(D*g+at[2]*f)/DEPTH,1])}

let quality=2,width=1,height=1,ratio=1;
return{count:0,engrave,
/* centre, half size, material pair and mix, yaw, rim light, open sides (no edge line where two boxes meet), ground flag */
box(x,y,z,a,b,c,m,m2=m,mix=0,yaw=0,rim=.1,e=0,ground=0){if(a<=.0005||b<=.0005||c<=.0005)return;const i=this.count++*STRIDE;
 if(this.count>OBJECTS_MAX)throw Error('too many objects');
 objects.set([x,y,z,a,b,c,m,m2,mix,yaw,e&1?1:0,e&2?1:0,e&4?1:0,e&8?1:0,rim,ground],i)},
layout(name,data){layouts[name]??=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,layouts[name]);gl.bufferData(gl.ARRAY_BUFFER,data,gl.STATIC_DRAW);
 cubes=data.length/4},
seed(data){gl.bindBuffer(gl.ARRAY_BUFFER,seeds);gl.bufferData(gl.ARRAY_BUFFER,data,gl.STATIC_DRAW);gl.bindVertexArray(cubeVAO);attribute(4,4,16,0);
 gl.bindVertexArray(null)},
resize(w,h,dpr){width=w;height=h;ratio=dpr;canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr)},
set quality(q){quality=q},get quality(){return quality},
render(f){const sun=sunMatrix(f.focus),view=viewMatrix(f.camera,width,height),c=f.cubes,count=this.count;
 gl.bindBuffer(gl.ARRAY_BUFFER,objectBuffer);gl.bufferSubData(gl.ARRAY_BUFFER,0,objects,0,count*STRIDE);
 if(c){gl.bindVertexArray(cubeVAO);gl.bindBuffer(gl.ARRAY_BUFFER,layouts[c.a]);attribute(2,4,16,0);gl.bindBuffer(gl.ARRAY_BUFFER,layouts[c.b]);attribute(3,4,16,0)}
 const draw=(kind,matrix)=>{for(const[name,vao,n]of[['obj',objectVAO,count],['cube',cubeVAO,c?cubes:0]]){if(!n)continue;
  const{p,u}=PRG[name+kind];gl.useProgram(p);gl.uniformMatrix4fv(u.uVP,false,matrix);if(u.uMat)gl.uniform3fv(u.uMat,f.palette);
  if(name==='cube'){gl.uniform4f(u.uMove,c.t,c.spread,c.lift,c.turns);gl.uniform4f(u.uShape,...c.shape);
   if(u.uFail)gl.uniform4f(u.uFail,c.fail,c.dim,0,0);if(u.uLine)gl.uniform2f(u.uLine,c.line,0)}
  if(u.uTall)gl.uniform1f(u.uTall,f.focus[3]);
  if(kind==='Shade'){gl.uniformMatrix4fv(u.uSun,false,sun);gl.uniform3fv(u.uLight,LIGHT);gl.uniform3fv(u.uShade,f.shade);gl.uniform3fv(u.uPool,f.pool);
   gl.uniform4f(u.uFocus,...f.focus);gl.uniform4f(u.uLook,f.shadow,f.occlusion,f.reach,f.camera.scale*ratio);gl.uniform4f(u.uFar,...f.far);
   gl.uniform1f(u.uDeep,2*Math.max(DEPTH,f.focus[2]));gl.uniform1i(u.uTaps,quality>1?30:quality>0?12:0);
   gl.uniform1i(u.uSoft,0);gl.uniform1i(u.uRaw,1);gl.uniform1i(u.uTop,2)}
  gl.bindVertexArray(vao);gl.drawElementsInstanced(gl.TRIANGLES,36,gl.UNSIGNED_SHORT,0,n)}};
 gl.enable(gl.DEPTH_TEST);gl.enable(gl.CULL_FACE);gl.frontFace(gl.CW);gl.disable(gl.BLEND); /* x and y both point down the screen, so the view is mirrored */
 if(quality>0){gl.bindFramebuffer(gl.FRAMEBUFFER,sunTarget);gl.viewport(0,0,SHADOW,SHADOW);gl.clear(gl.DEPTH_BUFFER_BIT);gl.enable(gl.POLYGON_OFFSET_FILL);
  gl.polygonOffset(1.5,3);gl.disable(gl.CULL_FACE);draw('Depth',sun);gl.disable(gl.POLYGON_OFFSET_FILL);gl.enable(gl.CULL_FACE)}
 gl.bindFramebuffer(gl.FRAMEBUFFER,tops[0].f);gl.viewport(0,0,TOP,TOP);gl.clearColor(0,0,0,1);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
 gl.disable(gl.CULL_FACE);draw('Depth',topMatrix(f.focus));gl.enable(gl.CULL_FACE);
 gl.disable(gl.DEPTH_TEST);gl.useProgram(PRG.blur.p);gl.bindVertexArray(emptyVAO);gl.activeTexture(gl.TEXTURE0);gl.uniform1i(PRG.blur.u.uSrc,0);
 for(const[to,from,x,y]of[[1,0,1,0],[0,1,0,1]]){gl.bindFramebuffer(gl.FRAMEBUFFER,tops[to].f);gl.bindTexture(gl.TEXTURE_2D,tops[from].t);
  gl.uniform2f(PRG.blur.u.uStep,x/TOP,y/TOP);gl.drawArrays(gl.TRIANGLES,0,3)}
 gl.bindFramebuffer(gl.FRAMEBUFFER,null);gl.viewport(0,0,canvas.width,canvas.height);gl.enable(gl.DEPTH_TEST);gl.clearColor(...f.background,1);
 gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
 gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,sunDepth);gl.bindSampler(0,compare);
 gl.activeTexture(gl.TEXTURE1);gl.bindTexture(gl.TEXTURE_2D,sunDepth);gl.activeTexture(gl.TEXTURE2);gl.bindTexture(gl.TEXTURE_2D,tops[0].t);
 draw('Shade',view);gl.bindSampler(0,null);
 if(f.words.length){const{p,u}=PRG.words;gl.useProgram(p);gl.uniformMatrix4fv(u.uVP,false,view);gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,atlas);
  gl.uniform1i(u.uAtlas,0);gl.bindVertexArray(quadVAO);gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA);gl.depthMask(false);gl.disable(gl.CULL_FACE);
  for(const w of f.words){const e=entries[w.text];if(!e||w.ink[3]<.01)continue;const k=w.size,n=w.right?-e.w*k:0,b=e.base*k;
   gl.uniform3f(u.uO,...[0,1,2].map(i=>w.at[i]+w.u[i]*n-w.v[i]*b));gl.uniform3f(u.uU,...w.u.map(x=>x*e.w*k));gl.uniform3f(u.uV,...w.v.map(x=>x*e.h*k));
   gl.uniform4f(u.uRect,...e.rect);gl.uniform4f(u.uInk,...w.ink);gl.drawArrays(gl.TRIANGLE_STRIP,0,4)}
  gl.depthMask(true)}
 gl.bindVertexArray(null)}}}
