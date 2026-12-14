// A view over the existing Graft corpus and passage machinery. Execution is explicit.
let activeHunt=null,huntBusy=false,huntEpoch=0,huntTimer=0,huntQuestion='',huntAdventure='balanced',huntMessage='',huntCandidate='';
const HUNT_CATEGORIES={nearby:'Hidden within the branches',across:'Across the canopy',beyond:'Beyond the familiar'};
function graftBranches(g){return [...(g?.map?.bridges||[]),...(g?.kept_hunt_branches||[]).filter(b=>!g?.map?.bridges?.some(old=>old.id===b.id))];}
function resetHunt(){huntEpoch++;clearTimeout(huntTimer);activeHunt=null;huntBusy=false;huntMessage='';huntCandidate='';huntQuestion='';}
function huntDecision(h,id){return (h?.reviews||[]).filter(r=>r.candidate_id===id).at(-1)?.decision||'unreviewed';}
const HUNT_GROUPS={cross:'New cross-folder leads',within:'New within-folder leads',revisit:'Revisit',uncertain:'Continuity uncertain'};
function huntMemory(b){return activeHunt?.discovery?.[b.id]||{group:'uncertain'};}
function huntLabel(b){
 const m=huntMemory(b), parts=[];
 if(m.group==='revisit'){
  if(m.historical)parts.push('Historical match');
  if(m.shown)parts.push('Previously shown');
  if(m.opened)parts.push('Opened');
  if(m.saved)parts.push('Previously saved');
  parts.push(m.location==='cross'?'Cross-folder':m.location==='within'?'Within folder':'Scope uncertain');
 }else if(m.group==='uncertain')parts.push('Passage or scope match uncertain');
 else if(m.familiar_sources)parts.push('Familiar sources, different passages');
 const decision=huntDecision(activeHunt,b.id);
 if(decision!=='unreviewed')parts.push('This Hunt · '+decision.replaceAll('_',' '));
 return parts.join(' · ');
}
function huntEmptyMessage(result){
 const idx=result.passage_index||{};
 return idx.seed_passages===0||idx.candidate_passages===0||idx.reason?
  'There wasn’t enough readable text to compare. Your Graft is still saved.':
  'No connections qualified. Your Graft is still saved.';
}
function huntSummaryHTML(branches){
 const idx=activeHunt.result.passage_index||{};
 const missing=idx.seed_passages===0||idx.candidate_passages===0||idx.reason;
 const count=key=>branches.filter(b=>huntMemory(b).group===key).length;
 const cross=count('cross'),uncertain=count('uncertain');
 const summary=!branches.length?huntEmptyMessage(activeHunt.result):missing?'Too little eligible captured text to compare.':cross?cross+' new cross-folder '+(cross===1?'lead':'leads'):'No new cross-folder lead qualified.';
 return `<div class="hunt-memory"><p role="status">${summary}</p><small>${count('within')} new within folder · ${count('revisit')} to revisit${uncertain?' · '+uncertain+' uncertain':''}</small></div>`;
}
function huntGroupsHTML(branches){
 const groups=Object.entries(HUNT_GROUPS).map(([key,label])=>[key,label,branches.filter(b=>huntMemory(b).group===key)]);
 scheduleHuntVisibility();
 return `<div class="hunt-memory">
 <small>New means no matching comparison in this library’s available history. All leads still need review.</small>
 ${groups.map(([key,label,items])=>!items.length&&key==='uncertain'?'':`<section class="hunt-category" data-group="${key}"><h5>${label} · ${items.length}</h5>
 ${items.map(b=>`<button class="hunt-candidate" data-hunt-id="${esc(activeHunt.id)}" data-hunt-candidate="${esc(b.id)}" aria-pressed="${b.id===huntCandidate}"><strong>${esc(b.direction)}</strong><small>${esc([HUNT_CATEGORIES[b.category],huntLabel(b)].filter(Boolean).join(' · '))}</small></button>`).join('')}</section>`).join('')}</div>`;
}

