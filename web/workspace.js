// Project navigation preserves the folder API and existing saved collections.
let projectTab='research',workspacePage='explore',atlasDisplay='branches';
const intakeMethods=new Map();
function projectInitial(name){return Array.from(text(name).trim())[0]?.toLocaleUpperCase()||'A';}
function workspaceBeast(name){const template=$('workspace-'+name);return template?.innerHTML||'';}
function projectCardsHTML(folders){return folders.map((f,i)=>`<button class="project-card pigment-${i%3}" data-project="${esc(f.id)}"><span class="project-initial" aria-hidden="true">${esc(projectInitial(f.name))}</span><span><strong>${esc(f.name)}</strong><small>${list(f.report_ids).length} saved ${list(f.report_ids).length===1?'item':'items'}${f.has_map?(f.stale?' · New material to connect':' · Map saved'):''}</small><span class="project-card-action">Open project ↗</span></span></button>`).join('');}
function renderWorkspaceHome(){const host=$('workspace-projects');if(!host)return;host.innerHTML=`<div class="workspace-section-heading"><div><h2>Your projects</h2><p>Bring sources and questions together. Discover what connects them.</p></div><button class="quiet-button" data-workspace-projects>View all ↗</button></div>${researchFolders.length?`<div class="project-shelf">${projectCardsHTML(researchFolders.slice(0,4))}</div>`:`<div class="workspace-empty"><h3>Start with a question or a source.</h3><p>Ask a question above for a quick search. Create a project for a longer investigation, your own sources, and a Serendipity map.</p><button class="quiet-button" data-new-project>Create your first project ↗</button></div>`}`;}
function setWorkspacePage(page){workspacePage=page;document.body.dataset.workspace=page;document.querySelectorAll('[data-workspace-nav]').forEach(b=>b.setAttribute('aria-current',b.dataset.workspaceNav===page?'page':'false'));}
function openWorkspaceTree(){setWorkspacePage('tree');$('explore-view').hidden=true;$('library-view').hidden=false;$('page-name').textContent='Your tree';closeNav();renderAccountTree();window.scrollTo(0,0);}
function selectProjectTab(tab){projectTab=['research','questions','map','investigation'].includes(tab)?tab:'research';document.querySelectorAll('[data-project-tab]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.projectTab===projectTab)));document.querySelectorAll('[data-project-panel]').forEach(p=>p.hidden=p.dataset.projectPanel!==projectTab);$('library-grid').hidden=['map','investigation'].includes(projectTab);$('project-map-host').hidden=projectTab!=='map';if(projectTab==='map'){$('project-map-host').append($('intro'));$('intro').hidden=false;renderResearchAtlas();}if(projectTab==='investigation')loadInvestigation(true);renderFolderReports();}
function openProjectIntake(){if(!researchFolders.some(f=>f.id===libraryFolder)){openAddResearch();return;}selectProjectTab('research');const panel=document.querySelector('.source-intake-panel');if(panel){panel.open=true;panel.scrollIntoView({behavior:'smooth',block:'start'});panel.querySelector('[data-intake-method][aria-pressed="true"]')?.focus();}}
function openAddResearch(){const current=researchFolders.find(f=>f.id===libraryFolder);if(workspacePage==='projects'&&current){openProjectIntake();return;}const dialog=$('research-destination');$('destination-existing').innerHTML='<option value="">Create a new project…</option>'+researchFolders.map(f=>`<option value="${esc(f.id)}">${esc(f.name)}</option>`).join('');$('destination-existing').value=current?.id||'';$('destination-name').value='';$('destination-error').textContent='';updateDestination();dialog.showModal();}
function updateDestination(){const existing=$('destination-existing').value;$('destination-name-wrap').hidden=Boolean(existing);$('destination-name').required=!existing;}
async function submitDestination(event){event.preventDefault();if(!connected){$('destination-error').textContent='Connect the research engine before adding sources. Use Settings & sharing for setup.';return;}const key=recipientKey,epoch=folderEpoch;let id=$('destination-existing').value;const button=$('destination-submit');button.disabled=true;try{if(!id){const result=await api('/api/folders',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'create',name:$('destination-name').value.trim(),report_ids:[]})});id=result.folder_id;await loadHistory();}if(key!==recipientKey||epoch!==folderEpoch)return;$('research-destination').close();openFolderLibrary(id);openProjectIntake();}catch(e){$('destination-error').textContent=e.message||'Could not open this project.';}finally{button.disabled=false;}}
function setIntakeMethod(method){if(!['url','pdf','citation','text'].includes(method))return;rememberSourceDraft();intakeMethods.set(libraryFolder,method);const kind=method==='citation'?'url':method;$('source-kind').value=kind;document.querySelectorAll('[data-intake-method]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.intakeMethod===method)));document.querySelectorAll('[data-citation-field]').forEach(e=>e.hidden=method!=='citation');updateSourceKind();rememberSourceDraft();}
function initWorkspace(){
 setWorkspacePage('explore');
 $('open-projects').addEventListener('click',()=>openFolderLibrary(''));
 $('open-library').addEventListener('click',openWorkspaceTree);
 $('global-add-research').addEventListener('click',openAddResearch);
 $('open-dispatches').addEventListener('click',()=>{if(busy){toast('Your research is still running.');return;}$('new-research').click();setResearchMode('news');setIntent({mode:'words'});});
 $('research-destination-form').addEventListener('submit',submitDestination);
 $('destination-existing').addEventListener('change',updateDestination);
 $('destination-cancel').addEventListener('click',()=>$('research-destination').close());
 document.addEventListener('click',e=>{const project=e.target.closest('[data-project]'),tab=e.target.closest('[data-project-tab]'),method=e.target.closest('[data-intake-method]');
  if(project)openFolderLibrary(project.dataset.project);
  else if(tab)selectProjectTab(tab.dataset.projectTab);
  else if(method)setIntakeMethod(method.dataset.intakeMethod);
  else if(e.target.closest('[data-map-view]')){atlasDisplay=e.target.closest('[data-map-view]').dataset.mapView==='list'?'list':'branches';renderResearchAtlas();}
  else if(e.target.closest('[data-workspace-projects]'))openFolderLibrary('');
  else if(e.target.closest('[data-new-project]')){openFolderLibrary('');const creator=$('project-create-panel');creator.open=true;$('folder-name').focus();}
  else if(e.target.closest('[data-project-add]'))openProjectIntake();
  else if(e.target.closest('[data-investigate-report]'))continueReportInProject();
  else if(e.target.closest('[data-add-existing]'))openSavedResearch();
  else if(e.target.closest('[data-home-add]'))openAddResearch();
 });
 renderWorkspaceHome();
}

let researchMenuId='',researchMenuTrigger=null,draggedResearch='',savedResearchTarget='';
function hideResearchMenu(restore=false){const menu=$('research-item-menu');if(menu)menu.hidden=true;if(restore&&researchMenuTrigger?.isConnected)researchMenuTrigger.focus();}
function showResearchMenu(id,trigger,x,y){if(!connected||imported.has(id)||folderSaving)return;researchMenuId=id;researchMenuTrigger=trigger;const menu=$('research-item-menu');menu.querySelector('[data-menu-remove]').hidden=!reportFolder(id);menu.hidden=false;const box=menu.getBoundingClientRect();menu.style.left=Math.max(8,Math.min(x,window.innerWidth-box.width-8))+'px';menu.style.top=Math.max(8,Math.min(y,window.innerHeight-box.height-8))+'px';menu.querySelector('button').focus();}
async function moveResearchItem(id,destination){if(!connected||folderSaving||imported.has(id))return;const current=reportFolder(id);if((current?.id||'')===(destination||''))return;await changeFolder({action:'move',report_ids:[id],folder_id:destination||null});}
function renderSavedResearch(){const folder=researchFolders.find(f=>f.id===savedResearchTarget);$('saved-research-destination').textContent='Adding to: '+(folder?.name||'Project');const available=libraryItems().filter(r=>!imported.has(r.id)&&reportFolder(r.id)?.id!==savedResearchTarget);$('saved-research-list').innerHTML=available.map(r=>`<button class="saved-research-choice" data-save-research="${esc(r.id)}" ${folderSaving?'disabled':''}><strong>${esc(r.title||r.topic)}</strong><small>${esc(reportFolder(r.id)?.name||'Unfiled research')} · Move here ＋</small></button>`).join('')||'<p>No other saved research is available. Add a source or ask a question in this project.</p>';}
function openSavedResearch(){savedResearchTarget=libraryFolder;renderSavedResearch();$('saved-research-dialog').showModal();}
function initResearchDrag(){
 const library=$('library-grid'),menu=$('research-item-menu');
 // A pointer handle complements native HTML dragging and works on touchscreens.
 let pointerDrag=null;
 const clearPointerDrag=()=>{document.querySelector('.research-drag-preview')?.remove();document.querySelectorAll('.drop-ready').forEach(n=>n.classList.remove('drop-ready'));document.body.classList.remove('dragging-research');pointerDrag=null;};
 library.addEventListener('pointerdown',e=>{const handle=e.target.closest('.research-drag'),item=handle?.closest('[data-research-item]');if(!item||e.button!==0||!connected||folderSaving||imported.has(item.dataset.researchItem))return;e.preventDefault();handle.setPointerCapture(e.pointerId);pointerDrag={id:item.dataset.researchItem,pointer:e.pointerId,x:e.clientX,y:e.clientY,active:false,title:item.querySelector('strong')?.textContent||'Research'};});
 document.addEventListener('pointermove',e=>{if(!pointerDrag||e.pointerId!==pointerDrag.pointer)return;if(!pointerDrag.active&&Math.hypot(e.clientX-pointerDrag.x,e.clientY-pointerDrag.y)<8)return;pointerDrag.active=true;document.body.classList.add('dragging-research');let preview=document.querySelector('.research-drag-preview');if(!preview){preview=document.createElement('div');preview.className='research-drag-preview';preview.textContent=pointerDrag.title;document.body.append(preview);}preview.style.left=Math.max(8,Math.min(e.clientX+14,window.innerWidth-240))+'px';preview.style.top=Math.max(8,e.clientY-40)+'px';const target=document.elementFromPoint(e.clientX,e.clientY)?.closest('[data-project],[data-history-folder]');document.querySelectorAll('.drop-ready').forEach(n=>n.classList.toggle('drop-ready',n===target));target?.classList.add('drop-ready');});
 document.addEventListener('pointerup',async e=>{if(!pointerDrag||e.pointerId!==pointerDrag.pointer)return;const drag=pointerDrag,target=document.elementFromPoint(e.clientX,e.clientY)?.closest('[data-project],[data-history-folder]'),destination=target?.dataset.project||target?.dataset.historyFolder;clearPointerDrag();if(drag.active&&destination&&researchFolders.some(f=>f.id===destination))await moveResearchItem(drag.id,destination);});
 document.addEventListener('pointercancel',clearPointerDrag);
 library.addEventListener('contextmenu',e=>{const item=e.target.closest('[data-research-item]');if(!item||!connected||imported.has(item.dataset.researchItem))return;e.preventDefault();showResearchMenu(item.dataset.researchItem,item.querySelector('[data-item-menu]'),e.clientX,e.clientY);});
 library.addEventListener('click',e=>{const button=e.target.closest('[data-item-menu]');if(!button)return;const r=button.getBoundingClientRect();showResearchMenu(button.dataset.itemMenu,button,r.left,r.bottom);});
 library.addEventListener('keydown',e=>{const item=e.target.closest('[data-research-item]');if(item&&(e.key==='ContextMenu'||e.shiftKey&&e.key==='F10')){e.preventDefault();const button=item.querySelector('[data-item-menu]'),r=button.getBoundingClientRect();showResearchMenu(item.dataset.researchItem,button,r.left,r.bottom);}});
 library.addEventListener('dragstart',e=>{const item=e.target.closest('[data-research-item]');if(!item||item.draggable!==true||folderSaving){e.preventDefault();return;}draggedResearch=item.dataset.researchItem;e.dataTransfer.setData('application/x-allusion-research',draggedResearch);e.dataTransfer.effectAllowed='move';document.body.classList.add('dragging-research');});
 document.addEventListener('dragend',()=>{draggedResearch='';document.body.classList.remove('dragging-research');document.querySelectorAll('.drop-ready').forEach(e=>e.classList.remove('drop-ready'));});
 function target(e){return e.target.closest('[data-project],[data-history-folder]');}
 document.addEventListener('dragover',e=>{const t=target(e);if(!t||!draggedResearch||folderSaving)return;e.preventDefault();e.dataTransfer.dropEffect='move';t.classList.add('drop-ready');});
 document.addEventListener('dragleave',e=>{const t=target(e);if(t&&!t.contains(e.relatedTarget))t.classList.remove('drop-ready');});
 document.addEventListener('drop',async e=>{const t=target(e);if(!t||!draggedResearch)return;e.preventDefault();const id=e.dataTransfer.getData('application/x-allusion-research'),destination=t.dataset.project||t.dataset.historyFolder;document.querySelectorAll('.drop-ready').forEach(n=>n.classList.remove('drop-ready'));document.body.classList.remove('dragging-research');if(id===draggedResearch&&libraryItems().some(r=>r.id===id)&&researchFolders.some(f=>f.id===destination))await moveResearchItem(id,destination);draggedResearch='';});
 document.addEventListener('click',e=>{if(!menu.contains(e.target)&&!e.target.closest('[data-item-menu]'))hideResearchMenu();});
 menu.addEventListener('keydown',e=>{const buttons=[...menu.querySelectorAll('button')].filter(b=>!b.hidden),i=buttons.indexOf(document.activeElement);if(e.key==='Escape'){e.preventDefault();hideResearchMenu(true);}else if(['ArrowDown','ArrowUp','Home','End'].includes(e.key)){e.preventDefault();buttons[e.key==='Home'?0:e.key==='End'?buttons.length-1:(i+(e.key==='ArrowDown'?1:-1)+buttons.length)%buttons.length].focus();}else if(e.key==='Tab')hideResearchMenu();});
 menu.addEventListener('click',async e=>{if(e.target.closest('[data-menu-open]')){hideResearchMenu();openReport(researchMenuId);}else if(e.target.closest('[data-menu-remove]')){hideResearchMenu();await moveResearchItem(researchMenuId,'');}else if(e.target.closest('[data-menu-move]')){hideResearchMenu();$('research-move-target').innerHTML=folderOptions(reportFolder(researchMenuId)?.id||'');$('research-move-dialog').showModal();}});
 $('research-move-form').addEventListener('submit',async e=>{e.preventDefault();const id=researchMenuId,target=$('research-move-target').value;$('research-move-dialog').close();await moveResearchItem(id,target);});
 document.querySelector('[data-move-cancel]').addEventListener('click',()=>$('research-move-dialog').close());
 document.querySelector('[data-saved-close]').addEventListener('click',()=>$('saved-research-dialog').close());
 $('saved-research-list').addEventListener('click',async e=>{const b=e.target.closest('[data-save-research]');if(!b||folderSaving)return;b.disabled=true;await moveResearchItem(b.dataset.saveResearch,savedResearchTarget);renderSavedResearch();});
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
