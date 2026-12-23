# Point 10: KG content quality / Kvalita znalostných grafov

The SK and EN graphs remain separate. Inventory reports label signals, edge-only
records, missing definitions, incomplete/ambiguous summaries, and missing direct
relation provenance. A signal is not proof of falsehood: a fragment may be valid
definition evidence and unknown origin is not a negative fact.

Read-only inventory:
```text
python -B -m runtime5.kg_quality_review autosave_kg.json --language SK --report quality-sk-review.json
python -B -m runtime5.kg_quality_review autosave_kg_en.json --language EN --report quality-en-review.json
```

Record quarantine is an explicit process. Review a snapshot, select exact relation
indices + canonical SHA256 fingerprints and give a reason; the preview binds the
language and full original snapshot. Call `stage(data, review, approved_checksum=digest(review))`
after approval (or use the CLI with `--review`, `--approved-checksum` and `--candidate`
pointing to new files). No source file is overwritten. Keep the original with its
receipt; `restore(candidate, original, receipt)` rejects changes to either snapshot.
The candidate retains exact archived relation records and dependent cached
Professor explanations in `quality_quarantine`. It does not erase entities.

The runtime preserves this registry across ordinary JSON export and import,
rejects exact archived records during reimport/exchange, and blocks unsourced
Professor proposals of the same assertion. A separate sourced relation is not
automatically a rejected record. Cached explanations referencing a quarantined
assertion must be rebuilt from active evidence. The registry is local to the
graph and is not included in exported exchange packs.

Do not replace an active graph while SIRIUS is running. Adopt a candidate only
after review and separate data approval. Preserve both user graphs and backups;
publishing code alone never applies a candidate.

## SK

Inventúra oddelí chýbajúcu definíciu, nejednoznačné heslo, fragment, existujúcu
hranu a pôvod. Návrh karantény ponechá presný pôvodný záznam aj dôvod a vyžaduje
samostatnú kontrolu. Nová kópia grafu vznikne mimo živého súboru. Pôvodný graf
sa automaticky nemení. Pri obnove je nutná zhodná kontrolná suma kandidáta aj
originálu. Žiadne plošné mazanie ani domýšľanie údajov.
