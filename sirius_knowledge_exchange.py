"""SIRIUS exchange v1: lossless local data contract, shared by BETA/GAMA.

No networking, no execution of code in data, no implicit import consent.
A checksum establishes consistency, not publisher identity.
"""
import copy
import hashlib
import json
import math
import re

FORMAT = 'sirius-knowledge-exchange'
SCHEMA_VERSION = 1
MAX_BYTES = 16 * 1024 * 1024
MAX_ENTITIES = 50000
MAX_EDGES = 100000
MAX_DEPTH = 24
NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z')


class ExchangeError(ValueError):
    pass


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      separators=(',', ':'), allow_nan=False).encode('utf-8')


def strict_json(raw):
    if not isinstance(raw, (bytes, str)):
        raise ExchangeError('invalid_json_input')
    if len(raw.encode('utf-8') if isinstance(raw, str) else raw) > MAX_BYTES:
        raise ExchangeError('size_limit')
    def pairs(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ExchangeError('duplicate_json_key')
            out[key] = value
        return out
    def constant(_):
        raise ExchangeError('nonfinite_number')
    try:
        value = json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)
        validate_json(value)
        return value
    except (UnicodeError, ValueError, RecursionError, TypeError) as exc:
        if isinstance(exc, ExchangeError):
            raise
        raise ExchangeError('invalid_json') from exc


def validate_json(value, depth=0):
    if depth > MAX_DEPTH:
        raise ExchangeError('depth_limit')
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise ExchangeError('nonstring_key')
            validate_json(item, depth + 1)
    elif isinstance(value, list):
        for item in value:
            validate_json(item, depth + 1)
    elif value is not None and type(value) not in (str, bool, int, float):
        raise ExchangeError('nonjson_value')
    if isinstance(value, float) and not math.isfinite(value):
        raise ExchangeError('nonfinite_number')


def stable_id(kind, graph_id, language, label):
    # 53-bit identifiers are exact in Python and JavaScript. Collisions are rejected.
    raw = canonical([kind, graph_id, language, label])
    return str((int.from_bytes(hashlib.sha256(raw).digest()[:8], 'big') & ((1 << 52) - 1)) + (1 << 52))


def checksum(package):
    return hashlib.sha256(canonical({k: v for k, v in package.items() if k != 'checksum'})).hexdigest()


def validate(package):
    validate_json(package)
    fields = {'format', 'schema_version', 'graph_id', 'language', 'entities', 'relation_types', 'edges', 'checksum'}
    if not isinstance(package, dict) or set(package) != fields:
        raise ExchangeError('invalid_exchange_fields')
    if package['format'] != FORMAT or type(package['schema_version']) is not int or package['schema_version'] != SCHEMA_VERSION:
        raise ExchangeError('unsupported_schema')
    graph_id, language = package['graph_id'], package['language']
    if not isinstance(graph_id, str) or not NAME.fullmatch(graph_id) or language not in ('sk', 'en'):
        raise ExchangeError('invalid_graph_identity')
    entities, types, edges = package['entities'], package['relation_types'], package['edges']
    if not isinstance(entities, dict) or not isinstance(types, dict) or not isinstance(edges, list):
        raise ExchangeError('invalid_graph_containers')
    if len(entities) > MAX_ENTITIES or len(edges) > MAX_EDGES or len(types) > MAX_EDGES:
        raise ExchangeError('count_limit')
    names = set()
    for identifier, entity in entities.items():
        if not isinstance(entity, dict) or set(entity) != {'name', 'attributes'} or not isinstance(entity['attributes'], dict):
            raise ExchangeError('invalid_entity')
        name = entity['name']
        if not isinstance(name, str) or not name.strip() or name != name.strip().lower() or len(name) > 10000:
            raise ExchangeError('noncanonical_entity_name')
        if identifier != stable_id('entity', graph_id, language, name) or name in names:
            raise ExchangeError('entity_id_conflict')
        names.add(name)
    labels = set()
    for identifier, label in types.items():
        if not isinstance(label, str) or not label.strip() or len(label) > 1000:
            raise ExchangeError('invalid_relation_label')
        if identifier != stable_id('relation', graph_id, language, label) or label in labels:
            raise ExchangeError('relation_id_conflict')
        labels.add(label)
    seen = set()
    for edge in edges:
        if not isinstance(edge, dict) or set(edge) != {'source', 'relation', 'target', 'source_name', 'target_name', 'metadata'}:
            raise ExchangeError('invalid_edge')
        if not all(isinstance(edge[k], str) for k in ('source', 'relation', 'target')):
            raise ExchangeError('invalid_edge_id')
        if edge['source'] not in entities or edge['target'] not in entities or edge['relation'] not in types:
            raise ExchangeError('dangling_edge')
        for endpoint in ('source', 'target'):
            text = edge[endpoint + '_name']
            if not isinstance(text, str) or text.strip().lower() != entities[edge[endpoint]]['name']:
                raise ExchangeError('endpoint_name_mismatch')
        if not isinstance(edge['metadata'], dict) or set(edge['metadata']) & {'source', 'relation', 'target'}:
            raise ExchangeError('invalid_edge_metadata')
        key = edge['source'], edge['relation'], edge['target']
        if key in seen:
            raise ExchangeError('duplicate_edge')
        seen.add(key)
    digest = package['checksum']
    if not isinstance(digest, str) or not re.fullmatch('[a-f0-9]{64}', digest) or digest != checksum(package):
        raise ExchangeError('checksum_mismatch')
    if len(canonical(package)) > MAX_BYTES:
        raise ExchangeError('size_limit')
    return package


