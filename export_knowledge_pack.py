"""Explicit small local export for a desktop GAMA import trial. No network."""
import argparse
from pathlib import Path
import json
import os
import sirius_knowledge_exchange as exchange


def select_entity(data, entity):
    if not isinstance(data, dict) or data.get('version') != '5.x' or not isinstance(data.get('entities'), dict) or not isinstance(data.get('relations'), list):
        raise exchange.ExchangeError('unsupported_beta_schema')
    name = entity.strip().lower()
    if name not in data['entities']:
        raise exchange.ExchangeError('entity_not_found')
    relations = [r for r in data['relations'] if r['source'].strip().lower() == name]
    names = {name} | {r['target'].strip().lower() for r in relations}
    return {'version': '5.x', 'entities': {n: data['entities'][n] for n in sorted(names)}, 'relations': relations}


def export_small(graph, entity, output, *, language='sk', confirmed=False):
    graph, output = Path(graph), Path(output)
    if graph.resolve() == output.resolve():
        raise exchange.ExchangeError('source_output_conflict')
    if graph.stat().st_size > exchange.MAX_BYTES:
        raise exchange.ExchangeError('size_limit')
    with graph.open('rb') as stream:
        data = exchange.strict_json(stream.read(exchange.MAX_BYTES + 1))
    # Validate the selected graph through the same shared contract.
    package = exchange.from_beta(select_entity(data, entity), language)
    info = dict(exchange.preview(package), output=str(output.resolve()))
    if not confirmed:
        return info
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise exchange.ExchangeError('output_already_exists')
    # Exclusive creation prevents overwriting an unrelated existing file.
    raw = exchange.canonical(package)
    with output.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    return dict(info, status='exported')


def main():
    parser = argparse.ArgumentParser(description='Malý lokálny export BETA pre GAMU')
    parser.add_argument('--graph', default=str(Path(__file__).resolve().parent/'autosave_kg.json'))
    parser.add_argument('--entity', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--language', choices=['sk','en'], default='sk')
    parser.add_argument('--confirm', action='store_true')
    args = parser.parse_args()
    try:
        print(json.dumps(export_small(args.graph, args.entity, args.output, language=args.language, confirmed=args.confirm), ensure_ascii=False))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, 'Export zastavený: ' + str(exc) + '\n')


if __name__ == '__main__':
    main()
