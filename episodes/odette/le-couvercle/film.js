// « Le Couvercle » : un dessin par plan. u = temps depuis le début du plan ; c = { t, d, O, B, L, parle }.
import { cam, q, pas, aspire, tombe, clamp, lerp, seg, ss, back, eo } from '/outils.js';
import { W, H, INK, push, pop, translate, rotate, scale, reset, shape, fillOnly, stroke, ell, arc, spline, rr, rect, noodle, text, screenRect } from '/toon.js';
import { eye, mouth, hand } from '/visage.js';
import { odette, basile, panier, tourbillon, machine } from '/acteurs.js';
import { buanderie, bande } from '/decors.js';
const TASSE={tD:'tasse',bD:[30,40,40]};
const BLEU='#4f9be0',VERT='#4fc3a1',ORANGE='#ff9d3c',VIOLET='#8a6bd6';
// ---- objets de l'épisode
const tasse=(x,y,s=1)=>{push();translate(x,y);scale(s);shape(rr(-34,-62,68,62,14),{fill:'#fff',lw:6,shade:()=>fillOnly(rect(8,-66,40,70),'#dfe3ee',{boil:.3})});shape(ell(0,-60,30,8,16),{fill:'#a86a3c',lw:4});stroke(arc(34,-34,20,17,-1.5,1.5),6);pop()};
const vapeur=(x,y,t)=>{for(const k of[-1,0,1])stroke([[x+k*20,y],[x+k*20+8,y-26+Math.sin(t*4+k)*3],[x+k*20-6,y-52],[x+k*20+6,y-80]],4,{line:'#fff'})};
const vis=(cx,cy,e,c,{look=[0,0],lid=.15,o=0,sm=0}={})=>{eye(cx-e*.55,cy,e*.34,e*.42,{look,lid,skin:'#fff',lw:4});eye(cx+e*.55,cy,e*.34,e*.42,{look,lid,skin:'#fff',lw:4});mouth(cx,cy+e*.95,e*.8,{o,sm,lw:4,teeth:false})};
const boite=(x,y,w,h,c,{face=null,lc=null}={})=>{shape(rr(x-w/2,y-h,w,h,10),{fill:c,lw:6,shade:()=>fillOnly(rect(x+w/6,y-h-4,w/2,h+8),'rgba(0,0,0,.14)',{boil:.3})});if(lc)shape(rr(x-w/2-5,y-h-14,w+10,16,6),{fill:lc,lw:5});else shape(rr(x-w/2+6,y-h-4,w-12,10,5),{fill:'#2a2233',lw:5});if(face)vis(x,y-h*.58,Math.min(w,h)*.3,c,face)};
const boites=(x,y)=>{boite(x-34,y,120,74,VERT);boite(x+52,y,96,86,ORANGE);boite(x+8,y-74,110,66,VIOLET);boite(x-44,y-140,100,60,'#ff6f91')};
const couv=(x,y,r,c,{face=null,fondu=0,rot=0}={})=>{push();translate(x,y);rotate(rot);
 const P=fondu?spline([[-r,-r*.1],[-r*.72,-r*.92],[-r*.05,-r*.7],[r*.6,-r*1.02],[r*1.08,-r*.15],[r*.72,r*.95],[r*.12,r*.7],[-r*.55,r*1.12]]):ell(0,0,r,r,40);
 shape(P,{fill:c,lw:7,shade:()=>fillOnly(ell(r*.3,r*.35,r*.95,r*.95,30),'rgba(0,0,0,.14)',{boil:.3})});
 if(!fondu){shape(rr(-r*.17,-r*1.12,r*.34,r*.2,6),{fill:c,lw:5});stroke(arc(0,0,r*.82,r*.82,.5,2.6,16),4,{line:'rgba(255,255,255,.7)'})}
 if(face)vis(0,-r*.12,r*.42,c,face);pop()};
