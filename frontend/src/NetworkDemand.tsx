import {useEffect,useState,type ReactNode} from 'react';
type Row=Record<string,any>;
export function NetworkDemand({renderChart,reference=false}:{reference?:boolean;renderChart:(rows:Row[])=>ReactNode}){
 const [division,setDivision]=useState(''),[sub,setSub]=useState(''),[feeder,setFeeder]=useState(''),[data,setData]=useState<Row|null>(null),[busy,setBusy]=useState(true),[error,setError]=useState('');
 useEffect(()=>{const controller=new AbortController();let pending=false;
 async function load(){if(pending)return;pending=true;setBusy(true);setError('');try{
 const params=new URLSearchParams();if(division)params.set('division',division);if(sub)params.set('sub_division',sub);if(feeder)params.set('feeder_name',feeder);
 const response=await fetch('/api/operator/network-demand?'+params,{signal:controller.signal});
 if(!response.ok)throw new Error('Network demand is temporarily unavailable.');
 const result=await response.json();if(!controller.signal.aborted)setData(result);
 }catch(e){if(!controller.signal.aborted)setError((e as Error).message)}finally{pending=false;if(!controller.signal.aborted)setBusy(false)}}
 load();const timer=setInterval(load,60000);return()=>{controller.abort();clearInterval(timer)};
 },[division,sub,feeder]);
 const locations:Row[]=data?.locations||[];
 const divisions=[...new Set<string>(locations.map(r=>r.division).filter(Boolean))].sort();
 const subs=[...new Set<string>(locations.filter(r=>r.division===division).map(r=>r.sub_division).filter(Boolean))].sort();
 const feeders=[...new Set<string>(locations.filter(r=>(!division||r.division===division)&&(!sub||r.sub_division===sub)).map(r=>r.feeder_name).filter(Boolean))].sort();
 const title=reference?'Next-day reference demand':'Network demand';
 const rows=(data?.intervals||[]).map((r:Row)=>({time:r.interval_start_ts.slice(11,16),usage:r.system_kwh_15min*4}));
 const peak=rows.reduce((best:Row,r:Row)=>r.usage>(best.usage??-1)?r:best,{});
 return <section className="panel" aria-label={title}><div className="panel-heading"><div><h2>{title}</h2><p>{reference?'Latest daily profile repeated as a next-day reference':'Observed 15-minute demand in kW'}</p></div></div>
 <div className="location-controls"><label>Division<select aria-label="Network demand division" value={division} onChange={e=>{setDivision(e.target.value);setSub('');setFeeder('')}}><option value="">All divisions</option>{divisions.map(d=><option key={d}>{d}</option>)}</select></label>
 <label>Sub-division<select aria-label="Network demand sub-division" value={sub} disabled={!division} onChange={e=>{setSub(e.target.value);setFeeder('')}}><option value="">All sub-divisions</option>{subs.map(d=><option key={d}>{d}</option>)}</select></label>{reference&&<label>Feeder<select aria-label="Reference demand feeder" value={feeder} onChange={e=>setFeeder(e.target.value)}><option value="">All feeders</option>{feeders.map(f=><option key={f}>{f}</option>)}</select></label>}</div>
 {busy?<p className="empty" role="status">Loading network demand...</p>:error?<p className="error" role="alert">{error}</p>:<>{rows.length?renderChart(rows):<p className="empty">No observed readings for this selection.</p>}<div className="chart-footer">Reading date: {data?.date||'Unavailable'}{rows.length>0&&<> | {reference?'Reference peak':'Observed peak'}: {peak.time} | {peak.usage.toLocaleString('en-IN',{maximumFractionDigits:1})} kW</>}</div><p className="footnote">{reference?'This seasonal-naive reference repeats the source date profile; it is not a trained forecast. ':''}Demand reflects reporting meters only. Updates every 60 seconds.</p></>}
 </section>
}
