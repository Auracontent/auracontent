// Boîte à outils de mise en scène partagée par tous les épisodes.
import { clamp, lerp, seg, ss, eo, ei, back, hash } from './lib.js';
import { W, H, reset, translate, scale } from './toon.js';
export const q=t=>Math.floor(t*12+1e-6)/12;                     // les personnages bougent à 12 images par seconde
export const cam=(x,y,z,sec=0,t=0)=>{reset();translate(W/2,H/2);if(sec){const f=Math.floor(t*24);translate((hash(f)-.5)*sec*2,(hash(f+7)-.5)*sec*2)}scale(z);translate(-x,-y)};
export const cligne=(t,k)=>{const n=Math.floor(t*12);return hash(Math.floor(n/30)*7.1+k)>.35&&n%30<2};
export const pas=(t,on,a=26)=>on?{lL:[Math.sin(q(t)*13)*a,-Math.max(0,Math.cos(q(t)*13))*16],lR:[-Math.sin(q(t)*13)*a,-Math.max(0,-Math.cos(q(t)*13))*16]}:{};
export const aspire=(P,t,a,b,x,y)=>{const u=ei(seg(t,a,b));return u<=0?P:{...P,x:lerp(P.x,x,u),y:lerp(P.y,y+160,u),s:(P.s??1)*(1-u*.93),sq:1+u*.5,lean:(P.lean||0)+u*.5}};
export const tombe=(P,t,a,b,x,y)=>{if(t<a)return null;if(t<b){const u=seg(t,a,b);return{...P,x:lerp(x,P.x,u),y:lerp(y,P.y,u)-Math.sin(u*Math.PI)*170,s:(P.s??1)*lerp(.3,1,eo(u*2)),sq:1.2,lean:(1-u)*.6,bG:[-70,-90,-20],bD:[70,-90,20]}}const v=t-b;return{...P,sq:v<.5?1-.2*Math.exp(-v*9)*Math.cos(v*30):P.sq}};
export { clamp, lerp, seg, ss, eo, ei, back, hash };
