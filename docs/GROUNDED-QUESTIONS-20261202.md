# Distinct grounded questions — deployed BETA patch, 2 December 2026

The desktop BETA now distinguishes a brief definition, products, reasons for existence, causes of formation, the formation process, and a general overview. The same routing and evidence contracts apply to Slovak and English. Follow-up questions preserve the topic within a session, channel and language; `/new` clears it and pending confirmations.

## Source changes

- `inspektor_general/controller.py`: route explicit and contextual questions before general lookup; invalidate stale approval state when the question changes.
- `inspektor_general/question_answering.py`: select evidence for the requested aspect, resolve aliases, retain source references and admit missing knowledge without repeating a definition.
- `inspektor_general/cli.py`: expose `/new` in the console.
- `knowledge_packs/question_aspects_v1.json`: separately sourced SK/EN volcano facts. The supplement is read in memory; existing graph attributes remain authoritative and saved graphs are not overwritten.

The final process hotfix gives `formation_process` priority over legacy `formation`. A specific HOW answer therefore does not append the old broad formation report or an unknown-source marker.

The four production files are byte-for-byte copies of the final files deployed to Richard's live desktop BETA. Public graph snapshots remain unchanged. This supplement is not automatically included in BETA–GAMA knowledge exchange.

## Verification

- Eleven acceptance methods cover five distinct questions in both languages, contextual follow-ups, general overview, accent-free and plural forms, missing evidence, language isolation, another synthetic entity, pending-approval cancellation, the actual panel formatter, real CLI sessions and the legacy-report regression.
- Ten routing regressions use synthetic graphs. Their unit fixtures isolate the supplement; their Runtime subprocess uses explicit fixture attributes.
- Fresh-source start/restart, bridge-consent and knowledge-exchange regression suites remain part of validation. Tests execute operational code only in disposable copies.
- Richard manually verified all five Slovak aspects. After the process hotfix, the desktop showed a short sourced SK HOW answer; the EN desktop showed the English definition and HOW answer without the broad report. EN products/existence/formation-cause and general overview have automated coverage, not a separately documented manual desktop check.

This verifies the supported question patterns and stored evidence, not general language understanding or the quality of every graph fact. Older unrelated TECHNIC and Professor suite limitations are not addressed by this patch.
