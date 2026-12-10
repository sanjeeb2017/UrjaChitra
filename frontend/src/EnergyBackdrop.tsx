import {useEffect,useState,type CSSProperties} from 'react';
import {Pause,Play} from 'lucide-react';
import './energy-backdrop.css';

export function EnergyBackdrop({variant='login'}:{variant?:'login'|'consumer'}){
 const [paused,setPaused]=useState(()=>{try{return localStorage.getItem('urja-background-paused')==='true'}catch{return false}});
 const [reduced,setReduced]=useState(()=>window.matchMedia('(prefers-reduced-motion: reduce)').matches);
 const [hidden,setHidden]=useState(document.hidden);
 useEffect(()=>{const preference=window.matchMedia('(prefers-reduced-motion: reduce)');const change=()=>setReduced(preference.matches);const visibility=()=>setHidden(document.hidden);preference.addEventListener('change',change);document.addEventListener('visibilitychange',visibility);return()=>{preference.removeEventListener('change',change);document.removeEventListener('visibilitychange',visibility)}},[]);
 function toggle(){const next=!paused;setPaused(next);try{localStorage.setItem('urja-background-paused',String(next))}catch{/* Session-only preference remains usable. */}window.dispatchEvent(new Event('urja-motion-change'))}
 const paths=['M 690 -80 C 470 70 810 260 560 420 S 830 690 550 960','M 790 40 C 510 160 840 370 650 530 S 430 780 750 1020','M -80 620 C 130 510 35 770 190 810 S 340 1020 150 1100'];
 return <>
 <div className={'energy-backdrop energy-backdrop-'+variant+' '+(paused||reduced||hidden?'energy-motion-paused':'')} aria-hidden="true">
  <div className="energy-haze energy-haze-teal"/><div className="energy-haze energy-haze-gold"/>{variant==='consumer'&&<div className="energy-haze energy-haze-blue"/>}
  <svg className="energy-flow-lines" viewBox="0 0 740 1000" preserveAspectRatio="none" focusable="false">
   <defs><linearGradient id="login-energy-stream" x1="0" y1="1" x2="1" y2="0"><stop stopColor="#53c6a5"/><stop offset=".55" stopColor="#9acdb9"/><stop offset="1" stopColor="#f4bd61"/></linearGradient></defs>
   {paths.map((path,i)=><g key={path}><path className="energy-flow-track" d={path}/><path className={'energy-flow-pulse energy-flow-pulse-'+i} d={path} pathLength="100"/></g>)}
   <g className="energy-network"><path d="M 550 100 L 600 128 L 650 100 L 700 128 M 600 128 L 600 185 L 650 214 L 700 185 M 650 100 L 650 45"/><circle cx="550" cy="100" r="3"/><circle cx="600" cy="185" r="3"/><circle cx="700" cy="128" r="3"/><circle cx="650" cy="45" r="3"/></g>
  </svg>
  {[['12%','18%','0s'],['82%','30%','-7s'],['92%','65%','-3s'],['18%','81%','-11s'],['72%','90%','-5s'],['90%','12%','-9s']].map(([left,top,delay],i)=><i key={i} className={'energy-mote '+(i%2?'energy-mote-gold':'')} style={{left,top,'--drift-delay':delay} as CSSProperties}/>)}
 </div>
 {!reduced&&<button type="button" className={'energy-motion-toggle energy-motion-toggle-'+variant} onClick={toggle} aria-label={paused?'Play background animation':'Pause background animation'} title={paused?'Play background animation':'Pause background animation'}>{paused?<Play size={14}/>:<Pause size={14}/>}</button>}
 </>
}
