// Odette et Basile : personnages originaux de la chaîne, dessinés en code. Origine aux pieds, y vers le bas, face=1 regarde à droite.
import { clamp, hash, TAU, vnoise, lerp } from './lib.js';
import { INK, push, pop, translate, rotate, scale, shape, fillOnly, stroke, ell, arc, spline, rr, rect, noodle, quad, dot, text } from './toon.js';
import { eye, mouth, hand } from './visage.js';
const PEAU='#cf9468',PEAUs='#ab7049',CHEV='#b9a9d9',CHEVs='#927fbb',BIG='#ff6f91',BIGs='#d94a70';
export const HAB={or:['#f2b632','#cf9120','#fff3d0'],bleu:['#5b7fd6','#3d5cad','#dfe8ff']},PULL={corail:['#ff6b4a','#d64a2d'],bleu:['#4f8fe8','#3368b8']};
// une chaussette debout ou posée : base du motif de tout le film
export function chaussette(x,y,s,{rot=0,c='#f7f1e3',r='#e8392b',lw=6,face=null,t=0,lunettes=false,o=0}={}){push();translate(x,y);rotate(rot);scale(s);
 const P=spline([[-26,-150],[26,-150],[28,-60],[36,-34],[78,-20],[84,8],[60,24],[-6,22],[-30,-4],[-28,-70]]);
 shape(P,{fill:c,lw,shade:()=>{for(let k=0;k<4;k++)fillOnly(rect(-60,-134+k*28,170,13),r,{boil:.3});fillOnly(ell(74,6,24,26,16),r,{boil:.3});fillOnly(ell(-20,10,20,20,14),r,{boil:.3})}});
 shape(rr(-32,-160,64,22,8),{fill:c,lw});
 if(face){eye(-10,-104,15,17,{look:face.look||[0,0],lid:face.lid??.2,pupil:4,skin:c,lw:4});eye(18,-104,14,16,{look:face.look||[0,0],lid:face.lid??.2,pupil:4,skin:c,lw:4});mouth(5,-66,30,{o,sm:.8,lw:4,teeth:false});
  if(lunettes){for(const e of[-11,19])shape(rr(e-15,-116,29,20,7),{fill:'#1b1422',lw:4});stroke([[2,-110],[6,-110]],5)}}
 pop()}
export function panier(x,y,s=1,{plein=1}={}){push();translate(x,y);scale(s);if(plein){shape(spline([[-70,-60],[-50,-96],[-10,-84],[24,-104],[62,-80],[74,-56]]),{fill:'#fff',lw:6,shade:()=>fillOnly(ell(30,-70,40,20,14),'#9fd6e8',{boil:.3})})}
 shape([[-88,-62],[88,-62],[70,20],[-70,20]],{fill:'#e9a75a',lw:7,shade:()=>{for(let k=0;k<4;k++)fillOnly(rect(-100,-44+k*18,200,6),'#b97b35',{boil:.3})}});pop()}
