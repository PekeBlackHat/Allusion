// Navigation over a saved Serendipity graft. No new edges, sources, or research.
let treeSeed='',treeIllumination=null,treeIlluminateEpoch=0,treeDiscoveryMessage='';
function resetTreeDiscovery(){resetHunt();treeSeed='';treeIllumination=null;treeDiscoveryMessage='';treeIlluminateEpoch++;}
function edgeKey(e){return [e.a,e.b].sort().join('|')+'|'+e.branch_id;}
function associationPaths(graph,seed,maxSteps=3){
 const nodes=new Set((graph?.nodes||[]).map(n=>n.id));if(!nodes.has(seed))return new Map();
 const paths=new Map([[seed,[]]]),queue=[seed];
 for(let i=0;i<queue.length;i++){
  const from=queue[i],path=paths.get(from);if(path.length>=maxSteps)continue;
  for(const edge of graph.edges||[]){const to=edge.a===from?edge.b:edge.b===from?edge.a:null;if(!nodes.has(to)||paths.has(to))continue;paths.set(to,[...path,edge]);queue.push(to);}
 }
 return paths;
}
function rankedAssociations(value,activation){
 if(!value||!activation)return [];
 const paths=associationPaths(value.graph,activation.seed);
 return Object.entries(activation.scores||{}).filter(([id,score])=>id!==activation.seed&&Number.isFinite(score)&&score>0&&paths.has(id))
  .sort((a,b)=>b[1]-a[1]||a[0].localeCompare(b[0])).slice(0,6).map(([id,score])=>({id,score,path:paths.get(id)}));
}
function illuminatedEdgeKeys(value){return new Set(rankedAssociations(value,treeIllumination).flatMap(r=>r.path.map(edgeKey)));}
function treeDiscoveryHTML(value,activation){
 if(!value?.scope)return '<h3>Discovery across your projects</h3><p>Choose collections and run a graft to explore their captured evidence together.</p><button class="quiet-button" data-open-concordance>Choose collections ↗</button>';
 const rows=rankedAssociations(value,activation),reports=value.scope.reports,branches=new Map(graftBranches(value).map(b=>[b.id,b]));
 const title=id=>entries.find(e=>e.id===id)?.title||reports[id]?.topic||id;
 return `<div class="discovery-margin-heading"><div class="discovery-panther" aria-hidden="true">${arborBeast('panther')}</div><h3>Elsewhere in your research</h3></div><p>Selected corpus: ${value.scope.folders.map(f=>esc(value.current_names?.[f.id]||f.name)).join(' · ')}</p><label>Explore from an investigation<select id="tree-discovery-seed"><option value="">Select a leaf or investigation…</option>${Object.keys(reports).map(id=>`<option value="${esc(id)}" ${treeSeed===id?'selected':''}>${esc(title(id))}</option>`).join('')}</select></label><p class="discovery-status" role="status">${esc(treeDiscoveryMessage)}</p>${huntPanelHTML(value)}${treeSeed?`<button class="quiet-button" data-open-report="${esc(treeSeed)}">Read selected investigation ↗</button>`:''}${activation?`<p>${value.stale?'Historical snapshot: collection or evidence versions have changed. ':''}Existing links ranked for navigation. Illumination is not confidence or verification.</p>${rows.map(r=>`<article><span class="graft-kicker">${r.path.length===1?'Direct proposed association':`Indirect route · ${r.path.length} associations`}</span><h4>${esc(title(r.id))}</h4><p>${esc(value.scope.folders.find(f=>f.report_ids.includes(r.id))?.name||'')}</p>${r.path.map(edge=>`<button class="discovery-evidence" data-tree-relationship="${esc(edge.branch_id)}">Inspect passages · ${esc(bridgeDirection(branches.get(edge.branch_id)||{}))} ↗</button>`).join('')}<button class="quiet-button" data-open-report="${esc(r.id)}">Read investigation ↗</button><button class="quiet-button" data-discovery-seed="${esc(r.id)}">Explore from here</button></article>`).join('')||'<p>No connected investigation is present in this saved graft. That does not establish that no relationship exists.</p>'}`:'<p>Selecting a leaf follows saved source-linked relationships. No searches run and no research moves between projects.</p>'}`;
}
function renderTreeDiscovery(){
 const host=$('tree-associations');if(!host)return;host.hidden=treePerspective!=='concordance';
 if(!host.hidden)host.innerHTML=manuscriptActive()?manuscriptInquiryHTML(graftCurrent,treeIllumination):treeDiscoveryHTML(graftCurrent,treeIllumination);
 if(manuscriptActive())renderManuscriptFolios();
 const rows=rankedAssociations(graftCurrent,treeIllumination),scores=new Map(rows.map(r=>[r.id,r.score])),maximum=Math.max(...scores.values(),.001);
 document.querySelectorAll('.canopy-leaf').forEach(leaf=>{
  const id=leaf.dataset.report,inScope=Boolean(graftCurrent?.scope?.reports[id]),active=treePerspective==='concordance'&&Boolean(treeIllumination),score=scores.get(id)||0;
  leaf.classList.toggle('association-seed',active&&id===treeSeed);leaf.classList.toggle('association-related',active&&score>0);leaf.classList.toggle('association-dim',treePerspective==='concordance'&&Boolean(graftCurrent?.scope)&&(!inScope||(active&&id!==treeSeed&&!score)));
  leaf.style.setProperty('--association-glow',String(2+4*score/maximum)+'px');
  const item=entries.find(e=>e.id===id);leaf.setAttribute('aria-label',(treePerspective==='concordance'&&inScope?'Explore related research: ':'Open report: ')+(item?.title||item?.topic||id));
 });
 if(manuscriptActive()&&$('tree-leaf-topic')){$('tree-leaf-topic').textContent=treeSeed?(entries.find(e=>e.id===treeSeed)?.title||graftCurrent?.scope?.reports[treeSeed]?.topic||'Selected investigation'):'Choose a research leaf';$('tree-leaf-detail').textContent='Dashed vines are saved proposals. Illumination guides navigation; it does not signify verification. Every investigation is also available in the list.';}
 const desc=$('account-tree-desc');if(desc&&treePerspective==='concordance')desc.textContent='Original research leaves. Leaves in the explicitly selected graft explore saved associations; other leaves open their report. Illumination is navigation relevance, not truth.';
}
async function illuminateTree(id){
 const g=graftCurrent;if(!g?.scope||!g.scope.reports[id])return;
 resetHunt();graftBranch='';const epoch=++treeIlluminateEpoch,key=recipientKey;treeSeed=id;treeIllumination=null;treeDiscoveryMessage='Following the saved relationships…';updateTreePerspective();
 try{
  const result=await api('/api/grafts',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'illuminate',graft_id:g.id,seed:id})});
  if(epoch!==treeIlluminateEpoch||key!==recipientKey||graftCurrent?.id!==g.id)return;
  if(result.scope_version!==g.scope.version)throw new Error('Reload the saved comparison before exploring it.');
  g.stale=result.stale;treeIllumination=result;treeDiscoveryMessage='Up to six related investigations, through at most three saved associations.';updateTreePerspective();
 }catch(e){if(epoch===treeIlluminateEpoch&&key===recipientKey){treeDiscoveryMessage=e.message;updateTreePerspective();}}
}
function initAssociations(){
 document.addEventListener('change',e=>{if(e.target.id==='tree-discovery-seed'){if(e.target.value)illuminateTree(e.target.value);else{resetTreeDiscovery();updateTreePerspective();}}});
 document.addEventListener('click',e=>{const b=e.target.closest('[data-discovery-seed]');if(b)illuminateTree(b.dataset.discoverySeed);});
}
