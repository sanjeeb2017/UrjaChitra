import {ResponsiveContainer,LineChart,Line,CartesianGrid,XAxis,YAxis,Tooltip,Legend,BarChart,Bar} from 'recharts';
type Row=Record<string,any>;
export function ProfileChart({intervals}:{intervals:Row[]}){
 const slots:Record<string,{sum:number;count:number}>={};
 intervals.filter(r=>r.kwh_import!=null).forEach(r=>{const h=r.interval_start_ts.slice(11,13)+':00';slots[h]??={sum:0,count:0};slots[h].sum+=r.kwh_import;slots[h].count++});
 const rows=Object.entries(slots).sort(([a],[b])=>a.localeCompare(b)).map(([time,v])=>({time,kw:Number((v.sum/v.count*4).toFixed(3))}));
 if(!rows.length)return <p className="empty">No readings for a load profile.</p>;
 return <div style={{height:220}}><ResponsiveContainer><BarChart data={rows}><CartesianGrid vertical={false} stroke="#edf1f3"/><XAxis dataKey="time" minTickGap={35} axisLine={false} tickLine={false} tick={{fontSize:10}}/><YAxis axisLine={false} tickLine={false} tick={{fontSize:10}}/><Tooltip formatter={(v:any)=>[v+' kW','Average demand']}/><Bar dataKey="kw" fill="#8cb5a4" radius={[3,3,0,0]}/></BarChart></ResponsiveContainer></div>
}
export function ForecastComparison({rows}:{rows:Row[]}){
 if(!rows.length)return <p className="empty">No forecast is available for tomorrow.</p>;
 const points=rows.map(r=>({time:r.interval_start_ts.slice(11,16),forecast:r.forecast_kwh,actual:r.kwh_import}));
 return <><div style={{height:240}}><ResponsiveContainer><LineChart data={points}><CartesianGrid vertical={false} stroke="#edf1f3"/><XAxis dataKey="time" minTickGap={45} axisLine={false} tickLine={false} tick={{fontSize:10}}/><YAxis axisLine={false} tickLine={false} tick={{fontSize:10}}/><Tooltip formatter={(v:any)=>Number(v).toFixed(3)+' kWh'}/><Legend wrapperStyle={{fontSize:10}}/><Line type="monotone" dataKey="forecast" name="Forecast" stroke="#daa746" strokeWidth={2} dot={false}/><Line type="monotone" dataKey="actual" name="Actual" stroke="#178e7d" strokeWidth={2} dot={false} connectNulls={false}/></LineChart></ResponsiveContainer></div>{!points.some(r=>r.actual!=null)&&<p className="footnote">Actual consumption for the forecast period is not available yet.</p>}</>
}
