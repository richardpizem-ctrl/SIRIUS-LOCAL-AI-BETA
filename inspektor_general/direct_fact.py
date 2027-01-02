"""Bounded bilingual polar questions and typed direct-relationship evidence.

No matching by word co-occurrence, no alias traversal, no transposition,
no closed-world assumption. Unsupported syntax is a knowledge gap.
"""
import re
from contextlib import nullcontext
from urllib.parse import urlsplit

from .explanation_contract import DIRECT_RELATION, Evidence, Request, key
from .topic_resolution import exact, surface, spelling_equivalent, build_resolution, check_topic, has_alias_edge
from .general import run, _result

_PREDICATES = {
    "SK": {
        "type": ({"je", "su", "je druh", "is a", "is a type of", "is a kind of"}, {"nie je", "nie su"}),
        "possession": ({"ma", "maju"}, {"nema", "nemaju"}),
        "component": ({"obsahuje", "obsahuju"}, {"neobsahuje", "neobsahuju"}),
        "composition": ({"sklada sa z", "pozostava z"}, {"nesklada sa z"}),
        "use": ({"pouziva", "pouzivaju"}, {"nepouziva", "nepouzivaju"}),
        "purpose": ({"pouziva sa na", "pouziva sa", "vyuziva sa na", "sluzi na", "sluzi", "used for", "is used for", "has use", "has purpose"},
                    {"nepouziva sa na", "nevyuziva sa na", "nesluzi na", "is not used for"}),
        "material": ({"vyraba sa z", "sa vyraba z", "sa vyraba zo", "vyraba sa zo", "vyrobene z", "vyrobena z", "vyrobeny z", "stavia sa z", "material"}, {"nevyraba sa z", "sa nevyraba z", "sa nevyraba zo", "nevyraba sa zo"}),
        "membership": ({"patri medzi", "patria medzi"}, {"nepatri medzi", "nepatria medzi"}),
    },
    "EN": {
        "type": ({"is", "are", "is a", "is a type of", "is a kind of"}, {"is not", "are not"}),
        "possession": ({"has", "have"}, {"does not have", "do not have"}),
        "component": ({"contains", "contain"}, {"does not contain", "do not contain"}),
        "composition": ({"consists of","consist of"},{"does not consist of","do not consist of"}),
        "use": ({"uses", "use"}, {"does not use", "do not use"}),
        "purpose": ({"used for", "is used for", "are used for", "has use", "has purpose", "pouziva sa na"},
                    {"is not used for", "are not used for", "not used for", "nepouziva sa na"}),
        "material_input": ({"made from","is made from","are made from"},{"is not made from","are not made from"}),
        "material": ({"made of","is made of","are made of"},{"is not made of","are not made of"}),
        "membership": ({"belongs among", "belong among", "belongs to", "belong to"},
                       {"does not belong among", "do not belong among", "does not belong to", "do not belong to"}),
    },
}
_INACTIVE = {"pending", "proposed", "quarantined", "draft", "rejected"}
_QUALIFIERS = {"all", "every", "any", "only", "always", "never", "some", "usually", "typically", "exactly",
               "by", "mass", "volume", "same", "other", "than", "and", "or", "not",
               "vsetky", "vsetci", "kazdy", "kazda", "kazde", "iba", "len", "vzdy", "nikdy", "niektore",
               "obvykle", "presne", "hmotnosti", "objemu", "rovnaky", "rovnake", "rovnaka", "alebo", "nie", "jedina", "jediny", "jedine", "vsetko", "vsetok"}