export function odette(P){const f=P.face??1,H=HAB[P.robe||'or'];push();translate(P.x,P.y);scale((P.s??1)*f,(P.s??1)*(P.sq??1));const lL=P.lL||[0,0],lR=P.lR||[0,0];
 for(const[sx,l]of[[-1,lL],[1,lR]]){shape(noodle([sx*44,-80],[sx*46+l[0],-20+l[1]],0,42,38),{fill:'#d9b79a',lw:7});shape(spline([[sx*46+l[0]-34,l[1]],[sx*46+l[0]-30,l[1]-26],[sx*46+l[0]+12,l[1]-32],[sx*46+l[0]+48,l[1]-14],[sx*46+l[0]+46,l[1]]]),{fill:'#a83246',lw:7,shade:()=>{for(let k=0;k<4;k++)fillOnly(rect(sx*46+l[0]-30+k*22,l[1]-40,7,50),'#e8d06a',{boil:.3})}})}
 push();rotate(P.lean??0);
 const bras=(sh,a,tient)=>{const h=[sh[0]+a[0],sh[1]+a[1]];shape(noodle(sh,h,a[2]??16,54,40),{fill:H[0],lw:7});const g=Math.atan2(a[1],a[0]);if(tient==='chaussette')chaussette(h[0]+4,h[1]+90,.72,{rot:.05});if(tient==='tasse'){shape(rr(h[0]-10,h[1]-40,52,48,8),{fill:'#fff',lw:6});shape(ell(h[0]+16,h[1]-40,26,7,16),{fill:'#7b4a2d',lw:5})}hand(h[0],h[1],g,20,PEAU,{fist:!!tient})};
 bras([-78,-236],P.bG||[-26,96,-18],P.tG);
 shape(spline([[-52,-292],[-104,-240],[-124,-130],[-118,-62],[0,-50],[118,-62],[124,-130],[104,-240],[52,-292]]),{fill:H[0],lw:7,shade:()=>{fillOnly(spline([[60,-300],[140,-240],[150,-60],[70,-40],[92,-150]]),H[1],{boil:.4});for(let i=0;i<15;i++)dot(-96+(i%5)*48+(i/5|0)%2*22,-240+(i/5|0)*66,7,H[2])}});
 stroke([[0,-286],[4,-54]],5);for(let k=0;k<3;k++)dot(14,-236+k*60,6,INK);
 // tête large et basse
 push();translate(6,-352);rotate(P.tete??0);
 shape(ell(-8,-66,104,66,34),{fill:CHEV,lw:7,shade:()=>fillOnly(ell(50,-50,60,60,20),CHEVs,{boil:.3})});
 for(const[a,b,r]of[[-66,-104,-.4],[-4,-128,0],[58,-108,.4]]){push();translate(a,b);rotate(r);shape(rr(-30,-20,60,40,17),{fill:BIG,lw:6,shade:()=>{fillOnly(rect(-40,4,80,20),BIGs,{boil:.3})}});stroke([[-14,-18],[-14,18]],4);stroke([[10,-18],[10,18]],4);pop()}
 shape(spline([[-100,-30],[-70,-72],[0,-84],[72,-70],[102,-24],[96,30],[56,64],[0,72],[-58,64],[-98,30]]),{fill:PEAU,lw:7,shade:()=>{fillOnly(ell(74,40,50,46,20),PEAUs,{boil:.3});fillOnly(ell(-44,34,20,12,14),'#d9755f',{boil:.3})}});
 const lid=P.blink?1:P.lid??.5,lk=P.look||[0,0];eye(-6,-20,30,30,{lid,look:lk,skin:PEAU,pupil:4.6});eye(52,-20,26,28,{lid,look:lk,skin:PEAU,pupil:4.2});
 for(const e of[-6,52])stroke(arc(e,14,22,8,.4,2.7,8),4);
 const br=P.brow??0;stroke([[-38,-62-br*10],[20,-60+br*8]],8,{line:CHEVs});stroke([[32,-60+br*8],[80,-64-br*10]],8,{line:CHEVs});
 for(const[e,w]of[[-6,41],[54,36]])stroke([...arc(e,-18,w,40,0,TAU,26)],6,{line:'#7a1f3d'});stroke([[-47,-20],[-92,-30]],6,{line:'#7a1f3d'});   // demi-lunes au bout du nez
 shape(spline([[24,-8],[30,20],[52,28],[48,42],[24,40],[12,26]]),{fill:PEAU,lw:6});
 const m=P.m||{o:0};mouth(26,56,46,{o:m.o,w:.9,sm:P.sm??-.3,lw:6});pop();
 bras([80,-232],P.bD||[24,98,18],P.tD);pop();pop()}