// Absence of a receipt is not evidence of reading. The current view stays
// stable while scrolling. The next load projects newly recorded encounters.
const huntReceipts=new WeakMap(),huntWrites=new Set();
let huntObserver,visibilityFrame;
function recordHuntEvent(event,ids){
 const h=activeHunt;
 if(!h||h.status!=='complete'||h.graft_id!==graftCurrent?.id||h.seed!==treeSeed||h.scope_version!==graftCurrent.scope.version)return;
 if(!huntReceipts.has(h))huntReceipts.set(h,new Set());
 const sent=huntReceipts.get(h);
 const fresh=[...new Set(ids)].filter(id=>!sent.has(event+id)&&!h.discovery?.[id]?.[event]&&h.result.bridges.some(b=>b.id===id));
 if(!fresh.length)return;
 fresh.forEach(id=>sent.add(event+id));
 const body=JSON.stringify({action:'hunt_encounter',graft_id:h.graft_id,hunt_id:h.id,candidate_ids:fresh,event});
 const write=api('/api/grafts',{method:'POST',headers:{'Content-Type':'application/json'},body,keepalive:true})
  .catch(()=>{fresh.forEach(id=>sent.delete(event+id));if(activeHunt===h){
   const note=document.querySelector('.hunt-memory small');
   if(note)note.textContent='Could not save viewing history. Newness may be incomplete.';
  }}).finally(()=>huntWrites.delete(write));
 huntWrites.add(write);
}
function scheduleHuntVisibility(){
 if(typeof IntersectionObserver==='undefined'||visibilityFrame)return;
 visibilityFrame=requestAnimationFrame(()=>{
  visibilityFrame=0;huntObserver?.disconnect();
  if(document.hidden||!activeHunt)return;
  huntObserver=new IntersectionObserver(rows=>{
   if(document.hidden)return;
   const ids=[];
   for(const row of rows){
    const el=row.target,r=row.intersectionRect;
    if(!el.isConnected||el.dataset.huntId!==activeHunt?.id||row.intersectionRatio<.5)continue;
    if(el.contains(document.elementFromPoint(r.left+r.width/2,r.top+r.height/2)))ids.push(el.dataset.huntCandidate);
   }
   recordHuntEvent('shown',ids);
  },{threshold:[.5,1]});
  document.querySelectorAll('[data-hunt-id][data-hunt-candidate]').forEach(el=>huntObserver.observe(el));
 });
}
function huntPanelHTML(g,unavailable=false,binding=false){
 if(!treeSeed)return '';
 const history=(g.hunts||[]).filter(h=>h.seed===treeSeed);
 const branches=activeHunt?.result?.bridges||[],chosen=branches.find(b=>b.id===huntCandidate);
 return `<section class="panther-hunt ${huntBusy?'hunt-working':''}" aria-label="Panther’s Hunt"><h4>The Panther’s Hunt</h4>${activeHunt?.result&&!huntBusy?huntSummaryHTML(branches):''}<p>Look beyond the saved vines. Compare this leaf with captured passages throughout your selected collections.</p><details><summary>Shape the hunt</summary><label for="hunt-question">A direction to explore (optional)<textarea id="hunt-question" ${huntBusy?'disabled':''} rows="2" maxlength="2000">${esc(huntQuestion)}</textarea></label><label for="hunt-adventure">Adventurousness<select id="hunt-adventure" ${huntBusy?'disabled':''}>${[['nearby','Closer connections'],['balanced','Balanced · connections & surprises'],['adventurous','More exploratory leads']].map(([v,l])=>`<option value="${v}" ${v===huntAdventure?'selected':''}>${l}</option>`).join('')}</select></label><p>Balanced starts with a 50 / 30 / 20 preference. Available evidence decides the mix; no category is filled by lowering standards.</p></details><button class="quiet-button hunt-start" data-hunt-start ${unavailable||huntBusy||g.stale?'disabled':''}>${huntBusy?'Hunting through captured passages…':binding?'Run Hunt':'Hunt through selected collections ↗'}</button><p>No web searches or research movement. Text stays local; first use may download the semantic model. This button approves the local comparison.</p>${g.stale?'<p>Historical scope: refine this graft before a new hunt or review decision.</p>':''}<p role="status">${esc(huntMessage)}</p>${history.length?`<label>Saved hunts<select id="hunt-history"><option value="">Choose an earlier hunt…</option>${history.map(h=>`<option value="${esc(h.id)}" ${activeHunt?.id===h.id?'selected':''}>${esc(formatDate(h.created))} · ${esc(h.focus||h.adventure)} · ${esc(h.status)}</option>`).join('')}</select></label>`:''}${activeHunt?`<div class="hunt-results"><p>${esc(activeHunt.status)} · ${branches.length} ${branches.length===1?'candidate':'candidates'}${branches.length?' · all unverified':''}</p>${activeHunt.error?`<p role="alert">${esc(activeHunt.error)}</p>`:''}${activeHunt.result?`<details><summary>Coverage &amp; retrieval limits</summary><p>${activeHunt.result.passage_index.lexical_passages||0} target passages scored lexically; ${activeHunt.result.passage_index.semantic_passages||0} compared semantically. ${activeHunt.result.passage_index.semantic_omitted||0} outside the semantic sample. Only captured text is available.</p><p>Folders and lexical/semantic distance guide categories; they do not establish a discipline, originality, independence, or truth.</p></details><button class="quiet-button" data-hunt-export>Export hunt &amp; review history</button>${huntGroupsHTML(branches)}`:''}</div>`:''}${chosen&&!manuscriptActive()?`<article class="hunt-comparison" tabindex="-1"><button class="quiet-button" data-hunt-back>← Back to candidates</button><h4>${esc(chosen.direction)}</h4><p>${esc(chosen.why)}</p><p>${chosen.independence.status==='same_publisher_unconfirmed'?'Shared publisher; independence is unconfirmed.':'Source independence is unconfirmed.'} ${esc(chosen.independence.basis)}</p><p>Passage comparison: ${esc((chosen.relation_diagnostic?.status||'requires_review').replaceAll('_',' '))}. This is a provisional check, not verification.</p>${evidencePairHTML(chosen)}<details><summary>Hypothesis &amp; unresolved evidence</summary>${hypothesisHTML(chosen.hypothesis,chosen.id,false)}</details><p>${esc(chosen.boundary)}</p><p><strong>Next question:</strong> ${esc(chosen.question)}</p><div class="hunt-review"><button class="quiet-button" data-hunt-review="kept_lead" ${g.stale?'disabled':''}>Keep as research lead</button><button class="quiet-button" data-hunt-review="dismissed" ${g.stale?'disabled':''}>Dismiss</button><button class="quiet-button" data-hunt-review="unreviewed" ${g.stale?'disabled':''}>Clear decision</button></div><p>Keeping adds an unverified vine to this graft’s tree. The historical map and other projects’ reviews stay unchanged.</p><button class="quiet-button" data-hunt-refine ${g.stale?'disabled':''}>Prepare follow-up in the originating project ↗</button></article>`:''}</section>`;
}
async function loadHunt(id){
 const epoch=++huntEpoch,key=recipientKey,gid=graftCurrent?.id,seed=treeSeed;clearTimeout(huntTimer);
 if(huntWrites.size)await Promise.all(huntWrites);
 if(epoch!==huntEpoch||key!==recipientKey||gid!==graftCurrent?.id||seed!==treeSeed)return;
 try{const h=await api('/api/grafts',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'get_hunt',graft_id:gid,hunt_id:id})});
  if(epoch!==huntEpoch||key!==recipientKey||gid!==graftCurrent?.id||seed!==treeSeed)return;
  if(h.id!==id||h.graft_id!==gid||h.seed!==seed||h.scope_version!==graftCurrent?.scope.version)return;
  if(activeHunt?.id!==h.id)huntCandidate='';
  activeHunt=h;huntBusy=h.status==='running';huntMessage=h.status==='complete'?(h.result?.bridges?.length?'Captured passages ready to inspect. No relationship is verified.':''):h.error||'Hunting through captured passages…';
  graftCurrent.hunts=[h,...(graftCurrent.hunts||[]).filter(v=>v.id!==h.id)];
  renderTreeDiscovery();if(h.status==='complete'&&h.result?.bridges?.length)moveYale(document.querySelector('.discovery-panther .arbor-beast'),'wake');if(huntBusy)huntTimer=setTimeout(()=>loadHunt(id),1600);
 }catch(e){if(epoch===huntEpoch&&key===recipientKey){huntBusy=false;huntMessage=e.message;renderTreeDiscovery();}}
}
async function startHunt(){
 if(huntBusy||!treeSeed||!graftCurrent)return;
 const epoch=++huntEpoch,key=recipientKey,gid=graftCurrent.id,seed=treeSeed;
 huntBusy=true;huntMessage='Preparing the selected captured corpus…';renderTreeDiscovery();moveYale(document.querySelector('.discovery-panther .arbor-beast'),'wake');
 try{const r=await api('/api/grafts',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'hunt',graft_id:gid,seed,focus:huntQuestion,adventure:huntAdventure,approved:true})});
  if(epoch!==huntEpoch||key!==recipientKey||gid!==graftCurrent?.id||seed!==treeSeed)return;await loadHunt(r.hunt_id);
 }catch(e){if(epoch===huntEpoch&&key===recipientKey){huntBusy=false;huntMessage=e.message;renderTreeDiscovery();}}
}
async function reviewHunt(decision){
 const h=activeHunt,g=graftCurrent,cid=huntCandidate,epoch=huntEpoch,key=recipientKey;if(!h||!cid||g.stale)return;
 try{const result=await api('/api/grafts',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'review_hunt',graft_id:g.id,hunt_id:h.id,candidate_id:cid,decision})});
  const fresh=await api('/api/grafts/'+g.id);if(epoch!==huntEpoch||key!==recipientKey||graftCurrent?.id!==g.id)return;
  activeHunt=result;graftCurrent=fresh;
  const activation=await api('/api/grafts',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'illuminate',graft_id:g.id,seed:treeSeed})});
  if(epoch!==huntEpoch||key!==recipientKey||graftCurrent?.id!==g.id)return;
  treeIllumination=activation;huntMessage=decision==='kept_lead'?'Saved as an unverified research lead.':'Review decision saved; no evidence was changed.';updateTreePerspective();
 }catch(e){if(epoch===huntEpoch&&key===recipientKey){huntMessage=e.message;renderTreeDiscovery();}}
}
function initHunt(){
 document.addEventListener('visibilitychange',scheduleHuntVisibility);
 document.addEventListener('click',e=>{
  const item=e.target.closest('[data-hunt-candidate]');
  if(item&&item.dataset.huntId===activeHunt?.id)recordHuntEvent('shown',[item.dataset.huntCandidate]);
  if(!huntCandidate||!e.target.closest('[data-manuscript-lens="discernment"],[data-at-perspective="discernment"],[data-at-beast="hydra"]'))return;
  const h=activeHunt,id=huntCandidate;
  requestAnimationFrame(()=>{
   if(h===activeHunt&&id===huntCandidate&&manuscriptLens==='discernment'&&$('at-reading')?.open)recordHuntEvent('opened',[id]);
  });
 },true);
 document.addEventListener('input',e=>{if(e.target.id==='hunt-question')huntQuestion=e.target.value;});
 document.addEventListener('change',e=>{if(e.target.id==='hunt-adventure')huntAdventure=e.target.value;if(e.target.id==='hunt-history'&&e.target.value)loadHunt(e.target.value);});
 document.addEventListener('click',async e=>{const b=e.target.closest('[data-hunt-start],[data-hunt-candidate],[data-hunt-review],[data-hunt-export],[data-hunt-refine],[data-hunt-back]');if(!b)return;
  if(b.hasAttribute('data-hunt-start'))startHunt();
  else if(b.hasAttribute('data-hunt-candidate')){
   if(b.dataset.huntId!==activeHunt?.id)return;
   huntCandidate=b.dataset.huntCandidate;
   if(manuscriptActive())setManuscriptLens('discernment');else renderTreeDiscovery();
   recordHuntEvent('opened',[huntCandidate]);
   document.querySelector('.hunt-comparison [data-hunt-back]')?.focus();
  }
  else if(b.hasAttribute('data-hunt-back'))document.querySelector('.hunt-candidate[aria-pressed=true]')?.focus();
  else if(b.hasAttribute('data-hunt-review'))reviewHunt(b.dataset.huntReview);
  else if(b.hasAttribute('data-hunt-export'))download(JSON.stringify({graft_scope:graftCurrent.scope,hunt:activeHunt},null,2),'allusion-panther-hunt.json','application/json');
  else if(b.hasAttribute('data-hunt-refine')){const candidate=activeHunt?.result?.bridges.find(c=>c.id===huntCandidate);if(candidate)await prepareGraftFollowup(candidate,b.closest('.missing-folio')?$('graft-parent-report')?.value:activeHunt.seed);}
 });
}