_PREFIX = {
    "SK": r"(?P<verb>nie je|nie sú|nie su|je|sú|su|má|ma|majú|maju|nemá|nema|nemajú|nemaju|obsahuje|obsahujú|obsahuju|neobsahuje|neobsahuju|používa|pouziva|používajú|pouzivaju|nepoužívajú|nepouzivaju|nepoužíva|nepouziva|patrí|patri|patria|nepatrí|nepatri|nepatria|slúži|sluzi|slúžia|sluzia|neslúži|nesluzi|neslúžia|nesluzia)\s+(?P<rest>.+)",
    "EN": r"(?P<verb>isn't|aren't|doesn't|don't|is|are|has|have|does|do)\s+(?P<rest>.+)",
}
_EN_DO = r"(?P<subject>.+?)\s+(?P<not>not\s+)?(?P<verb>use|have|contain|consist of|belong among|belong to)\s+(?P<target>.+)"
_STATEMENT = {
    "SK": r"(?P<subject>.+?)\s+(?P<verb>nie je|nie sú|nie su|je druh|je|sú|su|slúži na|sluzi na|neslúži na|nesluzi na|sa používa na|sa pouziva na|sa nepoužíva na|sa nepouziva na|má|ma|majú|maju|nemá|nema|nemajú|nemaju|obsahuje|obsahujú|obsahuju|neobsahuje|neobsahuju|používa|pouziva|používajú|pouzivaju|nepoužívajú|nepouzivaju|nepoužíva|nepouziva|patrí medzi|patri medzi|patria medzi|nepatrí medzi|nepatri medzi|nepatria medzi|skladá sa z|sklada sa z|sa vyrába zo?|sa vyraba zo?|sa nevyrába zo?|sa nevyraba zo?|vyrába sa zo?|vyraba sa zo?|nevyrába sa zo?|nevyraba sa zo?)\s+(?P<target>.+)",
    "EN": r"(?P<subject>.+?)\s+(?P<verb>is not made of|is not made from|is made of|is made from|are made of|are made from|does not use|do not use|does not have|do not have|does not contain|do not contain|does not belong among|do not belong among|does not belong to|do not belong to|is not|are not|is a type of|is a kind of|is|are|has|have|contains|contain|uses|use|consists of|consist of|belongs among|belong among|belongs to|belong to)\s+(?P<target>.+)",
}

def clean(text):
    return " ".join(text.strip().strip('\"„“”').strip().rstrip("?! .").split()).replace("’", "'")

def predicate_role(language, predicate, family=None):
    if family == "taxonomy":
        from .explanation_contract import taxonomy_relation
        if taxonomy_relation(predicate):
            return "taxonomy", False
        if key(predicate) in {"nie je druh","nie je typ","is not a type of","is not a kind of","is not a species of"}:
            return "taxonomy", True
        return None
    label = key(predicate).replace("_", " ")
    for family, (positives, negatives) in _PREDICATES[language].items():
        if label in positives:
            return family, False
        if label in negatives:
            return family, True
    return None

def is_polar(text, language):
    value = clean(text)
    if re.fullmatch(_PREFIX[language], value, re.I):
        return True
    # Do not intercept wh-questions, imperatives or ordinary learning.
    first=key(value).split()[:1]
    openers={"co","kto","ako","aky","aka","ake","aku","akeho","akej","akemu","akym","akou","akych","akymi","ktory","ktora","ktore","ktoru","ktoreho","ktorej","ktoremu","ktorym","ktorou","ktorych","ktorymi","kolko","kde","kedy","preco","z","na","kam","odkial","vysvetli","porovnaj","povedz","preskumaj","daj","prosim","a","vies","mozes","viete","mozete",
             "what","which","who","where","when","why","how","compare","explain","tell","show","give","describe","please","and","can","could","would","should"}
    return bool(first and first[0] not in openers and "," not in value and text.rstrip().endswith("?") and re.fullmatch(_STATEMENT[language], value, re.I))

