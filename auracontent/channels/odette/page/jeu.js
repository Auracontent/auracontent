// Joue un épisode : /episode/film.js dessine chaque plan, /episode/voice/temps.json donne les temps calés sur les voix.
import { INK, W, H, init, frame, g, shape, rr, text, screenRect, reset } from './toon.js';
import { q, cligne, clamp, ei } from './outils.js';
import { tourbillon } from './acteurs.js';
import { PLANS } from '/episode/film.js';
init(document.getElementById('c'));const J=async f=>(await fetch(f)).json();
const plan=await J('/episode/plan.json'),T=await J('/episode/voice/temps.json'),DUR=T.duree;
const COUL={ODETTE:'#c98a14',ODETTE2:'#3d5cad',BASILE:'#e2502f'};
const parle=(qui,t)=>{for(const l of T.lignes){if(l.qui===qui&&t>=l.t0&&t<l.t1)return{o:l.levres[Math.floor((q(t)-l.t0)*24+1)]??0,on:1}}return{o:0,on:0}};
const acteur=(qui,k,base)=>(t,o={})=>{const m=parle(o.voix||qui,t);return{...base,m,t,tete:m.on?(m.o-.3)*.08:k===5?Math.sin(q(t)*1.6)*.02:0,sq:1+.009*Math.sin(q(t)*2.4),blink:cligne(t,k),...o}};
const O=acteur('ODETTE',1,{x:1190,y:930,face:-1}),B=acteur('BASILE',5,{x:700,y:930,face:1});
function couper(s,max){const out=[''];for(const w of s.split(' ')){const e=out.at(-1)?out.at(-1)+' '+w:w;if(g.measureText(e).width>max&&out.at(-1))out.push(w);else out[out.length-1]=e}return out}
// lignes équilibrées, et jamais « ? » seul à la ligne
function lignesDe(s,max){s=s.replace(/ ([?!:;»])/g,'\u00a0$1');const n=couper(s,max).length;let m=max;while(m>300&&couper(s,m-20).length===n&&couper(s,m-20).every(l=>g.measureText(l).width<=max))m-=20;return couper(s,m)}
function sousTitre(t){const ls=T.lignes.filter(l=>t>=l.t0&&t<Math.max(l.t1+.3,l.t0+1.1));const l=ls.at(-1);if(!l)return;
 g.setTransform(1,0,0,1,0,0);g.font='800 74px "Baloo 2"';const R=lignesDe(l.texte,880),y=1450;const n=plan.personnages[l.qui].nom;g.font='800 34px "Baloo 2"';const p=g.measureText(n).width+44;
 shape(rr(W/2-p/2,y-104,p,54,18),{fill:plan.personnages[l.qui].couleur||COUL[l.qui]||'#a82a28',lw:5});text(n,W/2,y-75,{font:'800 34px "Baloo 2"',fill:'#fff'});R.forEach((r,i)=>text(r,W/2,y+i*82,{font:'800 74px "Baloo 2"',fill:'#fff',outlineW:20}))}
function etiquette(P,u,d){const k=P.etiquette;if(!k||u<.4)return;const n=Math.floor((q(u)-.4)*26),w=Math.max(k[0].length*33,k[1].length*22)+70,x=W/2-w/2;shape(rr(x,170,w,134,12),{fill:k[2],lw:7});text(k[0].slice(0,n),x+34,216,{font:'400 68px "VT323"',fill:'#fff',align:'left'});text(k[1].slice(0,Math.max(0,n-k[0].length)),x+34,272,{font:'400 46px "VT323"',fill:'#fff',align:'left'})}
window.render=t=>{t=clamp(t,0,DUR-.01);frame(t);screenRect('#000');const i=T.plans.findLastIndex(p=>t>=p.t0),P=T.plans[i],u=t-P.t0,d=P.t1-P.t0;
 // L(id) : début de la réplique, compté depuis le début du plan
 PLANS[P.id](u,{t,d,O:o=>O(t,o),B:o=>B(t,o),parle:qui=>parle(qui,t),L:id=>T.lignes.find(l=>l.id===id).t0-P.t0});
 for(const p of T.plans){if(!p.saut)continue;const e=t-p.t0;if(Math.abs(e)<.22){reset();tourbillon(W/2,H/2,1500,t*1.5,e<0?ei(1+e/.22):1-ei(e/.22))}}
 reset();etiquette(P,u,d);sousTitre(t)};
window.DUR=DUR;await Promise.all(['800 40px "Baloo 2"','400 40px "Titan One"','400 40px "VT323"'].map(f=>document.fonts.load(f,'éÉ°')));window.render(0);window.READY=true;
