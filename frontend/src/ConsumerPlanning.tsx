import {useEffect,useState} from 'react';
import {Bell, Zap, Wallet} from 'lucide-react';
import {Bar,BarChart,CartesianGrid,ReferenceLine,ResponsiveContainer,Tooltip,XAxis,YAxis} from 'recharts';
import './consumer-planning.css';
import {outageTime} from './PlannedOutages';
type Row=Record<string,any>;
type Api=(path:string,method?:string,body?:unknown)=>Promise<any>;
const money=(v:number)=>v.toLocaleString('en-IN',{style:'currency',currency:'INR',maximumFractionDigits:2});
const month=(v:unknown)=>{const s=String(v);return new Date(Number(s.slice(0,4)),Number(s.slice(4))-1,1).toLocaleDateString('en-IN',{month:'short',year:'numeric'})};

export function OutageAlert({api}:{api:Api}){
 const [data,setData]=useState<Row|null>(null),[error,setError]=useState(false);
 useEffect(()=>{let active=true;let pending=false;async function refresh(){if(pending)return;pending=true;try{const result=await api('/consumer/area-outages');if(active){setData(result);setError(false)}}catch{if(active)setError(true)}finally{pending=false}}refresh();const timer=setInterval(refresh,60000);return()=>{active=false;clearInterval(timer)}},[]);
 if(error)return <section className="outage-banner" role="status"><Bell size={22}/><div><strong>Area outage updates unavailable</strong><p>We could not check recent reports. Please try the page again shortly.</p></div></section>;
 if(!data)return null;
 const reported=data.recent_count>0;
 return <section className={'outage-banner '+(data.unconfirmed_count?'outage-warning':'')} role="status" aria-label="Area power alerts"><Bell size={24}/><div><strong>{data.unconfirmed_count?'Power interruption reported in your area':reported?'Recent power interruption — restoration recorded':'Area power alerts'}</strong><p>{data.area}{reported?` · ${data.recent_count} meter interruption report${data.recent_count===1?'':'s'} in the last 24 hours`:' · No interruption reports in the last 24 hours.'}</p>{data.unconfirmed_count>0&&<p>Restoration has not been confirmed for {data.unconfirmed_count} report{data.unconfirmed_count===1?'':'s'}. Check with your utility for current status.</p>}{(data.planned||[]).map((notice:Row)=><article className="planned-outage" key={notice.id}><strong>{new Date(notice.start).getTime()>Date.now()?'Upcoming scheduled power outage':'Scheduled outage window'}{notice.scope==='meter'?' for your meter':' in your area'}</strong><p><b>Starts:</b> {outageTime(notice.start)}</p><p><b>Expected end:</b> {outageTime(notice.end)}</p><p>{notice.reason}</p><small>Operator-issued notice. Planned times may change; this is not confirmation of an active interruption.</small></article>)}<small>{data.note} Checked {new Date(data.checked_at).toLocaleTimeString('en-IN',{hour:'2-digit',minute:'2-digit',timeZone:'Asia/Kolkata'})} IST.</small></div></section>
}

