import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const read=p=>fs.readFileSync(new URL('../'+p,import.meta.url),'utf8');
const template=read('web/Allusion.template.html');
const modules=['folders','workspace','investigation','adaptive','hypothesis','concordance','associations','hunt','living-manuscript'];
const main=template.match(/<script>([\s\S]*?)<\/script>/)[1]
 .replace('{{FOLDERS_SCRIPT}}',modules.map(n=>read('web/'+n+'.js')).join('\n'))
 .replace('{{BESTIARY_SCRIPT}}',read('web/bestiary.js')+'\n'+read('web/arbor-beasts.js'))
 .replace('{{ATLAS_SCRIPT}}',read('web/atlas.js')).replace('{{INTENT_SCRIPT}}',read('web/intent.js'));
const source=['project-tree','citation-root','atmosphere'].map(n=>read('web/'+n+'.js')).join('\n');new vm.Script(source);
const context=vm.createContext({URL,clearTimeout(){},setTimeout(){},document:{documentElement:{outerHTML:'<html></html>'},getElementById:()=>null,querySelector:()=>null,querySelectorAll:()=>[]}});
vm.runInContext(main.split('let printDetails=[];')[0],context);
vm.runInContext(source.replace(/initAtmosphere\(\);\s*setTimeout\(atmosphereRestore,500\);/,''),context);
const run=s=>vm.runInContext(s,context);
const initial=run('rootPainting()');
assert.equal((initial.match(/href="#lb-rochester"/g)||[]).length,2);
assert.ok(initial.includes('href="#ar-spur"'));
assert.doesNotMatch(initial,/data-at-drawer|tabindex|rt-knot|role="button"/);
assert.ok(template.includes('id="show-binding"'));
assert.ok(template.includes('alt="porters"'));
assert.doesNotMatch(read('web/citation-root.css'),/root-awake[^{}]*lb-roots/);
run("atmosphereRefresh=()=>{};renderConcordance=()=>{};updateTreePerspective=()=>{};renderTreeDiscovery=()=>{};entries=[];recipientKey='';");
const graft=(id)=>({id,focus:'A question',status:'complete',scope:{version:id+'-v1',reports:{leaf:{topic:'Saved question'},other:{topic:'Another question'}},folders:[]},map:{bridges:[]},hunts:[]});
context.A=graft('A');context.B=graft('B');
// Late Graft A must not overwrite more recently selected Graft B.
run('var pending=[];api=path=>new Promise(resolve=>pending.push({path,resolve}));');
const a=run("readGraft('A')"),b=run("readGraft('B')");
run('pending[1].resolve(B)');await b;run('pending[0].resolve(A)');await a;
assert.equal(run('graftCurrent.id'),'B');assert.equal(run('atmosphere.switching'),'');
// A delayed preparation cannot replace a newly chosen Graft or leave controls locked.
run('pending=[];graftWorking=false;graftCurrent=A;');
const preparation=run("graftCommand('prepare',{folder_ids:['one','two']})");
const navigation=run("readGraft('B')");
run('pending[1].resolve(B)');await navigation;
run('pending[0].resolve(A)');await preparation;
assert.equal(run('graftCurrent.id'),'B');assert.equal(run('graftWorking'),false);
// A delayed follow-up preparation must not navigate after its selected leaf changes.
run("pending=[];graftCurrent={...B,scope:{...B.scope,folders:[{id:'f',report_ids:['leaf']}]}};");
context.proposal={question:'Challenge the mechanism'};
const refinement=run("legacyFollowup(proposal,'leaf')");
run('treeIlluminateEpoch++;pending[0].resolve(B)');await refinement;
assert.equal(run('pending.length'),1);
// Late illumination for a previous leaf cannot replace the new selection.
run('pending=[];graftCurrent=B;');
const first=run("illuminateTree('leaf')"),second=run("illuminateTree('other')");
run("pending[1].resolve({scope_version:'B-v1',seed:'other',scores:{}})");await second;
run("pending[0].resolve({scope_version:'B-v1',seed:'leaf',scores:{}})");await first;
assert.equal(run('treeSeed'),'other');assert.equal(run('treeIllumination.seed'),'other');
// Late Hunt data cannot populate a different leaf or Graft.
run("pending=[];treeSeed='leaf';activeHunt=null");
const hunt=run("loadHunt('hunt')");run("treeSeed='other';pending[0].resolve({id:'hunt',status:'complete',result:{bridges:[]}})");await hunt;
assert.equal(run('activeHunt'),null);
run("activeHunt={graft_id:'B',scope_version:'B-v1',seed:'other',result:{bridges:[{id:'candidate'}]}};huntCandidate='candidate'");
assert.equal(run('atmosphereCandidates().length'),1);
for(const assignment of ["activeHunt.graft_id='A'","activeHunt.scope_version='old'","activeHunt.seed='leaf'"]){
 run("activeHunt.graft_id='B';activeHunt.scope_version='B-v1';activeHunt.seed='other';"+assignment);
 assert.equal(run('atmosphereCandidates().length'),0);assert.equal(run('manuscriptChosen()'),undefined);
}
// The same resident remains physically anchored as the perspective changes.
for(const [lens,beast] of Object.entries({discovery:'panther',discernment:'hydra',perspective:'manticore'})){
 context.lens=lens;
 assert.equal(run('atmosphereGuide(lens)'),beast);
}
run("arborRig=name=>'<svg class=\"arbor-rig\"></svg>'");
for(const [fn,beast] of [['arborRoots','panther'],['arborLeftFork','manticore'],['arborRightFork','hydra']]){
 const markup=run(fn+'()');
 assert.ok(markup.includes('data-resident="'+beast+'"'));
 assert.ok(markup.includes('data-at-beast="'+beast+'" tabindex="0" role="button"'));
 assert.ok(markup.includes('href="#ar-original"'));
 assert.ok(!markup.includes('data-tree-relationship'));
}
run("graftBranch='old';pending=[];graftCurrent=B;");
const changedLeaf=run("illuminateTree('other')");
assert.equal(run('graftBranch'),'');
run("pending[0].resolve({scope_version:'B-v1',seed:'other',scores:{}})");await changedLeaf;
// Candidate display is escaped, and preserving exact passages delegates to the original renderer.
run("activeHunt=null;treeSeed='';graftCurrent=null;entries=[]");
assert.ok(run('atmosphereMarginaliaHTML()').includes('first question'));
run("graftCurrent=B;treeSeed='leaf';entries=[{id:'leaf',title:'<img src=x onerror=alert(1)>'}];treeIllumination=null;");
assert.ok(run('atmosphereMarginaliaHTML()').includes('&lt;img'));assert.ok(!run('atmosphereMarginaliaHTML()').includes('<img src=x'));
assert.ok(source.includes('evidencePairHTML(b)'));assert.ok(source.includes('legacyFollowup(candidate,parentId)'));
assert.ok(!/[a-z]:[\\/]+Users[\\/]|\/Users\/|\/home\/[\w.-]+\/|(?:19|20)\d{6}-\d{6}-\d{6}-/.test(source));
const restore=source.slice(source.indexOf('async function atmosphereRestore'));
assert.ok(!/startHunt\(|graftCommand\(|submitResearch\(|adaptiveCommand\(/.test(restore));
assert.ok(read('web/atmosphere.css').includes('prefers-reduced-motion:reduce'));
console.log('Atmosphere: Graft/leaf/Hunt race isolation, candidate scope guards, generalized staging, escaping, exact-passage reuse, and no-execution restore passed.');

vm.runInContext(read('web/binding.js'),context);
context.pair={id:'pair',graft_origins:[['leaf'],['other']],evidence_pair:[
 {title:'Weather observations',excerpt:'Pressure rose.'},{title:'Station logs',excerpt:'Reading changed.'}
]};
run("atmosphere.binding=true;graftCurrent=B;treeSeed='';graftBranch='';resetHunt();");
assert.match(run('bindingMargin()'),/No saved relationship/);
run("graftCurrent=null;entries=[]");
assert.match(run('bindingMargin()'),/first question/);
assert.match(run('bindingMargin()'),/Ask a research question/);
run("entries=[{id:'leaf',topic:'Oral histories & archives'}];treeSeed='leaf'");
assert.match(run('bindingMargin()'),/Oral histories &amp; archives/);
run("graftCurrent={status:'draft',scope:{reports:{leaf:{}}}}");
assert.doesNotMatch(run('bindingMargin()'),/Explore overlooked/);
run("bindingChecks.set(graftCurrent,{leaves:{leaf:'target'}})");
assert.match(run('bindingMargin()'),/different source/);
run("bindingChecks.set(graftCurrent,{leaves:{leaf:'ready'}})");
assert.match(run('bindingMargin()'),/Oral histories &amp; archives.*data-at-drawer="hunt"/s);
assert.match(run("bindingMargin()"), /Your Graft is ready\. Run Hunt to look for overlooked connections across these folders\./);
assert.match(run('bindingMargin()'), />Run Hunt<\/button>/);
run("bindingChecks.set(graftCurrent,{leaves:{leaf:'within'}})");
assert.doesNotMatch(run('bindingMargin()'), /Your Graft is ready|lb-run/);
run("pending=[];workspacePage='concordance';manuscriptMode='living';graftCurrent={...B,status:'draft'};treeSeed='';bindingPending.add(graftCurrent)");
const checking=run('bindingCheckScope(graftCurrent)');
assert.doesNotMatch(run('bindingMargin()'),/lb-run/);
run("pending[0].resolve({scope_version:'B-v1',leaves:{leaf:'seed',other:'ready'}})");
await checking;
assert.equal(run("treeSeed"),'other');
assert.equal(run("pending.length"),1); // readiness only
run("activeHunt={graft_id:'B',scope_version:'B-v1',seed:'other',status:'complete',result:{bridges:[]}}");
assert.match(run("bindingMargin()"), /No connections qualified\. Your Graft is still saved/);
assert.doesNotMatch(run("bindingMargin()"), /Your Graft is ready/);
run("resetHunt();treeSeed='leaf';graftCurrent={...B,status:'draft'};pending=[];bindingPending.add(graftCurrent)");
const delayed=run("bindingCheckScope(graftCurrent)");
run("graftCurrent=A;treeSeed='other';pending[0].resolve({scope_version:'B-v1',leaves:{leaf:'ready'}})");
await delayed;
assert.equal(run('treeSeed'),'other');
assert.equal(run('bindingReadiness()'),'waiting');
// Empty folders cannot change ornament. Only the explicitly prepared scope counts.
const turns=[];
const slot={dataset:{},innerHTML:'',childElementCount:0,replaceChildren(){this.innerHTML='';this.childElementCount=0},
 querySelector:()=>null,insertAdjacentHTML(position,markup){assert.equal(position,'beforeend');this.innerHTML+=markup;this.childElementCount++},
 lastElementChild:{querySelector:()=>({animate:(frames,options)=>turns.push([frames,options])})}};
run('atmosphere.binding=true;activeHunt=null;huntBusy=false;var bookMotionOff=()=>false');
context.plate={querySelector:()=>slot};
context.growth=['l','r','s'].map((report,i)=>({dataset:{report},transform:{baseVal:{getItem:()=>({matrix:{e:100+i*90,f:100}})}}}));
run("var plots=growth.map(l=>({report_ids:[l.dataset.report]})), testHabitat=(n,active=true)=>bindingHabitat(plate,growth,{id:String(n),scope:{folders:[...plots.slice(0,n),{report_ids:[]}]}},active)");
run('testHabitat(1)');assert.equal(slot.innerHTML,'');
run('testHabitat(2,false)');assert.equal(slot.innerHTML,'');
run('testHabitat(2)');assert.match(slot.innerHTML,/lb-beard/);
assert.doesNotMatch(slot.innerHTML,/lb-wheel/);
assert.equal(turns.length,0);
run('testHabitat(3)');assert.match(slot.innerHTML,/lb-wheel/);
assert.equal((slot.innerHTML.match(/lb-stitch/g)||[]).length,3);
run('testHabitat(3)');assert.equal(turns.length,1);
assert.equal(turns[0][0][1].transform,'rotate(360deg)');
run('testHabitat(1)');assert.equal(slot.innerHTML,'');
const mockLeaf=x=>({querySelector:()=>({getScreenCTM:()=>({}),getBoundingClientRect:()=>({left:x,top:5,width:10,height:10})})});
context.overlap=[mockLeaf(5),mockLeaf(13)];
assert.equal(run("bindingNearby(overlap,overlap[1],10,10).length"),2);
run("graftCurrent=B;B.map.bridges=[pair];graftBranch='pair';treeSeed='leaf';");
assert.match(run('bindingMargin()'),/Unverified relationship/);
run("var visibleLeaves=['leaf','other'].map(report=>({dataset:{report}}))");
assert.equal(run('bindingAnchors(pair,B.scope,visibleLeaves).length'),2);
for(const origins of [[['other'],['other']],[[],['other']],[['leaf','other'],['other']],[['leaf'],['outside']]]){
 context.origins=origins;
 assert.equal(run('bindingAnchors({...pair,graft_origins:origins},B.scope,visibleLeaves)'),null);
}
assert.equal(run('bindingAnchors(pair,B.scope,visibleLeaves.slice(0,1))'),null);
assert.equal(run('bindingAnchors({...pair,evidence_pair:[]},B.scope,visibleLeaves)'),null);
// Exercise the actual lens handler with replacement controls, as in a margin rerender.
let focused=false,closed=false,cleared=false;
const elements={
 'at-reading':{querySelector:()=>null,classList:{remove(){}},close(){closed=true}},
 'concordance-view':{scrollTop:320},'at-marginalia':{scrollTop:41},
 'lb-read':{focus(opts){focused=opts.preventScroll}},
 'manuscript-folios':{replaceChildren(){cleared=true}},
 'at-consent':{replaceChildren(){}},'at-tree-plane':{},'at-leaf-count':{}
};
context.document.getElementById=id=>elements[id]||null;
context.document.activeElement={isConnected:false};
run("atmosphere.zoom=1.15;manuscriptLens='discovery';setManuscriptLens('discernment')");
elements['concordance-view'].scrollTop=elements['at-marginalia'].scrollTop=0;
run("setManuscriptLens('discovery')");
assert.ok(focused);assert.equal(elements['concordance-view'].scrollTop,320);
assert.equal(elements['at-marginalia'].scrollTop,41);assert.equal(run('atmosphere.zoom'),1.15);
assert.equal(run('treeSeed'),'leaf');assert.equal(run('bindingChosen().id'),'pair');
run("setManuscriptLens('perspective');pending=[];atmosphere.drawer='collections';researchFolders=[];graftSelection.clear()");
const late=run("loadHunt('old')");
run("bindingChangeScope();pending[0].resolve({id:'old',status:'complete'})");await late;
assert.ok(closed&&cleared);assert.equal(run('atmosphere.returnView'),null);
assert.equal(run('graftCurrent'),null);assert.equal(run('activeHunt'),null);
assert.equal(run('treeSeed+graftBranch+huntCandidate'),'');
assert.equal(run('bindingChosen()'),null);assert.equal(run('B.map.bridges.length'),1);
console.log('Binding: empty scopes, exclusive source anchors, keyboard/viewport return, scope invalidation and stale Hunt rejection passed.');
