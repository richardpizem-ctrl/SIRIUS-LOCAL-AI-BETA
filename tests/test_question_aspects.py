"""Run the deployed-patch acceptance suite in an isolated source copy."""
import json,os,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class QuestionAspectsIntegration(unittest.TestCase):
    def test_deployed_acceptance_suite(self):
        with tempfile.TemporaryDirectory(prefix='sirius-aspects-') as tmp:
            app=Path(tmp)
            for name in json.loads((ROOT/'MANIFEST-SHA256.json').read_text(encoding='utf-8')):
                dest=app/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/name,dest)
            result=subprocess.run([sys.executable,'-B','-X','utf8',str(app/'tests'/'volcano_acceptance.py')],cwd=app,
                env=dict(os.environ,PYTHONUTF8='1',PYTHONPATH=str(app),SIRIUS_DATA_DIR=str(app/'private-data')),
                capture_output=True,encoding='utf-8',timeout=150)
            self.assertEqual(result.returncode,0,result.stdout[-2000:]+'\n'+result.stderr[-6000:])
            print(result.stderr)
