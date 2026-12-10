import {useEffect,useRef,useState} from 'react';
import {Download,X} from 'lucide-react';
import './billing.css';

export function BillingStatements({meter,account,bills,api}:{meter:string;account:string;bills:Record<string,any>[];api:(path:string,method?:string,body?:unknown)=>Promise<any>}){
 const [details,setDetails]=useState({name:'',address:'',editable:false}),[ready,setReady]=useState(false),[dirty,setDirty]=useState(false),[busy,setBusy]=useState(''),[error,setError]=useState(''),[message,setMessage]=useState('');
 const [selected,setSelected]=useState<Record<string,any>|null>(null);
 const dialog=useRef<HTMLDialogElement>(null);
 const latest=Math.max(...bills.map(b=>Number(b.posting_month)));
 const labelFor=(month:unknown)=>{const value=String(month);return new Date(Number(value.slice(0,4)),Number(value.slice(4))-1,1).toLocaleDateString('en-IN',{month:'long',year:'numeric'})};
 useEffect(()=>{if(selected){dialog.current?.showModal();return()=>dialog.current?.close()}},[selected]);
 useEffect(()=>{let active=true;function load(){setReady(false);setDirty(false);setError('');api('/consumer/billing-details?meter='+encodeURIComponent(meter)).then(d=>{if(active){setDetails(d);setReady(true)}}).catch(e=>{if(active)setError(e.message)})}load();window.addEventListener('consumer-profile-saved',load);return()=>{active=false;window.removeEventListener('consumer-profile-saved',load)}},[meter]);
 async function save(e:React.FormEvent){e.preventDefault();setBusy('save');setError('');setMessage('');try{setDetails(await api('/consumer/billing-details','PUT',{name:details.name,address:details.address}));setDirty(false);setMessage('Billing details saved. Your downloads will include these details.');window.dispatchEvent(new Event('consumer-billing-saved'))}catch(e){setError((e as Error).message)}finally{setBusy('')}}
 async function download(month:string){setBusy(month);setError('');try{const response=await fetch('/api/consumer/bills/'+encodeURIComponent(month)+'/download?meter='+encodeURIComponent(meter));if(!response.ok){const data=await response.json();throw new Error(typeof data.detail==='string'?data.detail:'Unable to download this bill.')}const url=URL.createObjectURL(await response.blob());const a=document.createElement('a');a.href=url;a.download='UrjaChitra-bill-'+month+'.pdf';document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),10000)}catch(e){setError((e as Error).message)}finally{setBusy('')}}
 const amount=(v:unknown)=>v==null?'Not available':Number(v).toLocaleString('en-IN',{maximumFractionDigits:2});
 return <>
 <form className="billing-details" onSubmit={save}>
 <div><h3>Customer details on your bill</h3><p className="footnote">Add your postal address to include it in monthly PDFs. These details are saved for future downloads.</p></div>
 <label>Customer name<input required minLength={2} maxLength={100} value={details.name} disabled={!ready||!details.editable||!!busy} onChange={e=>{setDetails({...details,name:e.target.value});setDirty(true);setMessage('')}}/></label>
 <label>Postal address<textarea maxLength={600} rows={3} placeholder="House / flat, street, city, state and PIN code" value={details.address} disabled={!ready||!details.editable||!!busy} onChange={e=>{setDetails({...details,address:e.target.value});setDirty(true);setMessage('')}}/></label>
 {details.editable&&<button className="secondary" disabled={!dirty||!!busy}>{busy==='save'?'Saving...':'Save billing details'}</button>}
 {dirty&&<small>Save your changes before downloading.</small>}
 </form>
 {error&&!selected&&<p className="error" role="alert">{error}</p>}{message&&<p role="status">{message}</p>}
 <div className="table-wrap"><table><thead><tr><th>Billing period</th><th>Consumption</th><th>Bill amount</th><th>Statement</th></tr></thead><tbody>{bills.map(b=>{const month=String(b.posting_month);const label=labelFor(month);return <tr key={month}><td><strong>{label}</strong>{Number(month)===latest&&<small>Latest month</small>}</td><td>{amount(b.net_units_kwh)}{b.net_units_kwh!=null?' kWh':''}</td><td>{b.net_billed_amount!=null?'INR ':''}{amount(b.net_billed_amount)}</td><td><button className="secondary" aria-label={'View bill details for '+label} disabled={!ready} onClick={()=>{setError('');setSelected(b)}}>View details</button></td></tr>})}</tbody></table>{!bills.length&&<p>No billing statements available.</p>}</div>
 <p className="footnote">View a statement to see that month's bill and usage. Downloads are available for earlier months.</p>
 {selected&&<dialog ref={dialog} className="ticket-dialog bill-dialog" aria-labelledby="bill-dialog-title" onCancel={e=>{e.preventDefault();setSelected(null)}}>
 <header className="ticket-detail-heading"><div><h2 id="bill-dialog-title">Bill details</h2><p>{labelFor(selected.posting_month)}</p></div><button className="icon-button" aria-label="Close bill details" autoFocus onClick={()=>setSelected(null)}><X size={20}/></button></header>
 <dl className="ticket-facts"><div><dt>Customer name</dt><dd>{details.name||'Not available'}</dd></div><div><dt>Postal address</dt><dd style={{whiteSpace:'pre-line'}}>{details.address||'Address not provided'}</dd></div><div><dt>Account</dt><dd>{account}</dd></div><div><dt>Meter</dt><dd>{meter}</dd></div><div><dt>Billed usage</dt><dd>{amount(selected.net_units_kwh)}{selected.net_units_kwh!=null?' kWh':''}</dd></div><div><dt>Bill amount</dt><dd>{selected.net_billed_amount!=null?'INR ':''}{amount(selected.net_billed_amount)}</dd></div><div><dt>Tariff / rate category</dt><dd>{selected.rate_category||'Not available'}</dd></div></dl>
 {error&&<p className="error" role="alert">{error}</p>}
 {Number(selected.posting_month)===latest?<p className="notice">Downloads are not available for the latest billing month.</p>:<><p className="footnote">This PDF contains only {labelFor(selected.posting_month)}. It is a billing summary, not an original utility invoice.</p>{dirty&&<p className="notice">Close this window and save your customer details before downloading.</p>}<button className="primary" disabled={dirty||!!busy} onClick={()=>download(String(selected.posting_month))}><Download size={16}/>{busy===String(selected.posting_month)?'Preparing...':'Download PDF'}</button></>}
 </dialog>}
 </>
}
