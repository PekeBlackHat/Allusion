"""Guard the real deployment boundary, including files omitted by Docker."""
from pathlib import Path
from fnmatch import fnmatchcase
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class DistributionContextTests(unittest.TestCase):
    def included(self, name):
        # This repository uses a deny-all followed by explicit allowlist entries.
        patterns = (ROOT / '.dockerignore').read_text().splitlines()
        self.assertEqual(patterns[0], '**')
        self.assertTrue(all(p.startswith('!') for p in patterns[1:] if p))
        return any(fnmatchcase(name, p[1:]) for p in patterns if p.startswith('!'))

    def test_every_docker_copy_input_survives_context_filter(self):
        for line in (ROOT / 'Dockerfile').read_text().splitlines():
            if not line.startswith('COPY '):
                continue
            for item in line.split()[1:-1]:
                paths = list((ROOT / item).rglob('*')) if item.endswith('/') else [ROOT / item]
                for path in paths:
                    if path.is_file():
                        self.assertTrue(self.included(path.relative_to(ROOT).as_posix()), str(path))

    def test_private_material_stays_outside_context(self):
        for name in ['.env', '.allusion/research.sqlite', 'research_archive/pilot.json',
                     '.venv/token', '.git/config', 'dist/private.zip', 'models/model.onnx']:
            self.assertFalse(self.included(name), name)

    def test_default_container_budget_can_hold_measured_evidence_model(self):
        compose = (ROOT / 'compose.yaml').read_text()
        budget = re.search(r'mem_limit: \$\{ALLUSION_MEMORY_LIMIT:-(\d+)g\}', compose)
        self.assertIsNotNone(budget)
        self.assertGreaterEqual(int(budget.group(1)), 4)


if __name__ == '__main__':
    unittest.main()