const coeur=(x,y,s,c)=>{push();translate(x,y);scale(s);shape(spline([[0,-34],[40,-74],[92,-40],[84,18],[0,92],[-84,18],[-92,-40],[-40,-74]]),{fill:c,lw:6});pop()};
const cloche=(x,y)=>{shape(spline([[x-30,y],[x-24,y-30],[x,y-40],[x+24,y-30],[x+30,y]]),{fill:'#ffd23c',lw:5});shape(ell(x,y-44,7,7,10),{fill:'#ffd23c',lw:4})};
const couvTop=(x,y,s=1)=>{push();translate(x,y);scale(s);shape(spline([[-130,-22],[-70,-54],[40,-58],[120,-36],[136,-8],[70,4],[-50,0],[-120,-4]]),{fill:'#9aa8c8',lw:7,shade:()=>fillOnly(rect(0,-70,160,80),'rgba(0,0,0,.14)',{boil:.3})});shape(ell(0,-26,78,13,24),{fill:'#7f8fb2',lw:4});pop()};
const gratin=(x,y,s=1)=>{push();translate(x,y);scale(s);shape(rr(-150,-52,300,52,16),{fill:'#f7f1e3',lw:6,shade:()=>fillOnly(rect(40,-56,120,60),'#ddd3bd',{boil:.3})});shape(ell(0,-52,142,16,30),{fill:'#e0a030',lw:5});shape(ell(-158,-34,16,12,10),{fill:'#f7f1e3',lw:5});shape(ell(158,-34,16,12,10),{fill:'#f7f1e3',lw:5});for(const k of[-70,-10,50])shape(ell(k,-54,16,5,10),{fill:'#b86f1c',lw:3});pop()};
const etiq=(x,y,s,rot=0)=>{push();translate(x,y);rotate(rot);shape(rr(-54,-20,108,40,4),{fill:'#fff',lw:5});text(s,0,0,{font:'800 26px "Baloo 2"'});pop()};
const objet=(k,x,y,s)=>{switch(k){
 case'tup':boite(x,y,110,70,'#7ad0f0',{lc:'#fff'});break;
 case'livre':shape(rr(x-50,y-30,100,30,3),{fill:'#d8403a',lw:5});shape(rr(x-44,y-60,88,30,3),{fill:'#4f8fe8',lw:5});shape(rr(x-52,y-88,104,28,3),{fill:'#ffd23c',lw:5});break;
 case'para':shape(spline([[x-70,y-110],[x-40,y-170],[x+40,y-170],[x+70,y-110],[x+34,y-124],[x,y-110],[x-34,y-124]]),{fill:'#3d5cad',lw:6});stroke([[x,y-112],[x,y-6],[x-16,y+2]],7);break;
 case'plante':shape(rr(x-40,y-60,80,60,6),{fill:'#c9764f',lw:6});for(const a of[-.7,0,.7]){push();translate(x,y-60);rotate(a);shape(ell(0,-50,18,50,14),{fill:'#4fbf6b',lw:5});pop()}break;
 case'perceuse':shape(rr(x-70,y-62,120,44,10),{fill:'#e8a21a',lw:6});shape(rr(x-18,y-22,40,60,8),{fill:'#c4801a',lw:6});stroke([[x+50,y-40],[x+96,y-40]],8);break;
 case'pot':shape(rr(x-50,y-84,100,84,8),{fill:'#d8403a',lw:6});shape(rr(x-56,y-96,112,18,6),{fill:'#b8302c',lw:5});break}};
