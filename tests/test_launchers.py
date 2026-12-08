"""Exercise the Mac shell launcher without installing or starting anything."""
import os
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BASH = (str(Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Git/bin/bash.exe")
        if os.name == "nt" else shutil.which("bash"))


@unittest.skipUnless(BASH and Path(BASH).is_file(), "Bash is required for launcher checks")
class MacLauncherTests(unittest.TestCase):
    def launch(self, exit_code):
        with tempfile.TemporaryDirectory(prefix="Allusion spaces ") as directory:
            root = Path(directory)
            launcher = root / "Start Allusion.command"
            launcher.write_bytes((ROOT / launcher.name).read_bytes().replace(b"\r\n", b"\n"))
            python = root / ".venv/bin/python"
            python.parent.mkdir(parents=True)
            python.write_text(
                '#!/bin/bash\nif [ "$1" = -c ]; then exit 0; fi\n'
                'printf "%s\\n" "$PWD" "$@" > invoked.txt\n'
                f'exit {exit_code}\n', encoding="utf-8", newline="\n")
            python.chmod(0o755)
            # Run from another working directory to reproduce a Finder launch.
            result = subprocess.run([BASH, str(launcher), "--setup-only", "an argument with spaces"],
                                    cwd=ROOT, input="\n", text=True, capture_output=True, timeout=15)
            invoked = (root / "invoked.txt").read_text(encoding="utf-8").splitlines()
            self.assertTrue(invoked[0].endswith(root.name))
            self.assertEqual(invoked[1:], ["bootstrap.py", "--setup-only", "an argument with spaces"])
            return result

    def test_launch_from_another_directory_and_forward_arguments(self):
        result = self.launch(0)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("Setup could not finish", result.stdout)

    def test_failure_keeps_error_visible_and_preserves_exit_status(self):
        result = self.launch(7)
        self.assertEqual(result.returncode, 7, result.stderr)
        self.assertIn("Setup could not finish", result.stdout)


@unittest.skipUnless(os.name == 'nt', 'Windows CMD launcher')
class WindowsLauncherTests(unittest.TestCase):
    def launch(self, status):
        with tempfile.TemporaryDirectory(prefix='Allusion launcher spaces ') as directory:
            root=Path(directory)
            launcher=root/'Start Allusion.cmd'
            launcher.write_bytes((ROOT/launcher.name).read_bytes())
            (root/'bootstrap.py').write_text(
                'import sys,json,os\nfrom pathlib import Path\n'
                'Path("invoked.json").write_text(json.dumps([os.getcwd(),sys.argv[1:]]))\n'
                f'sys.exit({status})\n',encoding='utf-8')
            command=f'"{os.environ["COMSPEC"]}" /d /c ""{launcher}" --setup-only "an argument with spaces""'
            result=subprocess.run(command,cwd=ROOT,input='\n',text=True,capture_output=True,timeout=20)
            invoked=json.loads((root/'invoked.json').read_text())
            self.assertEqual(Path(invoked[0]),root)
            self.assertEqual(invoked[1],['--setup-only','an argument with spaces'])
            return result

    def test_windows_launch_from_other_directory_forwards_arguments(self):
        result=self.launch(0)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)

    def test_windows_failure_stays_visible(self):
        result=self.launch(7)
        self.assertEqual(result.returncode,1,result.stdout+result.stderr)
        self.assertIn('Setup could not finish',result.stdout)


if __name__ == "__main__":
    unittest.main()
