# BETA point 5/5: public source search when evidence is missing

Depends on #115–117 and the point 4 audit. Explicit local evidence gaps now offer a simple next step in the chat: "Použi Envoy" / "Use Envoy". This works for generic polar claims and specialized missing-evidence cases, including missing periodic-table entries and absent atmosphere evidence. The response remains unknown; no graph fact is invented, no web request is made. The command displays the exact original public query and asks for separate YES/NO approval; scope is limited to one language, conversation and 120 seconds. New topics, refusal, expiry, repeated approvals and another conversation cannot authorize the old search. Private-looking queries, contact details, secrets, action instructions, rejected/conflicting evidence and ambiguity do not receive this offer. The network layer repeats the public-query prefilter.

The returned Wikipedia titles and links are only candidate sources, not verified claims; no article is silently accepted and nothing from a candidate search is stored in the graph. A user-approved exact article lookup and the independently audited Professor pipeline handle confirmed new article evidence. This change does not promise that missing knowledge is already available offline or that all natural language is understood.

120 new public queries (60 each language), half tested with accepted mocked source search and half with refusal. Scope, expiry, wrong conversation/language, exact query, private data, source-only command, repeat approval, unapproved and policy-denied lookup; 30/30 affected regression methods passed. No actual network or data publication in tests.

Public graph field regression: all 6 previously audited answers remain audited, and all 22 evidence gaps now explicitly offer the consented source-search path. No network calls, and both public graph checksums unchanged. Updated legacy regression expectations only for the new non-executing hint; no YES/NO or network before the explicit command.

Additional exact-notation guard in the generic selector: a raw short uppercase symbol is not normalized into an ordinary name (CO/Co). Targeted notation and use-direction regression passed.

Final full cloud regression: 565 methods (564 passed, one platform-specific skip), 11/11 nested acceptance, 517 manifest hashes. Windows CI follows.