def candidates(text, language, *, direct):
    value = clean(text)
    if not value or len(value) > 240:
        return ()
    pref = re.fullmatch(_PREFIX[language], value, re.I) if direct else None
    if not pref:
        # Keep explicit taxonomy and purpose distinct from generic copula
        # and directed input-use claims, including wrapped assertions.
        explicit = (
            (("taxonomy", r"(.+?) (nie je|je) (?:druh|typ|druhom|typom) (.+)"),
             ("purpose", r"(.+?) (?:sa )?(používa|pouziva|nepoužíva|nepouziva|slúži|sluzi|neslúži|nesluzi)(?: sa)? na (.+)"))
            if language=="SK" else
            (("taxonomy", r"(.+?) (is not|are not|is|are) (?:a|an) (?:type|kind|species) of (.+)"),
             ("purpose", r"(.+?) (is not|are not|is|are) used for (.+)"))
        )
        for family,pattern in explicit:
            if m:=re.fullmatch(pattern,value,re.I):
                neg=key(m[2]).startswith(("nie","nepouz","nesl")) or " not" in key(m[2])
                return ((m[1],family,m[3],neg),)
        match = re.fullmatch(_STATEMENT[language], value, re.I)
        if not match:
            return ()
        role = predicate_role(language, match["verb"])
        return ((match["subject"], role[0], match["target"], role[1]),) if role else ()
    verb, tail = key(pref["verb"]), pref["rest"]
    if language == "EN" and verb in {"does", "do", "doesn't", "don't"}:
        match = re.fullmatch(_EN_DO, tail, re.I)
        if not match:
            return ()
        role = predicate_role(language, match["verb"])
        if role and not (match["not"] and verb.endswith("n't")):
            return ((match["subject"], role[0], match["target"], bool(match["not"] or verb.endswith("n't"))),)
        return ()
    if language == "EN" and verb in {"is", "are", "isn't", "aren't"}:
        for family,pattern in (
            ("taxonomy",r"(.+?)\s+(not\s+)?(?:a|an) (?:type|kind|species) of\s+(.+)"),
            ("purpose",r"(.+?)\s+(not\s+)?used for\s+(.+)"),
        ):
            if match:=re.fullmatch(pattern,tail,re.I):
                if match[2] and verb.endswith("n't"):
                    return ()
                return ((match[1],family,match[3],bool(match[2] or verb.endswith("n't"))),)
        # Keep the more specific material predicate separate from a copula.
        match = re.fullmatch(r"(.+?)\s+(not\s+)?made\s+(of|from)\s+(.+)", tail, re.I)
        if match:
            return ((match[1], "material_input" if match[3].lower()=="from" else "material", match[4], bool(match[2] or verb.endswith("n't"))),)
        polarity = verb.endswith("n't")
        role = ("type", polarity)
    elif language == "SK" and verb in {"je","su","nie je","nie su"}:
        if match:=re.fullmatch(r"(.+?)\s+(?:druh|typ|druhom|typom)\s+(.+)",tail,re.I):
            return ((match[1],"taxonomy",match[2],verb.startswith("nie")),)
        match=re.fullmatch(r"(.+?)\s+vyroben[áaýyeé]\s+zo?\s+(.+)",tail,re.I)
        if match:
            return ((match[1],"material",match[2],verb.startswith("nie")),)
        role=predicate_role(language,verb)
    elif language=="SK" and (verb in {"sluzi","sluzia","nesluzi","nesluzia"} or
          (verb in {"pouziva","pouzivaju","nepouziva","nepouzivaju"} and tail.casefold().startswith("sa "))):
        body=tail[3:] if tail.casefold().startswith("sa ") else tail
        match=re.fullmatch(r"(.+?)\s+na\s+(.+)",body,re.I)
        return ((match[1],"purpose",match[2],verb.startswith("ne")),) if match else ()
    elif language == "SK" and verb in {"patri", "patria", "nepatri", "nepatria"}:
        match = re.fullmatch(r"(.+?)\s+medzi\s+(.+)", tail, re.I)
        return ((match[1], "membership", match[2], verb.startswith("ne")),) if match else ()
    else:
        role = predicate_role(language, verb)
    if not role:
        return ()
    words = tail.split()
    rows = []
    for i in range(1,len(words)):
        a,b = " ".join(words[:i])," ".join(words[i:])
        neg = role[1]
        if language == "EN" and role[0] == "type" and b.lower().startswith("not "):
            if neg:
                continue
            b,neg=b[4:],True
        rows.append((a,role[0],b,neg))
    return tuple(rows)

def clean_endpoint(value, language):
    term=surface(value,language)
    if not term or len(term)>96 or not all(c.isalnum() or c in " -()" for c in term):
        return None
    if set(key(term).split()) & _QUALIFIERS:
        return None
    return term

def _resolve(term, names, edges, language, *, inflect=False):
    from .question_types import inflected_topic
    raw=clean_endpoint(term,language)
    if not raw or has_alias_edge(raw,edges,language):
        return None
    # Chemical symbol/formula case is not a spelling variant. Leave these to
    # the explicit chemical reference route, not the generic copula.
    if re.fullmatch(r"[A-Za-z0-9]{1,3}",term.strip()) and term.strip()!=term.strip().lower():
        return None
    matches=[n for n in names if spelling_equivalent(raw, surface(n,language))]
    route="name"
    if not matches and inflect and language=="SK":
        matches=inflected_topic(key(raw),names,key);route="inflection"
    if len(matches)!=1:
        return None
    name=matches[0]
    if has_alias_edge(name,edges,language):
        return None
    resolution=build_resolution(raw,name,language,route=route)
    if check_topic(Request(language,name,DIRECT_RELATION,resolution)):
        return None
    return name,resolution

