import os
from pathlib import Path
import runpy

root = Path(__file__).resolve().parent
os.chdir(root)
os.environ['SIRIUS_DATA_DIR'] = str(root / 'private-data')
runpy.run_path(str(root / 'sirius_orchestrator.py'), run_name='__main__')
