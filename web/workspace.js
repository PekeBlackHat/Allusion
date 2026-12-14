// Project navigation preserves the folder API and existing saved collections.
let projectTab='research',workspacePage='explore',atlasDisplay='branches';
const intakeMethods=new Map();
function projectInitial(name){return Array.from(text(name).trim())[0]?.toLocaleUpperCase()||'A';}
function workspaceBeast(name){const template=$('workspace-'+name);return template?.innerHTML||'';}
function projectCardsHTML(folders){return folders.map((f,i)=>`<button class="project-card pigment-${i%3}" data-project="${esc(f.id)}" data-drop-folder="${esc(f.id)}"><span class="project-initial" aria-hidden="true">${esc(projectInitial(f.name))}</span><span><strong>${esc(f.name)}</strong><small>${list(f.report_ids).length?list(f.report_ids).length+' saved '+(list(f.report_ids).length===1?'item':'items'):'Empty folder · drop research here'}${f.has_map?(f.stale?' · New material to connect':' · Map saved'):''}</small><span class="project-card-action">Open project ↗</span></span></button>`).join('');}
function renderWorkspaceHome(){const host=$('workspace-projects');if(!host)return;host.innerHTML=`<div class="workspace-section-heading"><div><h2>Your projects</h2><p>Bring sources and questions together. Discover what connects them.</p></div><button class="quiet-button" data-workspace-projects>View all ↗</button></div>${researchFolders.length?`<div class="project-shelf">${projectCardsHTML(researchFolders.slice(0,4))}</div>`:`<div class="workspace-empty"><h3>Start with a question or a source.</h3><p>Ask a question above for a quick search. Create a project for a longer investigation, your own sources, and a Serendipity map.</p><button class="quiet-button" data-new-project>Create your first project ↗</button></div>`}`;}
function setWorkspacePage(page){if(page!=='concordance')parkManuscriptTree();if($('concordance-view'))$('concordance-view').hidden=page!=='concordance';workspacePage=page;document.body.dataset.workspace=page;document.querySelectorAll('[data-workspace-nav]').forEach(b=>b.setAttribute('aria-current',b.dataset.workspaceNav===page?'page':'false'));}
const projectTree={id:'',back:null};
function openWorkspaceTree(){setWorkspacePage('tree');$('explore-view').hidden=true;$('library-view').hidden=false;$('page-name').textContent='Your tree';closeNav();renderAccountTree();window.scrollTo(0,0);}
function selectProjectTab(tab){$('report-actions').hidden=!['research','questions'].includes(tab);projectTab=['research','questions','map','investigation'].includes(tab)?tab:'research';document.querySelectorAll('[data-project-tab]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.projectTab===projectTab)));document.querySelectorAll('[data-project-panel]').forEach(p=>p.hidden=p.dataset.projectPanel!==projectTab);$('library-grid').hidden=['map','investigation'].includes(projectTab);if($('research-tools'))$('research-tools').hidden=['map','investigation'].includes(projectTab);$('project-map-host').hidden=projectTab!=='map';if(projectTab==='map'){$('project-map-host').append($('intro'));$('intro').hidden=false;renderResearchAtlas();}if(projectTab==='investigation')loadInvestigation(true);renderFolderReports();}
function openProjectIntake(){if(!researchFolders.some(f=>f.id===libraryFolder)){openAddResearch();return;}selectProjectTab('research');const panel=document.querySelector('.source-intake-panel');if(panel){panel.open=true;panel.scrollIntoView({behavior:'smooth',block:'start'});panel.querySelector('[data-intake-method][aria-pressed="true"]')?.focus();}}
function openAddResearch(){const current=researchFolders.find(f=>f.id===libraryFolder);if(workspacePage==='projects'&&current){openProjectIntake();return;}const dialog=$('research-destination');$('destination-existing').innerHTML='<option value="">Create a new project…</option>'+researchFolders.map(f=>`<option value="${esc(f.id)}">${esc(f.name)}</option>`).join('');$('destination-existing').value=current?.id||'';$('destination-name').value='';$('destination-error').textContent='';updateDestination();dialog.showModal();}
function updateDestination(){const existing=$('destination-existing').value;$('destination-name-wrap').hidden=Boolean(existing);$('destination-name').required=!existing;}
async function submitDestination(event){event.preventDefault();if(!connected){$('destination-error').textContent='Connect the research engine before adding sources. Use Settings & sharing for setup.';return;}const key=recipientKey,epoch=folderEpoch;let id=$('destination-existing').value;const button=$('destination-submit');button.disabled=true;try{if(!id){const result=await api('/api/folders',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'create',name:$('destination-name').value.trim(),report_ids:[]})});id=result.folder_id;await loadHistory();}if(key!==recipientKey||epoch!==folderEpoch)return;$('research-destination').close();openFolderLibrary(id,'research');openProjectIntake();}catch(e){$('destination-error').textContent=e.message||'Could not open this project.';}finally{button.disabled=false;}}
function setIntakeMethod(method){if(!['url','pdf','citation','text'].includes(method))return;rememberSourceDraft();intakeMethods.set(libraryFolder,method);const kind=method==='citation'?'url':method;$('source-kind').value=kind;document.querySelectorAll('[data-intake-method]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.intakeMethod===method)));document.querySelectorAll('[data-citation-field]').forEach(e=>e.hidden=method!=='citation');updateSourceKind();rememberSourceDraft();}
function initWorkspace(){
 initArborBeasts();
 initConcordance();
 initAssociations();
 initHunt();
 initLivingManuscript();
 initReportRename();
 setWorkspacePage('explore');
 $('open-projects').addEventListener('click',()=>openFolderLibrary(''));

 $('global-add-research').addEventListener('click',openAddResearch);
 $('research-destination-form').addEventListener('submit',submitDestination);
 $('destination-existing').addEventListener('change',updateDestination);
 $('destination-cancel').addEventListener('click',()=>$('research-destination').close());
 document.addEventListener('click',e=>{const project=e.target.closest('[data-project]'),tab=e.target.closest('[data-project-tab]'),method=e.target.closest('[data-intake-method]');
  if(project)openFolderLibrary(project.dataset.project);
  else if(tab)selectProjectTab(tab.dataset.projectTab);
  else if(method)setIntakeMethod(method.dataset.intakeMethod);
  else if(e.target.closest('[data-map-view]')){atlasDisplay=e.target.closest('[data-map-view]').dataset.mapView==='list'?'list':'branches';renderResearchAtlas();}
  else if(e.target.closest('[data-workspace-projects]'))openFolderLibrary('');
  else if(e.target.closest('[data-new-project]'))openEmptyFolder();
  else if(e.target.closest('[data-project-add]'))openProjectIntake();
  else if(e.target.closest('[data-investigate-report]'))continueReportInProject();
  else if(e.target.closest('[data-home-add]'))openAddResearch();
 });
 renderWorkspaceHome();
}

let researchMenuId='',researchMenuTrigger=null,draggedResearch='',moveIds=[],moveUndo=null;let draggedIds=[];
function hideResearchMenu(restore=false){const menu=$('research-item-menu');if(menu)menu.hidden=true;if(restore&&researchMenuTrigger?.isConnected)researchMenuTrigger.focus();}
function showResearchMenu(id,trigger,x,y){if(!connected||imported.has(id)||folderSaving)return;researchMenuId=id;researchMenuTrigger=trigger;const menu=$('research-item-menu');menu.querySelector('[data-menu-remove]').hidden=!reportFolder(id);menu.hidden=false;const box=menu.getBoundingClientRect();menu.style.left=Math.max(8,Math.min(x,window.innerWidth-box.width-8))+'px';menu.style.top=Math.max(8,Math.min(y,window.innerHeight-box.height-8))+'px';menu.querySelector('button').focus();}
function clearMoveUndo(){moveUndo=null;const host=$('research-move-feedback');if(host)host.hidden=true;}
function movementIds(id){return selectedReports.has(id)?[...selectedReports]:[id];}
async function moveResearchItem(id,destination){return moveResearchItems([id],destination);}
async function moveResearchItems(ids,destination){
 if(!connected||folderSaving)return;const unique=[...new Set(ids)].filter(id=>!imported.has(id)&&(reportFolder(id)?.id||'')!==(destination||''));
 if(!unique.length){toast('These items are already in that destination.');return;}
 if(destination&&!researchFolders.some(f=>f.id===destination)){toast('Choose an existing project.');return;}
 const key=recipientKey,epoch=folderEpoch,name=researchFolders.find(f=>f.id===destination)?.name||'Unfiled research';
 const result=await changeFolder({action:'move',report_ids:unique,folder_id:destination||null});
 if(result?.move_receipt&&key===recipientKey&&epoch===folderEpoch){moveUndo={receipt:result.move_receipt,key,epoch};const host=$('research-move-feedback');host.hidden=false;host.querySelector('[data-move-message]').textContent=`${unique.length} ${unique.length===1?'item':'items'} moved to ${name}. Reports and evidence history kept.`;host.querySelector('[data-undo-move]').focus();}
}
function openMoveDialog(ids){moveIds=[...new Set(ids)].filter(id=>!imported.has(id));if(!moveIds.length)return;$('research-move-target').innerHTML=folderOptions(reportFolder(moveIds[0])?.id||'');$('research-move-description').textContent=`Move ${moveIds.length} saved ${moveIds.length===1?'item':'items'}. Each item belongs to one project. This changes membership, keeps reports intact, and leaves existing evidence assessments in their original project.`;$('research-move-dialog').showModal();}
async function undoResearchMove(){const undo=moveUndo;if(!undo||folderSaving||undo.key!==recipientKey||undo.epoch!==folderEpoch)return;const result=await changeFolder({action:'undo_move',receipt:undo.receipt});if(result){clearMoveUndo();$('library-search')?.focus();}}
function openEmptyFolder(){if(!connected||folderSaving)return;$('folder-name').value='';$('empty-folder-dialog').showModal();$('folder-name').focus();}
function researchDropTarget(node){const target=node?.closest('[data-drop-folder]');if(!target)return null;const id=target.dataset.dropFolder;return id===''||researchFolders.some(f=>f.id===id)?{element:target,id}:null;}
function initResearchDrag(){
 const library=document,menu=$('research-item-menu');
 let dragContext=null,suppressClickUntil=0;
 document.addEventListener('click',e=>{if(Date.now()<suppressClickUntil){e.preventDefault();e.stopPropagation();}},true);
 $('folder-create').addEventListener('submit',async e=>{e.preventDefault();if(folderSaving)return;const result=await changeFolder({action:'create',name:$('folder-name').value,report_ids:[]});if(result)$('empty-folder-dialog').close();});
 $('empty-folder-cancel').addEventListener('click',()=>$('empty-folder-dialog').close());
 // A pointer handle complements native HTML dragging and works on touchscreens.
 let pointerDrag=null;
 const clearPointerDrag=()=>{document.querySelector('.research-drag-preview')?.remove();document.querySelectorAll('.drop-ready').forEach(n=>n.classList.remove('drop-ready'));document.body.classList.remove('dragging-research');pointerDrag=null;};
 library.addEventListener('pointerdown',e=>{const handle=e.target.closest('.research-drag'),item=handle?.closest('[data-research-item]');if(!item||e.button!==0||!connected||folderSaving||imported.has(item.dataset.researchItem))return;e.preventDefault();handle.setPointerCapture(e.pointerId);pointerDrag={ids:movementIds(item.dataset.researchItem),id:item.dataset.researchItem,pointer:e.pointerId,x:e.clientX,y:e.clientY,active:false,key:recipientKey,epoch:folderEpoch,title:item.querySelector('strong')?.textContent||item.querySelector('[data-open-report]')?.textContent||'Research'};});
 document.addEventListener('pointermove',e=>{if(!pointerDrag||e.pointerId!==pointerDrag.pointer)return;if(!pointerDrag.active&&Math.hypot(e.clientX-pointerDrag.x,e.clientY-pointerDrag.y)<8)return;pointerDrag.active=true;document.body.classList.add('dragging-research');let preview=document.querySelector('.research-drag-preview');if(!preview){preview=document.createElement('div');preview.className='research-drag-preview';document.body.append(preview);}preview.style.left=Math.max(8,Math.min(e.clientX+14,window.innerWidth-240))+'px';preview.style.top=Math.max(8,e.clientY-40)+'px';const target=researchDropTarget(document.elementFromPoint(e.clientX,e.clientY));document.querySelectorAll('.drop-ready').forEach(n=>n.classList.remove('drop-ready'));target?.element.classList.add('drop-ready');preview.textContent=target?`Move ${pointerDrag.ids.length} to ${researchFolders.find(f=>f.id===target.id)?.name||'Unfiled'}`:`Move ${pointerDrag.ids.length} · Drop on a folder (Esc cancels)`;const history=$('history'),box=history.getBoundingClientRect();if(e.clientX>=box.left&&e.clientX<=box.right){if(e.clientY<box.top+35)history.scrollTop-=14;else if(e.clientY>box.bottom-35)history.scrollTop+=14;}});
 document.addEventListener('pointerup',async e=>{if(!pointerDrag||e.pointerId!==pointerDrag.pointer)return;const drag=pointerDrag,target=researchDropTarget(document.elementFromPoint(e.clientX,e.clientY));clearPointerDrag();if(!drag.active)return;suppressClickUntil=Date.now()+400;if(target&&drag.key===recipientKey&&drag.epoch===folderEpoch)await moveResearchItems(drag.ids,target.id);else toast('Move canceled. Drop onto a folder or Unfiled.');});
 document.addEventListener('pointercancel',clearPointerDrag);
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&pointerDrag){clearPointerDrag();toast('Move canceled.');}});
 window.addEventListener('blur',clearPointerDrag);
 library.addEventListener('contextmenu',e=>{const item=e.target.closest('[data-research-item]');if(!item||!connected||imported.has(item.dataset.researchItem))return;e.preventDefault();showResearchMenu(item.dataset.researchItem,item.querySelector('[data-item-menu]'),e.clientX,e.clientY);});
 library.addEventListener('click',e=>{const button=e.target.closest('[data-item-menu]');if(!button)return;const r=button.getBoundingClientRect();showResearchMenu(button.dataset.itemMenu,button,r.left,r.bottom);});
 library.addEventListener('keydown',e=>{const item=e.target.closest('[data-research-item]');if(item&&(e.key==='ContextMenu'||e.shiftKey&&e.key==='F10')){e.preventDefault();const button=item.querySelector('[data-item-menu]'),r=button.getBoundingClientRect();showResearchMenu(item.dataset.researchItem,button,r.left,r.bottom);}});
 library.addEventListener('dragstart',e=>{const item=e.target.closest('[data-research-item]');if(!item)return;if(item.draggable!==true||folderSaving){e.preventDefault();return;}draggedResearch=item.dataset.researchItem;draggedIds=movementIds(draggedResearch);dragContext={key:recipientKey,epoch:folderEpoch};e.dataTransfer.setData('application/x-allusion-research',draggedResearch);e.dataTransfer.effectAllowed='move';document.body.classList.add('dragging-research');});
 document.addEventListener('dragend',()=>{draggedResearch='';draggedIds=[];dragContext=null;document.body.classList.remove('dragging-research');document.querySelectorAll('.drop-ready').forEach(e=>e.classList.remove('drop-ready'));});
 document.addEventListener('dragover',e=>{const t=researchDropTarget(e.target);if(!t||!draggedResearch||folderSaving)return;e.preventDefault();e.dataTransfer.dropEffect='move';t.element.classList.add('drop-ready');});
 document.addEventListener('dragleave',e=>{const t=researchDropTarget(e.target);if(t&&!t.element.contains(e.relatedTarget))t.element.classList.remove('drop-ready');});
 document.addEventListener('drop',async e=>{const t=researchDropTarget(e.target);if(!t||!draggedResearch)return;e.preventDefault();const id=e.dataTransfer.getData('application/x-allusion-research'),ids=[...draggedIds],valid=id===draggedResearch&&dragContext?.key===recipientKey&&dragContext?.epoch===folderEpoch&&libraryItems().some(r=>r.id===id);document.querySelectorAll('.drop-ready').forEach(n=>n.classList.remove('drop-ready'));document.body.classList.remove('dragging-research');draggedResearch='';draggedIds=[];dragContext=null;suppressClickUntil=Date.now()+400;if(valid)await moveResearchItems(ids,t.id);});
 document.addEventListener('click',e=>{if(!menu.contains(e.target)&&!e.target.closest('[data-item-menu]'))hideResearchMenu();});
 menu.addEventListener('keydown',e=>{const buttons=[...menu.querySelectorAll('button')].filter(b=>!b.hidden),i=buttons.indexOf(document.activeElement);if(e.key==='Escape'){e.preventDefault();hideResearchMenu(true);}else if(['ArrowDown','ArrowUp','Home','End'].includes(e.key)){e.preventDefault();buttons[e.key==='Home'?0:e.key==='End'?buttons.length-1:(i+(e.key==='ArrowDown'?1:-1)+buttons.length)%buttons.length].focus();}else if(e.key==='Tab')hideResearchMenu();});
 menu.addEventListener('click',async e=>{if(e.target.closest('[data-menu-open]')){hideResearchMenu();openReport(researchMenuId);}else if(e.target.closest('[data-menu-remove]')){hideResearchMenu();await moveResearchItem(researchMenuId,'');}else if(e.target.closest('[data-menu-move]')){hideResearchMenu();openMoveDialog([researchMenuId]);}});
 $('research-move-form').addEventListener('submit',async e=>{e.preventDefault();const ids=[...moveIds],target=$('research-move-target').value;$('research-move-dialog').close();await moveResearchItems(ids,target);});
 document.querySelector('[data-move-cancel]').addEventListener('click',()=>$('research-move-dialog').close());
 document.addEventListener('click',async e=>{
  if(e.target.closest('[data-select-visible]')){currentLibraryItems().filter(r=>!imported.has(r.id)).forEach(r=>selectedReports.add(r.id));renderFolderReports();}
  else if(e.target.closest('[data-clear-selected]')){selectedReports.clear();renderFolderReports();}
  else if(e.target.closest('[data-move-selected]'))openMoveDialog([...selectedReports]);
  else if(e.target.closest('[data-undo-move]'))await undoResearchMove();
  else if(e.target.closest('[data-dismiss-move]'))clearMoveUndo();
  else if(e.target.closest('[data-research-tool]'))await openResearchTool(e.target.closest('[data-research-tool]').dataset.researchTool);
 });
 window.addEventListener('resize',()=>hideResearchMenu());
}

