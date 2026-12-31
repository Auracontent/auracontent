// « Le Chargeur » : un dessin par plan. u = temps depuis le début du plan ; c = { t, d, O, B, L, parle }.
import { cam, q, pas, aspire, tombe, clamp, lerp, seg, ss, back, eo } from '/outils.js';
import { W, H, INK, push, pop, translate, rotate, scale, reset, shape, fillOnly, stroke, ell, arc, spline, rr, rect, noodle, text, screenRect, dot } from '/toon.js';
import { eye, mouth, hand } from '/visage.js';
import { odette, basile, tourbillon, machine } from '/acteurs.js';
import { buanderie, bande } from '/decors.js';
const OR='#ffd23c',ROUGE='#d63a2f';
// ---- objets de l'épisode
const vis=(cx,cy,e,{look=[0,0],lid=.15,o=0,sm=0}={})=>{eye(cx-e*.55,cy,e*.34,e*.42,{look,lid,skin:'#fff',lw:4});eye(cx+e*.55,cy,e*.34,e*.42,{look,lid,skin:'#fff',lw:4});mouth(cx,cy+e*.95,e*.8,{o,sm,lw:4,teeth:false})};
const chargeur=(x,y,s=1,{face=null,couronne=0,rot=0,prongs=1}={})=>{push();translate(x,y);rotate(rot);scale(s);
 stroke(spline([[60,-40],[110,-34],[136,10],[112,60],[130,110]]),11);
 if(prongs){shape(rr(-34,18,16,48,3),{fill:'#b9bdc9',lw:5});shape(rr(18,18,16,48,3),{fill:'#b9bdc9',lw:5})}
 shape(rr(-62,-100,124,122,24),{fill:'#f4f4f8',lw:7,shade:()=>fillOnly(rect(20,-104,48,130),'rgba(0,0,0,.12)',{boil:.3})});
 if(face)vis(0,-62,60,face);
 if(couronne){shape(spline([[-46,-98],[-56,-156],[-28,-128],[0,-170],[28,-128],[56,-156],[46,-98]]),{fill:OR,lw:6});shape(ell(0,-110,46,8,16),{fill:'#e0a030',lw:4})}
 pop()};
const tel=(x,y,s=1,{pct='1 %',face=null,rot=0}={})=>{push();translate(x,y);rotate(rot);scale(s);
 shape(rr(-55,-100,110,200,16),{fill:'#2a2f3d',lw:6});shape(rr(-45,-86,90,172,8),{fill:'#eaf0f8',lw:4});
 shape(rr(14,-80,24,12,3),{fill:ROUGE,lw:3});
 if(face)vis(0,-30,56,face);
 text(pct,0,face?58:10,{font:'800 34px "Baloo 2"',fill:ROUGE,outlineW:0});pop()};
const telB=(B,bD,s=.62,pct='1 %')=>{tel(B.x+52+bD[0],B.y-378+bD[1]-48,s,{pct})};
const prise=(x,y,s=1)=>{push();translate(x,y);scale(s);shape(rr(-40,-40,80,80,12),{fill:'#f3efe0',lw:5});dot(-14,0,6,'#2a2233');dot(14,0,6,'#2a2233');pop()};
// ---- décors
const jungle=t=>{bande(-1500,-1500,5000,2400,'#bfe6c8');bande(-1500,300,5000,550,'#a5d6b2');bande(-1500,850,5000,1500,'#5d9a73');stroke([[-1500,850],[3500,850]],7);
 const C=['#e8392b','#4f8fe8','#ffd23c','#8a6bd6','#ff9d3c','#fff'];
 for(let i=-1;i<12;i++){const x=i*190+(i%3)*30,sw=Math.sin(t*1.2+i)*16,e=300+(i%4)*110;stroke(spline([[x,-300],[x+sw+40,e*.35],[x-30+sw,e*.7],[x+sw,e]]),12,{line:C[i%6]});shape(rr(x+sw-14,e,28,44,5),{fill:'#3a3340',lw:5})}
 for(const[x,c]of[[300,'#4f8fe8'],[1050,'#e8392b'],[1700,'#ffd23c'],[2300,'#8a6bd6']]){stroke(ell(x,960,150,28,30),13,{line:c});stroke(ell(x+60,1010,110,20,30),11,{line:'#3a3340'})}};
