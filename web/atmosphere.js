// Visual projection of existing Graft/Hunt state. No parallel research storage or automatic execution.
const atmosphere={drawer:'',concept:'inhabited',zoom:1,returnFocus:null,scopeKey:'',restoring:false};
const legacyFolios=renderManuscriptFolios;
const legacyWorkspace=setWorkspacePage;
const legacyFollowup=prepareGraftFollowup;
const legacyReadGraft=readGraft;
readGraft=async function(id){const seq=(atmosphere.navigationEpoch||0)+1;atmosphere.navigationEpoch=seq;const changing=id!==graftCurrent?.id;if(changing){atmosphere.switching=id;if(canopyMode())bindingInvalidate();else{resetTreeDiscovery();graftBranch='';atmosphereParkRefinement();$('at-reading')?.close();manuscriptLens='discovery';}atmosphereRefresh();}try{await legacyReadGraft(id);}finally{if(seq===atmosphere.navigationEpoch){atmosphere.switching='';atmosphereRefresh();}}};
// All dimensions are in the original illumination's 760-unit coordinate system.
function arborOrnament(){
 return `<defs>
 <linearGradient id="ar-gilt" x2=".22" y2="1"><stop stop-color="#754019"/><stop offset=".22" stop-color="#e2ad52"/><stop offset=".39" stop-color="#f9e4a7"/><stop offset=".65" stop-color="#ac7327"/><stop offset=".9" stop-color="#e1bd6f"/><stop offset="1" stop-color="#70471f"/></linearGradient>
 <linearGradient id="ar-laurel" x2=".8" y2="1"><stop stop-color="#d9be68"/><stop offset=".35" stop-color="#83813d"/><stop offset="1" stop-color="#39482d"/></linearGradient>
 <g id="ar-frond" stroke-linejoin="round"><path d="M0 0Q-5 -12 -17 -14Q-12 -16 -8 -14Q-17 -21 -17 -31Q-12 -24 -8 -24Q-11 -34 -4 -45Q-5 -37 1 -32Q7 -27 5 -21Q10 -24 12 -30Q15 -18 7 -12Q12 -15 15 -14Q2 -9 0 0Z" fill="url(#ar-laurel)" stroke="#b5984c" stroke-width="1"/>
 <path d="M0 0Q-2 -15 -3 -35M-1 -10Q6 -16 8 -20M-2 -17Q-8 -20 -13 -26M-2 -23L2 -26" fill="none" stroke="#eccd75" stroke-width=".9"/></g>
 <g id="ar-flower">${Array.from({length:6},(_,i)=>`<path transform="rotate(${60*i})" d="M0 0C-11 -6 -6 -15 0 -12C6 -15 11 -6 0 0Z" fill="#813f2e" stroke="#d9ab59" stroke-width="1.2"/>`).join('')}<circle r="5" fill="url(#ar-gilt)" stroke="#805626"/><circle r="1.6" fill="#fff7b2"/></g>
 <g id="ar-twig"><path d="M0 0Q-7 -36 12 -66" fill="none" stroke="#ad8c46" stroke-width="1.7"/>${[0,1,2,3,4].map((i)=>`<use href="#ar-frond" transform="translate(${i*i*.48-1} ${-5-i*11}) rotate(${i%2?42:-53}) scale(${.56-i*.044})"/>`).join('')}<use href="#ar-flower" transform="translate(12 -66) scale(.52)"/></g>
 </defs>`;
}
function arborScroll(d,width=5){
 return `<g fill="none" stroke-linecap="round" stroke-linejoin="round"><path d="${d}" stroke="#432c14" stroke-width="${width+2}"/><path d="${d}" stroke="url(#ar-gilt)" stroke-width="${width}"/><path d="${d}" stroke="#ffdfa0" opacity=".73" transform="translate(0 -1)" stroke-width="${width*.22}"/></g>`;
}
function arborSprig(x,y,r,s=1,type='twig'){
 return `<use href="#ar-${type}" transform="translate(${x} ${y}) rotate(${r}) scale(${s})"/>`;
}
function arborResident(name,x,y,w,h,turn=0){
 const labels={panther:'Discover connections',hydra:'Compare passages · Hydra',manticore:'Explore missing evidence · Manticore'};
 const rig=arborRig(name);
 if(!rig)return '';
 const control=`data-at-beast="${name}" tabindex="0" role="button" aria-label="${labels[name]}"`;
 return `<g class="at-inhabitant at-${name} ${name==='panther'?'discovery-panther':''}" transform="translate(${x} ${y}) rotate(${turn} ${w/2} ${h/2})" data-resident="${name}" ${control}><title>${labels[name]}</title>
  <svg width="${w}" height="${h}" overflow="visible"><g class="arbor-beast arbor-${name}">${rig}</g></svg>
  <ellipse class="ar-focus" cx="${w/2}" cy="${h/2}" rx="${w/2}" ry="${h/2}"/>
 </g>`;
}
function arborCrossing(id,d){
 return `<clipPath id="ar-cut-${id}"><path d="${d}"/></clipPath><use href="#ar-original" clip-path="url(#ar-cut-${id})" pointer-events="none"/>`;
}
function arborRoots(){
 return arborScroll('M244 600C188 617 188 664 115 648S46 581 71 577C99 573 99 611 78 604C70 602 73 589 81 594',6)
 +arborScroll('M173 644C137 651 121 681 95 666C77 655 91 639 103 649',3)
 +arborSprig(103,643,-52,1.12)+arborSprig(133,648,-115,.84)
 +arborResident('panther',77,553,201,103,3)
 +arborCrossing('root','M151 526H316V678H161L169 624Q150 608 155 584Z')
 +arborScroll('M210 617C177 633 154 654 120 649C89 644 84 611 103 608C114 606 119 620 107 622',4)
 +arborSprig(147,646,-34,.68)+arborSprig(113,648,-70,.64,'frond')
 +arborSprig(105,644,0,.75,'flower')+arborSprig(181,638,32,.82,'frond');
}
// The paws and webbed toes sit on the two forks of the 760-unit tree.
function arborLeftFork(){
 return arborResident('manticore',163,286,159,106,9)
 +arborCrossing('bough','M182 383Q202 381 211 389L241 402L264 399V411H182Z');
}
function arborRightFork(){
 return arborResident('hydra',466,305,174,116,-6)
 +arborCrossing('coil','M511 423Q549 431 575 418L594 408V439H511Z')
 +arborScroll('M617 550Q689 550 718 481C743 421 690 379 667 408C656 421 671 438 683 424',4)
 +arborSprig(706,506,32,1)+arborSprig(718,465,47,.65)
 +'<g id="ar-spur">'+arborScroll('M620 550C670 526 705 556 727 513C741 487 714 474 702 494Q698 505 709 508',4)
 +arborSprig(680,538,14,.79)+arborSprig(697,534,61,.81,'frond')+arborSprig(670,539,-25,.93,'flower')+'</g>';
}
function arborBorder(){
 // Gilded pricking and florets follow the painted rim, interrupted at its terminals.
 const side=Array.from({length:79},(_,i)=>{
   const angle=8+i*1.54;
   if([42,90].some(a=>Math.abs(angle-a)<3))return '';
   return `<g transform="rotate(${angle} 380 373)">${i%11===0?'<path d="M380 26l3 6 -3 6 -3 -6Z" fill="url(#ar-gilt)"/>':`<circle cx="380" cy="32" r="${i%2?.82:1.24}" fill="#d4b56d"/>`}</g>`;
 }).join('');
 const arc='<path d="M420 36A340 340 0 0 1 673 545" fill="none" stroke="#c59c51" stroke-width=".65" opacity=".52"/>';
 return `<g opacity=".68">${arc+side}<g transform="translate(760 0) scale(-1 1)">${arc+side}</g></g>`;
}
function arborMargin(){
 const trail='M2 37C41 39 37 2 67 9C85 14 66 33 58 22Q54 11 68 15M3 37C47 38 64 31 89 15Q116 -2 148 11';
 return `<svg aria-hidden="true" viewBox="0 0 160 48" class="ar-margin">${arborScroll(trail,1.8)}${arborSprig(31,30,-46,.6,'frond')}${arborSprig(80,21,58,.74,'frond')}${arborSprig(51,34,112,.46,'frond')}${arborSprig(119,8,0,.55,'flower')}<circle cx="150" cy="11" r="2" fill="#dbb15d"/></svg>`;
}
function atmosphereGuide(lens){
 return lens==='discernment'?'hydra':lens==='perspective'?'manticore':'panther';
}
function atmosphereStageInhabitants(){
 const scene=$('at-scene'),svg=scene?.querySelector('#manuscript-tree-slot .account-tree-art>svg');
 const original=svg?.querySelector(':scope>image');
 if(!original)return;
 // The original paint stays in place. Reprint selected curls and forks over
 // the residents. Leaf anchors and saved relationship links remain above both.
  const engraving=svg.querySelector('.at-engraving');
 if(engraving&&Boolean(engraving.querySelector('.at-panther'))===canopyMode()){
  engraving.remove();
 }
 if(!svg.querySelector('.at-engraving')){
  original.id='ar-original';
  original.insertAdjacentHTML('afterend','<g class="at-engraving">'+arborOrnament()+arborBorder()+arborLeftFork()+(canopyMode()?'':arborRoots())+arborRightFork()+'</g>');
  // Both residents stay below report targets so a leaf always wins a hit.
  svg.querySelectorAll('[data-at-beast]').forEach(beast=>{
   beast.addEventListener('keydown',event=>{
    if(event.key!=='Enter'&&event.key!==' ')return;
    event.preventDefault();
    beast.dispatchEvent(new MouseEvent('click',{bubbles:true}));
   });
  });
 }
 const guide=atmosphereGuide(manuscriptLens);
 const changed=scene.dataset.guide!==guide||atmosphere.lastSeed!==treeSeed;
 scene.dataset.guide=guide;
 scene.querySelectorAll('[data-at-perspective]').forEach(control=>{
  control.setAttribute('aria-pressed',String(control.dataset.atPerspective===manuscriptLens));
 });
 atmosphere.lastSeed=treeSeed;
 for(const el of svg.querySelectorAll('[data-resident]')){
  const active=el.dataset.resident===guide;
  el.dataset.active=String(active);
  if(active&&changed&&treeSeed&&(!projectTree.id||atmosphere.binding)&&!atmosphere.reduceMotion&&!atmosphere.restoring)
   moveYale(el.querySelector('.arbor-beast'),'wake');
 }
}

