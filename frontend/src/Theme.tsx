import {createContext,useContext,useEffect,useId,useState,type ImgHTMLAttributes,type ReactNode} from 'react';
import './brand-motion.css';
import {Monitor,Moon,Sun} from 'lucide-react';

type Preference='light'|'dark'|'system';
const key='urjachitra-theme';
const valid=(value:unknown):value is Preference=>value==='light'||value==='dark'||value==='system';
const ThemeContext=createContext<{preference:Preference;resolved:'light'|'dark';setPreference:(value:Preference)=>void}>({preference:'system',resolved:'light',setPreference:()=>{}});
export function ThemeProvider({children}:{children:ReactNode}){
 useEffect(()=>{const motion=window.matchMedia('(prefers-reduced-motion: reduce)');const sync=()=>{let paused=false;try{paused=localStorage.getItem('urja-background-paused')==='true'}catch{}document.documentElement.dataset.energyMotion=paused||motion.matches||document.hidden?'paused':'playing'};sync();window.addEventListener('urja-motion-change',sync);window.addEventListener('storage',sync);document.addEventListener('visibilitychange',sync);motion.addEventListener('change',sync);return()=>{window.removeEventListener('urja-motion-change',sync);window.removeEventListener('storage',sync);document.removeEventListener('visibilitychange',sync);motion.removeEventListener('change',sync)}},[]);
 const [preference,setPreference]=useState<Preference>(()=>{try{const saved=localStorage.getItem(key);return valid(saved)?saved:'system'}catch{return 'system'}});
 const [systemDark,setSystemDark]=useState(()=>window.matchMedia('(prefers-color-scheme: dark)').matches);
 const resolved=preference==='system'?(systemDark?'dark':'light'):preference;
 useEffect(()=>{const media=window.matchMedia('(prefers-color-scheme: dark)');const onChange=()=>setSystemDark(media.matches);media.addEventListener('change',onChange);return()=>media.removeEventListener('change',onChange)},[]);
 useEffect(()=>{document.documentElement.dataset.theme=resolved;document.documentElement.style.colorScheme=resolved;document.querySelector('meta[name="theme-color"]')?.setAttribute('content',resolved==='dark'?'#101b25':'#f6f8fa');document.querySelector('link[rel="icon"]')?.setAttribute('href',resolved==='dark'?'/Urjachitra-dark.png':'/Urjachitra-transparent.png');try{localStorage.setItem(key,preference)}catch{/* Theme still works when browser storage is unavailable. */}},[preference,resolved]);
 useEffect(()=>{const sync=(e:StorageEvent)=>{if(e.key===key||e.key===null)setPreference(valid(e.newValue)?e.newValue:'system')};window.addEventListener('storage',sync);return()=>window.removeEventListener('storage',sync)},[]);
 return <ThemeContext.Provider value={{preference,resolved,setPreference}}>{children}</ThemeContext.Provider>;
}
export function ThemePicker(){
 const {preference,setPreference}=useContext(ThemeContext);
 const Icon=preference==='system'?Monitor:preference==='dark'?Moon:Sun;
 return <label className="theme-picker"><Icon size={16} aria-hidden="true"/><select aria-label="Color theme" value={preference} onChange={e=>setPreference(e.target.value as Preference)}><option value="light">Light</option><option value="dark">Dark</option><option value="system">System</option></select></label>;
}
export function BrandLogo(props:ImgHTMLAttributes<HTMLImageElement>){
 const {resolved}=useContext(ThemeContext);
 return <AnimatedBrand source={resolved==='dark'?'/Urjachitra-dark.png':'/Urjachitra-transparent.png'} className={props.className} label={props.alt||'UrjaChitra'}/>;
}
export function BrandMark({className,tone='auto'}:{className?:string;tone?:'auto'|'light'}){
 const {resolved}=useContext(ThemeContext);
 return <AnimatedBrand source={tone==='light'||resolved==='dark'?'/urjachitra-mark-light.png':'/urjachitra-mark.png'} className={className} label="UrjaChitra icon" mark/>;
}
function AnimatedBrand({source,className='',label,mark=false}:{source:string;className?:string;label:string;mark?:boolean}){
 const id=useId(),width=mark?309:675,height=mark?293:595;
 return <svg className={'brand-logo '+className} viewBox={`0 0 ${width} ${height}`} role="img" aria-label={label} focusable="false">
  <defs><mask id={id+'-mask'} maskUnits="userSpaceOnUse" x="0" y="0" width={width} height={height}><image href={mark?'/urjachitra-mark-signal-mask.png':'/urjachitra-signal-mask.png'} width={width} height={height}/></mask><linearGradient id={id+'-shine'}><stop stopColor="#ffd982" stopOpacity="0"/><stop offset=".5" stopColor="#fff3bb"/><stop offset="1" stopColor="#ffd982" stopOpacity="0"/></linearGradient></defs>
  <image href={source} width={width} height={height}/>
  <g mask={`url(#${id}-mask)`} aria-hidden="true"><rect className="brand-signal-pulse" width={width} height={height} fill="#ffc568"/><rect className="brand-signal-sweep" x={mark?-75:90} y="0" width="75" height={height} fill={`url(#${id}-shine)`}/></g>
 </svg>
}