export function basile(P){const f=P.face??1,U=PULL[P.pull||'corail'],n=P.nerv??0,t=P.t||0,j=n?(hash(Math.floor(t*12)*3.3)-.5)*7*n:0;push();translate(P.x+j,P.y);scale((P.s??1)*f,(P.s??1)*(P.sq??1));const lL=P.lL||[0,0],lR=P.lR||[0,0];
 for(const[sx,l]of[[-1,lL],[1,lR]]){shape(noodle([sx*22,-236],[sx*28+l[0],-24+l[1]],sx*-5,30,26),{fill:'#3e4a78',lw:7});const nu=sx<0;shape(spline([[sx*28+l[0]-22,l[1]],[sx*28+l[0]-18,l[1]-26],[sx*28+l[0]+12,l[1]-28],[sx*28+l[0]+50,l[1]-12],[sx*28+l[0]+48,l[1]]]),{fill:nu?'#c98d63':'#f7f1e3',lw:6,shade:nu?null:()=>{for(let k=0;k<4;k++)fillOnly(rect(sx*28+l[0]-22+k*19,l[1]-40,8,50),'#e8392b',{boil:.3})}});if(nu)for(let k=0;k<3;k++)stroke([[sx*28+l[0]+32+k*6,l[1]-13],[sx*28+l[0]+32+k*6,l[1]-5]],3)}
 push();translate(0,-230);rotate(P.lean??0);
 const bras=(sh,a,q)=>{const h=[sh[0]+a[0],sh[1]+a[1]];shape(noodle(sh,h,a[2]??12,32,26),{fill:U[0],lw:7});if(q==='chaussette')chaussette(h[0]+4,h[1]+80,.62,{rot:.08});hand(h[0],h[1],Math.atan2(a[1],a[0]),17,'#c98d63',{fist:!!q})};
 bras([-50,-150],P.bG||[-22,110,-12],P.tG);
 shape(spline([[-40,-182],[-62,-130],[-52,-20],[0,-6],[52,-20],[62,-130],[40,-182]]),{fill:U[0],lw:7,shade:()=>fillOnly(spline([[28,-190],[80,-130],[70,0],[22,0],[40,-90]]),U[1],{boil:.4})});
 shape(spline([[-32,-78],[32,-78],[44,-34],[-44,-34]]),{fill:U[1],lw:5});stroke([[-14,-172],[-16,-122]],4,{line:'#fff'});stroke([[14,-172],[16,-128]],4,{line:'#fff'});
 shape(noodle([0,-176],[2,-222],0,26,24),{fill:'#c98d63',lw:6});
 push();translate(4,-296);rotate(P.tete??0);
 shape(ell(-66,14,24,30,20),{fill:'#c98d63',lw:6,shade:()=>fillOnly(ell(-62,16,11,16,12),'#a56d47',{boil:.3})});shape(ell(78,14,18,26,20),{fill:'#c98d63',lw:6});
 shape(spline([[-60,-50],[0,-76],[64,-50],[74,10],[58,66],[8,96],[-44,66],[-64,10]]),{fill:'#c98d63',lw:7,shade:()=>fillOnly(ell(58,44,36,60,18),'#a56d47',{boil:.3})});
 const cur=[];for(let i=0;i<22;i++){const a=Math.PI*1.02+i/21*Math.PI*.98,k=i%2?1.2:.98;cur.push([4+Math.cos(a)*78*k,-34+Math.sin(a)*78*k])}shape(spline([...cur,[74,-26],[40,-44],[10,-34],[-24,-46],[-66,-24]]),{fill:'#3a2438',lw:7,shade:()=>fillOnly(ell(40,-90,40,30,16),'#5a3a56',{boil:.3})});
 const E=P.eyeS??1,lk=P.look||[0,0];eye(-16,2,27*E,31*E,{lid:P.blink?1:P.lid??0,look:lk,pupil:P.pupil??4.2,skin:'#c98d63'});eye(38,2,25*E,30*E,{lid:P.blink?1:P.lid??0,look:lk,pupil:P.pupil??4.2,skin:'#c98d63'});
 const b=P.brow??.5;stroke([[-42,-38+b*4],[4,-44-b*8]],7,{line:'#3a2438'});stroke([[22,-44-b*8],[64,-38+b*4]],7,{line:'#3a2438'});
 shape(spline([[10,20],[24,30],[14,42],[2,36]]),{fill:'#c98d63',lw:5});for(const[a,c]of[[-34,44],[-24,50],[50,46],[58,40]])dot(a,c,2.6,'#8a5636');
 const m=P.m||{o:0};mouth(12,66,(P.bouche??1)*38,{o:m.o,w:1,sm:P.sm??-.2,lw:5});
 if(n>.5)for(const[a,c]of[[-84,-40],[94,-30]]){const u=(t*1.2+a*.01+1)%1;shape(spline([[a,c-14+u*40],[a+8,c+4+u*40],[a,c+12+u*40],[a-8,c+4+u*40]]),{fill:'#bfe9ff',lw:4})}
 pop();bras([52,-148],P.bD||[22,110,12],P.tD);pop();pop()}
