"""Local, additive exchange adapter; no network or automatic persistence.

Only explicit approval of the previewed content allows a commit. The caller
must still enforce its normal permissions/UI flow. Existing facts are not deleted.
"""
from copy import deepcopy
import sirius_knowledge_exchange as exchange


class KGExchangeAdapter5:
    def __init__(self, kg):
        self.kg = kg

    def export_exchange(self, language, graph_id='sirius_beta'):
        with self.kg.write_lock:
            data = {'version': '5.x',
                'entities': {name: deepcopy(entity['attributes']) for name, entity in self.kg.entities.items()},
                'relations': deepcopy(self.kg.relations)}
        return exchange.from_beta(data, language, graph_id)

    @staticmethod
    def _identity(package, language, graph_id):
        exchange.validate(package)
        if package['language'] != language or package['graph_id'] != graph_id:
            raise exchange.ExchangeError('expected_graph_identity_mismatch')

    def _candidate(self, package):
        data = exchange.to_beta(package)
        candidate = deepcopy(self.kg)
        added_entities = 0
        added_attributes = 0
        added_relations = 0
        from runtime5.kg_quality_review import blocked_attribute
        for name, attrs in data['entities'].items():
            if any(blocked_attribute(candidate.quality_quarantine, name, k, v) for k, v in attrs.items()):
                raise exchange.ExchangeError("quarantined_attribute_record")
            if name in candidate.entities:
                existing = candidate.entities[name]['attributes']
                if any(k in existing and exchange.canonical(existing[k]) != exchange.canonical(v) for k, v in attrs.items()):
                    raise exchange.ExchangeError('entity_attribute_conflict')
                added_attributes += len(set(attrs) - set(existing))
                existing.update(deepcopy(attrs))
            else:
                candidate.add_entity(name, silent=True)
                if name in candidate.entities:
                    candidate.entities[name]['attributes'] = deepcopy(attrs)
                if name not in candidate.entities or candidate.entities[name]['attributes'] != attrs:
                    raise exchange.ExchangeError('entity_rejected_by_beta')
                added_entities += 1
                added_attributes += len(attrs)
        index = {(r['source'].strip().lower(), r['relation'], r['target'].strip().lower()): r for r in candidate.relations}
        from runtime5.kg_quality_review import is_quarantined
        for incoming in data['relations']:
            if is_quarantined(candidate.quality_quarantine, incoming):
                raise exchange.ExchangeError("quarantined_relation_record")
            key = incoming['source'].strip().lower(), incoming['relation'], incoming['target'].strip().lower()
            if key in index:
                existing = index[key]
                if any(k in existing and exchange.canonical(existing[k]) != exchange.canonical(v) for k, v in incoming.items()):
                    raise exchange.ExchangeError('relation_metadata_conflict')
                existing.update(deepcopy(incoming))
            else:
                normalized = candidate.relation_key(*key)
                if any(candidate.relation_key(r['source'], r['relation'], r['target']) == normalized for r in candidate.relations):
                    raise exchange.ExchangeError('beta_relation_normalization_conflict')
                if not candidate.add_relation(*key, silent=True, record=incoming):
                    raise exchange.ExchangeError('relation_rejected_by_beta')
                stored = candidate.find_relation(*key)
                if not isinstance(stored, dict):
                    raise exchange.ExchangeError('relation_rejected_by_beta')
                stored.update(deepcopy(incoming))
                index[key] = stored
                added_relations += 1
        return candidate, {'added_entities': added_entities, 'added_attributes': added_attributes, 'added_relations': added_relations}

    def preview_exchange(self, package, *, language, graph_id='sirius_beta'):
        try:
            package = deepcopy(package)
            self._identity(package, language, graph_id)
            with self.kg.write_lock:
                _, stats = self._candidate(package)
            return dict(exchange.preview(package), **stats)
        except (ValueError, KeyError, TypeError, RecursionError) as exc:
            return {'status': 'error', 'reason': str(exc)}

    def import_exchange(self, package, *, language, graph_id='sirius_beta', approved=False, expected_checksum=None):
        try:
            package = deepcopy(package)
            exchange.require_approval(package, approved, expected_checksum)
            self._identity(package, language, graph_id)
            with self.kg.write_lock:
                candidate, stats = self._candidate(package)
                # All validation and guard checks finish before changing the active KG.
                self.kg.entities = candidate.entities
                self.kg.relations = candidate.relations
                self.kg.relation_index = candidate.relation_index
                self.kg.explanations = candidate.explanations
            return dict(exchange.preview(package), status='imported', **stats)
        except (ValueError, KeyError, TypeError, RecursionError) as exc:
            return {'status': 'error', 'reason': str(exc)}