function atmosphereParkRefinement(){if(atmosphere.refinementNode&&atmosphere.refinementHome?.isConnected)atmosphere.refinementHome.append(atmosphere.refinementNode);atmosphere.refining=false;$('at-reading')?.classList.remove('at-refining');}
prepareGraftFollowup=async function(candidate=null,parentId=''){
 const gid=graftCurrent?.id,seedEpoch=treeIlluminateEpoch,navEpoch=atmosphere.navigationEpoch;await legacyFollowup(candidate,parentId);
 if(seedEpoch!==treeIlluminateEpoch||navEpoch!==atmosphere.navigationEpoch||!currentRefinement()||!$('investigation-workspace')||graftCurrent?.id!==gid)return;
 atmosphere.refinementNode=$('investigation-workspace');atmosphere.refinementHome=atmosphere.refinementNode.parentElement;
 await openConcordance();atmosphere.refining=true;$('at-reading').classList.add('at-refining');
 $('manuscript-folios').hidden=false;$('manuscript-folios').replaceChildren(atmosphere.refinementNode);
 $('at-reading').showModal();$('at-reading').scrollTop=0;$('adaptive-question')?.focus({preventScroll:true});
};
function atmosphereTitle(id){const r=entries.find(e=>e.id===id);return r?.title||r?.topic||graftCurrent?.scope?.reports[id]?.topic||'Saved investigation';}
function atmosphereNavigation(active){document.querySelectorAll('#sidebar,.main>.topbar').forEach(el=>el.inert=active);}
function atmosphereCandidates(){return activeHunt?.graft_id===graftCurrent?.id&&activeHunt?.seed===treeSeed&&activeHunt?.scope_version===graftCurrent?.scope?.version?activeHunt.result?.bridges||[]:[];}
manuscriptChosen=function(){return atmosphereCandidates().find(b=>b.id===huntCandidate)||graftBranches(graftCurrent).find(b=>b.id===graftBranch);};
function atmosphereRemember(){if(!graftCurrent||shared||atmosphere.restoring)return;try{sessionStorage.setItem('allusion-atmosphere-v1',JSON.stringify({project:projectTree.id,back:projectTree.back,graft:graftCurrent.id,scope:graftCurrent.scope.version,seed:treeSeed,hunt:activeHunt?.id,candidate:huntCandidate,branch:graftBranch,lens:manuscriptLens,binding:!!atmosphere.binding,reduced:!!atmosphere.reduceMotion,concept:atmosphere.concept,zoom:atmosphere.zoom}));}catch{}}
setWorkspacePage=function(page){if(page!=='concordance'){atmosphereParkRefinement();$('at-reading')?.close();}legacyWorkspace(page);const active=page==='concordance'&&manuscriptMode==='living';document.body.classList.toggle('atmosphere-open',active);atmosphereNavigation(active);const back=$('atmosphere-return');if(back)back.hidden=page==='concordance'||page==='projects'&&!graftCurrent||(!graftCurrent&&!canopyMode());};
function atmosphereDrawerHTML(){const kind=atmosphere.drawer,g=graftCurrent;
 if(!kind)return '';
 const title={trails:'Source trails',citations:'Citation trail',collections:'Bring knowledge together',saved:'Revisit a graft',records:'Your research leaves',connections:'Source-linked marginalia',hunt:'The Panther’s Hunt',scope:canopyMode()&&!g?'Tree settings':'Captured scope'}[kind];
 let body='';
 if(kind==='trails'||kind==='citations')body=rootDrawerHTML(kind);
 if(kind==='collections')body=`<form id="graft-form"><fieldset><legend>Select collections</legend><p>${canopyMode()?'Choose at least two folders with saved reports. Preparing a Graft saves this selection. It does not start a search.':'Drag a collection onto the tree, or check its name.'}</p>${researchFolders.map(f=>`<label class="at-collection" draggable="${Boolean(f.report_ids.length)}" data-weave-folder="${esc(f.id)}"><input type="checkbox" name="folder" value="${esc(f.id)}" ${graftSelection.has(f.id)?'checked':''} ${f.report_ids.length?'':'disabled'}><span><strong>${esc(f.name)}</strong><small>${f.report_ids.length} saved ${f.report_ids.length===1?'item':'items'}</small></span></label>`).join('')||'<p>No collections yet. Add research to a project first.</p>'}</fieldset><label for="graft-focus">A question to bring them together <small>(optional)</small></label><textarea id="graft-focus" rows="3" maxlength="2000">${esc(graftFocus)}</textarea><p id="manuscript-scope-count" role="status"></p><button class="at-action" id="manuscript-prepare" type="submit">Prepare Graft →</button><p class="at-fine">Preparation saves a scope. Comparing evidence is a separate, explicit action. Folders stay separate.</p></form>`;
 if(kind==='saved')body=graftSaved.map(v=>`<button class="at-record" data-at-graft="${esc(v.id)}"><span>${esc(v.focus||(v.folders||v.scope?.folders||[]).map(f=>f.name).join(' × '))}</span><small>${esc(v.status)} · saved comparison${canopyMode()?'<br>'+bindingSnapshotLabel(v):''}</small></button>`).join('')||'<p>No saved grafts yet.</p>';
 if(kind==='records')body=`<label>Find a research leaf<input id="at-find-leaf" type="search" autocomplete="off"></label><div id="at-record-list">${scopeReports().slice().reverse().map(r=>`<button class="at-record" data-at-leaf="${esc(r.id)}"><span>${esc(r.title||r.topic)}</span><small>${esc(reportFolder(r.id)?.name||'Unfiled')} · ${g?'in selected scope':'saved report'}</small></button>`).join('')||'<p>Your first saved investigation will grow a leaf.</p>'}</div>`;
 if(kind==='connections')body=`<p>Saved proposals, not established findings.</p>${graftBranches(g).slice().sort((a,b)=>Number(!!b.human_review)-Number(!!a.human_review)).map(b=>`<button class="at-record" data-tree-relationship="${esc(b.id)}"><span>${esc(bridgeDirection(b))}</span><small>${b.human_review?'Kept lead':'Proposed relationship'} · unverified</small></button>`).join('')||'<p>No saved relationships. Choose collections and explicitly compare their captured evidence.</p>'}`;
 if(kind==='hunt'){
  const unavailable=canopyMode()&&!['ready','within'].includes(bindingReadiness());
  const saved=g?.hunts?.some(h=>h.seed===treeSeed);
  body=(unavailable?bindingRequirement():'')+(unavailable&&!saved?'':g&&g.scope.reports[treeSeed]?huntPanelHTML(g,unavailable,canopyMode()):'<p>Choose collections and prepare a graft first.</p>');
 }
 if(kind==='scope')body=`<label><input type="checkbox" id="at-reduce-motion" ${atmosphere.reduceMotion?'checked':''}> Reduce motion here</label><p class="at-fine">System reduced-motion preferences are always respected.</p>`+(g?`<button data-graft-refine>Refine this scope</button><button data-graft-export>Export evidence</button>${graftScopeHTML(g)}`:canopyMode()?'':'<p>No captured scope selected.</p>');

 return `<header><h2>${title}</h2><button data-at-close-drawer aria-label="Close panel">×</button></header>${body}`;
}
function atmosphereCloseDrawer(){
 const key=atmosphere.drawer;
 atmosphereOpenDrawer('');
 const target=key==='trails'?$('root-source'):key==='citations'?$('root-read'):canopyMode()&&key==='hunt'?
  document.querySelector('#at-scene [data-lb-revisit],#at-marginalia [data-at-drawer="hunt"]')||bindingReturnTarget():
  document.querySelector(`[data-at-drawer="${key}"]`);
 target?.focus();
}
function atmosphereOpenDrawer(kind){
 if(!kind&&atmosphere.drawer==='collections'&&projectTree.back&&!graftCurrent&&!graftWorking){
  projectReturn();return;
 }
 if(kind==='collections')rememberProject();
 if(kind&&kind!=='trails'&&kind!=='citations')clearRootTrail();
 atmosphere.drawer=kind;if(canopyMode()){
 atmosphereRefresh();
 const panel=$('at-drawer');
 panel?.querySelector('input,button')?.focus({preventScroll:true});
 if(kind==='collections'&&window.matchMedia('(max-width:700px)').matches)panel?.scrollIntoView({block:'nearest'});
 return;}const drawer=$('at-drawer');if(!drawer)return;drawer.hidden=!kind;drawer.innerHTML=atmosphereDrawerHTML();document.querySelectorAll('[data-at-drawer]').forEach(b=>b.setAttribute('aria-expanded',String(b.dataset.atDrawer===kind)));updateManuscriptScope();drawer.querySelector('input,button')?.focus({preventScroll:true});}
