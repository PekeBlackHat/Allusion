from pathlib import Path
import base64
import logging

import streamlit as st
from allusion import AllusionAgent, save_report, source_rank

ROOT = Path(__file__).resolve().parent
LOGO_PATH = ROOT / "assets" / "allusion_logo.png"

st.set_page_config(page_title="Allusion · Research Scout", page_icon="🌳", layout="wide")
st.markdown(f"<style>{(ROOT / 'assets' / 'theme.css').read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)

with st.sidebar:
    st.markdown('<div class="sidebar-brand">A<span>✧</span></div><div class="eyebrow">THE RESEARCH DESK</div>', unsafe_allow_html=True)
    st.header("Shape your search")
    st.caption("A little direction. Room for discovery.")
    max_results = st.slider("Sources to explore", min_value=5, max_value=100, value=20, step=5)
    include_social = st.checkbox("Include social & video sources", value=False)
    source_focus = st.selectbox('Source focus', ['all', 'primary', 'secondary'])
    with st.expander("Advanced settings"):
        delay = st.slider("Delay between fetches", min_value=0.0, max_value=3.0, value=0.75, step=0.25)
        verbose = st.checkbox("Research debug mode", value=False)
    st.divider()
    st.markdown('<div class="eyebrow">HOW IT WORKS</div>', unsafe_allow_html=True)
    st.markdown("**01 · Explore**  \nSearch public pages and papers.\n\n**02 · Connect**  \nFind sources that match your question.\n\n**03 · Keep**  \nDownload your research as a report.")
    st.divider()
    st.caption("Public sources. An open mind.\n\nFollow the evidence wherever it grows.")

logo_data = base64.b64encode(LOGO_PATH.read_bytes()).decode("ascii")
st.markdown(f"""
<div class="masthead"><div class="wordmark">ALLUSION <span>✧</span></div><span class="masthead-note">YOUR FIELD GUIDE TO THE INTERESTING</span></div>
<section class="hero">
  <div class="hero-copy">
    <div class="eyebrow"><span class="seed-dot"></span> DISCOVER · CONNECT · GROW</div>
    <h1>Curiosity takes<br><em>root here.</em></h1>
    <p>Follow a question into the unexpected. Unearth useful papers,<br class="desktop-break"> hidden connections, and ideas worth exploring.</p>
    <div class="hero-footnote">A research scout for whatever draws you in.</div>
  </div>
  <div class="hero-art"><img src="data:image/png;base64,{logo_data}" alt="Allusion’s flowering tree, surrounded by a gold compass and parchment scroll"></div>
</section>
""", unsafe_allow_html=True)

st.markdown('<div class="section-heading"><span class="eyebrow">01 / PLANT A QUESTION</span><span class="section-note">Every discovery starts somewhere.</span></div>', unsafe_allow_html=True)
with st.form("research_search", border=False):
    topic = st.text_input("What are you curious about?", placeholder="A question, a niche interest, an idea you can’t let go of…")
    search_col, hint_col = st.columns([1, 3])
    with search_col:
        run = st.form_submit_button("Explore sources  ↗", type="primary", use_container_width=True)
    with hint_col:
        st.caption("Be specific, stay curious. A subject and a question make a great starting point.")

if run:
    if not topic.strip():
        st.warning("Plant a question first: enter a topic to explore.")
    else:
        try:
            with st.spinner("Following the roots of your question…"):
                agent = AllusionAgent(delay_seconds=delay, include_social=include_social, verbose=verbose)
                report = agent.explore(topic.strip(), max_results=max_results, source_focus=source_focus)
                path = save_report(report, topic.strip())
                st.session_state["research_report"] = report
                st.session_state["research_path"] = str(path)
        except Exception as exc:
            st.error("This search could not finish. Please try again.")
            if verbose:
                st.exception(exc)
            logging.exception("Research search failed")

report = st.session_state.get("research_report")
if report is None:
    st.markdown("""
<div class="empty-state">
  <div class="empty-symbol">✧</div>
  <div><h3>A little curiosity goes a long way.</h3><p>Your sources and discoveries will grow here. Start with something you’ve always wanted to understand.</p></div>
</div>
<div class="inspiration"><span>PATHS YOU COULD FOLLOW</span><p>Ancient pigments <i>·</i> Bird migration <i>·</i> Fermentation science <i>·</i> Experimental architecture</p></div>
""", unsafe_allow_html=True)
else:
    st.divider()
    st.markdown('<div class="eyebrow">02 / THE FIELD NOTES</div>', unsafe_allow_html=True)
    st.subheader(report.topic)
    st.caption("Saved to your research archive · " + report.generated_at.replace("T", " · "))
    usable = [doc for doc in report.sources if doc.status in {"ok", "thin_text"}]
    matched = [doc for doc in usable if doc.relevance_score > 0]
    metric_cols = st.columns(3)
    for col, label, value in zip(metric_cols, ["Sources found", "Readable sources", "Query matches"], [len(report.sources), len(usable), len(matched)]):
        col.metric(label, value)
    if not report.sources:
        st.info("No sources came back this time. Try a different phrase or a narrower question.")
    tab_sources, tab_report, tab_signals, tab_export = st.tabs(["Sources", "Research brief", "Connections", "Export"])
    with tab_sources:
        st.caption("Ordered by query relevance, with discovery signals as a secondary factor. Scores are heuristics, not quality ratings.")
        kind = st.selectbox('Show sources', ['all', 'primary', 'secondary', 'mixed', 'tertiary', 'unclassified'], index=['all', 'primary', 'secondary', 'mixed', 'tertiary', 'unclassified'].index(report.source_focus))
        visible = [d for d in report.sources if kind == 'all' or (d.historical_source_type == kind and (kind not in {'primary','secondary'} or d.source_assessment.query_match is not False and not d.duplicate_of))]
        st.caption(f'{len(visible)} of {len(report.sources)} candidates shown. Exports preserve all candidates.')
        for index, doc in enumerate(sorted(visible, key=source_rank, reverse=True), start=1):
            with st.container(border=True):
                main, score = st.columns([5, 1])
                with main:
                    st.caption(f"{index:02d} / {doc.domain} · {doc.status.replace('_', ' ')}")
                    st.markdown(f"### [{doc.title}]({doc.url})")
                    if doc.relevance_reasons:
                        st.write(doc.relevance_reasons[0])
                    elif doc.niche_reasons:
                        st.write(doc.niche_reasons[0])
                with score:
                    st.metric("Research rank", f"{source_rank(doc):.0f}")
                if doc.keywords:
                    st.caption(" / ".join(doc.keywords[:6]))
                with st.expander("Why this source?"):
                    st.write(f'**Source role:** {doc.historical_source_type} · **Classification confidence:** {doc.source_assessment.confidence} (heuristic)')
                    for reason in doc.historical_source_reasons:
                        st.write(reason)
                    st.json(doc.source_metadata)
                    for evidence in doc.source_assessment.evidence:
                        st.caption(f'{evidence.field}, characters {evidence.start}–{evidence.end}')
                        st.text(evidence.quote)
                    st.write(f"**Query relevance:** {doc.relevance_score:.0f}/100 · **Discovery score:** {doc.niche_score:.0f}/100 · **Mainstream score:** {doc.mainstream_score:.0f}/100")
                    for reason in doc.relevance_reasons + doc.niche_reasons:
                        st.write(f"- {reason}")
    with tab_report:
        st.markdown(report.markdown)
    with tab_signals:
        st.subheader("Research leads")
        for signal in report.niche_signals:
            st.write(f"- {signal}")
        st.divider()
        st.subheader("Repeated themes")
        for theme in report.themes:
            st.write(f"- {theme}")
        st.divider()
        st.subheader("Possible connections")
        for item in report.allusions:
            st.write(f"- {item}")
    with tab_export:
        st.subheader("Keep your discoveries")
        st.caption("A Markdown report you can read, annotate, or take into your next project.")
        st.download_button("Download research brief  ↓", data=report.markdown, file_name="allusion_report.md", mime="text/markdown")
        with st.expander("View Markdown"):
            st.code(report.markdown, language="markdown")

st.markdown('<footer class="page-footer"><span>ALLUSION</span><span>Discover deeply. Connect thoughtfully. Grow.</span><span>✧</span></footer>', unsafe_allow_html=True)