def from_beta(data, language, graph_id='sirius_beta'):
    if not isinstance(data, dict) or data.get('version') != '5.x':
        raise ExchangeError('unsupported_beta_schema')
    entities, relations = data.get('entities'), data.get('relations')
    if not isinstance(entities, dict) or not isinstance(relations, list):
        raise ExchangeError('invalid_beta_graph')
    ids = {name: stable_id('entity', graph_id, language, name) for name in entities}
    if len(set(ids.values())) != len(ids):
        raise ExchangeError('entity_id_collision')
    labels = set()
    for edge in relations:
        if not isinstance(edge, dict) or not all(isinstance(edge.get(k), str) and edge[k].strip() for k in ('source', 'relation', 'target')):
            raise ExchangeError('invalid_beta_relation')
        labels.add(edge['relation'])
    relids = {label: stable_id('relation', graph_id, language, label) for label in labels}
    if len(set(relids.values())) != len(relids):
        raise ExchangeError('relation_id_collision')
    package = {'format': FORMAT, 'schema_version': SCHEMA_VERSION, 'graph_id': graph_id, 'language': language,
        'entities': {identifier: {'name': name, 'attributes': copy.deepcopy(entities[name])} for name, identifier in ids.items()},
        'relation_types': {identifier: label for label, identifier in relids.items()}, 'edges': []}
    for edge in relations:
        source, target = edge['source'].strip().lower(), edge['target'].strip().lower()
        if source not in ids or target not in ids:
            raise ExchangeError('dangling_beta_relation')
        package['edges'].append({'source': ids[source], 'relation': relids[edge['relation']], 'target': ids[target],
            'source_name': edge['source'], 'target_name': edge['target'],
            'metadata': copy.deepcopy({k: v for k, v in edge.items() if k not in ('source', 'relation', 'target')})})
    # Order-independent canonical contract. No timestamps or random IDs in the data.
    package['edges'].sort(key=lambda edge: canonical(edge))
    package['checksum'] = checksum(package)
    return copy.deepcopy(validate(package))


def to_beta(package):
    validate(package)
    entities, labels = package['entities'], package['relation_types']
    return {'version': '5.x',
        'entities': {e['name']: copy.deepcopy(e['attributes']) for e in entities.values()},
        'relations': [dict(copy.deepcopy(edge['metadata']), source=edge['source_name'],
                           relation=labels[edge['relation']], target=edge['target_name']) for edge in package['edges']]}


def require_approval(package, approved, expected_checksum):
    validate(package)
    if approved is not True:
        raise ExchangeError('approval_required')
    if not isinstance(expected_checksum, str) or expected_checksum != package['checksum']:
        raise ExchangeError('approval_content_mismatch')


def preview(package):
    validate(package)
    return {'status': 'preview', 'graph_id': package['graph_id'], 'language': package['language'],
        'entities': len(package['entities']), 'relations': len(package['edges']), 'checksum': package['checksum']}