const plat=t=>{bande(-1500,-1500,5000,2400,'#7b6a74');bande(-1500,300,5000,550,'#6a5a63');bande(-1500,850,5000,1500,'#4a3b44');stroke([[-1500,850],[3500,850]],7);
 for(let i=-5;i<14;i++)stroke([[i*240-60,850],[i*300-420,1500]],5,{line:'#352a31'});
 shape(rr(620,150,560,90,10),{fill:'#d9c8b0',lw:7});text("SALLE D'ATTENTE",900,196,{font:'800 44px "Baloo 2"'});
 const fl=Math.floor(t*6)%9===0;shape(ell(450,150,50,16,20),{fill:fl?'#fff7c0':'#c9bfa0',lw:5});
 for(const[x,y,r,s]of[[560,820,1.45,.85],[880,850,-1.4,.8],[1190,830,1.5,.85],[1330,880,-1.3,.8],[1450,830,1.4,.8],[1600,850,-1.5,.8]])tel(x,y,s,{rot:r,face:{lid:.85,sm:-.7,look:[0,.4]}})};
const troneDec=t=>{bande(-1500,-1500,5000,2400,'#5a2d82');bande(-1500,250,5000,600,'#6e3a98');bande(-1500,850,5000,1500,'#2f1a4a');stroke([[-1500,850],[3500,850]],7);
 for(let i=-4;i<12;i++)for(const y of[320,470])prise(i*160+(y>400?80:0),y,.9);
 shape(rr(300,874,1200,120,10),{fill:'#c4303a',lw:6});stroke([[300,890],[1500,890]],5,{line:OR});
 shape(rr(1070,250,250,600,60),{fill:OR,lw:8,shade:()=>fillOnly(rect(1250,300,70,550),'#e0a030',{boil:.3})});shape(ell(1195,300,34,34,20),{fill:ROUGE,lw:6})};
