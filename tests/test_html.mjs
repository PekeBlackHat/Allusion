import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const template = fs.readFileSync(new URL('../web/Allusion.template.html', import.meta.url), 'utf8');
const script = template.match(/<script>([\s\S]*?)<\/script>/)[1].replace('{{BESTIARY_SCRIPT}}',fs.readFileSync(new URL('../web/bestiary.js',import.meta.url),'utf8')).replace('{{GRIFFIN_RIG}}',fs.readFileSync(new URL('../web/griffin.svg',import.meta.url),'utf8')).replace('{{YALE_RIG}}',fs.readFileSync(new URL('../web/yale.svg',import.meta.url),'utf8')).replace('{{FOLDERS_SCRIPT}}',fs.readFileSync(new URL('../web/folders.js',import.meta.url),'utf8')+'\n'+fs.readFileSync(new URL('../web/workspace.js',import.meta.url),'utf8')+'\n'+fs.readFileSync(new URL('../web/investigation.js',import.meta.url),'utf8')+'\n'+fs.readFileSync(new URL('../web/adaptive.js',import.meta.url),'utf8')+'\n'+fs.readFileSync(new URL('../web/hypothesis.js',import.meta.url),'utf8')).replace('{{ATLAS_SCRIPT}}',fs.readFileSync(new URL('../web/atlas.js',import.meta.url),'utf8')).replace('{{NEWS_SCRIPT}}',fs.readFileSync(new URL('../web/evidence.js',import.meta.url),'utf8')+'\n'+fs.readFileSync(new URL('../web/news.js',import.meta.url),'utf8'));
new vm.Script(script); // Check the complete script, including event bindings.
const logic = script.split("let printDetails=[];")[0];
const context = vm.createContext({URL, document:{getElementById:()=>null,documentElement:{outerHTML:'<html></html>'}}});
vm.runInContext(logic, context);
const report = {
  topic:'Test <img src=x onerror=alert(1)>', generated_at:'2026-10-05',
  markdown:'# Original markdown', query:'An example', search_queries:['<img src=x onerror=alert(1)>'],
  sources:[{title:'<script>alert(1)</script>',url:'javascript:alert(1)',domain:'example.org',
    status:'ok',text:'<svg onload=alert(1)>',ranking_score:70,relevance_score:80,niche_score:20,
    keywords:['<b>test</b>'],relevance_reasons:['<img src=x onerror=alert(1)>'],
    source_metadata:{creator:'<img src=x onerror=alert(1)>', malformed:{nested:true}},
    discovery_queries:['<img src=x onerror=alert(1)>']}],
};
context.input = report;
const normalized = vm.runInContext('normalizeReport(input)', context);
assert.equal(normalized.markdown, report.markdown);
const html = vm.runInContext('reportDocument(normalizeReport(input))', context);
assert.ok(html.startsWith('<!doctype html>'));
assert.ok(html.includes('&lt;script&gt;'));
assert.ok(!html.includes('<script>'));
assert.ok(!html.includes('href="javascript:'));
assert.ok(!html.includes('<img src=x'));
assert.ok(html.includes('Searches used'));
assert.ok(html.includes('Publisher-supplied metadata'));
assert.ok(html.includes('Found through'));
assert.equal(normalized.sources[0].source_metadata.malformed, undefined);
assert.equal(vm.runInContext('safeURL("https://example.org/paper")', context), 'https://example.org/paper');
assert.equal(vm.runInContext('safeURL("data:text/html,hello")', context), null);
assert.equal(vm.runInContext('csvCell("=1+1")', context), '"\'=1+1"');
assert.equal(vm.runInContext('csvCell("a,b\\nc")', context), '"a,b\nc"');
assert.throws(() => vm.runInContext('normalizeReport({sources: []})', context));
assert.equal(vm.runInContext('number("Infinity")', context), 0);
assert.equal(normalized.sources[0].historical_source_type, 'unclassified');
context.input.sources.push({...report.sources[0], title:'Diary',historical_source_type:'primary',historical_source_reasons:['Original diary']});
assert.equal(vm.runInContext("filteredSources(normalizeReport(input),'primary').length",context),1);
assert.equal(vm.runInContext("filteredSources(normalizeReport(input),'unclassified').length",context),1);
assert.equal(vm.runInContext("filteredSources(normalizeReport(input),'secondary').length",context),0);
assert.ok(vm.runInContext('reportDocument(normalizeReport(input))',context).includes('Original diary'));
const evidenceText='Transcription:\nA relevant original passage <img src=x onerror=alert(1)> that should be escaped and preserved.';
context.assessmentInput={topic:'Roman correspondence',markdown:'Report',source_focus:'primary',sources:[{title:'A letter',url:'https://example.org/letter',status:'ok',text:evidenceText,historical_source_type:'primary',source_metadata:{creator:'A soldier',item_date:'150',publication_date:'2024'},source_assessment:{question:'Roman correspondence',confidence:'medium',discipline:'history',evidence_supported:true,material_kind:'reproduction',evidence:[{field:'text',quote:evidenceText,start:0,end:evidenceText.length}],uncertainties:['Confirm the translator.']}}]};
assert.equal(vm.runInContext("filteredSources(normalizeReport(assessmentInput),'primary').length",context),1);
const assessedHTML=vm.runInContext('reportDocument(normalizeReport(assessmentInput))',context);
assert.ok(assessedHTML.includes('Original creation date'));
assert.ok(assessedHTML.includes('Publication date'));
assert.ok(assessedHTML.includes('Confirm the translator.'));
assert.ok(assessedHTML.includes('reproduction'));
assert.ok(!template.includes('id="source-mode"'));
assert.ok(!template.includes('id="strict-filter"'));
assert.ok(!assessedHTML.includes('<img src=x'));
assert.ok(assessedHTML.includes('class="source-rationale" open'));
context.assessmentInput.sources[0].source_assessment.evidence[0].quote='Fabricated evidence';
assert.equal(vm.runInContext('normalizeReport(assessmentInput).sources[0].source_assessment.evidence_supported',context),false);
assert.ok(!vm.runInContext('reportDocument(normalizeReport(assessmentInput))',context).includes('Fabricated evidence'));
context.assessmentInput.sources[0].duplicate_of='https://example.org/earlier-copy';
assert.equal(vm.runInContext("filteredSources(normalizeReport(assessmentInput),'primary').length",context),0);
assert.equal(vm.runInContext("filteredSources(normalizeReport(assessmentInput),'all').length",context),1);
const claim='Researchers measured a 30 percent reduction in methane emissions using seaweed cattle feed in controlled farm trials.';
context.newsInput={topic:'Seaweed <script>bad</script>',mode:'news',markdown:'News report',sources:[
 {title:'Lead',url:'https://example.org/article',domain:'example.org',status:'ok',text:claim,news:{coverage:'article_excerpt',published:'2026-10-22',date_status:'in_range',role:'reporting',excerpt:claim}},
 {title:'Study',url:'https://journal.org/study',domain:'journal.org',status:'ok',text:claim,news:{}}
],stories:[{id:'story',title:'Lead',lead_url:'https://example.org/article',urls:['https://example.org/article'],verification:'supported',outlets:1,checks:['<img src=x onerror=alert(1)>'],support:[{url:'https://journal.org/study',title:'Study',passage:claim,kind:'linked_document'}]}]};
assert.equal(vm.runInContext('normalizeReport(newsInput).stories[0].verification',context),'supported');
const newsHTML=vm.runInContext('reportDocument(normalizeReport(newsInput))',context);
assert.ok(newsHTML.includes('Evidence checked'));
assert.ok(newsHTML.includes(claim));
assert.ok(!newsHTML.includes('<script>'));
assert.ok(!newsHTML.includes('<img src=x'));
// Evidence trails separate matching passages, unresolved links, and repeated coverage.
context.newsInput.sources[0].news.evidence_links=[
  {url:'https://journal.org/study',title:'Study'},
  {url:'https://archive.org/document',title:'Unretrieved <img src=x onerror=alert(1)>'},
  {url:'javascript:alert(1)',title:'Unsafe link'}
];
let trailHTMLResult=vm.runInContext('newsCards(normalizeReport(newsInput))',context);
assert.ok(trailHTMLResult.includes('Linked source · matching passage'));
assert.ok(trailHTMLResult.includes('Not retrieved · connection unchecked'));
assert.ok(trailHTMLResult.includes('class="evidence-unresolved"')||trailHTMLResult.includes('evidence-branch evidence-unresolved'));
assert.ok(!trailHTMLResult.includes('<img src=x'));
assert.ok(!trailHTMLResult.includes('href="javascript:'));
const evidenceExport=vm.runInContext('reportDocument(normalizeReport(newsInput))',context);
assert.ok(evidenceExport.includes('<details class="news-evidence evidence-trail" open>'));
assert.ok(evidenceExport.includes('<details class="evidence-node" open>'));
assert.ok(evidenceExport.includes('<details class="evidence-notes" open>'));
context.newsInput.sources.push({title:'Syndicated copy',url:'https://copy.org/article',domain:'copy.org',status:'ok',text:claim,news:{copy_of:'https://example.org/article'}});
context.newsInput.stories[0].urls.push('https://copy.org/article');
trailHTMLResult=vm.runInContext('newsCards(normalizeReport(newsInput))',context);
assert.ok(trailHTMLResult.includes('Overlapping copy'));
assert.ok(trailHTMLResult.includes('Repeated wording is not additional corroboration.'));
context.newsInput.stories[0].support[0].passage='A fabricated supporting passage not found in the actual retrieved study content.';
assert.equal(vm.runInContext('normalizeReport(newsInput).stories[0].verification',context),'unverified');
assert.ok(vm.runInContext("newsCards(normalizeReport(newsInput),'supported')",context).includes('The evidence comes first'));
trailHTMLResult=vm.runInContext('newsCards(normalizeReport(newsInput))',context);
assert.ok(trailHTMLResult.includes('No supporting passage established'));
assert.ok(trailHTMLResult.includes('Read · no matching passage established'));
assert.ok(!trailHTMLResult.includes('A fabricated supporting passage'));
context.newsInput.stories[0].support=[{url:'https://example.org/article',title:'Self-reference',passage:claim,kind:'linked_document'}];
assert.equal(vm.runInContext('normalizeReport(newsInput).stories[0].verification',context),'unverified');
context.newsInput.sources[0].news.coverage='snippet_only';
assert.ok(vm.runInContext('newsCards(normalizeReport(newsInput))',context).includes('Its discovery snippet cannot stand in for a checked article.'));
context.assessmentInput.sources[0].duplicate_of='';
context.assessmentInput.sources[0].source_assessment.query_match=false;
assert.equal(vm.runInContext("filteredSources(normalizeReport(assessmentInput),'primary').length",context),0);
assert.equal(vm.runInContext("filteredSources(normalizeReport(input),'primary').length",context),1); // Old report labels remain inspectable.
context.input.sources[0].url='https://example.org/item';
context.input.sources[0].text='A source passage with <img src=x onerror=alert(1)> and enough context to investigate.';
context.input.follow_ups=[{id:'lead-1',kind:'Look closer',focus:'<b>focus</b>',question:'What explains this?',evidence:[{source_url:'https://example.org/item',source_title:'<script>bad</script>',excerpt:context.input.sources[0].text}]},{id:'forged',question:'Invented',evidence:[{source_url:'https://example.org/item',excerpt:'This is not in the source text.'}]}];
context.input.research_memory={root_topic:'<img src=x>',parent_report_id:'parent',depth:1,steps:[{report_id:'parent',topic:'<script>bad</script>'}],interests:'<svg onload=alert(1)>',passage:{source_url:'javascript:alert(1)',source_title:'Bad URL',excerpt:'<img src=x>'}};
const trailReport=vm.runInContext('normalizeReport(input)',context);
assert.equal(trailReport.follow_ups.length,1);
const trailExport=vm.runInContext('reportDocument(normalizeReport(input))',context);
assert.ok(trailExport.includes('In the margins'));
assert.ok(trailExport.includes('What explains this?'));
assert.ok(trailExport.includes('Earlier questions'));
assert.ok(!trailExport.includes('<script>'));
assert.ok(!trailExport.includes('<img src=x'));
assert.ok(!trailExport.includes('href="javascript:'));
assert.ok(!trailExport.includes('data-follow='));
assert.ok(!trailExport.includes('Read &amp; investigate'));
assert.ok(trailExport.includes('The passage you followed'));
assert.ok(vm.runInContext('sourceHTML(normalizeReport(input).sources[0],0,true)',context).includes('Read &amp; investigate'));
assert.ok(!vm.runInContext('sourceHTML(normalizeReport(input).sources[0],0)',context).includes('Read &amp; investigate'));
context.treeInput={...report,research_memory:{root_topic:'Root question',root_report_id:'root',parent_report_id:'root',depth:1,steps:[{report_id:'root',topic:'Root question'}]},sources:[]};
context.treeLibrary=[{id:'root',topic:'Root question',root_report_id:'root',parent_report_id:''},{id:'sibling',topic:'Sibling <img src=x>',root_report_id:'root',parent_report_id:'root'},{id:'unrelated',topic:'Other exploration',root_report_id:'other',parent_report_id:''}];
const pathHTML=vm.runInContext("trailHTML(normalizeReport(treeInput),true,treeLibrary,'current')",context);
assert.ok(pathHTML.includes('data-report="root"'));
assert.ok(!pathHTML.includes('data-report="sibling"'));
const staticPath=vm.runInContext("trailHTML(normalizeReport(treeInput),false,treeLibrary,'current')",context);
assert.ok(staticPath.includes('Earlier questions'));
assert.ok(!staticPath.includes('data-report='));
assert.ok(!staticPath.includes('data-open-tree'));
assert.ok(staticPath.includes('<section class="question-path">'));
const treeHTML=vm.runInContext('accountTreeHTML(treeLibrary,true)',context);
assert.equal((treeHTML.match(/class="canopy-leaf/g)||[]).length,3);
assert.ok(treeHTML.includes('data-report="unrelated"')); // Every topic, not only this report's root.
assert.ok(treeHTML.includes('Sibling &lt;img src=x&gt;'));
assert.ok(!treeHTML.includes('<img src=x>'));
const bareTree=vm.runInContext('accountTreeHTML([])',context);
assert.ok(bareTree.includes('Your bare research tree'));
assert.equal((bareTree.match(/class="canopy-leaf/g)||[]).length,0);
context.growth=[{id:'first',topic:'First',generated_at:'2026-01-01'},{id:'second',topic:'Second',generated_at:'2026-02-01'}];
const oneLeaf=vm.runInContext('accountTreeHTML(growth.slice(0,1))',context);
assert.equal((oneLeaf.match(/class="canopy-leaf/g)||[]).length,1);
const before=vm.runInContext('accountTreeHTML(growth)',context);
context.growth.unshift({id:'third',topic:'Third',generated_at:'2026-03-01'});
const after=vm.runInContext('accountTreeHTML(growth)',context);
assert.equal(before.match(/data-report="first"[^>]*transform="([^"]+)"/)[1],after.match(/data-report="first"[^>]*transform="([^"]+)"/)[1]);
assert.equal(after,vm.runInContext('accountTreeHTML([...growth].reverse())',context));
context.growth.push(context.growth[0],{id:'import-123',topic:'Imported'},{id:'bad" onclick="evil',topic:'Invalid'});
assert.equal(vm.runInContext('treeReports(growth).length',context),3);
context.manyReports=Array.from({length:150},(_,i)=>({id:'report-'+String(i).padStart(3,'0'),topic:'Question '+i}));
const matureTree=vm.runInContext('accountTreeHTML(manyReports)',context);
assert.equal((matureTree.match(/class="canopy-leaf/g)||[]).length,120);
assert.ok(matureTree.includes('<strong>150</strong>'));
assert.ok(matureTree.includes('Showing the latest 120 leaves'));
assert.ok(matureTree.includes('data-report="report-149"'));
assert.ok(!matureTree.includes('data-report="report-000"'));
for(const [count,key,name] of [
  [0,'olive','Olive'],[119,'olive','Olive'],
  [120,'gold','Gold'],[239,'gold','Gold'],
  [240,'platinum','Platinum'],[359,'platinum','Platinum'],
  [360,'amethyst','Amethyst'],[480,'sapphire','Sapphire'],
  [600,'emerald','Emerald'],[720,'ruby','Ruby'],
  [840,'diamond','Diamond'],[960,'diamond','Diamond 2'],
  [1200,'diamond','Diamond 4']
]){
  context.tierCount=count;
  const tier=vm.runInContext('treeTier(tierCount)',context);
  assert.equal(tier.key,key);assert.equal(tier.name,name);
  assert.equal(tier.level,Math.floor(count/120));
}
assert.ok(matureTree.includes('data-tier="gold"'));
assert.ok(!matureTree.includes('<progress'));
assert.ok(!matureTree.includes('more to'));
assert.ok(!matureTree.includes('Platinum'));
assert.ok(!bareTree.includes('Gold'));
context.tierReports=Array.from({length:360},(_,i)=>({id:'saved-'+i,topic:'Question '+i}));
const amethystTree=vm.runInContext('accountTreeHTML(tierReports)',context);
assert.ok(amethystTree.includes('data-tier="amethyst"'));
assert.equal((amethystTree.match(/class="canopy-leaf/g)||[]).length,120); // Upgrades never empty the canopy.
assert.ok(amethystTree.includes('<strong>360</strong>'));
// A delayed library response must not restore the previous person's tree after sign-out.
const raceContext=vm.createContext({URL,document:{getElementById:()=>null,documentElement:{outerHTML:'<html></html>'}}});
vm.runInContext(logic,raceContext);
vm.runInContext("let releaseHistory; let renders=0; connected=true; recipientKey='alice'; api=url=>url==='/api/folders'?Promise.resolve([{id:'private-folder',name:'Private folder'}]):new Promise(resolve=>releaseHistory=resolve); renderHistory=()=>renders++;",raceContext);
const pendingHistory=vm.runInContext('loadHistory()',raceContext);
vm.runInContext("connected=false;recipientKey='';entries=[];releaseHistory([{id:'alice-report',topic:'Private report'}]);",raceContext);
await pendingHistory;
assert.equal(vm.runInContext('entries.length',raceContext),0);
assert.equal(vm.runInContext('researchFolders.length',raceContext),0);
assert.equal(vm.runInContext('renders',raceContext),0);
assert.ok(vm.runInContext('sourceHTML(normalizeReport(input).sources[0],0)',context).includes('FOL. 01'));
const admin = fs.readFileSync(new URL('../web/admin.html',import.meta.url),'utf8');
new vm.Script(admin.match(/<script>([\s\S]*?)<\/script>/)[1]);
assert.ok(!admin.includes('.innerHTML'));
const built = fs.readFileSync(new URL('../Allusion.html', import.meta.url), 'utf8');
assert.ok(!built.includes('{{HERO_IMAGE}}'));
assert.ok(built.includes('data:image/png;base64,'));
assert.ok(!/\{\{(?:GRIFFIN_RIG|GRIFFIN_IMAGE|BESTIARY_SCRIPT)\}\}/.test(built));
// Hero and result mascots must resolve their own paint and clipping definitions.
const griffinRigs=vm.runInContext("griffinRigMarkup('data:image/png;base64,AA==','hero')+griffinRigMarkup('data:image/png;base64,AA==','report')",context);
const griffinIds=[...griffinRigs.matchAll(/id="([^"]+)"/g)].map(m=>m[1]);
assert.equal(new Set(griffinIds).size,griffinIds.length);
for(const match of griffinRigs.matchAll(/(?:href="#|url\(#)([^"\)]+)/g))assert.ok(griffinIds.includes(match[1]));
assert.ok(!griffinRigs.includes('@ID@'));
assert.ok(!griffinRigs.includes('@PAINT@'));
assert.ok(!built.includes('<script src='));
console.log('HTML script, report export escaping, CSV handling, import validation, and embedded artwork checks passed.');

context.intentReport={...report,search_intent:{mode:'words',focus:'<img src=x onerror=alert(1)>'}};
const intentExport=vm.runInContext('reportDocument(normalizeReport(intentReport))',context);
assert.ok(intentExport.includes('Follow the words'));
assert.ok(intentExport.includes('&lt;img src=x'));
assert.ok(!intentExport.includes('<img src=x'));

context.mapInput={version:1,problem:'<img src=x onerror=alert(1)>',bridges:[{id:'test',field:'Other field',title:'<script>bad</script>',excerpt:'A retrieved passage <svg onload=alert(1)>',url:'javascript:alert(1)',similarity:.7,vocabulary:[],coverage:{status:'fetch_failed'}}],translations:[],negative_results:[],warnings:[],queries:[]};
const mapExport=vm.runInContext('serendipityReportHTML(mapInput)',context);
assert.ok(mapExport.includes('&lt;script&gt;'));
assert.ok(!mapExport.includes('<script>'));
assert.ok(!mapExport.includes('<svg onload'));
assert.ok(!mapExport.includes('href="javascript:'));
assert.ok(mapExport.includes('not establish'));
assert.ok(mapExport.includes('<details class="bridge-method" open>'));
assert.equal(vm.runInContext('serendipityReportHTML(null)',context),'');
assert.ok(vm.runInContext('citationHTML({total_available:132,inspected:50,classified:50,outside:46,inside:4})',context).includes('132 available'));
assert.ok(vm.runInContext("negativeHTML([{url:'https://example.org/paper.pdf',page:173,excerpt:'A limitation.'}])",context).includes('PDF page 173'));
context.mapInput.bridges[0].source_anchor={title:'<img src=x>',url:'javascript:bad()',excerpt:'<script>unsafe</script>'};
const anchorExport=vm.runInContext('serendipityReportHTML(mapInput)',context);
assert.ok(anchorExport.includes('&lt;script&gt;unsafe'));
assert.ok(!anchorExport.includes('href="javascript:'));
Object.assign(context.mapInput.bridges[0],{grounding_version:2,evidence_tier:'tentative',field_scope:'neighboring_field',match_type:'related_wording',match_reason:'<img src=x onerror=alert(1)>'});
const gradedExport=vm.runInContext('serendipityReportHTML(mapInput)',context);
assert.ok(gradedExport.includes('Tentative lead'));
assert.ok(gradedExport.includes('Related subfield'));
assert.ok(gradedExport.includes('Starting source phrase'));
assert.ok(!gradedExport.includes('<img src=x'));
assert.ok(gradedExport.includes('claims still need checking'));
Object.assign(context.mapInput.bridges[0],{discovery_route:'source_link',via_url:'javascript:alert(1)',match_type:'semantic_context'});
const webExport=vm.runInContext('serendipityReportHTML(mapInput)',context);
assert.ok(webExport.includes('Followed a source link'));
assert.ok(webExport.includes('Starting source phrase'));
assert.ok(!webExport.includes('Shared phrase in both sources'));
assert.ok(!webExport.includes('href="javascript:'));
assert.ok(webExport.includes('not an academic discipline'));

// A late GET must not resurrect a map after Clear map has completed.
const mapRace=vm.createContext({URL,document:{getElementById:()=>null,documentElement:{outerHTML:'<html></html>'}}});
vm.runInContext(logic,mapRace);
vm.runInContext("connected=true;recipientKey='alice';atlasSelection='sample';atlasMap={version:1};renderResearchAtlas=()=>{};loadHistory=async()=>{};let releaseMap;api=(url,options)=>options?Promise.resolve({cleared:true}):new Promise(resolve=>releaseMap=resolve);",mapRace);
const pendingMap=vm.runInContext("loadAtlasMap('sample','alice')",mapRace);
await vm.runInContext('clearAtlasMap()',mapRace);
vm.runInContext('releaseMap({map:{version:1,bridges:[]}})',mapRace);
await pendingMap;
assert.equal(vm.runInContext('atlasMap',mapRace),null);
assert.equal(vm.runInContext('atlasJob',mapRace),'');
assert.ok(vm.runInContext('atlasMessage',mapRace).startsWith('Map cleared.'));

// Folder names are display text, never injected markup or a default search focus.
vm.runInContext("connected=true;researchFolders=[{id:'safe',name:'<img src=x onerror=alert(1)>',report_ids:['alpha','beta'],stale:true}];",context);
const folderMapHTML=vm.runInContext("atlasHTML([], 'folder:safe')",context);
assert.ok(folderMapHTML.includes('&lt;img src=x'));
assert.ok(!folderMapHTML.includes('<img src=x'));
assert.ok(folderMapHTML.includes('Project<select'));
assert.ok(!folderMapHTML.includes('Individual reports'));
assert.equal(vm.runInContext("atlasReports([{id:'individual',topic:'Hidden report'}]).length",context),1);
assert.ok(folderMapHTML.includes('New research is ready'));
assert.ok(/id="serendipity-problem"[^>]*><\/textarea>/.test(folderMapHTML));
assert.equal(vm.runInContext("JSON.stringify(atlasTarget('folder:safe',{action:'clear'}))",context),'{"folder_id":"safe","action":"clear"}');
assert.equal(vm.runInContext("JSON.stringify(atlasTarget('alpha',{action:'clear'}))",context),'{"report_id":"alpha","action":"clear"}');
vm.runInContext("entries=[{id:'alpha',topic:'Pressure loss'},{id:'beta',topic:'Plant vessels'},{id:'gamma',topic:'Medieval music'}];libraryFolder='safe';librarySearch='plant';",context);
assert.equal(vm.runInContext("visibleLibraryItems().map(r=>r.id).join(',')",context),'beta');
vm.runInContext("libraryFolder='';librarySearch='';",context);
assert.equal(vm.runInContext("visibleLibraryItems().map(r=>r.id).join(',')",context),'gamma');
context.folderMapping={...context.mapInput,collection:{name:'<img src=x>',report_ids:['alpha','beta']}};
vm.runInContext('let folderDownload;download=(...args)=>folderDownload=args;atlasMap=folderMapping;exportFolderMap("html");',context);
assert.ok(vm.runInContext('folderDownload[0]',context).includes('2 reports at the time of mapping'));
assert.ok(!vm.runInContext('folderDownload[0]',context).includes('<img src=x'));
vm.runInContext('exportFolderMap("json")',context);
assert.equal(JSON.parse(vm.runInContext('folderDownload[0]',context)).collection.report_ids.length,2);

// The same delayed-read protection applies to a folder map.
vm.runInContext("atlasSelection='folder:safe';atlasMap={version:1};",mapRace);
const pendingFolderMap=vm.runInContext("loadAtlasMap('folder:safe','alice')",mapRace);
await vm.runInContext('clearAtlasMap()',mapRace);
vm.runInContext('releaseMap({map:{version:1,bridges:[]}})',mapRace);
await pendingFolderMap;
assert.equal(vm.runInContext('atlasMap',mapRace),null);
console.log('Folder filtering, payload routing, safe exports, and account/map race checks passed.');
vm.runInContext('researchFolders=[];',context);
const noFolders=vm.runInContext("atlasHTML([{id:'report',topic:'Saved report'}])",context);
assert.ok(noFolders.includes('Create a project'));
assert.ok(!noFolders.includes('id="serendipity-report"'));

// Map nodes name an evidence-derived direction; publisher attribution stays in details.
vm.runInContext("researchFolders=[{id:'directions',name:'Transport',report_ids:['a','b']}];",context);
context.directionMap={version:1,grounding_version:2,retrieval_version:4,bridges:[{id:'hydraulics',direction:'hydraulic resistance',mechanism:'hydraulic resistance',field:'publisher.example',excerpt:'Evidence passage',title:'Source title'}]};
const directionHTML=vm.runInContext("atlasHTML([],'folder:directions',directionMap)",context);
assert.ok(directionHTML.includes('<strong>hydraulic resistance</strong></button>'));
assert.ok(!directionHTML.includes('<strong>publisher.example</strong></button>'));
assert.ok(directionHTML.includes('publisher.example ·'));
context.directionMap.bridges[0].direction='<img src=x onerror=alert(1)>';
assert.ok(!vm.runInContext("atlasHTML([],'folder:directions',directionMap)",context).includes('<img src=x'));

// A folder query carries the exact destination and chosen search interpretation.
const queryElements={'folder-refresh-map':{checked:false},'folder-query':{value:'Plant vascular fluid transport'},'folder-query-mode':{value:'words'},'folder-query-sources':{value:'primary'},'folder-query-context':{value:'history'}};
const queryContext=vm.createContext({URL,document:{getElementById:id=>queryElements[id]||null,documentElement:{outerHTML:'<html></html>'}}});
vm.runInContext(logic,queryContext);
vm.runInContext("connected=true;libraryFolder='destination';let sent,chosenIntent;openFolderMap=()=>{};setResearchMode=()=>{};setContinuation=()=>{};setIntent=value=>chosenIntent=value;submitResearch=async(...args)=>{sent=args;return {job_id:'test'};};folderQueryDrafts.set('destination','draft');",queryContext);
await vm.runInContext('researchIntoFolder()',queryContext);
assert.equal(vm.runInContext('sent[1].folder_id',queryContext),'destination');
assert.equal(vm.runInContext('sent[1].refresh_map',queryContext),false);
assert.equal(vm.runInContext('sent[1].source_focus',queryContext),'primary');
assert.equal(vm.runInContext('chosenIntent.mode',queryContext),'words');
assert.equal(vm.runInContext('chosenIntent.context',queryContext),'history');
assert.equal(vm.runInContext("folderQueryDrafts.has('destination')",queryContext),false);

// Large maps keep all supported branches navigable and escape personal names.
context.largeMap={version:1,grounding_version:2,bridges:Array.from({length:30},(_,i)=>({id:'branch-'+i,excerpt:'Original passage',mechanism:'Original source phrase',direction:'Research direction '+i,custom_label:i===23?'<script>personal name</script>':undefined}))};
const largeHTML=vm.runInContext("atlasHTML([],'folder:directions',largeMap)",context);
assert.equal((largeHTML.match(/data-bridge="/g)||[]).length,24);
assert.ok(largeHTML.includes('XXIV'));
assert.ok(largeHTML.includes('id="branch-jump"'));
assert.ok(largeHTML.includes('manuscript-stems'));
assert.ok(!largeHTML.includes('<script>personal name'));
const namedExport=vm.runInContext('serendipityReportHTML(largeMap)',context);
assert.ok(namedExport.includes('&lt;script&gt;personal name'));
assert.ok(namedExport.includes('Original source phrase'));
assert.ok(!namedExport.includes('id="branch-name-form"'));
console.log('Expanded manuscript map, personal names, and exports passed.');

context.jointBridge={new_to_folder:true,intersection:{note:'A lead, not a proven relationship.',evidence:[{phrase:'selective disclosure',excerpt:'New source passage <script>x</script>',source:{question:'Question A',title:'Source A',url:'https://example.org/a',excerpt:'Original A'}},{phrase:'brokerage networks',excerpt:'New source B',source:{question:'Question B',title:'Source B',url:'javascript:alert(1)',excerpt:'Original B'}}]}};
const jointHTML=vm.runInContext('intersectionEvidenceHTML(jointBridge)',context);
assert.ok(jointHTML.includes('Two research threads meet here.'));
assert.ok(jointHTML.includes('Question A')&&jointHTML.includes('Question B'));
assert.ok(jointHTML.includes('Original A')&&jointHTML.includes('Original B'));
assert.ok(!jointHTML.includes('<script>')&&!jointHTML.includes('href="javascript:'));
assert.ok(jointHTML.includes('&lt;script&gt;'));
context.discoveryMap={discovery_version:1,audit:{new_sources:2,joint_discoveries:1},intersection_searches:[{query:'<img src=x>',questions:['A','B']}]};
assert.ok(!vm.runInContext('discoverySummaryHTML(discoveryMap)',context).includes('<img src=x>'));
console.log('Joint-discovery evidence, provenance, and escaping passed.');

context.lookupResult={note:'Possible matches',candidates:[{title:'<img src=x onerror=alert(1)>',url:'javascript:alert(1)',snippet:'unsafe'},{title:'<script>quoted</script>',url:'https://example.org/item',snippet:'<b>excerpt</b>'}]};
const candidatesHTML=vm.runInContext('citationCandidatesHTML(lookupResult)',context);
assert.ok(!candidatesHTML.includes('javascript:'));
assert.ok(!candidatesHTML.includes('<script>'));
assert.ok(candidatesHTML.includes('&lt;script&gt;'));
context.supplied={kind:'text',citation:'<img src=x onerror=alert(1)>',role:'primary',url:'javascript:alert(1)',locator:'Folio 9r'};
const suppliedHTML=vm.runInContext('suppliedSourceHTML(supplied)',context);
assert.ok(!suppliedHTML.includes('<img'));
assert.ok(!suppliedHTML.includes('href='));
assert.ok(suppliedHTML.includes('Folio 9r'));
assert.ok(suppliedHTML.includes('not independently verified'));
console.log('Citation candidates, provenance escaping, and history-context routing passed.');

context.pairedBridge={grounding_version:3,connection_claim:'Shared references <script>x</script>',evidence_pair:[
 {title:'Druce',url:'https://example.org/source.pdf#old',excerpt:'Original quotation <img src=x>',provenance:{page:26,offset_scope:'pdf_page',locator:'PDF page 26',material_kind:'scholarly_commentary',citation:'Druce citation'}},
 {title:'Tropper',url:'javascript:alert(1)',excerpt:'Second quotation',provenance:{page:10,offset_scope:'pdf_page',locator:'PDF page 10',material_kind:'unclassified_text'}}]};
const pairedHTML=vm.runInContext('evidencePairHTML(pairedBridge)',context);
assert.ok(pairedHTML.includes('Read both sides'));
assert.ok(pairedHTML.includes('source.pdf#page=26'));
assert.ok(pairedHTML.includes('PDF page 10'));
assert.ok(pairedHTML.includes('Scholarly commentary'));
assert.ok(pairedHTML.includes('Role uncertain'));
assert.ok(pairedHTML.includes('Druce citation'));
assert.ok(!pairedHTML.includes('<script>')&&!pairedHTML.includes('<img')&&!pairedHTML.includes('javascript:'));
assert.ok(pairedHTML.includes('&lt;script&gt;'));
context.indexedMap={passage_index:{passages:200,sources:3,semantic_passages:180,semantic_limit:2048,incomplete_sources:2,coverage:[{title:'<script>source</script>',scope:'Captured only',pages_indexed:[1,26]}]}};
const coverageHTML=vm.runInContext('passageCoverageHTML(indexedMap)',context);
assert.ok(coverageHTML.includes('200 passages indexed'));
assert.ok(coverageHTML.includes('180 passages compared'));
assert.ok(coverageHTML.includes('PDF pages indexed: 1, 26'));
assert.ok(!coverageHTML.includes('<script>'));
assert.equal(vm.runInContext('folderDownload[1]',context),'allusion-folder-map.json');
console.log('Paired passage evidence, PDF locations, coverage, and export filenames passed.');

// Projects preserve source titles safely, and the alternate map view keeps the same evidence IDs.
context.projectCards=[{id:'safe',name:'<img src=x onerror=alert(1)>',report_ids:['a'],has_map:true,stale:true}];
const cards=vm.runInContext('projectCardsHTML(projectCards)',context);
assert.ok(!cards.includes('<img'));
assert.ok(cards.includes('&lt;img'));
assert.ok(cards.includes('data-project="safe"'));
assert.ok(cards.includes('New material to connect'));
vm.runInContext("atlasDisplay='list';researchFolders=[{id:'directions',name:'Transport',report_ids:['a','b']}];",context);
const listMap=vm.runInContext("atlasHTML([],'folder:directions',directionMap)",context);
assert.ok(listMap.includes('map-connection-list'));
assert.ok(listMap.includes('data-bridge="hydraulics"'));
assert.ok(!listMap.includes('<img src=x'));
vm.runInContext("atlasDisplay='branches';",context);
const moveContext=vm.createContext({URL,document:{getElementById:()=>null,documentElement:{outerHTML:'<html></html>'}}});
vm.runInContext(logic,moveContext);
vm.runInContext("connected=true;researchFolders=[{id:'a',name:'A',report_ids:['source']},{id:'b',name:'B',report_ids:[]}];let moves=[];changeFolder=async data=>moves.push(data);",moveContext);
await vm.runInContext("moveResearchItem('source','a')",moveContext);
assert.equal(vm.runInContext('moves.length',moveContext),0);
await vm.runInContext("moveResearchItem('source','b')",moveContext);
assert.equal(vm.runInContext('moves[0].folder_id',moveContext),'b');
await vm.runInContext("moveResearchItem('source','')",moveContext);
assert.equal(vm.runInContext('moves[1].folder_id',moveContext),null);
assert.equal(vm.runInContext('moves[1].action',moveContext),'move');
vm.runInContext("imported.set('local-file',{});",moveContext);
await vm.runInContext("moveResearchItem('local-file','b')",moveContext);
assert.equal(vm.runInContext('moves.length',moveContext),2);
console.log('Project escaping, map list navigation, and non-destructive item movement passed.');

// Investigation evidence and analytical fields remain inert source text.
context.claimInput={text:'<script>claim</script>',relation:'analogy',mechanism:{medium:'" onfocus="evil()'},chronology:{cause_start:1200,cause_end:1250}};
const claimMarkup=vm.runInContext('claimFormHTML(claimInput)',context);
assert.ok(claimMarkup.includes('&lt;script&gt;'));
assert.ok(!claimMarkup.includes('<script>'));
assert.ok(!claimMarkup.includes('value="" onfocus='));
context.evidenceInput={title:'<img src=x>',url:'javascript:evil()',excerpt:'<script>fake</script>',provenance:{locator:'PDF page 8',page:8,citation:'Citation <b>supplied</b>'},capture:{scope:'One captured page'}};
const passageMarkup=vm.runInContext('investigationPassageHTML(evidenceInput)',context);
assert.ok(!passageMarkup.includes('<script>')&&!passageMarkup.includes('<img')&&!passageMarkup.includes('javascript:'));
assert.ok(passageMarkup.includes('PDF page 8')&&passageMarkup.includes('One captured page'));
assert.ok(script.includes("investigation_claim_id:investigationClaim"));
assert.ok(script.includes("refresh_map:false,source_focus:v.source_focus"));
assert.ok(listMap.includes('data-bridge-claim='));
console.log('Investigation passage escaping, source locations, query routing, and map handoff passed.');

context.adaptiveFixture={status:'planned',reason:'<script>unsafe</script>',settings:{searches:3,reads:8},counters:{searches:0,reads:0,accepted:0,seconds:0},tasks:[{id:'safe',kind:'terminology',query:'<img src=x>',reason:'Evidence gap',status:'proposed',depth:1,parent:'root',new_sources:0,log:[],origin:{quote:'<svg onload=x>',provenance:{locator:'PDF page 3'}}}],warnings:[],citation_edges:[]};
const adaptiveMarkup=vm.runInContext('adaptiveRunHTML(adaptiveFixture)',context);
assert.ok(adaptiveMarkup.includes('Start approved research'));
assert.ok(adaptiveMarkup.includes('PDF page 3'));
assert.ok(!adaptiveMarkup.includes('<script>')&&!adaptiveMarkup.includes('<img')&&!adaptiveMarkup.includes('<svg'));
assert.ok(adaptiveMarkup.includes('data-task-id="safe"'));
assert.ok(script.includes("adaptiveSynced!==syncKey"));
console.log('Adaptive planning UI, evidence escaping, task controls, and result synchronization passed.');

context.reviewFixture={quality_review:{considered:28,retained:24,capacity_deferred:1,rejected:{'<img src=x onerror=evil()>':3}},audit:{source_rejections:{navigation_only:2}}};
const reviewMarkup=vm.runInContext('mapQualityHTML(reviewFixture)',context);
assert.ok(!reviewMarkup.includes('<img'));
assert.ok(reviewMarkup.includes('24 leads retained from 28'));
assert.ok(reviewMarkup.includes('24-branch display limit'));
assert.ok(reviewMarkup.includes('before passage comparison'));
console.log('Map selection disclosure and untrusted review text escaping passed.');

context.acquisitionFixture={kind:'scholarly_acquisition',status:'paused',settings:{metadata_requests:16},counters:{metadata_requests:3,metadata_cache_hits:1},retry_at:12345,branch_reviews:[{title:'<img src=x>',status:'unresolved',gaps:[{category:'insufficient_supporting_evidence',basis:'<script>unsafe</script>',certainty:'unresolved'}],checks:[]}],metadata_log:[{provider:'Crossref',status:'rate_limited',query:'<svg onload=x>'}]};
const acquisitionMarkup=vm.runInContext('acquisitionReviewHTML(acquisitionFixture)',context);
assert.ok(!acquisitionMarkup.includes('<img')&&!acquisitionMarkup.includes('<script>')&&!acquisitionMarkup.includes('<svg'));
assert.ok(acquisitionMarkup.includes('Provider retry time')&&acquisitionMarkup.includes('independent evidence'));
assert.ok(script.includes('data-acquire-branch=')&&script.includes("'plan_hypotheses':'plan_branches'"));
console.log('Scholarly acquisition controls, cooldown disclosure, and untrusted metadata escaping passed.');

context.hypothesisFixture={actionable:false,proposed_relationship:'unresolved_comparison',statement:'<script>unsafe</script>',significance:'Needs evidence',gaps:['<img src=x>'],origins:[],entity_resolution:{status:'unresolved'},origin_independence:'unconfirmed',supporting_evidence:['<svg>'],alternatives:[],counterevidence:[],constraints:{project_context:'<iframe>',note:'No automatic verdict'},queries:[]};
const hypothesisMarkup=vm.runInContext("hypothesisHTML(hypothesisFixture,'safe')",context);
assert.ok(hypothesisMarkup.includes('data-hypothesis-branch="safe"'));
assert.ok(!hypothesisMarkup.includes('<script>')&&!hypothesisMarkup.includes('<img')&&!hypothesisMarkup.includes('<iframe>'));
assert.ok(hypothesisMarkup.includes('needs clarification')&&hypothesisMarkup.includes('semantic matches'));
console.log('Structured hypotheses, provisional evidence labels and untrusted content escaping passed.');

context.semanticFixture={decision:{label:'abstain',reasons:['<script>invalid</script>']},human_review_status:'not_reviewed',contextual_compatibility:{status:'not_established'},trace:[{quote:'<img src=x>',decision:{label:'neutral',reasons:[]},quotation:{status:'exact_captured_quote'},context_blocked:false}]};
const semanticMarkup=vm.runInContext('semanticDecisionHTML(semanticFixture)',context);
assert.ok(semanticMarkup.includes('Decision withheld')&&semanticMarkup.includes('Human review'));
assert.ok(!semanticMarkup.includes('<script>')&&!semanticMarkup.includes('<img'));
context.semanticFixture.decision.label='neutral';
assert.ok(vm.runInContext('semanticDecisionHTML(semanticFixture)',context).includes('Evidence does not resolve the proposition'));
console.log('Semantic decisions, abstention, human-review separation and trace escaping passed.');

context.outlineFixture={status:'planned',outline:{original_question:'<img src=x>',assumptions:['No assumed <script>facts</script>'],guidance:'Add a period'}};
const outlineMarkup=vm.runInContext('researchOutlineHTML(outlineFixture)',context);
assert.ok(!outlineMarkup.includes('<img')&&!outlineMarkup.includes('<script>'));
assert.ok(outlineMarkup.includes('editable, not a finding'));
assert.ok(script.includes('syncNavAccess')&&script.includes('.inert=hidden'));
assert.ok(script.includes('Continue in a project')&&script.includes('continueReportInProject'));
assert.ok(vm.runInContext('adaptivePanelHTML({profile:{question:"A question"}})',context).includes('Prepare research'));
assert.ok(script.includes('Pause requested — finishing'));
console.log('Question preparation, recovery guidance, mobile navigation and workflow checks passed.');

context.emptyFixture={sources:[],cautions:['<script>untrusted provider</script>']};
const emptyMarkup=vm.runInContext('emptySourcesHTML(emptyFixture)',context);
assert.ok(emptyMarkup.includes('No sources were retrieved')&&!emptyMarkup.includes('match this classification'));
assert.ok(!emptyMarkup.includes('<script>'));
vm.runInContext(`connected=true;activeId='demo';activeReport={topic:'Question'};folderSaving=false;libraryFolder='folder';investigationState={profile:{question:''}};reportFolder=()=>({id:'folder'});loadInvestigation=async()=>{};var savingAtOpen;openFolderLibrary=()=>{savingAtOpen=folderSaving;};`,context);
context.document.getElementById=()=>({value:''});
await vm.runInContext('continueReportInProject()',context);
assert.equal(vm.runInContext('savingAtOpen',context),false,'Project actions must be enabled when the destination renders');
console.log('Empty search recovery and enabled report-to-project actions passed.');
