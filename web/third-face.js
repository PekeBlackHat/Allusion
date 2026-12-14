// A reading state over the existing project. Never change the seed, zoom,
// notebook selection or Graft to inspect a claim.
let thirdReading=null;
const thirdFields={rationale:'My reasoning',assumptions:'Assumptions',limitations:'Limitations',questions:'Open questions'};
const thirdStance={supports:'Supporting passage',challenges:'Challenging passage',context:'Contextual passage'};

function thirdPlate(){
 // Reuse this project's actual leaf locations without duplicating interactive
 // targets or IDs. Both halves clip the same paint at the grain of the trunk.
 const leaves=Array.from(document.querySelectorAll('#at-tree-plane .canopy-leaf'),l=>
  `<use href="#painted-research-leaf" transform="${esc(l.getAttribute('transform'))}" opacity="${l.classList.contains('lb-picked')?1:.82}"/>`).join('');
 const residents=Array.from(document.querySelectorAll('#at-tree-plane :is(.at-manticore,.at-hydra)'),g=>{
  const art=g.querySelector('svg');
  if(!art)return '';
  if(!art.id)art.id='tf-resting-'+g.dataset.resident;
  return `<use href="#${esc(art.id)}" transform="${esc(g.getAttribute('transform'))}"/>`;
 }).join('');
 const seam='M380 266C379 340 349 327 380 383S405 450 381 504Q373 543 380 576';
 const half=(name,x)=>`<clipPath id="tf-${name}"><path d="${seam}H${x}V266Z"/></clipPath>
  <g class="tf-${name}"><g clip-path="url(#tf-${name})"><use href="#tf-tree"/></g></g>`;
 const jaw='M1086 0V144L1060 138L1020 139L992 161H765V0Z',other='M1086 0V144L1112 138L1152 139L1180 161H1407V0Z';
 return `<svg viewBox="0 0 760 760" class="tf-plate" aria-hidden="true">
 <defs>
  <g id="tf-tree"><use href="#ar-original"/>${leaves}${residents}
   <use href="#lb-coil" transform="translate(-110 89) rotate(-7) scale(301 451.5)"/>
   <use href="#rochester"/></g>
  <g id="tf-figure"><use href="#lb-porters" transform="scale(2172 724)"/></g>
  <clipPath id="tf-rim"><path clip-rule="evenodd" d="M-200 -50H990V820H-200ZM323 266H444V576H323Z"/></clipPath>
  <clipPath id="tf-head-l"><path d="${jaw}"/></clipPath><clipPath id="tf-head-r"><path d="${other}"/></clipPath>
  <clipPath id="tf-bearer"><path d="M0 0H765V161H992L1020 138H1152L1180 161H1407V0H2172V724H0Z"/></clipPath>
 </defs>
 <use href="#tf-tree" clip-path="url(#tf-rim)"/>
 ${half('west',323)}${half('east',444)}
 <g class="tf-thread">
  <path d="${seam}" pathLength="1" stroke="#935219" stroke-width="6"/>
  <path d="${seam}" pathLength="1" stroke="#fff3a0" stroke-width="3"/>
 </g>
 <g transform="translate(101 552) scale(${558/2172})">
  <use href="#tf-figure" clip-path="url(#tf-bearer)"/>
  <g class="tf-head-l"><use href="#tf-figure" clip-path="url(#tf-head-l)"/></g>
  <g class="tf-head-r"><use href="#tf-figure" clip-path="url(#tf-head-r)"/></g>
  <path class="tf-lip" d="M1043 670Q1086 641 1129 670Q1086 658 1043 670Z" fill="#592714" stroke="#c28d48" stroke-width="4"/>
 </g></svg>`;
}
function thirdSource(e){
 const r=e.record||{},p=r.provenance||{};
 let url=safeURL(r.url);
 if(url&&Number.isInteger(p.page)&&p.page>0)url=url.split('#')[0]+'#page='+p.page;
 const excerpt=typeof r.excerpt==='string'&&r.excerpt.trim()?r.excerpt:'';
 return `<h3>${esc(r.title||'Source title unavailable')}</h3>
 <p class="tf-locator">${esc(p.locator?.trim()||'No capture locator recorded.')}</p>
 ${e.locator_note?`<p>Recorded locator · ${esc(e.locator_note)}</p>`:''}
 ${e.availability==='snapshot'?'<p>As linked at the time of revision.</p>':e.availability==='current'?'':'<p class="tf-alert">Saved attachment · no match in the current capture.</p>'}
 ${excerpt?`<blockquote dir="auto">${esc(excerpt)}</blockquote>`:'<p class="tf-alert">No exact passage was saved.</p>'}
 ${url?`<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">Inspect original source ↗</a>`:'<p>No original link recorded.</p>'}
 ${p.citation?`<p class="tf-cite">${esc(p.citation)}</p>`:''}`;
}
function thirdReason(c,e){
 const n=e.reasoning,review=c.review,other=c.evidence.filter(x=>x.stance==='challenges'&&x.id!==e.id);
 const block=(name,value)=>value?`<h4>${esc(name)}</h4><p dir="auto">${esc(value)}</p>`:'';
 const machine=/^\s*(provisional\s+)?(codex|machine|automatic|AI\b)/i.test(e.note||'');
 return `<div class="tf-rubric">III · The Third Face</div><h3 tabindex="-1" id="tf-reason-title">The reasoning</h3>
 ${n?.claim_text&&n.claim_text!==c.text?'<p class="tf-alert">Note on an earlier wording. Check before reusing.</p>':''}
 ${Object.entries(thirdFields).map(([k,label])=>block(label,n?.[k])).join('')}
 ${review?block('Recorded review · '+review.verdict+(review.stale?' · needs review':''),review.note):''}
 ${!n&&!review?.note&&!e.note?'<p>No reasoning was recorded for this passage.</p>':!n&&!review?.note?'<p>No personal reasoning note saved.</p>':''}
 <details class="tf-write"><summary>${n?'Edit my note':'Add my note'}</summary>
 <form id="tf-note">${Object.entries(thirdFields).map(([k,label])=>`<label>${label}<textarea name="${k}" maxlength="2000" rows="3">${esc(n?.[k]||'')}</textarea></label>`).join('')}
 <button class="tf-ink" type="submit">Save my note</button><p role="alert"></p></form></details>
 <div role="status" id="tf-notice"></div>
 ${e.note?`<div class="tf-assessment">${block(machine?'Machine assessment · unreviewed':'Saved evidence assessment',e.note)}</div>`:''}
 ${e.stance==='challenges'?'<h4>Recorded challenge</h4><p>The selected passage is marked as challenging this claim.</p>':''}
 ${other.map(x=>`<button class="tf-challenge" data-tf-source="${esc(x.id)}">Read challenge · ${esc(x.record.title||'Attached passage')}</button>`).join('')}
 ${!other.length&&e.stance!=='challenges'?'<p>No challenging passage attached.</p>':''}
 ${c.warnings?.length?`<details><summary>Automated checks · ${c.warnings.length}</summary><ul>${c.warnings.map(w=>`<li>${esc(w)}</li>`).join('')}</ul></details>`:''}`;
}
function thirdList(s){
 s.dirty=false;
 thirdStop(s);
 const claims=s.state.claims.filter(c=>!c.archived);
 s.dialog.dataset.stage='list';s.dialog.scrollTop=0;
 s.body.innerHTML=`<section class="tf-choices"><h2 tabindex="-1">Saved claims</h2>
 ${claims.length?'<p>Select a claim to inspect its linked evidence.</p>':'<p>No active claims saved. Open the evidence chamber to record one.</p>'}
 ${s.binding&&typeof hydraHints==="function"?hydraHints(s.state,claims):""}
 ${claims.map(c=>`<button data-tf-claim="${esc(c.id)}">${esc(c.text)}<small>${c.evidence.length?c.evidence.length+' linked passage'+(c.evidence.length===1?'':'s'):'No passage linked'}</small></button>`).join('')}
 </section>`;
 s.body.querySelector('h2').focus();
}
function thirdShow(s,c,compare=false,eid=''){
 thirdStop(s);
 const e=c.evidence.find(x=>x.id===eid)||c.evidence[0];
 s.claim=c;s.evidence=e;s.dirty=false;
 const d=s.dialog;
 d.dataset.stage=compare?'pair':'selected';
 s.body.innerHTML=`<div class="tf-spread">
 <article class="tf-claim tf-paper" tabindex="0" aria-label="Saved claim">
 <div class="tf-rubric">I · Saved claim</div><h2 tabindex="-1" dir="auto">${esc(c.text)}</h2>
 <p>${esc(c.relation)} · ${c.review?esc(c.review.verdict)+(c.review.stale?' · needs review':' · recorded review'):'Unreviewed'}</p>
 ${e?'<button class="tf-ink tf-compare" data-tf-open>Compare claim and source</button>':'<p>No linked evidence. Attach a captured passage in the evidence chamber.</p>'}
 ${s.binding?revisionActions(c):''}
 <button data-tf-list>Choose another claim</button>
 </article>
 <div class="tf-spine">
 ${s.binding&&e?thirdPlate():''}
 ${e?`<button data-tf-open class="tf-at-root tf-compare">Compare claim and source</button>
 <button data-tf-reason aria-expanded="false" aria-controls="tf-reason">Examine the reasoning</button>`:''}
 </div>
 <article class="tf-source tf-paper" tabindex="0" aria-label="Captured source">
 <div class="tf-rubric">II · Captured source</div>
 ${e?`${c.evidence.length>1?`<label>Linked passage<select id="tf-source">${c.evidence.map((a,i)=>`<option value="${esc(a.id)}" ${a===e?'selected':''}>${i+1} · ${esc(thirdStance[a.stance])} · ${esc(a.record.title)}</option>`).join('')}</select></label>`:''}
 <p class="tf-stance">${esc(thirdStance[e.stance]||'Linked passage')}</p><div class="tf-exact">${thirdSource(e)}</div>
 <p class="tf-preview">${esc(e.record.title||'Source title unavailable')}</p>`:'<p>No source selected.</p>'}
 </article>
 ${e?`<section class="tf-paper tf-reason" id="tf-reason" hidden tabindex="0" aria-label="Recorded reasoning">${thirdReason(c,e)}</section>`:''}
 </div>`;
 s.body.querySelector('h2').focus({preventScroll:true});
 d.scrollTop=0;
}
// One reversible timeline. Only blank vellum moves. The actual reading page
// stays laid out, so neither the ink nor a scrolled passage is scaled.
function thirdEase(t,a,b){
 const u=Math.min(1,Math.max(0,(t-a)/(b-a)));
 return u*u*(3-2*u);
}
function thirdStop(s){
 const m=s.motion;
 if(!m)return;
 cancelAnimationFrame(m.frame);
 m.tail.remove();m.sheet.remove();
 for(const el of [m.lip,m.west,m.east,m.thread,m.panel])el.removeAttribute('style');
 m.panel.inert=false;s.motion=null;
}
function thirdPaint(m){
 const t=m.t,step=(a,b)=>thirdEase(t,a,b);
 const mouth=step(0,.15),stem=step(.135,.33),rise=step(.30,.60);
 const part=step(.19,.58),unroll=step(.555,.875),ink=step(.845,1);
 m.lip.style.transform='scaleY('+(1+mouth*(4.3-3.35*unroll))+')';
 m.thread.style.opacity=1-part;
 m.west.style.transform='rotate('+6*part+'deg)';
 m.east.style.transform='rotate('+-6*part+'deg)';
 m.tail.style.transform='scaleY('+stem+')';
 m.tail.style.opacity=1-ink;
 m.sheet.style.transform='scaleY('+rise+')';
 m.sheet.style.width=(m.tip+(m.width-m.tip)*unroll)+'px';
 m.sheet.style.setProperty('--crease',1-unroll);
 m.sheet.style.opacity=1-step(.97,1);
 m.panel.style.opacity=ink;
}
function thirdMotion(s,panel,plate,mobile){
 const spread=panel.parentElement,box=spread.getBoundingClientRect(),page=panel.getBoundingClientRect();
 const lip=plate.querySelector('.tf-lip'),mouth=lip.getBoundingClientRect();
 const x=mouth.left+mouth.width/2-box.left,y=mouth.top+mouth.height/2-box.top;
 const tip=Math.max(9,mouth.width*.85);
 // Both pieces share a physical edge. On phones the page opens downwards
 // directly below the chin, so the neck only spans the short intervening gap.
 function paper(name,top,height,width,origin){
  const el=document.createElement('div');
  el.className=name;el.setAttribute('aria-hidden','true');
  Object.assign(el.style,{top:top+'px',height:height+'px',width:width+'px',left:x+'px',transformOrigin:'50% '+origin});
  spread.append(el);
  return el;
 }
 const edge=(mobile?page.top:page.bottom)-box.top;
 const tail=paper('tf-tail',Math.min(edge,y)-1,Math.abs(edge-y)+3,tip,mobile?'top':'bottom');
 const sheet=paper('tf-blank',page.top-box.top,page.height,tip,mobile?'top':'bottom');
 panel.inert=true;
 return {panel,lip,tail,sheet,tip,width:page.width,mobile,
  west:plate.querySelector('.tf-west'),east:plate.querySelector('.tf-east'),thread:plate.querySelector('.tf-thread')};
}
function thirdUnfold(s,open,leave=false){
 const panel=$('tf-reason'),b=s.body.querySelector('[data-tf-reason]'),d=s.dialog;
 const plate=s.body.querySelector('.tf-plate'),phone=matchMedia('(max-width:900px)');
 if(s.motion?.leave)return;
 if(open&&panel.hidden)s.pairScroll=d.scrollTop;
 d.dataset.stage='reason';panel.hidden=false;
 b.setAttribute('aria-expanded',String(open));b.textContent=open?'Fold the reasoning':'Examine the reasoning';
 const reduced=()=>d.classList.contains('tf-still')||matchMedia('(prefers-reduced-motion:reduce)').matches;
 function settle(){
  thirdStop(s);
  if(leave){thirdClose(s);return;}
  if(!open){
   panel.hidden=true;d.dataset.stage='pair';
   if(phone.matches)d.scrollTop=s.pairScroll??0;
  }
  (open?$('tf-reason-title'):b).focus({preventScroll:true});
 }
 if(phone.matches&&!s.motion){
  const start=plate||panel;
  if(open||start.getBoundingClientRect().top<60||start.getBoundingClientRect().bottom>d.clientHeight)
   start.scrollIntoView({block:'start',behavior:'instant'});
 }
 if(!plate||reduced()){settle();return;}
 const m=s.motion??=thirdMotion(s,panel,plate,phone.matches);
 cancelAnimationFrame(m.frame);
 m.leave=leave;m.open=open;m.t??=open?0:1;
 const initial=m.t,then=performance.now();
 function tick(now){
  if(s.motion!==m)return;
  if(!thirdCurrent(s)){thirdClose(s);return;}
  if(reduced()||phone.matches!==m.mobile){settle();return;}
  m.t=initial+(open?1:-1)*Math.max(0,now-then)/1750;
  if(open?m.t>=1:m.t<=0){settle();return;}
  thirdPaint(m);
  m.frame=requestAnimationFrame(tick);
 }
 tick(then);
}
function thirdReturn(s){
 if(!thirdDiscard(s))return;
 if(s.dialog.dataset.stage==='reason')thirdUnfold(s,false,true);
 else thirdClose(s);
}
function thirdCurrent(s){
 return thirdReading===s&&s.dialog.open&&s.key===recipientKey&&s.folder===libraryFolder&&s.epoch===folderEpoch&&
  (!s.tree||projectTree.id===s.folder&&manuscriptActive()&&!graftCurrent&&treeSeed===s.seed);
}
function thirdClose(s){
 if(thirdReading!==s)return;
 if(typeof quietBook==='function')quietBook(s.dialog);
 thirdStop(s);thirdReading=null;s.dialog.close();s.dialog.remove();
 if(s.trigger.isConnected)s.trigger.focus({preventScroll:true});
 if(s.view?.isConnected)s.view.scrollTop=s.scroll;
}
function thirdDiscard(s){
 return !s.busy&&(!s.dirty||confirm(s.dialog.dataset.stage==='list'?'Discard the unsaved observation?':'Discard the unsaved reasoning note?'));
}
async function thirdSave(s,form){
 if(!thirdCurrent(s)||s.busy)return;
 const data=Object.fromEntries(new FormData(form));
 const button=form.querySelector('button');
 s.busy=true;button.disabled=true;form.querySelectorAll('textarea').forEach(t=>t.readOnly=true);
 try{
  const value=await api('/api/investigations',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({
   action:'reasoning_note',folder_id:s.folder,revision:s.state.revision,claim_id:s.claim.id,evidence_id:s.evidence.id,...data})});
  if(!thirdCurrent(s))return;
  s.state=value;
  if(investigationProject===s.folder&&investigationState?.revision===value.revision-1)investigationState=value;
  s.claim=value.claims.find(c=>c.id===s.claim.id);s.evidence=s.claim.evidence.find(e=>e.id===s.evidence.id);
  s.dirty=false;
  $('tf-reason').innerHTML=thirdReason(s.claim,s.evidence);
  $('tf-notice').textContent='Note saved. Review unchanged.';
  $('tf-reason').scrollTop=0;$('tf-reason-title').focus({preventScroll:true});
 }catch(err){if(thirdCurrent(s))form.querySelector('[role=alert]').textContent=err.message;}
 finally{s.busy=false;button.disabled=false;form.querySelectorAll('textarea').forEach(t=>t.readOnly=false);}
}
async function openThirdFace(trigger){
 if(thirdReading)return;
 const tree=trigger.hasAttribute('data-third-claims'),folder=tree?projectTree.id:investigationProject;
 if(!folder||folder==='*'||folder!==libraryFolder)return;
 const dialog=document.createElement('dialog'),view=$('concordance-view');
 const s=thirdReading={dialog,tree,folder,trigger,view,scroll:view?.scrollTop,seed:treeSeed,key:recipientKey,epoch:folderEpoch,
  binding:tree&&atmosphere.binding};
 dialog.id='third-face';dialog.setAttribute('aria-label','Compare claim and source');
 dialog.classList.toggle('tf-plain',!s.binding);dialog.classList.toggle('tf-still',!!atmosphere.reduceMotion);
 dialog.innerHTML=`<header><button data-tf-back>← ${tree?'Return to tree':'Return to claim'}</button>
 <span>${esc(researchFolders.find(f=>f.id===folder)?.name||'Project')}</span>
 <small>The Third Face</small></header><div class="tf-body"><p role="status">Opening saved claims…</p></div>`;
 s.body=dialog.querySelector('.tf-body');
 document.body.append(dialog);dialog.showModal();
 dialog.addEventListener('cancel',ev=>{ev.preventDefault();thirdReturn(s);});
 dialog.addEventListener('input',ev=>{if(ev.target.matches('textarea,#wake-observe input'))s.dirty=true;});
 dialog.addEventListener('submit',ev=>{ev.preventDefault();if(ev.target.id==="tf-note")thirdSave(s,ev.target);});
 dialog.addEventListener('change',ev=>{
  if(ev.target.id!=='tf-source')return;
  if(!thirdDiscard(s)){ev.target.value=s.evidence.id;return;}
  const old=dialog.dataset.stage;
  thirdShow(s,s.claim,old!=='selected',ev.target.value);
  if(old==='reason')thirdUnfold(s,true);else $('tf-source').focus();
 });
 dialog.addEventListener('click',ev=>{
  const b=ev.target.closest('button');if(!b)return;
  if(!thirdCurrent(s)){thirdClose(s);return;}
  if(b.hasAttribute('data-tf-back')){thirdReturn(s);}
  else if(b.hasAttribute('data-tf-list')){if(thirdDiscard(s))thirdList(s);}
  else if(b.dataset.tfClaim&&thirdDiscard(s))thirdShow(s,s.state.claims.find(c=>c.id===b.dataset.tfClaim));
  else if(b.hasAttribute('data-tf-open')){
   dialog.dataset.stage='pair';
   const mobile=matchMedia('(max-width:900px)').matches;
   const start=s.body.querySelector(mobile?'.tf-claim h2':'[data-tf-reason]');
   start.focus({preventScroll:true});
   if(mobile)s.body.querySelector('.tf-claim').scrollIntoView({block:'start'});
  }else if(b.hasAttribute('data-tf-reason'))thirdUnfold(s,b.getAttribute('aria-expanded')!=='true');
  else if(b.dataset.tfSource&&thirdDiscard(s)){thirdShow(s,s.claim,true,b.dataset.tfSource);s.body.querySelector('.tf-source').focus();}
 });
 try{
  const state=await api('/api/investigations/'+encodeURIComponent(folder));
  if(!thirdCurrent(s)){thirdClose(s);return;}
  s.state=state;
  const claim=state.claims.find(c=>c.id===trigger.dataset.thirdCompare);
  if(claim)thirdShow(s,claim,!!claim.evidence.length);else thirdList(s);
 }catch(err){if(thirdCurrent(s))s.body.textContent=err.message;else thirdClose(s);}
}
document.addEventListener('click',event=>{
 const button=event.target.closest('[data-third-claims],[data-third-compare]');
 if(button)openThirdFace(button);
});