const trone=(roi,t)=>{const r=roi||{};shape(rr(1040,745,310,105,14),{fill:'#c4303a',lw:7});};
const sujets=(t,k=1)=>{for(const[x,y,r]of[[890,940,-.1],[990,950,.08]])tel(x,y,.48,{rot:r,pct:'1 %',face:{lid:.7,sm:-.4,look:[.8,.2]}})};
const rideau=(u,x0)=>{};
// ---- les plans
export const PLANS={
manque(u,{t,d,O,B}){cam(945,600,lerp(1.42,1.5,u/d));buanderie(t);odette(O({look:[.5,.1]}));const P=B({x:725,look:[.8,.1],bD:[96,-90,20],nerv:.8,brow:1.3,sm:-.7});basile(P);telB(P,[96,-90])},
passage(u,{t,O,B}){const T=.28,on=u<T?0:Math.min(1.12,back(seg(u,T,T+.3),1.6)),p=u>T;cam(945,610,1.45,p&&u<T+.4?16*(1-seg(u,T,T+.4)):0,t);buanderie(t,{on:Math.min(1,on)});
 const bD=p&&u<1.5?[70,-120,20]:[22,110,12],P=B({x:p?660:700,nerv:p?1:.3,eyeS:p?1.25:1,pupil:3,look:[.8,.1],bD,bG:p&&u<1.5?[-70,-120,-20]:[-22,110,-12]});basile(P);if(p&&u<1.5)telB(P,bD);
 odette(O({x:1240,look:[.6,.2],bD:u<.5?[lerp(24,110,ss(seg(u,0,.25))),lerp(98,-90,ss(seg(u,0,.25))),20]:[24,98,18]}))},
viens(u,{t,O}){cam(1190,590,2.35);buanderie(t,{on:1});odette(O({look:[.5,0],lid:.55}))},
saut(u,{t,O,B}){cam(945,lerp(610,660,u),1.45+ss(seg(u,.3,1))*.5);buanderie(t,{on:1});let o={...O({x:lerp(1240,1150,ss(seg(u,0,.25))),look:[.6,.2]}),...pas(t,u<.25,16)};o=aspire(o,u,.25,.55,960,690);let b={...B({x:lerp(660,780,seg(u,.35,.6)),nerv:1,eyeS:1.25,pupil:3,look:[.8,.1]}),...pas(t,u>.35)};b=aspire(b,u,.6,.9,960,690);if(u<.9)basile(b);if(u<.55)odette(o)},
titre(u,{t}){screenRect('#5b2fd0');reset();tourbillon(W/2,H/2,1500,t*1.4,1);const k=back(clamp((q(u)+.09)/.22),2),n=back(clamp((q(u)-.18)/.25),2);push();translate(W/2,850);scale(Math.max(.01,k));rotate(-.04);text('LE',0,-150,{font:'400 170px "Titan One"',fill:OR,outlineW:38});text('CHARGEUR',0,20,{font:'400 140px "Titan One"',fill:'#fff',outlineW:38});pop();push();translate(W/2,1020);scale(Math.max(.01,n));text('une aventure de Mamie Odette',0,0,{font:'800 60px "Baloo 2"',fill:OR,outlineW:18});pop();chargeur(W/2+Math.sin(t*3)*60,1480,1.5,{rot:t*2.4})},
noeuds(u,{t,O,B}){cam(850,620,1.32);jungle(t);machine(500,830,.8,t,{on:u<1.3?1:0});
 const o=tombe(O({x:1010,y:985,face:1,look:[.7,0]}),q(u),.05,.4,500,690),b=tombe(B({x:760,y:985,look:[.8,0],eyeS:1.15,brow:1.4,nerv:.6,sm:-.8,bouche:1.3}),q(u),.2,.6,500,690);
 if(b){basile(b);if(u>.6){const k=Math.min(1,(u-.6)*3);for(const[a,c,x1,y1,x2,y2]of[[0,'#e8392b',-80,-500,90,-300],[1,'#4f8fe8',90,-480,-90,-280],[2,'#ffd23c',-90,-340,90,-180],[3,'#8a6bd6',-80,-120,80,-40]])shape(noodle([b.x+x1*k,b.y+y1*k],[b.x+x2*k,b.y+y2*k],a%2?50:-50,18,18),{fill:c,lw:6})}}if(o)odette(o)},
honte(u,{t,O}){cam(880,650,2.35);jungle(t);odette(O({x:880,y:985,face:1,look:[.3,.1],lid:.55,tete:.02}))},
defait(u,{t,O,B}){const k=ss(seg(u,.1,.8));cam(850,620,1.32);jungle(t);odette(O({x:1010,y:985,face:1,look:[-.3,0],lid:.5}));const b=B({x:760,y:985,lid:1,sm:.2,brow:.3,nerv:0});basile(b);
 for(const[a,c,x1,y1,x2,y2,fx]of[[0,'#e8392b',-80,-500,90,-300,260],[1,'#4f8fe8',90,-480,-90,-280,380],[2,'#ffd23c',-90,-340,90,-180,480],[3,'#8a6bd6',-80,-120,80,-40,560]]){const ex=lerp(x2,fx,k),ey=lerp(y2,-30,k),sx=lerp(x1,x1-60,k),sy=lerp(y1,-60,k);shape(noodle([b.x+sx,b.y+sy],[b.x+ex,b.y+ey],a%2?50:-50,18,18),{fill:c,lw:6});if(k>.7)vis(b.x+ex+(a%2?22:-22),b.y+ey-6,22,{look:[a%2?1:-1,.4],lid:.5,sm:-.3})}},
plat(u,{t,O,B}){cam(850,620,1.32);plat(t);machine(500,830,.8,t,{on:u<1.3?1:0});
 const o=tombe(O({x:1010,y:985,face:1,look:[.7,.2]}),q(u),.05,.4,500,690),b=tombe(B({x:760,y:985,look:[.9,.3],eyeS:1.15,brow:1.3,nerv:.5,sm:-.7}),q(u),.2,.6,500,690);if(b)basile(b);if(o)odette(o)},
mourant(u,{t,parle}){cam(1000,790,2.1);plat(t);tel(1000,940,1.5,{rot:-.2,pct:u%.8<.5?'1 %':'',face:{look:[.4,.5],lid:.7,sm:-.8,o:parle('MOURANT').o}})},
courant(u,{t,O}){cam(880,650,2.35);plat(t);odette(O({x:880,y:985,face:1,look:[.3,.1],lid:.5,tete:.02}))},
leroi(u,{t,parle}){cam(1000,790,2.1);plat(t);tel(1000,940,1.5,{rot:-.15,pct:'',face:{look:[1,.1],lid:.85,sm:-.8,o:parle('MOURANT').o}})},
royaume(u,{t,O,B,parle}){cam(850,620,1.2);troneDec(t);sujets(t);machine(480,830,.75,t,{on:u<1.3?1:0});chargeur(1190,735,1.15,{couronne:1,face:{look:[-.5,.1],lid:.3,sm:-.5,o:parle('ROI').o}});trone();
 const o=tombe(O({x:780,y:985,face:1,look:[.7,0]}),q(u),.05,.4,480,690),b=tombe(B({x:620,y:985,look:[.9,0],eyeS:1.2,brow:1.2,nerv:.6}),q(u),.2,.6,480,690);if(b)basile(b);if(o)odette(o)},
prete(u,{t,B}){cam(640,540,2.05);troneDec(t);const bD=[96,-60,20],P=B({x:600,y:1000,look:[.7,-.1],brow:1.5,eyeS:1.15,nerv:.5,sm:-.8,bD,bouche:1.2});basile(P)},
regne(u,{t,d,parle}){cam(1190,690,lerp(2.1,2.3,u/d));troneDec(t);chargeur(1190,735,1.15,{couronne:1,face:{look:[-.6,0],lid:.35,sm:-.6,o:parle('ROI').o}});trone()},
debranche(u,{t,d,parle}){cam(1190,690,lerp(2.3,2.5,u/d));troneDec(t);chargeur(1190,735,1.15,{couronne:1,face:{look:[-.3,.5],lid:.5,sm:-1,o:parle('ROI').o}});trone()},
un(u,{t,B}){cam(640,540,2.05);troneDec(t);const bD=[96,-110,20],P=B({x:600,y:1000,look:[.7,-.2],brow:1.7,eyeS:1.25,pupil:3,nerv:1,sm:-.9,bD,bouche:1.4});basile(P);telB(P,bD,.8)},
chuchote(u,{t,O,B}){const a=ss(seg(u,0,.55)),lean=ss(seg(u,.6,.95)),f=ss(seg(u,.8,1.5));cam(900,620,1.2);troneDec(t);sujets(t);
 const sh=u>.9?Math.sin(t*70)*4:0;chargeur(1190+sh,735,1.15,{couronne:1,face:{look:[-.7,.1],lid:lerp(.3,0,f),sm:lerp(-.5,-1,f),o:f>.4?.6:0}});trone();
 basile(B({x:640,y:985,look:[.9,0],brow:1,nerv:.4}));
 odette({...O({x:lerp(800,935,a),y:985,face:1,look:[.8,.1],lean:.22*lean}),...pas(t,u<.55,18)})},
fuite(u,{t,O,B}){const k=ss(seg(u,.15,.85)),x=lerp(1190,500,k),y=735-Math.abs(Math.sin(u*14))*90*(u>.15&&u<.85?1:0)+(u>.8?0:0),sc=1.15*(1-ss(seg(u,.78,.9))*.9);cam(850,620,1.2);troneDec(t);sujets(t);
 if(u<.2)shape(ell(1190,700,50,12,16),{fill:OR,lw:5});else shape(ell(1190+Math.sin(u*9)*20,724+(u-.2)*160,50,12,16),{fill:OR,lw:5,});
 basile(B({x:650,y:985,look:[.9,0],eyeS:1.2,brow:1.4,nerv:.8}));odette(O({x:990,y:985,face:1,look:[-.8,0],lid:.5}));
 trone();if(sc>.05)chargeur(x,y,sc,{face:{look:[-1,.1],lid:0,sm:-1,o:.8},rot:-.25*Math.sin(u*14)});machine(480,830,.75,t,{on:u>.15?1:0})},
retour(u,{t,O,B}){cam(850,610,1.4);buanderie(t);const bD=[96,-70,20],P=B({x:560,look:[.9,0],bD,sm:.5,brow:.9});prise(880,720,1.1);chargeur(880,730,.9,{prongs:0,couronne:1,face:{look:[-.8,.3],lid:.2,sm:-.6}});basile(P);telB(P,bD);
 stroke(spline([[880,810],[860,900],[760,560],[P.x+148,P.y-378+bD[1]]]),8);odette(O({x:1110,face:-1,look:[-.4,.1],lid:.5}))},
silence(u,{t,d,O}){cam(1100,620,lerp(1.9,2.1,ss(u/d)));buanderie(t);odette(O({x:1100,face:-1,look:u<.9?[-.6,-.1]:[-.2,0],lid:u>1?.62:.5,blink:0}))},
dit(u,{t,O}){cam(1100,620,2.1);buanderie(t);odette(O({x:1100,face:-1,look:[-.2,0],lid:.55,sm:.3}))},
faux(u,{t,B}){cam(640,540,2.0);buanderie(t);const bD=[96,-70,20],P=B({x:600,look:[.8,0],brow:1.6,eyeS:1.15,sm:-.9,bD,bouche:1.2});basile(P);telB(P,bD,.7,'100 %')},
chute(u,{t,d,O,B,L}){const f=L('e4'),sh=Math.sin(t*60)*2.5;cam(850,610,1.4);buanderie(t);const bD=[96,-70,20],P=B({x:560,look:[.9,.2],bD,sm:-.5,brow:1.4,eyeS:1.15,nerv:.3});prise(880,720,1.1);chargeur(880+sh,730,.9,{prongs:0,couronne:1,face:{look:[-.9,.5],lid:0,sm:-1}});basile(P);telB(P,bD,.62,'100 %');
 stroke(spline([[880,810],[860,900],[760,560],[P.x+148,P.y-378+bD[1]]]),8);odette(O({x:1110,face:-1,look:u<f-.2?[-.5,.1]:[-.1,0],lid:.55,sm:u>d-.5?.7:-.2}));if(u>.15)shape(spline([[930,650],[938,668],[930,676],[922,668]]),{fill:'#bfe9ff',lw:4})},
fin(u,{t}){screenRect('#2a1466');reset();tourbillon(W/2,800,620,t,1);chargeur(W/2+Math.sin(t*2)*26,900,2,{rot:t*1.6,couronne:1,face:{look:[0,0]}});push();translate(W/2,1400);scale(Math.max(.01,back(clamp((q(u)+.05)/.25),1.8)));text('À ta prochaine',0,-50,{font:'400 104px "Titan One"',fill:'#fff',outlineW:30});text('prise.',0,70,{font:'400 104px "Titan One"',fill:OR,outlineW:30});pop()}};
