import {useEffect,useRef,useState} from 'react';
import {CheckCircle2,Clock3,RefreshCw,Ticket,X} from 'lucide-react';
type Row=Record<string,any>;
function ticketFromHash(){try{return location.hash.startsWith('#ticket=')?decodeURIComponent(location.hash.slice(8)):null}catch{return null}}
function stamp(value:string){const date=new Date(value);return Number.isNaN(date.getTime())?'Unavailable':date.toLocaleString('en-IN',{dateStyle:'medium',timeStyle:'short',timeZone:'Asia/Kolkata'})+' IST'}
type Api=(path:string,method?:string,body?:unknown)=>Promise<any>;
export function TicketDetails({operator=false,api}:{operator?:boolean;api:Api}){
 const [reference,setReference]=useState<string|null>(ticketFromHash);
 useEffect(()=>{const changed=()=>setReference(ticketFromHash());window.addEventListener('hashchange',changed);return()=>window.removeEventListener('hashchange',changed)},[]);
 const close=()=>{history.replaceState(null,'',location.pathname+location.search);setReference(null)};
 return reference?<TicketDialog key={reference} reference={reference} onClose={close} operator={operator} api={api}/>:null;
}
function TicketDialog({reference,onClose,operator,api}:{reference:string;onClose:()=>void;operator:boolean;api:Api}){
 const dialog=useRef<HTMLDialogElement>(null),pending=useRef(false),controller=useRef<AbortController|null>(null);
 const [ticket,setTicket]=useState<Row|null>(null),[busy,setBusy]=useState(true),[error,setError]=useState('');
 const [draft,setDraft]=useState<Row|null>(null),[saving,setSaving]=useState(false),[saveError,setSaveError]=useState(''),[saved,setSaved]=useState('');
 function edit(){setSaved('');setSaveError('');setDraft({status:ticket?.status,description:ticket?.description,category:ticket?.category,urgency:ticket?.urgency,resolution:ticket?.resolution||'',comment:'',expected_updated_at:ticket?.updated_at})}
 async function save(e:React.FormEvent){e.preventDefault();setSaving(true);setSaveError('');try{const result=await api('/tickets/'+encodeURIComponent(reference),'PATCH',draft);setTicket(result);setDraft(null);setSaved('Ticket updated successfully.');window.dispatchEvent(new Event('operator-ticket-worked'))}catch(e){setSaveError((e as Error).message)}finally{setSaving(false)}}
 async function refresh(){
  if(pending.current)return;pending.current=true;setBusy(true);setError('');
  const request=new AbortController();controller.current=request;
  try{const response=await fetch('/api/tickets/'+encodeURIComponent(reference),{credentials:'same-origin',signal:request.signal});const body=await response.json();if(!response.ok)throw new Error(typeof body.detail==='string'?body.detail:'Unable to load the ticket. Please try again.');setTicket(body)}
  catch(e){if((e as Error).name!=='AbortError'){setError((e as Error).message);setTicket(null)}}
  finally{if(controller.current===request){pending.current=false;if(!request.signal.aborted)setBusy(false)}}
 }
 useEffect(()=>{const element=dialog.current;element?.showModal();refresh();const timer=setInterval(refresh,30000);return()=>{clearInterval(timer);controller.current?.abort();controller.current=null;pending.current=false;element?.close()}},[]);
 return <dialog ref={dialog} className="ticket-dialog" aria-labelledby="ticket-dialog-title" onCancel={e=>{e.preventDefault();onClose()}}>
  <header className="ticket-detail-heading"><div><span className="eyebrow"><Ticket size={14}/> YOUR SUPPORT REQUEST</span><h2 id="ticket-dialog-title">Ticket details</h2><p>{reference}</p></div><button className="icon-button" aria-label="Close ticket details" onClick={onClose} autoFocus><X size={20}/></button></header>
  {busy&&!ticket?<div className="empty" role="status"><span className="spinner"/>Loading your ticket…</div>:error?<div className="error" role="alert">{error} <button className="text-button" onClick={refresh}>Try again</button></div>:ticket&&<>
   <div className="ticket-current-status"><div><span>Current status</span><strong>{ticket.status==='Resolved'?<CheckCircle2 size={22}/>:<Clock3 size={22}/>} {ticket.status}</strong></div><button className="secondary" disabled={busy} onClick={refresh}><RefreshCw size={15} className={busy?'spin':''}/>Refresh status</button></div>
   <dl className="ticket-facts"><div><dt>Category</dt><dd>{ticket.category}</dd></div><div><dt>Urgency</dt><dd>{ticket.urgency}</dd></div><div><dt>Meter</dt><dd>{ticket.meter||'Unavailable'}</dd></div><div><dt>Created</dt><dd>{stamp(ticket.created)}</dd></div><div><dt>Last updated</dt><dd>{stamp(ticket.updated_at||ticket.created)}</dd></div></dl>
   <section className="ticket-description"><h3>Your request</h3><p>{ticket.description}</p></section>
   {ticket.resolution&&<section className="ticket-description"><h3>Resolution steps</h3><p>{ticket.resolution}</p></section>}{ticket.method&&<p>Update method: {ticket.method}</p>}
   {operator&&<section className="ticket-editor">{!draft?<button className="primary" onClick={edit}>Edit ticket / add comment</button>:<form onSubmit={save}><h3>Update ticket</h3><div className="ticket-edit-grid"><label>Status<select aria-label="Ticket status" value={draft.status} onChange={e=>setDraft({...draft,status:e.target.value})}>{['Open','In progress','Resolved'].map(v=><option key={v}>{v}</option>)}</select></label><label>Urgency<select aria-label="Ticket urgency" value={draft.urgency} onChange={e=>setDraft({...draft,urgency:e.target.value})}>{['Low','Normal','High'].map(v=><option key={v}>{v}</option>)}</select></label><label>Category<select aria-label="Ticket category" value={draft.category} onChange={e=>setDraft({...draft,category:e.target.value})}>{['Billing','High consumption','Meter issue','Outage','Other'].map(v=><option key={v}>{v}</option>)}</select></label></div><label>Ticket description<textarea required minLength={10} maxLength={2000} value={draft.description} onChange={e=>setDraft({...draft,description:e.target.value})}/></label><label>Resolution steps<textarea maxLength={4000} rows={4} value={draft.resolution} onChange={e=>setDraft({...draft,resolution:e.target.value})}/></label><label>Add comment<textarea maxLength={2000} value={draft.comment} onChange={e=>setDraft({...draft,comment:e.target.value})}/></label><p className="footnote">Comments and resolution steps are visible in the customer's ticket history.</p><div className="ticket-edit-actions"><button className="primary" disabled={saving}>{saving?'Saving...':'Save ticket updates'}</button><button type="button" className="secondary" disabled={saving} onClick={()=>{setDraft(null);setSaveError('')}}>Cancel editing</button></div></form>}{saveError&&<p className="error" role="alert">{saveError}</p>}{saved&&<p role="status">{saved}</p>}</section>}
   <section className="ticket-history"><h3>Ticket activity</h3><ol>{(ticket.history||[{status:ticket.status,at:ticket.created}]).map((event:Row,i:number)=><li key={i}><span className="ticket-history-dot"/><div><strong>{event.action||event.status}</strong>{event.comment&&<p>{event.comment}</p>}{event.resolution&&<p>Resolution: {event.resolution}</p>}{event.actor_name&&<small>{event.actor_name}</small>}<time dateTime={event.at}>{stamp(event.at)}</time></div></li>)}</ol></section>
   <p className="footnote">Status refreshes every 30 seconds while this window is open.</p>
  </>}
 </dialog>
}