function atmosphereScopeHTML(){const folders=atmosphere.drawer==='collections'?manuscriptScope().folders:graftCurrent?.scope.folders||[];return folders.map(f=>`<span style="--pigment:${manuscriptPigment(f.id)}">${esc(graftCurrent?.current_names?.[f.id]||f.name)}</span>`).join('');}
renderLivingManuscript=function(){if(!manuscriptActive())return;const host=$('concordance-view');if(!host)return;
 document.body.classList.add('atmosphere-open');atmosphereNavigation(true);
 const existing=$('at-scene');if(!existing){parkManuscriptTree();host.classList.add('living-manuscript','research-atmosphere');
 host.innerHTML=`<div id="at-scene" data-concept="${atmosphere.concept}"><header class="at-top"><button class="at-brand" data-at-exit>Allusion <small>← Projects</small></button><button id="binding-toggle" aria-pressed="false">Living Binding</button><span class="at-edition">Arbor Allusionis <small>The living research atmosphere</small></span><nav aria-label="Research navigation"><button id="tree-back" hidden></button><select id="tree-scope" aria-label="Folder scope"></select><button data-at-drawer="collections">Compare folders</button><button data-at-drawer="saved">Saved grafts</button><button id="tree-library">Saved reports</button><button id="tree-all-views">Growth history</button><button data-at-drawer="records">Find a leaf</button><button data-manuscript-mode="list">List view</button></nav></header><div class="at-stage"><div id="at-context"><span class="at-eyebrow">The living research atmosphere</span><h1>Knowledge takes root.</h1><div id="at-scopes"></div>${arborMargin()}</div><div id="at-tree-plane" data-weave-drop><div id="manuscript-tree-slot"></div><svg id="at-scope-threads" viewBox="0 0 760 760" aria-label="Selected collection scope; not discovered relationships"></svg></div><aside id="at-marginalia" aria-label="Research marginalia"></aside><div id="at-consent"></div><aside id="at-drawer" hidden aria-label="Research controls"></aside><div id="manuscript-inquiry" hidden></div><footer class="at-ground"><div><span id="at-leaf-count"></span><p>Leaves are saved research. Dashed vines are proposals.</p></div><div class="at-tools"><button data-at-zoom="out" aria-label="Zoom out">−</button><button data-at-zoom="reset">Whole tree</button><button data-at-zoom="in" aria-label="Zoom in">+</button><button data-at-drawer="scope">Graft details</button></div></footer></div><dialog id="at-reading" aria-label="Facing manuscript"><div class="at-reading-bar"><button data-at-return>← Return to selected leaf</button><nav><button data-manuscript-lens="discernment">Exact passages</button><button data-manuscript-lens="perspective">Missing evidence</button></nav><span>Proposed relationship · not verified</span></div><section id="manuscript-folios" aria-label="Facing Manuscript"></section></dialog></div>`;
 $('at-scene').querySelector('.at-ground').insertAdjacentHTML('beforeend','<nav class="at-ways" aria-label="Inquiry perspectives"><button data-at-perspective="discovery">Discover</button><button data-at-perspective="discernment">Compare</button><button data-at-perspective="perspective">Next questions</button></nav>');
 $('manuscript-tree-slot').append($('account-tree'));treePerspective='concordance';renderAccountTree();
 $('at-reading').addEventListener('cancel',e=>{e.preventDefault();setManuscriptLens('discovery');});
 }
 const scopeKey=graftCurrent?graftCurrent.id+':'+graftCurrent.scope.version:'';if(atmosphere.scopeKey!==scopeKey){if(canopyMode()){
 const keep=graftCurrent?.status==='draft'&&graftCurrent.scope.reports[treeSeed]?treeSeed:'';
 bindingInvalidate();treeSeed=keep;
 }else resetTreeDiscovery();graftBranch='';atmosphere.scopeKey=scopeKey;if(projectTree.id&&$('account-tree').parentElement===$('manuscript-tree-slot'))renderAccountTree();atmosphere.drawer='';manuscriptLens='discovery';$('at-reading')?.close();}
 if($('account-tree').parentElement!==$('manuscript-tree-slot')){$('manuscript-tree-slot').append($('account-tree'));treePerspective='concordance';renderAccountTree();}
 atmosphereRefresh();updateTreePerspective();if(atmosphere.restoring)$('at-scene').setAttribute('inert','');
};
manuscriptInquiryHTML=function(){return '';};
function atmosphereMarginaliaHTML(){const g=graftCurrent;if(!g)return `<span class="at-eyebrow">Begin with what you know</span><h2>${entries.length?'Your questions, still growing.':'A place for your first question.'}</h2><p>${entries.length?'Choose two collections to explore their captured sources together.':'Ask an ordinary question. Save research, then return to see its leaves grow.'}</p><button class="at-text" ${entries.length?'data-at-drawer="collections"':'data-at-exit'}>${entries.length?'Bring collections together':'Ask a question'} →</button>`;
 if(!treeSeed)return `<span class="at-eyebrow">${esc(g.status)} graft</span><h2>Touch a leaf.<br>Follow a question.</h2><p>Each leaf opens a saved investigation. Only this graft’s collections participate in discovery.</p><button class="at-text" data-at-drawer="records">Find an investigation →</button><button class="at-text" data-at-drawer="connections">${graftBranches(g).length} proposed relationships →</button>`;
 const leads=atmosphereCandidates().slice().sort((a,b)=>Object.keys(HUNT_GROUPS).indexOf(huntMemory(a).group)-Object.keys(HUNT_GROUPS).indexOf(huntMemory(b).group)),rows=rankedAssociations(g,treeIllumination);
 if(leads.length)scheduleHuntVisibility();
 return `<span class="at-eyebrow">Selected research leaf</span><h2 title="${esc(atmosphereTitle(treeSeed))}">${esc(atmosphereTitle(treeSeed))}</h2><button class="at-text" data-open-report="${esc(treeSeed)}">Read investigation ↗</button><div class="at-notes">${leads.length?leads.slice(0,2).map(b=>`<button class="at-note" data-hunt-id="${esc(activeHunt.id)}" data-hunt-candidate="${esc(b.id)}"><small>${esc(HUNT_GROUPS[huntMemory(b).group])} · unverified</small><span>${esc(b.direction)}</span><em>Read both passages →</em></button>`).join(''):rows.slice(0,2).map(r=>`<button class="at-note" data-tree-relationship="${esc(r.path[0].branch_id)}"><small>${r.path.length===1?'Saved association':'Indirect saved route'} · unverified</small><span>${esc(atmosphereTitle(r.id))}</span><em>Inspect the connection →</em></button>`).join('')||'<p>No saved pathway from this leaf. The Panther can compare its captured text with the selected corpus.</p>'}</div><button class="at-text" data-at-drawer="hunt">${leads.length?'All '+leads.length+' candidates & hunt controls':canopyMode()?'Explore overlooked passages':'Open the Panther’s Hunt'} →</button><p class="at-fine">Illumination indicates relevance, not truth.</p>`;
}
function atmosphereRefresh(){if(!manuscriptActive()||!$('at-scene'))return;const g=graftCurrent;
 $('at-scene').dataset.concept=atmosphere.concept;$('at-scene').dataset.seed=treeSeed?'selected':'none';
 $('at-scopes').innerHTML=atmosphereScopeHTML();$('at-context').querySelector('h1').textContent=g?'The living canopy':canopyMode()&&treeReports(scopeReports()).length<2?'Your tree':'Knowledge takes root.';
 $('at-leaf-count').textContent=(treeReports(scopeReports()).length===1?'1 saved research leaf':treeReports(scopeReports()).length+' saved research leaves')+(g?' · '+Object.keys(g.scope.reports).length+' in this graft':'');
 projectControls();if(canopyMode())bindingCheckScope(g);
 $('at-marginalia').innerHTML=rootMargin()||(atmosphere.switching?'<p role="status">Opening the selected graft…</p>':canopyMode()?bindingMargin():atmosphereMarginaliaHTML());$('at-marginalia').scrollTop=0;
 $('at-tree-plane').inert=Boolean(atmosphere.switching);$('at-scene').setAttribute('aria-busy',String(Boolean(atmosphere.switching)));$('at-scene').classList.toggle('at-reduced',Boolean(atmosphere.reduceMotion));
 $('at-consent').innerHTML=g&&['draft','failed','interrupted'].includes(g.status)?`<div class="at-consent"><strong>Scope prepared · ${Object.keys(g.scope.reports).length} records</strong><p>Compare captured text locally. No web search or research movement. First use may download the model.</p>${g.error?`<p role="alert">${esc(g.error)}</p>`:''}<button class="at-action" data-graft-run ${g.stale||graftWorking?'disabled':''}>Approve local comparison →</button></div>`:g?.status==='running'?'<p role="status">Comparing captured evidence locally… You can keep exploring.</p>':'';
 if(canopyMode()&&g?.status==='draft'&&!g.error)$('at-consent').innerHTML=`<details><summary>Compare all reports</summary>${$('at-consent').innerHTML}</details>`;
 if(g?.stale)$('at-consent').innerHTML='<p role="status">Historical scope. <button data-graft-refine>Refine selected collections</button> before new comparisons.</p>';
 if(atmosphere.switching||canopyMode()&&atmosphere.drawer==='collections')$('at-consent').innerHTML='';else if(graftMessage)$('at-consent').insertAdjacentHTML('beforeend',`<p role="status">${esc(graftMessage)}</p>`);
 if(!atmosphere.drawer)$('at-scope-threads').replaceChildren();
 if(atmosphere.drawer){$('at-drawer').hidden=false;$('at-drawer').innerHTML=atmosphereDrawerHTML();if(atmosphere.drawer==='collections')updateManuscriptScope();}else $('at-drawer').hidden=true;
 atmosphereStageInhabitants();
 bindingStage();
 $('at-tree-plane').style.setProperty('--tree-zoom',atmosphere.zoom);
 atmosphereRemember();
}
updateManuscriptScope=function(){const s=manuscriptScope();if($('manuscript-scope-count'))$('manuscript-scope-count').textContent=`${s.folders.length} of 2–8 collections · ${s.count} of 30 saved items.`;if($('manuscript-prepare'))$('manuscript-prepare').disabled=!s.valid||!connected||graftWorking;if($('at-scopes'))$('at-scopes').innerHTML=atmosphereScopeHTML();if(canopyMode())bindingStage();if($('at-scope-threads'))$('at-scope-threads').innerHTML=!canopyMode()&&atmosphere.drawer==='collections'?s.folders.map((f,i)=>`<path d="M${80+i*36} 705 Q${100+i*40} 660 380 655" stroke="${manuscriptPigment(f.id)}"><title>Selected scope: ${esc(f.name)}; not a discovered relationship</title></path>`).join(''):'';};
function atmosphereEvidenceHTML(b){const g=graftCurrent,h=b.hypothesis||{},isHunt=atmosphereCandidates().some(v=>v.id===b.id),origins=[...new Set((b.graft_origins||[]).flat())];
 const context=`<details class="at-reading-context"><summary>Why this was proposed · context &amp; uncertainty</summary><p>${esc(b.why||b.connection_claim||'A proposed comparison, requiring review.')}</p><p>${esc(b.boundary||'Similarity alone cannot establish the relationship.')}</p><p>${esc(b.independence?.basis||'Source independence has not been established.')}</p></details>`;
 const title=`<header class="folio-title"><h2>${esc(b.direction||bridgeDirection(b))}</h2><p class="at-fine">${isHunt?'Panther candidate · '+esc(huntDecision(activeHunt,b.id).replaceAll('_',' ')):'Saved proposed relationship'} · not verified</p></header>`;
 if(manuscriptLens==='discernment')return title+`<div class="unfolded-folios">${evidencePairHTML(b).replaceAll('<details class="passage-full">','<details class="passage-full" open>')}</div>${context}<div class="at-review-actions">${isHunt?`<button data-hunt-review="kept_lead" ${g.stale?'disabled':''}>Keep as research lead</button><button data-hunt-review="dismissed" ${g.stale?'disabled':''}>Dismiss</button><button data-hunt-review="unreviewed" ${g.stale?'disabled':''}>Clear decision</button>`:''}<button data-manuscript-lens="perspective">What evidence is missing? →</button></div><p class="at-fine">A kept lead is an unverified research direction. Review does not establish a finding.</p>`;
 return title+`<div class="at-gap-spread"><section><span class="at-eyebrow">Already in the corpus</span><h3>What we can inspect</h3>${(b.evidence_pair||[]).map(p=>`<p><strong>${esc(p.title)}</strong><br>${esc(p.provenance?.locator||'Captured passage')} · ${esc((p.provenance?.material_kind||'role uncertain').replaceAll('_',' '))}</p>`).join('')}<button class="at-text" data-manuscript-lens="discernment">Open both exact passages →</button><p>${esc(h.statement||b.connection_claim||'A relationship to investigate.')}</p></section><section><span class="at-eyebrow">The missing folio</span><h3>What remains unknown</h3><ul>${(h.gaps?.length?h.gaps:['Direct support and independent corroboration remain unestablished.']).map(x=>`<li>${esc(x)}</li>`).join('')}</ul><details><summary>What could support or challenge it?</summary><h4>Evidence needed</h4>${section('',h.supporting_evidence||[])}<h4>Candidate challenges · not recorded counterevidence</h4>${section('',h.counterevidence||[])}<h4>Alternative explanations</h4>${section('',h.alternatives||[])}<p>These are proposed tests, not evidence that opposition exists.</p></details></section></div><div class="at-next-question"><h3>A question to carry forward</h3><p>${esc(b.question||b.connection_claim||'Clarify the propositions and identify evidence that could distinguish them.')}</p><details class="missing-folio"><summary>Prepare a follow-up investigation</summary><label for="graft-parent-report">Parent investigation<select id="graft-parent-report">${origins.map(id=>`<option value="${esc(id)}">${esc(atmosphereTitle(id))}</option>`).join('')}</select></label><p>Keep the parent’s constraints and inherited references. Other projects’ sources and review decisions stay in place.</p><button class="at-action" ${isHunt?'data-hunt-refine':'data-graft-followup'} ${g.stale||!origins.length?'disabled':''}>Prepare follow-up draft →</button><p class="at-fine">Draft only. New searches require separate approval.</p></details></div>${context}<details class="at-reading-context"><summary>Detailed hypothesis diagnostics</summary>${hypothesisHTML(h,b.id,false)}</details>`;
}
renderManuscriptFolios=function(){const d=$('at-reading');if(!d){legacyFolios();return;}if(atmosphere.refining){atmosphereRefresh();return;}const b=manuscriptChosen();$('manuscript-folios').hidden=manuscriptLens==='discovery';if(manuscriptLens!=='discovery')$('manuscript-folios').innerHTML=b?atmosphereEvidenceHTML(b):'<p>No relationship selected. Return to the tree to choose a saved proposal.</p>';if(typeof wakeReaders==='function')wakeReaders(d,b);document.querySelectorAll('[data-manuscript-lens]').forEach(el=>el.setAttribute('aria-pressed',String(el.dataset.manuscriptLens===manuscriptLens)));atmosphereRefresh();if(manuscriptLens==='discovery'){if(d.open)d.close();if(canopyMode())$('manuscript-folios').replaceChildren();}else if(!d.open)d.showModal();};
setManuscriptLens=function(lens){if(lens==='discovery'&&typeof returnReaders==='function'&&returnReaders($('at-reading')))return;atmosphereParkRefinement();const next=['discernment','perspective'].includes(lens)?lens:'discovery';if(next!=='discovery'&&manuscriptLens==='discovery'){atmosphere.returnFocus=document.activeElement;
 if(canopyMode())atmosphere.returnView={scroll:$('concordance-view').scrollTop,margin:$('at-marginalia').scrollTop};}
 manuscriptLens=next;atmosphere.drawer='';renderTreeDiscovery();if(next==='discovery'){if(canopyMode()&&atmosphere.returnView){
 $('concordance-view').scrollTop=atmosphere.returnView.scroll;$('at-marginalia').scrollTop=atmosphere.returnView.margin;
 bindingReturnTarget()?.focus({preventScroll:true});atmosphere.returnView=null;
 }else if(atmosphere.returnFocus?.isConnected)atmosphere.returnFocus.focus({preventScroll:true});else document.querySelector('.association-seed')?.focus({preventScroll:true});}else{$('at-reading').scrollTop=0;$('at-reading').querySelector('[data-at-return]')?.focus({preventScroll:true});}atmosphereRemember();};