// ---- décors
const salon=t=>{bande(-1500,-1500,5000,2400,'#f6c1d0');bande(-1500,330,5000,520,'#eaa3b8');bande(-1500,850,5000,1500,'#8a3355');stroke([[-1500,850],[3500,850]],7);for(let i=-3;i<12;i++)stroke([[i*260,850],[i*340-300,1500]],5,{line:'#6e2744'});
 stroke([[-300,90],[500,150],[1300,120],[2300,70]],5);[[40,120,'#ff3d7f'],[420,140,'#ff9db8'],[820,140,'#ff3d7f'],[1220,130,'#ff9db8'],[1620,100,'#ff3d7f']].forEach(([x,y,c],i)=>{push();translate(x,y+Math.sin(t*1.4+i)*4);rotate(Math.sin(t*1.4+i)*.05);scale(.5);shape(spline([[0,0],[40,-40],[92,-6],[84,52],[0,126],[-84,52],[-92,-6],[-40,-40]]),{fill:c,lw:8});pop()});
 coeur(900,380,1.8,'#ff3d7f');text('4 MIN',900,372,{font:'400 70px "Titan One"',fill:'#fff',outlineW:10})};
const table=(x,w)=>{shape([[x-w/2,872],[x+w/2,872],[x+w/2+16,1030],[x-w/2-16,1030]],{fill:'#fff3f6',lw:6,shade:()=>fillOnly(rect(x+w/6,860,w/2,200),'rgba(0,0,0,.08)',{boil:.3})});shape(rr(x-w/2-10,850,w+20,30,8),{fill:'#fff3f6',lw:6})};
const prete=t=>{bande(-1500,-1500,5000,2400,'#dcb985');bande(-1500,-100,5000,900,'#d2a975');bande(-1500,860,5000,1500,'#8b5e3c');stroke([[-1500,860],[3500,860]],7);for(let i=-5;i<14;i++)stroke([[i*240-60,860],[i*300-420,1500]],5,{line:'#6e4a2d'});
 for(const x of[-100,640,1380,2100])shape(rr(x,60,30,800,4),{fill:'#7a4f2d',lw:6});
 for(const y of[300,560,820])shape(rr(-300,y,2800,26,4),{fill:'#9a6a3c',lw:6});
 const ks=['tup','livre','para','plante','perceuse','pot'],noms=['Monique','Gérard','Les voisins','Cousin Éric','Fanny','Mme Roux'];
 for(let r=0;r<3;r++)for(let i=0;i<9;i++){const x=-180+i*260+(r%2)*110,k=ks[(i*2+r*3)%6];if(r===2&&i>=4&&i<=6)continue;objet(k,x,[300,560,820][r],1);etiq(x,[300,560,820][r]+60,noms[(i+r*2)%6],((i+r)%3-1)*.05)}};
const tribunal=t=>{bande(-1500,-1500,5000,2400,'#7a4a32');for(let i=-4;i<14;i++)bande(i*200,-100,100,960,'#6e412c');bande(-1500,860,5000,1500,'#3a2822');stroke([[-1500,860],[3500,860]],7);for(let i=-5;i<14;i++)stroke([[i*240-60,860],[i*300-420,1500]],5,{line:'#241915'});
 shape(rr(700,170,640,90,10),{fill:'#d9b15c',lw:7});text('TRIBUNAL DES COUVERCLES',1020,215,{font:'800 36px "Baloo 2"'})};
const juge=(x,y,r,P)=>{couv(x,y,r,'#e6e8ee',{face:{look:[-.4,.1],lid:.35,sm:-.5,...P}});push();translate(x,y);shape(ell(-r*1.02,r*.12,r*.3,r*.6,16),{fill:'#fff',lw:6});shape(ell(r*1.02,r*.12,r*.3,r*.6,16),{fill:'#fff',lw:6});shape(ell(0,-r*.86,r*.92,r*.36,24),{fill:'#fff',lw:6});pop()};
const banc=()=>{shape(rr(600,640,820,300,10),{fill:'#5a321f',lw:8,shade:()=>fillOnly(rect(600,640,820,40),'#7a4a2c',{boil:.3})})};
const micro=(x,y,w,h,t,{lid=null,o=0,ding=0}={})=>{push();translate(x,y);shape(rr(-w/2,-h,w,h,16),{fill:'#cfd3dc',lw:8,shade:()=>fillOnly(rect(w*.2,-h,w*.3,h),'#b6bac6',{boil:.3})});shape(rr(-w/2+14,-h+14,w*.64,h-28,10),{fill:'#2a2f3d',lw:6});
 shape(rr(w*.2,-h+22,w*.26,46,6),{fill:'#20301f',lw:5});text('04:00',w*.33,-h+45,{font:'400 34px "VT323"',fill:ding?'#ff5a4a':'#9be36a'});for(let k=0;k<3;k++)shape(ell(w*.33,-h+110+k*44,13,13,12),{fill:'#fff',lw:5});
 if(lid)couv(-w/2+14+w*.32,-h/2,Math.min(w*.3,h*.36),'#6aa8e8',{fondu:1,face:{look:[.1,.3],lid:.55,sm:-.7,o}});pop()};
