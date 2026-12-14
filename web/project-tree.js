// The standard tree and Living Binding share the same scope, selection and plate.

function canopyMode(){return !!(projectTree.id||atmosphere.binding)}
function scopeReports(){
 if(!projectTree.id)return entries;
 if(graftCurrent)return entries.filter(e=>Object.hasOwn(graftCurrent.scope.reports,e.id));
 if(projectTree.id==='*')return entries;
 const ids=new Set(researchFolders.find(f=>f.id===projectTree.id)?.report_ids||[]);
 return entries.filter(e=>ids.has(e.id));
}
function projectName(){return projectTree.id==='*'?'All projects':researchFolders.find(f=>f.id===projectTree.id)?.name||'Project'}
function leaveProjectTree(){
 projectTree.id='';projectTree.back=null;atmosphere.scopeKey='';atmosphere.drawer='';
 atmosphere.switching='';atmosphere.navigationEpoch=(atmosphere.navigationEpoch||0)+1;
 resetConcordance();clearRootTrail();
 try{sessionStorage.removeItem('allusion-atmosphere-v1')}catch{}
}
function openProjectTree(id,seed='',zoom=1){
 if(id!=='*'&&!researchFolders.some(f=>f.id===id))return;
 rememberSourceDraft();leaveProjectTree();
 projectTree.id=id;libraryFolder=id;manuscriptMode='living';atmosphere.zoom=zoom;
 treeSeed=scopeReports().some(e=>e.id===seed)?seed:'';
 if(id!=='*')graftSelection.add(id);
 openConcordance();
}
function projectReturn(){
 const back=projectTree.back;
 if(!back)return;
 openProjectTree(back.id,back.seed,back.zoom);
 const leaf=document.querySelector('#at-scene .lb-picked');
 (leaf||$('tree-scope'))?.focus({preventScroll:true});
 if($('concordance-view'))$('concordance-view').scrollTop=back.scroll;
}
function rememberProject(){
 if(projectTree.id&&!projectTree.back)projectTree.back={id:projectTree.id,seed:treeSeed,zoom:atmosphere.zoom,scroll:$('concordance-view').scrollTop};
}
function projectControls(){
 const scene=$('at-scene'),id=projectTree.id;
 scene.classList.toggle('project-tree',!!id);
 if(!id)return;
 scene.classList.toggle('standard-tree',!atmosphere.binding);
 scene.classList.toggle('in-comparison',!!projectTree.back);
 const select=$('tree-scope'),options=researchFolders.map(f=>`<option value="${esc(f.id)}">${esc(f.name)}</option>`).join('')+'<option value="*">All projects</option>';
 if(select.innerHTML!==options)select.innerHTML=options;
 select.value=id;
 const g=graftCurrent;
 for(const beast of scene.querySelectorAll('[data-at-beast="hydra"],[data-at-beast="manticore"]')){
  const claims=atmosphere.binding&&!g&&id!=='*'&&connected&&scopeReports().length;
  const name=beast.dataset.atBeast==='hydra'?'Hydra':'Manticore';
  const label=claims?(name==='Hydra'?'Competing explanations':'Revision history')+' · Saved claims':(name==='Hydra'?'Compare passages':'Explore missing evidence');
  beast.toggleAttribute('data-third-claims',!!claims);
  beast.setAttribute('aria-label',name+' · '+label);
  beast.querySelector('title').textContent=name+' · '+label;
 }
 $('at-context').querySelector('h1').textContent=g?'Concordance':projectName();
 $('at-leaf-count').textContent=scopeReports().length+(scopeReports().length===1?' report':' reports')+(g?' in this Graft':'');
 $('tree-back').textContent='← '+projectName();
 $('tree-back').title='Return to '+projectName();
 $('tree-library').hidden=!!g;
 $('tree-all-views').hidden=id!=='*'||!!g;
 $('tree-scope').hidden=!!projectTree.back;
 $('tree-back').hidden=!projectTree.back;
}
function projectMargin(){
 const rows=scopeReports(), id=treeSeed||(rows.length===1?rows[0].id:'');
 if(!rows.length)return '<h2>Your first question</h2><p>Each saved report grows a leaf here.</p><button class="at-action" data-lb-ask>Ask a research question</button>';
 return (id?`<small class="at-eyebrow">${rows.length===1?'Your first leaf':'Selected report'}</small><h2 title="${esc(atmosphereTitle(id))}">${esc(atmosphereTitle(id))}</h2><button class="at-action" data-lb-report="${esc(id)}">Open saved report ↗</button>`:
 '<h2>Choose a leaf</h2><p>Each leaf holds a saved report.</p>')+
 (atmosphere.binding&&typeof serpentHint==='function'?serpentHint(rows,id):'')+
 (atmosphere.binding&&projectTree.id!=='*'&&connected?'<button class="at-text" data-third-claims>Saved claims →</button>':'')+
 (rows.length>1?'<button class="at-text" data-at-drawer="records">Find a report →</button>':'')+
 (researchFolders.filter(f=>f.report_ids.length).length<2?'<p>To explore overlooked passages, save reports with readable sources in two different folders.</p>':'');
}
function initProjectTree(){
 const picker=$('binding-picker');
 document.body.append(picker);
 function enter(id,seed=''){
  atmosphere.binding=true;
  if(projectTree.id===id&&(!seed||seed===treeSeed))openConcordance();
  else openProjectTree(id,seed);
  $('binding-toggle')?.focus({preventScroll:true});
 }
 $('show-binding').addEventListener('click',()=>{
  const report=document.body.classList.contains('reading-report')?activeId:'';
  const folder=report?reportFolder(report):workspacePage==='projects'&&researchFolders.find(f=>f.id===libraryFolder);
  if(folder)return enter(folder.id,report||undefined);
  if(!researchFolders.length)return enter('*',report);
  $('binding-projects').innerHTML=researchFolders.map(f=>
   `<button data-binding-project="${esc(f.id)}">${esc(f.name)} <small>${f.report_ids.length}</small></button>`
  ).join('')+'<button data-binding-project="*">All projects <small>↗</small></button>';
  picker.showModal();
  picker.querySelector('[data-binding-project]').focus();
 });
 picker.addEventListener('click',e=>{
  const choice=e.target.closest('[data-binding-project]');
  if(!choice)return;
  picker.close();enter(choice.dataset.bindingProject);
 });
 document.addEventListener('change',e=>{if(e.target.id==='tree-scope')openProjectTree(e.target.value)});
 document.addEventListener('click',e=>{
  const t=e.target.closest('button');if(!t)return;
  if(t.id==='tree-back')projectReturn();
  if(t.id==='tree-library')openFolderLibrary(projectTree.id,'research');
  if(t.id==='tree-all-views')openWorkspaceTree();
  if(t.hasAttribute('data-project-tree'))openProjectTree(t.dataset.projectTree,projectTree.id===t.dataset.projectTree?treeSeed:'');
  if(t.hasAttribute('data-at-graft'))rememberProject();
 },true);
}