// l'agrafeuse du guichet
export function agrafe(x,y,s,t,{o=0,look=[0,0],lid=.4}={}){push();translate(x,y);scale(s);shape(spline([[-190,-40],[190,-40],[200,10],[-200,10]]),{fill:'#3b3f4c',lw:8});push();translate(-150,-60);rotate(-.12-o*.22);shape(spline([[-40,-90],[60,-150],[250,-140],[330,-90],[330,-40],[-40,-20]]),{fill:'#d8403a',lw:8,shade:()=>fillOnly(rect(-60,-66,420,60),'#a82a28',{boil:.3})});for(const e of[190,262])eye(e,-150,34,38,{look,lid,skin:'#d8403a',pupil:5});shape(rr(180,-216,46,14,6),{fill:INK,lw:4});shape(rr(244,-216,46,14,6),{fill:INK,lw:4});pop();shape([[150,-50],[176,-50],[172,-26],[156,-26]],{fill:'#cfd3dc',lw:5});pop()}
// réveil du monde Lundi
export function reveil(x,y,s,t,{crie=0}={}){push();translate(x+(crie?(hash(Math.floor(t*24))-.5)*16:0),y);scale(s);for(const a of[-60,60]){shape(noodle([a,-20],[a*1.2,40],0,22,16),{fill:'#59637a',lw:6});shape(ell(a*1.05,-262,52,40,24),{fill:'#b9c2d4',lw:7})}shape(ell(0,-130,140,136,50),{fill:'#59637a',lw:8});shape(ell(0,-130,110,106,44),{fill:'#e8ecf4',lw:6});eye(-38,-158,30,32,{look:[0,0],lid:crie?0:.4,skin:'#e8ecf4',pupil:4.5});eye(38,-158,30,32,{look:[0,0],lid:crie?0:.4,skin:'#e8ecf4',pupil:4.5});mouth(0,-98,80,{o:crie,w:1,sm:-.6,lw:6});pop()}
// la machine : le seul objet qui brille, tambour violet et cyan plein de mousse
export function tourbillon(cx,cy,R,t,k=1){if(k<=.01)return;R*=k;push();translate(cx,cy);shape(ell(0,0,R,R,50),{fill:'#5b2fd0',lw:7,shade:()=>{fillOnly(ell(0,0,R*.9,R*.9,40),'#7a4cf0',{boil:.3});for(let a=0;a<5;a++){const p=[],q=[];for(let j=0;j<=20;j++){const u=j/20,r=R*(1-u)*.97,g=a/5*TAU+u*3.4+t*3.4;p.push([Math.cos(g)*r,Math.sin(g)*r]);const h=g+.52*(1-u*.7);q.push([Math.cos(h)*r,Math.sin(h)*r])}fillOnly([...p,...q.reverse()],a%2?'#5ce1ff':'#b28bff',{boil:.4})}fillOnly(ell(0,0,R*.26,R*.26,20),'#f2fbff',{boil:.4})}});for(let i=0;i<14;i++){const a=hash(i)*TAU+t*(1+hash(i+3)),d=R*(.95+.35*((t*.7+hash(i+8))%1)),r=R*(.04+.05*hash(i+5));shape(ell(Math.cos(a)*d,Math.sin(a)*d,r,r,12),{fill:'rgba(225,250,255,.85)',lw:3})}pop()}
export function machine(x,y,s,t,{on=0,visage=null}={}){push();translate(x+(on?Math.sin(t*70)*3*on:0),y);scale(s);if(on)fillOnly(ell(0,-190,330*on,310*on,40),'rgba(120,200,255,.20)',{boil:.5});shape(rr(-165,-400,330,400,20),{fill:'#fbfaf6',lw:8,shade:()=>{fillOnly(rect(110,-420,80,440),'#d5d6de',{boil:.3});fillOnly(rect(-180,-420,360,74),'#cfe6ea',{boil:.3})}});stroke([[-165,-346],[165,-346]],6);shape(ell(-108,-374,18,18,18),{fill:'#ff6f91',lw:5});shape(rr(-60,-388,120,28,5),{fill:'#22304a',lw:5});text(on?'AILLEURS':'COTON 40',0,-373,{font:'400 27px "VT323"',fill:on?'#7ff0ff':'#8fb7c8'});for(const a of[92,126])dot(a,-374,8,a>100&&on?'#ff5a4a':INK);
 shape(ell(0,-180,134,134,50),{fill:'#c3c8d2',lw:8});if(on)tourbillon(0,-180,112,t,1);else{shape(ell(0,-180,108,108,44),{fill:'#2f4a68',lw:7,shade:()=>{if(visage)visage();fillOnly(ell(-40,-226,34,16,16),'rgba(255,255,255,.5)',{boil:.2})}})}pop()}