const bureauSolo=()=>{};
// ---- les plans
export const PLANS={
manque(u,{t,d,O,B}){cam(945,600,lerp(1.42,1.5,u/d));buanderie(t);odette(O({...TASSE,look:[.5,.1]}));basile(B({x:725,look:[.8,.1],bD:[96,-90,20],nerv:.5,brow:1.2,sm:-.6}));boite(877,525,118,78,VERT,{lc:'#fff'});panier(600,985,.85,{plein:0});boites(600,935)},
passage(u,{t,O,B}){const T=.28,on=u<T?0:Math.min(1.12,back(seg(u,T,T+.3),1.6)),p=u>T;cam(945,610,1.45,p&&u<T+.4?16*(1-seg(u,T,T+.4)):0,t);buanderie(t,{on:Math.min(1,on)});
 basile(B({x:p?660:700,nerv:p?1:.3,eyeS:p?1.25:1,pupil:3,look:[.8,.1],bD:p&&u<1.5?[70,-120,20]:[22,110,12],bG:p&&u<1.5?[-70,-120,-20]:[-22,110,-12]}));odette(O({x:1240,look:[.6,.2],tD:'tasse',bD:u<.5?[lerp(24,110,ss(seg(u,0,.25))),lerp(98,-90,ss(seg(u,0,.25))),20]:[30,40,40]}))},
panier(u,{t,O}){cam(1190,590,2.35);buanderie(t,{on:1});odette(O({...TASSE,look:[.5,0],lid:.55}))},
saut(u,{t,O,B}){cam(945,lerp(610,660,u),1.45+ss(seg(u,.3,1))*.5);buanderie(t,{on:1});let o={...O({...TASSE,x:lerp(1240,1150,ss(seg(u,0,.25))),look:[.6,.2]}),...pas(t,u<.25,16)};o=aspire(o,u,.25,.55,960,690);let b={...B({x:lerp(660,780,seg(u,.35,.6)),nerv:1,eyeS:1.25,pupil:3,look:[.8,.1]}),...pas(t,u>.35)};b=aspire(b,u,.6,.9,960,690);if(u<.9)basile(b);if(u<.55)odette(o)},
titre(u,{t}){screenRect('#5b2fd0');reset();tourbillon(W/2,H/2,1500,t*1.4,1);const k=back(clamp((q(u)+.09)/.22),2),n=back(clamp((q(u)-.18)/.25),2);push();translate(W/2,850);scale(Math.max(.01,k));rotate(-.04);text('LE',0,-150,{font:'400 170px "Titan One"',fill:'#ffd23c',outlineW:38});text('COUVERCLE',0,20,{font:'400 140px "Titan One"',fill:'#fff',outlineW:38});pop();push();translate(W/2,1020);scale(Math.max(.01,n));text('une aventure de Mamie Odette',0,0,{font:'800 60px "Baloo 2"',fill:'#ffd23c',outlineW:18});pop();couv(W/2+Math.sin(t*3)*60,1430,120,BLEU,{rot:t*2.4})},
rencontres(u,{t,O,B}){cam(870,620,1.3);salon(t);table(1180,380);table(1640,380);boite(1090,850,100,78,VERT,{face:{look:[.8,0],sm:.7},lc:null});couv(1270,850-80,80,BLEU,{face:{look:[-.8,0],sm:.5,lid:.3}});cloche(1180,850);boite(1560,850,100,78,ORANGE,{face:{look:[.8,0],sm:.2}});couv(1730,850-80,80,'#e86a8a',{face:{look:[-.8,0],lid:.5,sm:-.4}});machine(470,840,.7,t,{on:u<1.3?1:0});
 const o=tombe(O({...TASSE,x:1010,y:985,face:1,look:[.7,0]}),q(u),.05,.4,470,690),b=tombe(B({x:690,y:985,look:[.9,0],eyeS:1.1,brow:1,nerv:.4,bD:[96,-90,20]}),q(u),.2,.6,470,690);if(b){basile(b);boite(b.x+152,b.y-470,118,78,VERT,{lc:'#fff'})}if(o)odette(o)},
essai(u,{t,d,B,parle}){cam(900,640,1.6);salon(t);table(1090,420);const m=parle('COUVERCLE').o,away=ss(seg(u,.7,1.2))*.6;couv(1090,850-110,110,BLEU,{face:{look:[lerp(-.6,.8,away),0],lid:.3,sm:.5,o:m}});basile(B({x:640,y:985,look:[.9,0],brow:1.3,sm:.6,eyeS:1.1,bD:[96,-90,20],bouche:1}));boite(792,525,118,78,VERT,{lc:'#fff'})},
rien(u,{t,d,O}){cam(880,650,2.35);salon(t);odette(O({...TASSE,x:880,y:985,face:1,look:[.2,0],lid:.58,tete:.02}));cloche(1240,850)},
prete(u,{t,O,B}){cam(850,620,1.3);prete(t);machine(470,840,.7,t,{on:u<1.3?1:0});
 const o=tombe(O({...TASSE,x:900,y:985,face:1,look:[.7,0]}),q(u),.05,.4,470,690),b=tombe(B({x:690,y:985,look:[.9,-.2],eyeS:1.15,brow:1.2,nerv:.4}),q(u),.2,.6,470,690);if(b)basile(b);if(o)odette(o)},
gratin(u,{t,d,O,L}){const f=L('c2'),x=lerp(900,1180,ss(seg(u,0,.45))),pick=ss(seg(u,f-.1,f+.45));cam(lerp(1000,1230,ss(seg(u,0,.5))),640,1.5);prete(t);
 if(pick<=.01)gratin(1300,820,1.1);
 odette(O({...TASSE,x,y:985,face:1,...pas(t,u<.45,18),look:[.9,.2],lid:.45}));
 if(pick>.01){gratin(lerp(1300,x+20,pick),lerp(820,880,pick),1.1)}
 etiq(1300,860,'1987',-.04)},
cherche(u,{t,O,B}){cam(900,640,1.45);prete(t);odette(O({...TASSE,x:1040,y:985,face:1,look:[0,.1],lid:.5}));gratin(1055,905,.85);basile(B({x:680,y:985,look:[.9,0],nerv:1,eyeS:1.2,brow:1.5,sm:-.8,bouche:1.4,bD:[70,-120,20],bG:[-70,-120,-20]}))},
jesais(u,{t,O}){cam(1050,610,2.3);prete(t);odette(O({...TASSE,x:1050,y:985,face:1,look:[-.3,0],lid:.6}))},
tribunal(u,{t,O,B}){cam(850,620,1.3);tribunal(t);juge(1000,510,120,{});banc();micro(1130,930,270,200,t,{lid:1});machine(450,840,.65,t,{on:u<1.3?1:0});
 const o=tombe(O({...TASSE,x:800,y:985,face:1,look:[.7,0]}),q(u),.05,.4,450,690),b=tombe(B({x:610,y:985,look:[.9,-.1],eyeS:1.1,brow:1,nerv:.5}),q(u),.2,.6,450,690);if(b)basile(b);if(o)odette(o)},
accuse(u,{t,parle}){const m=parle('ACCUSE').o;cam(1130,810,3.0,3,t);tribunal(t);banc();micro(1130,930,270,200,t,{lid:1,o:m,ding:u>1.2})},
verdict(u,{t,d,L,parle}){const f=L('d3'),h=ss(seg(u,f+1.4,f+2.1)),k=u>2.65&&u<2.8?1:0;cam(1020,480,2.1,k*14,t);tribunal(t);juge(1000,510,120,{o:parle('JUGE').o,lid:.3});banc();
 push();translate(1250,640);rotate(lerp(-.8,.15,seg(u,2.4,2.68)));shape(rr(-12,-120,24,130,6),{fill:'#c49a68',lw:6});shape(rr(-50,-150,100,50,10),{fill:'#8a6b48',lw:7});pop()},
tordu(u,{t,O,B}){cam(900,630,1.6);tribunal(t);banc();micro(1130,930,270,200,t,{lid:1});odette(O({...TASSE,x:900,y:985,face:1,look:[.6,0],lid:.5}));basile(B({x:680,y:985,look:[.9,0],nerv:1,eyeS:1.2,brow:1.5,sm:-.9,bouche:1.4,bD:[96,-90,20]}))},
jeprends(u,{t,O}){cam(1190,590,2.35);tribunal(t);odette(O({...TASSE,x:1190,y:985,face:1,look:[.6,0],lid:.5}))},
retour(u,{t,O,B}){cam(945,610,1.44);buanderie(t);couvTop(960,470);odette(O({...TASSE,x:1220,look:[-.4,.1],lid:.52}));basile(B({x:680,look:[.6,-.1],sm:-.7,brow:.8,lid:.3,bD:[22,110,12]}));boite(880,985,100,70,VERT,{lc:'#fff'});boites(600,985)},
silence(u,{t,d,O}){cam(1100,620,lerp(1.7,1.9,ss(u/d)));buanderie(t);couvTop(960,470);odette(O({...TASSE,x:1230,face:-1,look:u<1?[-.7,-.2]:[-.7,.1],lid:u>1?.62:.5,blink:0}))},
pose(u,{t}){const y=lerp(150,440,eo(seg(u,0,.6))),out=ss(seg(u,.78,1.3));cam(960,420,2.6);buanderie(t);couvTop(960,470);tasse(960,y,.95);if(u>.62)vapeur(960,y-70,t);
 push();shape(noodle([1300-out*60,y-700-out*300],[1030+out*220,y-34-out*220],-60,70,46),{fill:'#f2b632',lw:7});hand(1030+out*220,y-34-out*220,2.6,34,'#cf9468');pop()},
chute(u,{t,d,O,B,L}){cam(1000,580,1.45);buanderie(t);couvTop(960,470);tasse(960,442,.95);vapeur(960,372,t);odette(O({x:1230,face:-1,look:u<L('e2')-.2?[-.7,-.2]:[0,0],lid:.55,sm:u>d-.4?.7:-.2}));basile(B({x:740,look:[.9,-.1],sm:-.5,brow:1,eyeS:1.1}));boites(660,985)},
fin(u,{t}){screenRect('#2a1466');reset();tourbillon(W/2,800,620,t,1);couv(W/2+Math.sin(t*2)*26,860,150,BLEU,{rot:t*1.6});push();translate(W/2,1400);scale(Math.max(.01,back(clamp((q(u)+.05)/.25),1.8)));text('À ta prochaine',0,-50,{font:'400 104px "Titan One"',fill:'#fff',outlineW:30});text('tasse.',0,70,{font:'400 104px "Titan One"',fill:'#ffd23c',outlineW:30});pop()}};
