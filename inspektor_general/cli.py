"""One runtime for questions and terminal tools; no GUI dependency."""
import argparse
import json
import os
from pathlib import Path
from contextlib import redirect_stdout


def main():
    parser = argparse.ArgumentParser(description="SIRIUS Inspector General offline console")
    parser.add_argument('--language', choices=('SK', 'EN'), default='SK')
    parser.add_argument('--terminal', action='store_true')
    parser.add_argument('--ask', help='One request; no automatic confirmation')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    os.chdir(root)
    os.environ.setdefault('SIRIUS_DATA_DIR', str(root / 'private-data'))
    from runtime5.runtime_core_5 import RuntimeCore
    log_dir = Path(os.environ['SIRIUS_DATA_DIR'])
    log_dir.mkdir(parents=True, exist_ok=True)
    log = (log_dir / 'inspektor-console.log').open('a', encoding='utf-8')
    try:
        with redirect_stdout(log):
            runtime = RuntimeCore()
    except BaseException:
        log.close()
        raise
    language = args.language
    channel = 'terminal' if args.terminal else 'cli'
    try:
        if args.ask is not None:
            with redirect_stdout(log):
                result = runtime.process({'input': args.ask, 'language': language, 'channel': channel})
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return
        print('INŠPEKTOR GENERÁL | /sk /en /chat /terminal /new /exit')
        while True:
            try:
                text = input(f'{language}/{channel}> ').strip()
            except (EOFError, KeyboardInterrupt):
                break
            if text == '/exit':
                break
            if text == '/new':
                runtime.inspektor_general.reset_session('local')
                continue
            if text in ('/sk', '/en'):
                language = text[1:].upper()
                continue
            if text in ('/chat', '/terminal'):
                channel = 'cli' if text == '/chat' else 'terminal'
                continue
            with redirect_stdout(log):
                result = runtime.process({'input': text, 'language': language, 'channel': channel})
            print(result.get('message', result.get('response', str(result))))
    finally:
        try:
            with redirect_stdout(log):
                runtime.shutdown()
        finally:
            log.close()


if __name__ == '__main__':
    main()