async function continueReportInProject(){
 if(!connected||!activeId||imported.has(activeId)||folderSaving)return;
 const reportId=activeId,question=activeReport.topic,key=recipientKey,epoch=folderEpoch;
 folderSaving=true;
 try{
  let id=reportFolder(reportId)?.id;
  if(!id){const result=await api('/api/folders',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'create',name:question.slice(0,80),report_ids:[reportId]})});id=result.folder_id;await loadHistory();}
  folderSaving=false;
  if(key!==recipientKey||epoch!==folderEpoch)return;
  openFolderLibrary(id,'investigation');await loadInvestigation(true);
  if(key===recipientKey&&id===libraryFolder&&!investigationState?.profile?.question&&$('adaptive-question'))$('adaptive-question').value=question.slice(0,2000);
 }catch(e){toast(e.message||'Could not open a project. Your report is still saved.');}
 finally{folderSaving=false;}
}

// These routes reveal existing workflows; they never start research or alter evidence.
function projectDeskHTML(folder){return `<aside class="project-desk" aria-label="Project research tools"><div class="desk-status" id="project-desk-status">Opening saved research status…</div><div class="desk-routes"><button data-research-tool="run"><span>Ⅰ</span><strong>Continue research</strong><small>Depth, saved directions &amp; access limits</small></button><button data-research-tool="claims"><span>Ⅱ</span><strong>Review the evidence</strong><small>Claims, passages &amp; counterevidence</small></button><button data-project-tab="map"><span>Ⅲ</span><strong>Connect this project</strong><small>Serendipity leads, then hypothesis review</small></button></div><details class="desk-more"><summary>Vocabulary, comparisons &amp; exports</summary><button class="quiet-button" data-research-tool="compass">Define research vocabulary</button><button class="quiet-button" data-research-tool="compare">Compare captured passages</button><button class="quiet-button" data-research-tool="dossier">Export evidence dossier</button><button class="quiet-button" data-research-tool="model">Model setup &amp; recovery</button><p>Project membership is context, not evidence. Maps propose leads; your assessments stay separate.</p></details></aside>`;}
async function loadProjectDesk(id){const key=recipientKey,epoch=folderEpoch;try{const [state,run]=await Promise.all([api('/api/investigations/'+encodeURIComponent(id)),api('/api/adaptive/'+encodeURIComponent(id))]);if(id!==libraryFolder||key!==recipientKey||epoch!==folderEpoch)return;const claims=state.claims.filter(c=>!c.archived),reviewed=claims.filter(c=>c.review&&!c.review.stale).length;const pending=list(run?.tasks).filter(t=>['ready','working','proposed','deferred'].includes(t.status)).length;const host=$('project-desk-status');if(host)host.textContent=`${claims.length} claims · ${claims.length-reviewed} awaiting current human review${run?' · Last run: '+text(run.status).replaceAll('_',' ')+(pending?' · '+pending+' unfinished directions':''):''}`;}catch{if(id===libraryFolder&&key===recipientKey&&$('project-desk-status'))$('project-desk-status').textContent='Saved status unavailable. Open Investigation to retry.';}}
async function openResearchTool(tool){const id=libraryFolder,key=recipientKey;selectProjectTab('investigation');await loadInvestigation(false);if(id!==libraryFolder||key!==recipientKey)return;let target;
 if(tool==='dossier'){await exportInvestigation('html');return;}
 if(tool==='compass')target=document.querySelector('.investigation-scope');
 else if(tool==='run'){await loadAdaptive();target=adaptiveFolder===id&&adaptiveCurrent?$('adaptive-run'):$('adaptive-plan-form');}
 else if(tool==='model')target=document.querySelector('.model-status-panel');
 else if(tool==='compare')target=document.querySelector('.evidence-finder')||document.querySelector('.claim-review-workspace');
 else target=document.querySelector('.claim-review-workspace');
 if(target){if(target.tagName==='DETAILS')target.open=true;target.scrollIntoView({behavior:'smooth',block:'start'});const focus=target.querySelector('summary,button,input,textarea');focus?.focus({preventScroll:true});}
}