export function EnergyBudget({bills,api}:{bills:Row[];api:Api}){
 const [budget,setBudget]=useState<number|null>(null),[input,setInput]=useState(''),[ready,setReady]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState(''),[message,setMessage]=useState('');
 useEffect(()=>{let active=true;api('/consumer/budget').then(r=>{if(active){setBudget(r.amount);setInput(r.amount==null?'':String(r.amount));setReady(true)}}).catch(e=>{if(active)setError(e.message)});return()=>{active=false}},[]);
 async function save(remove=false){setBusy(true);setError('');setMessage('');try{const r=await api('/consumer/budget',remove?'DELETE':'PUT',remove?undefined:{amount:Number(input)});setBudget(r.amount);setInput(r.amount==null?'':String(r.amount));setMessage(remove?'Budget removed.':'Monthly budget saved.')}catch(e){setError((e as Error).message)}finally{setBusy(false)}}
 const history=[...bills].sort((a,b)=>Number(a.posting_month)-Number(b.posting_month)).slice(-6).map(b=>({month:month(b.posting_month),amount:b.net_billed_amount==null?null:Number(b.net_billed_amount)}));
 const available=[...bills].filter(b=>b.net_billed_amount!=null&&Number.isFinite(Number(b.net_billed_amount))).sort((a,b)=>Number(b.posting_month)-Number(a.posting_month));
 const latest=available[0],spent=latest?Number(latest.net_billed_amount):null;
 const ratio=budget&&spent!=null?Math.max(0,spent/budget):null,exceeded=ratio!=null&&ratio>1;
 // The full arc represents 150% of the budget; the marker denotes 100%.
 const fraction=Math.min(ratio??0,1.5)/1.5;
 const angle=(135+270/1.5)*Math.PI/180;
 const marker={x1:130+87*Math.cos(angle),y1:130+87*Math.sin(angle),x2:130+111*Math.cos(angle),y2:130+111*Math.sin(angle)};
 return <section className="panel energy-budget" aria-label="Monthly energy budget"><div className="panel-heading"><div><h2><Wallet size={21}/> Your energy budget</h2><p>Set a monthly electricity budget in rupees</p></div></div>
 <form className="budget-form" onSubmit={e=>{e.preventDefault();save()}}><label>Monthly budget (INR)<input type="number" min="0.01" max="10000000" step="0.01" required value={input} disabled={!ready||busy} placeholder="e.g. 2500" onChange={e=>setInput(e.target.value)}/></label><button className="primary" disabled={!ready||busy}>{busy?'Saving...':'Save budget'}</button>{budget!=null&&<button type="button" className="secondary" disabled={busy} onClick={()=>save(true)}>Remove budget</button>}</form>
 {error&&<p className="error" role="alert">{error}</p>}{message&&<p role="status">{message}</p>}
 <div className="budget-visuals"><div className={'budget-gauge '+(exceeded?'budget-over':'')}>
 <svg viewBox="0 0 260 240" role="img" aria-label={ratio==null?'Set a budget to compare billed spending':`${Math.round(ratio*100)} percent of monthly budget used for ${month(latest.posting_month)}`}><circle className="budget-track" cx="130" cy="130" r="99" fill="none" strokeWidth="17" pathLength="100" strokeDasharray="75 25" transform="rotate(135 130 130)" strokeLinecap="round"/><circle cx="130" cy="130" r="99" fill="none" stroke={exceeded?'#e96762':'#28b7a0'} strokeWidth="17" pathLength="100" strokeDasharray={`${fraction*75} 100`} transform="rotate(135 130 130)" strokeLinecap="round"/>{budget&&<line {...marker} stroke="#a782ed" strokeWidth="5" strokeLinecap="round"/>}</svg>
 <div className="budget-gauge-label"><Zap size={26}/><strong>{spent==null?'Unavailable':money(spent)}</strong><span>{latest?'Billed · '+month(latest.posting_month):'No billed amount available'}</span><b>{ratio==null?'Set your budget':Math.round(ratio*100)+'% of budget'}</b></div>
 <div className="budget-verdict" role="status">{budget==null?'Choose a budget to start tracking':spent==null?'Waiting for a billed amount':exceeded?`Budget exceeded by ${money(spent-budget)}`:spent===budget?'Budget reached':`${money(budget-spent)} below budget`}</div>
 {budget!=null&&<p className="footnote">Purple marker: {money(budget)} budget · gauge ends at 150%</p>}
 </div><div className="budget-history"><h3>Monthly bills against your budget</h3>{budget!=null&&<p className="budget-chart-key">Purple dashed line: {money(budget)} monthly budget</p>}{history.some(r=>r.amount!=null)?<div style={{height:260}}><ResponsiveContainer><BarChart data={history} margin={{top:25,right:20,left:5,bottom:0}}><CartesianGrid vertical={false} strokeDasharray="4 4"/><XAxis dataKey="month" tick={{fontSize:11}}/><YAxis tickFormatter={(v:number)=>v.toLocaleString('en-IN',{notation:'compact',maximumFractionDigits:1})} domain={[0,(max:number)=>Math.max(max,budget??0)*1.15]} tick={{fontSize:11}}/><Tooltip formatter={(v:any)=>money(Number(v))}/><Bar dataKey="amount" name="Billed amount" fill="#28b7a0" radius={[6,6,0,0]} maxBarSize={42}/>{budget!=null&&<ReferenceLine y={budget} stroke="#a782ed" strokeWidth={2} strokeDasharray="5 4"/>}</BarChart></ResponsiveContainer></div>:<p className="empty">No billed amounts are available yet.</p>}<p className="footnote">Actual billed amounts in INR. Missing amounts are left blank. Your saved budget is a recurring monthly target, applied to all displayed months.</p></div></div>
 <p className="footnote">{latest?`The gauge compares your latest available billed amount (${month(latest.posting_month)}) with your budget. `:''}This is not current-month spending or a live cost estimate.</p>
 </section>
}
