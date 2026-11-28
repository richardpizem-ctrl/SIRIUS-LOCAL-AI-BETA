"""Find a local Python with the application's dependencies before starting it."""
import os
from pathlib import Path
import shutil
import subprocess
import sys


def candidates(root):
    yield root / '.venv' / 'Scripts' / 'python.exe'
    yield Path(sys.executable)
    local = os.environ.get('LOCALAPPDATA')
    if local:
        yield from sorted((Path(local) / 'Programs' / 'Python').glob('Python*/python.exe'), reverse=True)
    on_path = shutil.which('python')
    if on_path:
        yield Path(on_path)


def main():
    root = Path(__file__).resolve().parent
    environment = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONUTF8='1')
    probe = ('import sys; assert sys.version_info >= (3, 10); '
             'import webview, requests, bs4, psutil, cryptography')
    seen = set()
    for candidate in candidates(root):
        key = str(candidate).casefold()
        if key in seen or not candidate.is_file():
            continue
        seen.add(key)
        try:
            result = subprocess.run([str(candidate), '-B', '-X', 'utf8', '-c', probe],
                                    cwd=root, env=environment, capture_output=True, timeout=20)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if result.returncode:
            continue
        print('SIRIUS Python:', candidate, flush=True)
        if '--check' in sys.argv:
            return 0
        console = '--console' in sys.argv[1:]
        target = 'start_inspektor.py' if console else 'start_updated_beta.py'
        arguments = [arg for arg in sys.argv[1:] if arg != '--console'] if console else []
        return subprocess.run([str(candidate), '-B', '-X', 'utf8',
                               str(root / target), *arguments],
                              cwd=root, env=environment).returncode
    print('Nenasiel sa Python 3.10+ s potrebnymi kniznicami.')
    print('V priecinku aplikacie vytvorte prostredie a nainstalujte zavislosti:')
    print('  py -3 -m venv .venv')
    print(r'  .venv\Scripts\python.exe -m pip install -r requirements.txt')
    print('Potom znova spustite SPUSTIT-SIRIUS.cmd.')
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