function initAtmosphere(){
 document.addEventListener('click',e=>{const b=e.target.closest('[data-at-perspective]');if(!b)return;const lens=b.dataset.atPerspective;if(lens==='discovery')atmosphereOpenDrawer(treeSeed&&graftCurrent?.scope.reports[treeSeed]?'hunt':graftCurrent?'records':'collections');else if(manuscriptChosen())setManuscriptLens(lens);else atmosphereOpenDrawer('connections');});
 document.addEventListener('change',e=>{if(canopyMode()&&e.target.matches('#graft-form input[name=folder]')){bindingChangeScope();updateManuscriptScope();}if(e.target.id==='at-reduce-motion'){atmosphere.reduceMotion=e.target.checked;document.querySelectorAll('.at-inhabitant').forEach(el=>el.getAnimations().forEach(a=>a.cancel()));atmosphereRefresh();$('at-reduce-motion')?.focus();}});

 let drag=null,suppressClick=0;
 document.addEventListener('pointerdown',e=>{const el=e.target.closest('.at-collection');if(!el||e.target.closest('input')||e.button!==0)return;drag={id:el.dataset.weaveFolder,x:e.clientX,y:e.clientY,element:el,pointer:e.pointerId,moved:false};el.setPointerCapture(e.pointerId);});
 document.addEventListener('dragstart',e=>{if(drag&&e.target.closest('.at-collection'))e.preventDefault();});
 document.addEventListener('pointermove',e=>{if(!drag||e.pointerId!==drag.pointer)return;if(Math.hypot(e.clientX-drag.x,e.clientY-drag.y)>8){drag.moved=true;drag.element.classList.add('at-dragging');$('at-tree-plane')?.classList.add('at-drop-ready');}});
 document.addEventListener('pointerup',e=>{if(!drag||e.pointerId!==drag.pointer)return;const d=drag;drag=null;d.element.classList.remove('at-dragging');$('at-tree-plane')?.classList.remove('at-drop-ready');if(!d.moved)return;suppressClick=Date.now()+350;const box=$('at-tree-plane')?.getBoundingClientRect();if(box&&e.clientX>=Math.max(box.left,$('at-drawer').getBoundingClientRect().right)&&e.clientX<=box.right&&e.clientY>=box.top&&e.clientY<=box.bottom&&researchFolders.some(f=>f.id===d.id&&f.report_ids.length)){graftSelection.add(d.id);bindingChangeScope();document.querySelectorAll('#graft-form input[name=folder]').forEach(input=>input.checked=graftSelection.has(input.value));updateManuscriptScope();}});
 document.addEventListener('click',e=>{if(Date.now()<suppressClick&&e.target.closest('.at-collection')){e.preventDefault();e.stopImmediatePropagation();}},true);
 document.addEventListener('pointercancel',()=>{drag?.element.classList.remove('at-dragging');$('at-tree-plane')?.classList.remove('at-drop-ready');drag=null;});
document.addEventListener('click',async e=>{const b=e.target.closest('[data-at-drawer],[data-at-close-drawer],[data-at-beast],[data-at-return],[data-at-graft],[data-at-leaf],[data-at-exit],[data-at-concept],[data-at-zoom],[data-at-resume]');if(!b)return;
 if(b.hasAttribute('data-at-drawer'))atmosphereOpenDrawer(atmosphere.drawer===b.dataset.atDrawer?'':b.dataset.atDrawer);
 else if(b.hasAttribute('data-at-close-drawer')){atmosphereCloseDrawer();}
 else if(b.hasAttribute('data-at-graft')){atmosphereOpenDrawer('');await readGraft(b.dataset.atGraft);}
 else if(b.hasAttribute('data-at-leaf')){atmosphereOpenDrawer('');if(graftCurrent?.scope.reports[b.dataset.atLeaf])await illuminateTree(b.dataset.atLeaf);else await openReport(b.dataset.atLeaf);}
 else if(b.hasAttribute('data-at-beast')){if(b.hasAttribute('data-third-claims'))return;moveYale(b.closest('.account-tree-art')?.querySelector('.at-'+b.dataset.atBeast+' .arbor-beast'),'wake');if(b.dataset.atBeast==='panther')atmosphereOpenDrawer(treeSeed&&graftCurrent?.scope.reports[treeSeed]?'hunt':graftCurrent?'records':'collections');else if(manuscriptChosen())setManuscriptLens(b.dataset.atBeast==='hydra'?'discernment':'perspective');else atmosphereOpenDrawer('connections');}
 else if(b.hasAttribute('data-at-return'))setManuscriptLens('discovery');
 else if(b.hasAttribute('data-at-exit')){if(projectTree.id)openFolderLibrary('');else{parkManuscriptTree();showExplore();}}
 else if(b.hasAttribute('data-at-concept')){atmosphere.concept=b.dataset.atConcept;atmosphereOpenDrawer('');atmosphereRefresh();}
 else if(b.hasAttribute('data-at-zoom')){atmosphere.zoom=b.dataset.atZoom==='reset'?1:Math.max(.8,Math.min(1.5,atmosphere.zoom+(b.dataset.atZoom==='in'?.15:-.15)));atmosphereRefresh();}
 else if(b.hasAttribute('data-at-resume')){await openConcordance();}
});
document.addEventListener('input',e=>{if(e.target.id==='at-find-leaf')document.querySelectorAll('#at-record-list .at-record').forEach(b=>b.hidden=!b.textContent.toLowerCase().includes(e.target.value.toLowerCase()));});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&atmosphere.drawer&&!$('at-reading')?.open){atmosphereCloseDrawer();}});
// Scope editor is local selection; inherited handlers retain preparation/approval rules.
document.addEventListener('click',e=>{if(e.target.closest('[data-graft-new],[data-graft-refine]')){atmosphereOpenDrawer('collections');}if(e.target.closest('[data-manuscript-mode="list"]')){atmosphereNavigation(false);document.body.classList.remove('atmosphere-open');}});
document.addEventListener('submit',e=>{if(e.target.id==='graft-form')atmosphere.drawer='';});
document.body.insertAdjacentHTML('beforeend','<button id="atmosphere-return" data-at-resume hidden>← Return to tree</button>');

}
// Revisit only a saved visual context; never execute comparison or search on reload.
async function atmosphereRestore(){if(shared)return;let saved;try{saved=JSON.parse(sessionStorage.getItem('allusion-atmosphere-v1')||'null');}catch{}if(!saved)return;if(!connected||!entries.length){atmosphere.restoreAttempts=(atmosphere.restoreAttempts||0)+1;if(atmosphere.restoreAttempts<30&&!atmosphere.restoring)setTimeout(atmosphereRestore,600);return;}atmosphere.restoring=true;document.body.dataset.atRestoring='true';try{
 if(saved.project&&(saved.project==='*'||researchFolders.some(f=>f.id===saved.project))){projectTree.id=libraryFolder=saved.project;projectTree.back=saved.back;}
 atmosphere.binding=saved.binding===true;atmosphere.reduceMotion=saved.reduced===true;atmosphere.concept='inhabited';atmosphere.zoom=Math.max(.8,Math.min(1.5,Number(saved.zoom)||1));await openConcordance();await readGraft(saved.graft);if(graftCurrent?.id!==saved.graft||graftCurrent.scope.version!==saved.scope)return;if(saved.seed&&graftCurrent.scope.reports[saved.seed])await illuminateTree(saved.seed);if(saved.hunt)await loadHunt(saved.hunt);if(graftCurrent?.id!==saved.graft||graftCurrent.scope.version!==saved.scope)return;graftBranch=graftBranches(graftCurrent).some(b=>b.id===saved.branch)?saved.branch:'';huntCandidate=atmosphereCandidates().some(b=>b.id===saved.candidate)?saved.candidate:'';if(manuscriptChosen()&&saved.lens!=='discovery')setManuscriptLens(saved.lens);else if(canopyMode())updateTreePerspective();
 }finally{atmosphere.restoring=false;document.body.dataset.atRestoring='false';$('at-scene')?.removeAttribute('inert');atmosphereRemember();}
}
if(typeof initBinding==='function'){initProjectTree();initRootTrail();initBinding();}
initAtmosphere();
setTimeout(atmosphereRestore,500);
