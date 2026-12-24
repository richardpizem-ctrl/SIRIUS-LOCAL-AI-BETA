"""Bounded relation-aware forms of existing names, not a general stemmer.

No new entity, typo correction or semantic alias is inferred. The parser
keeps the original words; the Auditor checks the literal against the forms
of real stored names and rejects collisions.
"""
from functools import lru_cache
import re
from .topic_resolution import exact, spelling_equivalent

_GEN = {"vyrába sa z", "vyrába sa pomocou", "is_a"}
_ACC = {"obsahuje", "používa", "vytvára", "potrebuje", "používa sa na", "patrí medzi"}
_LOC = {"žije v"}
_EN_PLURAL = {"contains", "uses", "produces", "requires", "lives in", "made from",
              "made of", "produced using", "used for", "is_a", "forms through"}


def _role(relation):
    if relation in _GEN:
        return "gen"
    if relation in _ACC:
        return "acc"
    if relation in _LOC:
        return "loc"
    return None


def _adj(word, case):
    if len(word)<4 or word[-1] not in "ýáé":
        return None
    endings = {
        "gen":{"ý":("ého",),"á":("ej",),"é":("ého","ých")},
        "acc":{"ý":("ý","ého"),"á":("ú",),"é":("é",)},
        "loc":{"ý":("om",),"á":("ej",),"é":("om","ých")},
    }
    return tuple(word[:-1]+suffix for suffix in endings[case][word[-1]])


def _noun(word, case):
    if len(word)<3:
        return ()
    out=set()
    if word.endswith("ia"):
        out.add(word[:-2]+{"gen":"ie","acc":"iu","loc":"ii"}[case])
    elif word.endswith("a"):
        stem=word[:-1]
        if case=="gen":
            out.add(stem+("e" if stem[-1] in "cčjďľňšťž" else "y"))
        elif case=="acc":
            out.add(stem+"u")
        else:
            out.add(stem+("i" if stem[-1] in "cčjďľňšťž" else "e"))
    elif word.endswith("o"):
        if case=="gen":out.add(word[:-1]+"a")
        elif case=="loc":out.add(word[:-1]+"e")
    elif word.endswith("inky") and case=="gen":
        out.add(word[:-4]+"iniek")
    elif word.endswith("e") and case=="gen":
        out.add(word[:-1]+"a")
    elif word[-1] in "bcčdďfghjklľĺmnňpqrŕsštťvzž":
        if case=="gen":
            out.update((word+"u",word+"a"))
            # Productive movable vowel before the nominal -k ending.
            # Do not accept arbitrary shortened strings; enumerate forward.
            if len(word)>=5 and word.endswith(("sok","šok","mok","nok","lok","rok")):
                out.add(word[:-2]+"ku")
        elif case=="loc":
            out.update((word+"e",word+"u"))
    return tuple(sorted(out))


@lru_cache(maxsize=16384)
def grammatical_forms(label, language, relation):
    name=exact(label)
    results={name}
    words=name.split()
    if not 1<=len(words)<=7 or not all(word.isalpha() for word in words):
        return frozenset(results)
    if language=="EN":
        # Regular number only; avoid irregular/sibilant guesses, short
        # notation and words with no unambiguous noun-number expansion.
        if relation in _EN_PLURAL:
            last=words[-1]
            if len(last)>=4 and not last.endswith(("s","x","z","ch","sh","y","ss")):
                results.add(" ".join([*words[:-1],last+"s"]))
        return frozenset(results)
    if language!="SK":
        return frozenset(results)
    if relation=="vzniká procesom":
        first,*rest=words
        if first.endswith("cia"):
            results.update(" ".join([first[:-3]+end,*rest]) for end in ("ciou","cie"))
        return frozenset(results)
    case=_role(relation)
    if not case:
        return frozenset(results)
    # A head can be preceded by agreeing adjectives or followed by a fixed
    # qualifier. Do not separately stem every token in a phrase.
    from itertools import product
    for i,head in enumerate(words):
        modifiers=[_adj(w,case) for w in words[:i]]
        if any(m is None for m in modifiers) or _adj(head,case) is not None:
            continue
        variants=_noun(head,case)
        if not variants:
            continue
        for adjs in product(*modifiers):
            for form in variants:
                results.add(" ".join([*adjs,form,*words[i+1:]]))
    return frozenset(results)


def literal_matches(literal,label,language,relation):
    return exact(literal) in grammatical_forms(label,language,relation)


def material_hint(literal,language):
    """Legacy proposal display hint, never a proof of identity."""
    if language!="SK":
        return literal
    words=literal.split()
    out=[]
    for idx,word in enumerate(words):
        if idx<len(words)-1 and word.endswith("ého"):out.append(word[:-3]+"ý")
        elif idx<len(words)-1 and word.endswith("ých"):out.append(word[:-3]+"é")
        elif idx==len(words)-1 and word.endswith("iniek"):out.append(word[:-5]+"inky")
        elif idx==len(words)-1 and word.endswith("y") and len(word)>3:out.append(word[:-1]+"a")
        elif idx==len(words)-1 and word.endswith("u") and len(word)>3:out.append(word[:-1])
        else:out.append(word)
    return " ".join(out)


def known_matches(literal,entities,edges,language,relation):
    from .topic_resolution import exact_label_matches
    from runtime5.TECHNIC import _attributes, ALIASES, _node
    # Preserve exact/direct candidates alongside inflected ones; two real
    # identities matching one surface must not be resolved by ranking.
    blocked={exact(e["source"]) for e in edges if _node(e["relation"]) in ALIASES}
    matches=set(exact_label_matches(literal,entities,edges,language))
    for node,entity in entities.items():
        attrs=_attributes(entity)
        if attrs.get("type")=="alias" or exact(node) in blocked:
            continue
        label=attrs.get("nazov") or attrs.get("name") or node
        if (isinstance(label,str) and spelling_equivalent(node,label)
                and literal_matches(literal,label,language,relation)
                and exact_label_matches(label,entities,edges,language)==[node]):
            matches.add(node)
    return sorted(matches)
