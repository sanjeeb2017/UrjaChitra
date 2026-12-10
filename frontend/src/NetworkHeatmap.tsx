import {useRef,useState} from 'react';
import {ArrowLeft,ArrowUpRight,ChevronRight,Grid2X2} from 'lucide-react';
import './network-heatmap.css';
type Row=Record<string,any>;
const levels=[{key:'division',name:'Division',plural:'Divisions'},{key:'section',name:'Section',plural:'Sections'},{key:'sub_division',name:'Sub-division',plural:'Sub-divisions'},{key:'feeder_name',name:'Feeder',plural:'Feeders'}];
const location=(row:Row,key:string):string|null=>row[key]==null||String(row[key]).trim()===''?null:String(row[key]).trim();
const label=(value:string|null)=>value??'Unassigned';
const dailyUsage=(r:Row):number|null=>r.avg_daily_kwh==null||!Number.isFinite(Number(r.avg_daily_kwh))||Number(r.avg_daily_kwh)<0?null:Number(r.avg_daily_kwh);
const high=(r:Row)=>String(r.bill_shock_risk).toLowerCase()==='high';
const fmt=(value:number)=>value.toLocaleString('en-IN',{maximumFractionDigits:1});
export function NetworkHeatmap({consumers,onSelect}:{consumers:Row[];onSelect:(meter:string)=>void}){
 const [path,setPath]=useState<(string|null)[]>([]);
 const divisions=[...new Set(consumers.map(r=>location(r,'division')))].sort((a,b)=>label(a).localeCompare(label(b)));
 const heading=useRef<HTMLHeadingElement>(null);
 function navigate(next:(string|null)[]){setPath(next);requestAnimationFrame(()=>heading.current?.focus({preventScroll:true}))}
 const selected=consumers.filter(r=>path.every((part,index)=>location(r,levels[index].key)===part));
 const level=levels[path.length];
 const groups=new Map<string|null,Row[]>();
 if(level)selected.forEach(row=>{const key=location(row,level.key);groups.set(key,[...(groups.get(key)||[]),row])});
 const cells=[...groups].map(([name,rows])=>{const readings=rows.map(dailyUsage).filter((v):v is number=>v!==null);const total=readings.reduce((a,b)=>a+b,0),average=readings.length?total/readings.length:null;return {name,rows,total,average,coverage:readings.length,highRisk:rows.filter(high).length}}).sort((a,b)=>(b.average??-1)-(a.average??-1)||label(a.name).localeCompare(label(b.name)));
 const availableUsage=selected.map(dailyUsage).filter((v):v is number=>v!==null);
 return <section className="panel network-heatmap" aria-label="Energy Utilization Division basis">
 <div className="panel-heading"><div><h2><Grid2X2 size={19}/> Energy Utilization Division basis</h2><p>Division → Section → Sub-division → Feeder</p></div></div>
 <label className="heat-division-select">Select division<select value={path.length?JSON.stringify(path[0]):'all'} onChange={e=>navigate(e.target.value==='all'?[]:[JSON.parse(e.target.value)])}><option value="all">All divisions</option>{divisions.map(d=><option key={JSON.stringify(d)} value={JSON.stringify(d)}>{label(d)}</option>)}</select></label>
 {path.length>0&&<nav className="heat-breadcrumbs" aria-label="Heat map location">{path.map((part,index)=><span key={index}>{index>0&&<ChevronRight size={13}/>}<button type="button" onClick={()=>navigate(path.slice(0,index+1))} aria-current={index===path.length-1?'location':undefined} title={levels[index].name}>{label(part)}</button></span>)}</nav>}
 <div className="heat-level-heading"><h3 ref={heading} tabIndex={-1}>{level?level.plural:label(path[3])+' — consumer details'}</h3>{path.length>0&&<button className="text-button" onClick={()=>navigate(path.slice(0,-1))}><ArrowLeft size={14}/>Back</button>}</div>
 <div className="heat-summary"><span><strong>{selected.length.toLocaleString('en-IN')}</strong> consumers</span><span><strong>{selected.filter(high).length}</strong> high bill-risk</span><span><strong>{availableUsage.length?fmt(availableUsage.reduce((a,b)=>a+b,0)/availableUsage.length):'Unavailable'}</strong> daily kWh / consumer</span></div>
 {level?<>
 <p className="heat-instruction">Select a {level.name.toLowerCase()} to {path.length===3?'view its consumers':'explore '+levels[path.length+1].plural.toLowerCase()}. Color shows average daily usage per consumer with available data.</p>
 <div className="heat-grid">{cells.map(cell=>{const tone=cell.average==null?'unknown':cell.average===0?'clear':cell.average<=10?'low':cell.average<=20?'watch':'high';return <button type="button" className={'heat-cell heat-'+tone} key={cell.name==null?'missing':'named-'+cell.name} onClick={()=>navigate([...path,cell.name])} aria-label={'Explore '+level.name.toLowerCase()+' '+label(cell.name)} title={`${label(cell.name)}: ${cell.average==null?'No usage data':fmt(cell.average)+' average kWh / consumer'}; coverage ${cell.coverage}/${cell.rows.length} consumers`}><span className="heat-cell-name">{label(cell.name)}<ChevronRight size={15}/></span><strong className="heat-cell-value">{cell.average==null?'No data':fmt(cell.average)}<small>{cell.average==null?'':' kWh / day'}</small></strong><span>{cell.rows.length} consumers · {cell.highRisk} high-risk</span>{cell.coverage<cell.rows.length&&<small>Coverage: {cell.coverage}/{cell.rows.length}</small>}</button>})}</div>
 <div className="heat-legend" aria-label="Heat map color legend"><span><i className="heat-clear"/>0</span><span><i className="heat-low"/>&gt;0-10</span><span><i className="heat-watch"/>&gt;10-20</span><span><i className="heat-high"/>&gt;20 kWh</span><span><i className="heat-unknown"/>No data</span></div>
 </>:<div className="table-wrap heat-consumers"><table><thead><tr><th>Consumer</th><th>Daily avg. kWh</th><th>Bill risk</th><th>Action</th></tr></thead><tbody>{selected.map(row=><tr key={row.meter_code}><td><strong>{row.masked_account||row.meter_code}</strong><small>{row.meter_code}</small></td><td>{dailyUsage(row)==null?'Unavailable':fmt(dailyUsage(row)!)}</td><td>{row.bill_shock_risk||'Unknown'}</td><td><button className="text-button" onClick={()=>onSelect(row.meter_code)}>View consumer <ArrowUpRight size={14}/></button></td></tr>)}</tbody></table></div>}
 {!selected.length&&<p className="empty">No consumers are available for this location.</p>}
 <p className="footnote">Colors compare historical average daily usage from consumer profiles, not live demand or capacity utilization. Only consumers with usage data are included in the average. Missing locations appear as Unassigned.</p>
 </section>
}
