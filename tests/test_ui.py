import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
from allusion import SearchResult, AllusionAgent, SourceDoc


class ResearchInterfaceTests(unittest.TestCase):
    def test_search_results_survive_settings_changes(self):
        doc = SourceDoc(title="Ceramics study", url="https://example.org/paper",
                        domain="example.org", text="Ceramics methods and results. " * 30)
        agent = AllusionAgent(delay_seconds=0)
        with patch.object(agent, "search", return_value=[SearchResult(title=doc.title,url=doc.url)]), \
             patch.object(agent, "fetch_text", return_value=doc):
            report = agent.explore("ceramics")
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run()
        self.assertEqual(len(app.exception), 0)
        with patch("allusion.AllusionAgent.explore", return_value=report), \
             patch("allusion.save_report", return_value=Path("research_archive/test/report.md")):
            app.text_input[0].set_value("ceramics")
            app.button[0].click().run()
        self.assertEqual(len(app.exception), 0)
        self.assertEqual(len(app.tabs), 4)
        self.assertEqual(app.session_state["research_report"].topic, "ceramics")
        app.slider[0].set_value(25).run()
        self.assertEqual(len(app.exception), 0)
        self.assertEqual(len(app.tabs), 4)
        self.assertEqual(app.session_state["research_report"].topic, "ceramics")

    def test_empty_search_shows_warning(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run()
        app.button[0].click().run()
        self.assertEqual(len(app.exception), 0)
        self.assertEqual(len(app.warning), 1)


if __name__ == "__main__":
    unittest.main()