def to_pack(package):
    validate(package)
    return {'name': 'sirius_exchange_' + package['language'], 'version': '1.0.0', 'language': package['language'],
        'pack_type': FORMAT, 'entries': {'kg.exchange.' + package['language']: copy.deepcopy(package)}}


def from_school_pack(pack, entry_key, graph_id):
    """Export existing GAMA KG1 through the same contract, including native IDs,
    display labels, aliases and source references as explicit origin metadata.
    The storage adapter validates the legacy pack before calling this function.
    """
    kg = pack['entries'][entry_key]
    data = {'version': '5.x', 'entities': {}, 'relations': []}
    id_to_name = {}
    for identifier, label in kg['entities'].items():
        name = label.strip().lower()
        if name in data['entities']:
            raise ExchangeError('native_entity_name_collision')
        id_to_name[identifier] = name
        aliases = sorted(alias for alias, ids in kg['lexicon'].items() if int(identifier) in ids)
        data['entities'][name] = {'sirius_gama': {'native_id': int(identifier), 'display_name': label,
            'aliases': aliases, 'pack_name': pack['name'], 'entry_key': entry_key, 'native_schema_version': kg['schema_version']}}
    for edge in kg['graph']['edges']:
        data['relations'].append({'source': id_to_name[str(edge['source'])],
            'relation': kg['relations'][str(edge['rel'])], 'target': id_to_name[str(edge['target'])],
            'source_text': kg['sources'][str(edge['provenance'])],
            'sirius_gama': {'native_relation_id': edge['rel'], 'native_provenance_id': edge['provenance']}})
    return from_beta(data, pack['language'], graph_id)


def _normalize(text, accents=True):
    import unicodedata
    text = unicodedata.normalize('NFC', text.casefold())
    if accents:
        return text
    return ''.join(c for c in unicodedata.normalize('NFD', text) if not unicodedata.combining(c))


def query(package, entity, relation):
    # Caller validates at the file boundary, not once for every edge lookup.
    if not isinstance(entity, str) or not isinstance(relation, str):
        return {'status': 'error', 'reason': 'invalid_query'}
    form, label = _normalize(entity.strip()), _normalize(relation.strip())
    nodes = package['entities']
    def aliases(e):
        origin = e['attributes'].get('sirius_gama', {})
        values = origin.get('aliases', []) if isinstance(origin, dict) else []
        return [e['name']] + ([v for v in values if isinstance(v, str)] if isinstance(values, list) else [])
    ids = [i for i, e in nodes.items() if any(_normalize(a) == form for a in aliases(e))]
    if not ids:
        ids = [i for i, e in nodes.items() if any(_normalize(a, False) == _normalize(form, False) for a in aliases(e))]
    if len(ids) > 1:
        return {'status': 'ambiguous', 'candidates': [nodes[i]['name'] for i in ids], 'message': 'Spresni názov pojmu.'}
    types = package['relation_types']
    rids = [i for i, r in types.items() if _normalize(r) == label]
    if not rids:
        rids = [i for i, r in types.items() if _normalize(r, False) == _normalize(label, False)]
    if len(rids) > 1:
        return {'status': 'ambiguous', 'candidates': [types[i] for i in rids], 'message': 'Spresni názov vzťahu.'}
    if not ids or not rids:
        return {'status': 'not_found'}
    answers = []
    for edge in package['edges']:
        if edge['source'] == ids[0] and edge['relation'] == rids[0]:
            metadata = edge['metadata']
            attrs = nodes[edge['source']]['attributes']
            source = next((v for obj in (metadata, attrs) for k in ('source_text', 'source_url', 'envoy_source_url', 'zdroj', 'sources')
                           if isinstance((v := obj.get(k)), str) and v.strip()), None)
            target = nodes[edge['target']]
            origin = target['attributes'].get('sirius_gama', {})
            display = origin.get('display_name') if isinstance(origin, dict) else None
            answers.append({'target_id': edge['target'], 'answer': display if isinstance(display, str) else edge['target_name'],
                'source': source or 'Zdroj v zázname BETY nie je uvedený.',
                'source_missing': source is None, 'metadata': copy.deepcopy(metadata)})
    return {'status': 'ok', 'results': answers} if answers else {'status': 'not_found'}