function renderReportRename(){const panel=$('report-rename');if(!panel)return;panel.hidden=!connected||!activeId||activeId.startsWith('import-');panel.open=false;$('report-name').value=(activeReport?.display_title||$('report-title').textContent||'').slice(0,160);$('report-name').placeholder=($('report-title').textContent||'Choose a short title').slice(0,160);$('report-name-error').textContent='';}
function initReportRename(){const form=$('report-rename-form');if(!form)return;form.addEventListener('submit',e=>{e.preventDefault();saveReportTitle($('report-name').value);});$('report-name-reset').addEventListener('click',()=>saveReportTitle(''));}
let reportTitleSaving=false;
async function saveReportTitle(title){
 if(reportTitleSaving||!connected||!activeId||activeId.startsWith('import-'))return;
 const id=activeId,key=recipientKey;reportTitleSaving=true;const buttons=[...$('report-rename-form').querySelectorAll('button')];buttons.forEach(b=>b.disabled=true);
 try{const result=await api('/api/report-title',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({report_id:id,title})});
 if(key!==recipientKey)return;
 await loadHistory();
 if(key!==recipientKey||id!==activeId)return;
 activeReport.display_title=result.display_title;$('report-title').textContent=result.display_title||entries.find(r=>r.id===id)?.title||activeReport.topic;renderReportRename();toast(result.display_title?'Investigation renamed.':'Automatic title restored.');
 }catch(e){if(key===recipientKey&&id===activeId)$('report-name-error').textContent=e.message||'Could not save this title.';}
 finally{reportTitleSaving=false;buttons.forEach(b=>b.disabled=false);}
}
