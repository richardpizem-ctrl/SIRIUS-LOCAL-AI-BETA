"""Reviewed counterexamples and exact individual identities, not answer templates."""
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit
from sirius_knowledge_exchange import strict_json
from .explanation_contract import key

_PATH = Path(__file__).resolve().parents[1] / "knowledge_packs" / "quantifier_witnesses_v1.json"

@lru_cache(maxsize=1)
def load():
    try:
        if _PATH.stat().st_size > 65536: return None
        data = strict_json(_PATH.read_bytes())
        if data["schema"] != "sirius.quantifier-witnesses.v1": return None
        nodes,sources,facts = (data[k] for k in ("nodes","sources","facts"))
        if not 1 <= len(nodes) <= 64 or not 1 <= len(facts) <= 128: return None
        for language in ("SK","EN"):
            seen=set()
            for row in nodes.values():
                for label in row[language]:
                    if not isinstance(label,str) or not key(label) or key(label) in seen: return None
                    seen.add(key(label))
                if not row[language]: return None
        for origin,title,url in sources.values():
            site=urlsplit(url)
            if not origin or not title or site.scheme!="https" or not site.hostname or site.username or site.password: return None
        for a,p,b,s,negative,note in facts:
            if a==b or a not in nodes or b not in nodes or s not in sources or p not in {"is_a","distinct_individual_from"} or type(negative) is not bool or not isinstance(note,str) or not note.strip(): return None
            if p=="distinct_individual_from" and negative: return None
        return nodes,sources,facts
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        return None