def traceable(sources):
    from .explanation_contract import key
    if key(str(sources.get("origin",""))) in {"pouzivatel","user"}:
        return True
    for field in ("source_url","envoy_source_url"):
        url=urlsplit(str(sources.get(field,"")))
        if url.scheme=="https" and url.hostname and not url.username and not url.password:
            return True
    return False

def verify(graph, language, body, *, direct=False):
    from runtime5.TECHNIC import _attributes, _edges, _provenance
    with getattr(graph,"write_lock",nullcontext()):
        edges=_edges(graph)
        names=[n for n,v in graph.entities.items() if isinstance(n,str) and _attributes(v).get("type")!="alias"]
        options=set()
        for a,family,b,neg in candidates(body,language,direct=direct):
            lhs=_resolve(a,names,edges,language)
            if family in {"taxonomy","purpose"}:
                # Match grammatical forms of existing labels, including
                # exact-vs-inflected collisions, but never invent a target.
                from .grammar_forms import known_matches
                term=clean_endpoint(b,language)
                relation="is_a" if family=="taxonomy" else "používa sa na" if language=="SK" else "used for"
                matches=known_matches(term,graph.entities,edges,language,relation) if term else []
                rhs=_resolve(matches[0],names,edges,language) if len(matches)==1 else None
            else:
                rhs=_resolve(b,names,edges,language,inflect=family in {"use","component","composition","material","material_input","possession"})
            if lhs and rhs and lhs[0]!=rhs[0]:
                options.add((lhs[0],family,rhs[0],neg,lhs[1]))
        if len(options)!=1:
            if any(family=="use" for _,family,_,_ in candidates(body,language,direct=direct)):
                return "unknown",{"status_override":"NEEDS_CLARIFICATION",
                    "message_hint":("I cannot verify whether one topic uses the other. Please specify both names."
                                    if language=="EN" else "Neviem overiť, či jeden pojem používa druhý. Spresni oba názvy.")}
            return None
        subject,family,target,neg,resolution=options.pop()
        request=Request(language,subject,DIRECT_RELATION,resolution,target,family)
        evidence=[]
        for edge in edges:
            if edge["source"]!=subject or edge.get("status") in _INACTIVE:
                continue
            role=predicate_role(language,edge["relation"],family)
            if not role or role[0]!=family:
                continue
            # The stored target may contain an English article, not a clause.
            if surface(edge["target"],language)!=surface(target,language):
                continue
            if any(edge.get(k) for k in ("scope","unit","qualifier","condition","quantifier")):
                continue
            prov=_provenance(edge,{})
            nested=edge.get("provenance")
            if isinstance(nested,dict):
                for k in ("source_url","envoy_source_url","origin","title","article_title"):
                    if isinstance(nested.get(k),str) and nested[k].strip() and k not in prov:
                        prov[k]=nested[k]
                if prov.get("origin")=="neznámy" and isinstance(nested.get("origin"),str):
                    prov["origin"]=nested["origin"]
            polarity=role[1] or edge.get("negated") is True or edge.get("polarity")=="negative"
            evidence.append(Evidence("E"+str(len(evidence)+1),language,subject,"relation",edge["relation"],edge["target"],tuple(prov.items()),polarity))
        _,trace=run(request,tuple(evidence))
        result={"entity":subject,"audit_trace":trace,"evidence":trace["evidence"],"fact_question_family":family,"fact_question_negated":neg}
        if family=="use" and trace["gaps"]==["missing_evidence"]:
            result["message_hint"]=(f"I have no stored use relation between ‘{subject}’ and ‘{target}’." if language=="EN" else
                                   f"V grafe nemám uložený vzťah použitia medzi pojmami „{subject}“ a „{target}“.")
        if trace["verdict"]!="audited" or trace["retries"] or not trace["claims"]:
            return ("conflict" if "contradictory_evidence" in trace["gaps"] else "unknown"),result
        supported=all(c["rule_id"]!="stored_negative_relation" for c in trace["claims"])
        return ("supported" if supported!=neg else "contradicted"),result
