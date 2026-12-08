// The trail renders retrieved evidence, never inferred provenance or confidence.
function evidenceTrailHTML(story, report) {
  const lead=report.sources.find(d=>d.url===story.lead_url);
  if(!lead)return '';
  const support=story.support.filter(p=>p.url!==lead.url);
  const matched=new Set(support.map(p=>p.url));
  const links=lead.news.evidence_links.filter((l,i,all)=>!matched.has(l.url)&&l.url!==lead.url&&all.findIndex(a=>a.url===l.url)===i);
  const coverage=story.urls.filter(u=>u!==lead.url&&!matched.has(u)&&!links.some(l=>l.url===u)).map(u=>report.sources.find(d=>d.url===u)).filter(Boolean);
  const anchor=(url,title)=>safeURL(url)?`<a href="${esc(safeURL(url))}" target="_blank" rel="noopener noreferrer">${esc(title)} ↗</a>`:esc(title);
  const node=(symbol,label,title,body,kind='matched')=>`<li class="evidence-branch evidence-${kind}"><span class="evidence-sigil" aria-hidden="true">${symbol}</span><details class="evidence-node"><summary><small>${esc(label)}</small><strong>${esc(title)}</strong><span class="evidence-node-hint">Inspect <span aria-hidden="true">＋</span></span></summary><div class="evidence-node-body">${body}</div></details></li>`;
  const passages=support.map(p=>{
    const source=report.sources.find(d=>d.url===p.url);
    const linked=lead.news.evidence_links.some(l=>l.url===p.url);
    const label=linked?'Linked source · matching passage':p.kind==='cross_check_search'?'Cross-check search · matching passage':'Other coverage · matching passage';
    return node(linked?'⌑':'❧',label,source?.title||p.title,`<blockquote>${esc(p.passage)}</blockquote><p>${esc(source?.domain||'')} · Retrieved text</p>${anchor(p.url,linked?'Open the linked source':'Open this source')}`);
  }).join('');
  const unconfirmed=links.map(l=>{
    const source=report.sources.find(d=>d.url===l.url);
    const state=source?.status==='ok'?'Read · no matching passage established':source?'Text unavailable · connection unchecked':'Not retrieved · connection unchecked';
    return node('◇','Link in the article',l.title,`<p>${state}. A link alone does not support the story.</p>${anchor(l.url,'Inspect this lead')}`,'unresolved');
  }).join('');
  const related=coverage.map(d=>node('≋',d.news.copy_of?'Overlapping copy':'Related coverage',d.title,`<p>${d.news.copy_of?'Repeated wording is not additional corroboration.':'Grouped by textual similarity. No supporting passage was established here; independent sourcing is unknown.'}</p>${anchor(d.url,'Read this coverage')}`,'unresolved')).join('');
  const gap=!support.length?`<li class="evidence-branch evidence-gap"><span class="evidence-sigil" aria-hidden="true">?</span><div><small>The missing connection</small><h4>No supporting passage established</h4><p>${lead.news.coverage==='article_excerpt'?'The article was readable, but this search did not establish a matching passage in another source.':'The article text was unavailable. Its discovery snippet cannot stand in for a checked article.'}</p></div></li>`:'';
  return `<details class="news-evidence evidence-trail"><summary><span class="trail-ornament" aria-hidden="true">❧</span><span><strong>Follow the evidence</strong><small>${support.length?`${support.length} matching ${support.length===1?'passage':'passages'}`:'An open question'}${links.length?` · ${links.length} unchecked ${links.length===1?'link':'links'}`:''}</small></span><span class="trail-toggle" aria-hidden="true">＋</span></summary><div class="evidence-map"><div class="evidence-origin"><span class="evidence-sigil" aria-hidden="true">¶</span><div><small>${lead.news.coverage==='article_excerpt'?'The reported excerpt':'Discovery snippet · article unavailable'}</small><blockquote>${esc(lead.news.excerpt||'No readable excerpt was available.')}</blockquote>${anchor(lead.url,'Return to the article')}</div></div><ul class="evidence-branches">${passages}${gap}${unconfirmed}${related}</ul><p class="evidence-key"><span>— Matching passage</span><span>┄ Unresolved connection</span></p><p class="evidence-limit">Connections apply to the displayed excerpt, not every claim in the article. Matching text does not establish truth or independent sourcing.</p><details class="evidence-notes"><summary>Reading notes &amp; limitations</summary><ul>${[...story.checks,...lead.news.uncertainty].map(c=>`<li>${esc(c)}</li>`).join('')}</ul></details></div></details>`;
}

function animateDispatchArrival(){
  if(activeReport?.mode!=='news')return;
  const beasts=document.querySelectorAll('.dispatch-beast,.dispatch-companion');
  beasts.forEach(moveGriffin);
  $('source-results').classList.add('ink-arrival');
}

const EVIDENCE_EXPORT_STYLES=`.evidence-trail>summary{display:flex;gap:12px;align-items:center}.evidence-trail summary small,.evidence-trail summary strong{display:block}.evidence-map{padding:20px 0}.evidence-origin,.evidence-branch{position:relative;padding:15px 15px 15px 40px}.evidence-sigil{position:absolute;left:5px;top:16px}.evidence-branches{list-style:none;margin:0 0 0 15px;padding:0;border-left:1px solid #8e815c}.evidence-branch{border-top:1px solid #aaa98d}.evidence-unresolved,.evidence-gap{border-top-style:dashed}.evidence-node{margin:0}.evidence-node summary{cursor:pointer}.evidence-node-body{padding:10px 0}.evidence-key{display:flex;gap:20px}.evidence-key,.evidence-limit,.evidence-node-hint{font:12px/1.7 system-ui,sans-serif}.evidence-gap h4{margin:5px 0}.trail-toggle,.evidence-node-hint{display:none}@media print{.evidence-node,.evidence-trail{break-inside:auto}}`;
