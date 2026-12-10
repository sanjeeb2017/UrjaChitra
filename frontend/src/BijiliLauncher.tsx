import {useEffect,useRef,useState,type PointerEvent} from 'react';

type Position={x:number;y:number};
export function BijiliLauncher({onOpen,operator=false}:{onOpen:()=>void;operator?:boolean}){
 const button=useRef<HTMLButtonElement>(null);
 const gesture=useRef<{pointer:number;startX:number;startY:number;origin:Position;moved:boolean}|null>(null);
 const suppressClick=useRef(false);
 const [position,setPosition]=useState<Position|null>(null),[dragging,setDragging]=useState(false);
 const clamp=(p:Position)=>{const rect=button.current?.getBoundingClientRect();return {x:Math.max(12,Math.min(p.x,window.innerWidth-(rect?.width||218)-12)),y:Math.max(12,Math.min(p.y,window.innerHeight-(rect?.height||64)-12))}};
 useEffect(()=>{const resize=()=>setPosition(p=>p?clamp(p):null);window.addEventListener('resize',resize);return()=>window.removeEventListener('resize',resize)},[]);
 function start(e:PointerEvent<HTMLButtonElement>){
  if(e.button!==0)return;
  const rect=e.currentTarget.getBoundingClientRect();
  gesture.current={pointer:e.pointerId,startX:e.clientX,startY:e.clientY,origin:{x:rect.left,y:rect.top},moved:false};
  suppressClick.current=false;
  e.currentTarget.setPointerCapture(e.pointerId);
 }
 function move(e:PointerEvent<HTMLButtonElement>){
  const g=gesture.current;if(!g||g.pointer!==e.pointerId)return;
  const dx=e.clientX-g.startX,dy=e.clientY-g.startY;
  if(!g.moved&&Math.hypot(dx,dy)<6)return;
  g.moved=true;setDragging(true);suppressClick.current=true;
  setPosition(clamp({x:g.origin.x+dx,y:g.origin.y+dy}));
 }
 function end(e:PointerEvent<HTMLButtonElement>){gesture.current=null;setDragging(false);if(e.currentTarget.hasPointerCapture(e.pointerId))e.currentTarget.releasePointerCapture(e.pointerId)}
 return <><button ref={button} className={'bijili-launcher '+(dragging?'is-dragging':'')} style={position?{left:position.x,top:position.y,right:'auto',bottom:'auto'}:undefined}
  aria-label={operator?"Chat with Bijili for Operator":"Chat with Bijili"} aria-describedby="bijili-movement-help" title="Chat with Bijili · Drag to move"
  onPointerDown={start} onPointerMove={move} onPointerUp={end} onPointerCancel={end}
  onClick={()=>{if(suppressClick.current){suppressClick.current=false;return}onOpen()}}
  onKeyDown={e=>{if(e.key==='Escape'){setPosition(null);return}if(e.key==='Enter'||e.key===' '){suppressClick.current=false;return}const delta:Record<string,Position>={ArrowLeft:{x:-1,y:0},ArrowRight:{x:1,y:0},ArrowUp:{x:0,y:-1},ArrowDown:{x:0,y:1}};const direction=delta[e.key];if(!direction)return;e.preventDefault();const rect=e.currentTarget.getBoundingClientRect();const step=e.shiftKey?40:16;setPosition(clamp({x:rect.left+direction.x*step,y:rect.top+direction.y*step}))}}>
  <span className="bijili-caption"><strong>{operator?"Bijili for Operator":"Chat with Bijili"}</strong><small>{operator?"Your operations assistant":"Your energy assistant"}</small></span><span className="bijili-orb"><img src="/bijili-leaf.png" alt="" draggable={false}/></span>
 </button><span id="bijili-movement-help" className="sr-only">Drag to reposition. When focused, use arrow keys to move, Escape to reset, and Enter to open the assistant.</span></>
}
