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


# Shared form resolver for read-only question paths.
# These are bounded productive patterns, not a dictionary or a stemmer.
# Generate from existing labels, never from a truncated user token.
_FORM_ROLES = {"membership", "definition", "comparison", "overview", "explanation"}
_SOFT = "c\u010d\u010f\u013e\u0148\u0155\u0161\u0165\u017ej"
_CONSONANTS = "bc\u010dd\u010ffghjkl\u013a\u013emn\u0148pqr\u0155s\u0161t\u0165vwxz\u017e"
_INACTIVE = {"pending", "proposed", "quarantined", "draft", "rejected"}


def _before_e_or_i(stem):
    # Slovak orthography omits the palatal accent before e/i.
    return stem[:-1]+stem[-1].translate(str.maketrans("\u013e\u0148\u0165\u010f","lntd"))


def _nominal_patterns(word):
    """Return bounded (noun, adjective suffix, gender) forms."""
    if len(word) < 3:
        return ()
    last = word[-1]
    result = []
    if word.endswith("ista") and len(word)>=6:
        result += [(word[:-1]+"i", "\u00ed", "m", "plural"),
                   (word[:-1]+"om", "\u00fdm", "m", "instrumental")]
    elif word.endswith("ia"):
        stem = word[:-2]
        result += [(stem+"ie", "\u00e9", "f", "plural"),
                   (stem+"iu", "\u00fa", "f", "accusative"),
                   (stem+"iou", "ou", "f", "instrumental")]
    elif last == "a":
        # These endings include irregular neuter/animate paradigms; do
        # not generate an alleged feminine plural from spelling alone.
        if word.endswith(("\u010da","\u0165a","iera")):
            return ()
        stem=word[:-1]
        plural = "e" if stem[-1] in _SOFT else "y"
        plural_stem=_before_e_or_i(stem) if plural=="e" else stem
        result += [(plural_stem+plural, "\u00e9", "f", "plural"),
                   (stem+"u", "\u00fa", "f", "accusative"),
                   (stem+"ou", "ou", "f", "instrumental"),
                   (stem+"ami", "\u00fdmi", "f", "instrumental"),
                   (_before_e_or_i(stem)+("i" if stem[-1] in _SOFT else "e"), "ej", "f", "locative")]
    elif last == "o":
        stem=word[:-1]
        result += [(stem+"\u00e1", "\u00e9", "n", "plural"),
                   (stem+"om", "\u00fdm", "n", "instrumental"),
                   (stem+"ami", "\u00fdmi", "n", "instrumental"),
                   (stem+"e", "om", "n", "locative")]
    elif word.endswith("ie"):
        stem=word[:-2]
        result += [(stem+"ia", "\u00e9", "n", "plural"),
                   (stem+"\u00edm", "\u00fdm", "n", "instrumental"),
                   (stem+"i", "om", "n", "locative")]
    elif last in _CONSONANTS:
        # Movable e in productive -ec, only after a consonantal stem.
        stem = word[:-2]+"c" if (len(word)>=5 and word.endswith("ec")
                                  and word[-3] in _CONSONANTS) else word
        soft = stem[-1] in _SOFT
        # The plural of an indiscriminately chosen animate noun cannot be
        # deduced from spelling. Do not invent animate-specific alternatives.
        plural_stem=_before_e_or_i(stem) if soft else stem
        result += [(plural_stem+("e" if soft else "y"), "\u00e9", "m", "plural"),
                   (stem+"om", "\u00fdm", "m", "instrumental"),
                   (stem+"mi", "\u00fdmi", "m", "instrumental"),
                   (stem+"och", "\u00fdch", "m", "locative"),
                   (stem+"ovi", "om", "m", "locative"),
                   (stem+"ov", "\u00fdch", "m", "genitive")]
        # Feminine consonantal noun (e.g. oceľ): keep alternatives bounded.
        if last in "\u013e\u0165\u010f\u0148":
            result.append((word+"ou", "ou", "f", "instrumental"))
    return tuple(result)


@lru_cache(maxsize=16384)
def entity_forms(label, language, role):
    """Only case/number candidates for the selected language and role."""
    name=exact(label)
    words=name.split()
    # Without a reviewed morphology record, a capitalized proper name or
    # acronym is not a productive common noun. Exact aliases still work.
    if role in _FORM_ROLES and any(w[:1].isupper() for w in label.split()):
        return frozenset((name,))
    if not 1<=len(words)<=5 or not all(w.isalpha() for w in words):
        return frozenset((name,))
    if role not in _FORM_ROLES:
        return grammatical_forms(label, language, role)
    if language=="EN":
        last=words[-1]
        if len(last)<3:
            return frozenset((name,))
        if last.endswith("z") and not last.endswith("zz") and last[-2] in "aeiou":
            plural=last+"zes"
        elif last.endswith(("ss","x","z","ch","sh")):
            plural=last+"es"
        elif last.endswith("y") and last[-2] not in "aeiou":
            plural=last[:-1]+"ies"
        elif last.endswith("s"):
            return frozenset((name,))
        else:
            plural=last+"s"
        return frozenset((name," ".join([*words[:-1],plural])))
    if language!="SK":
        return frozenset((name,))
    cases={"membership":{"plural","instrumental"}, "definition":{"plural"},
           "comparison":{"instrumental","plural"}, "explanation":{"accusative","plural"},
           "overview":{"locative","genitive","plural"}}[role]
    result={name}
    # Restrict multiword forms to adjective + noun with agreement.
    # No independent suffix guessing on arbitrary words in longer clauses.
    head=words[-1]
    for noun,suffix,gender,case in _nominal_patterns(head):
        if case not in cases or (case=="plural" and len(head)<4):
            continue
        base={"m":"\u00fd","f":"\u00e1","n":"\u00e9"}[gender]
        if not all(len(w)>=4 and w.endswith(base) for w in words[:-1]):
            continue
        result.add(" ".join([*(w[:-1]+suffix for w in words[:-1]),noun]))
    # Explicit comparisons allow accusative operands (compare X and Y)
    # as well as a genitive operand (how X differs from Y). Generate
    # these from the stored label, not by stripping the user's token.
    if role=="comparison":
        result.update(grammatical_forms(label,language,"obsahuje"))
        result.update(grammatical_forms(label,language,"vyrába sa z"))
    return frozenset(result)


@lru_cache(maxsize=32768)
def _label_keys(label):
    from .explanation_contract import key
    return exact(label),key(label)


@lru_cache(maxsize=16384)
def _form_keys(label,language,role):
    forms=tuple(_label_keys(f) for f in entity_forms(label,language,role))
    return frozenset(f[0] for f in forms),frozenset(f[1] for f in forms)


def _matches_keys(asked,label):
    direct,normalized=_label_keys(label)
    return asked[0]==direct or (asked[0]==asked[1] and asked[1]==normalized)


def _matches_forms(asked,label,language,role):
    direct,normalized=_form_keys(label,language,role)
    return asked[0] in direct or (asked[0]==asked[1] and asked[1] in normalized)


def entity_form_matches(token, label, language, role):
    return _matches_forms(_label_keys(token),label,language,role)


def resolve_entity_form(token, language, known_entities, aliases=None, *, role="definition",
                        include_exact=True, strict_collision=False):
    """Return (tier, candidates); never pick an ambiguous generated form.

    known_entities maps canonical identity to its actual stored label.
    aliases maps reviewed spelling to one or more canonical identities.
    The caller supplies only the active language inventory. Exact names and
    reviewed aliases precede generated forms; evidence audit remains separate.
    """
    from .topic_resolution import surface
    from .explanation_contract import key
    if language not in {"SK","EN"} or not isinstance(token,str) or not token.strip():
        return "missing", ()
    raw=token.strip()
    # Do not let generic number/case inference reinterpret notation.
    if any(c.isdigit() for c in raw) or (re.fullmatch(r"[A-Za-z]{1,3}",raw) and raw!=raw.lower()):
        return "missing", ()
    asked=surface(token,language)
    if not asked or len(asked)>96:
        return "missing", ()
    asked_keys=_label_keys(asked)
    exact_hits=set()
    if include_exact:
        exact_hits={n for n,label in known_entities.items()
                    if asked_keys[0]==_label_keys(label)[0] or asked_keys[0]==_label_keys(n)[0]}
        if not exact_hits or (language=="SK" and asked_keys[0]==asked_keys[1]):
            exact_hits={n for n,label in known_entities.items()
                        if _matches_keys(asked_keys,label) or _matches_keys(asked_keys,n)}
    alias_hits=set()
    if aliases and include_exact:
        for name,ids in aliases.items():
            if _matches_keys(asked_keys,name):
                hits=(ids,) if isinstance(ids,str) else ids
                alias_hits.update(n for n in hits if n in known_entities)
    def finish(tier,hits):
        return (tier if len(hits)==1 else "ambiguous",tuple(sorted(hits)))
    if include_exact and not strict_collision:
        if exact_hits:return finish("exact",exact_hits)
        if alias_hits:return finish("alias",alias_hits)
    forms={n for n,label in known_entities.items()
           if _matches_forms(asked_keys,label,language,role)}
    if strict_collision and include_exact:
        forms |= exact_hits | alias_hits
    if forms:return finish("form",forms)
    return "missing", ()


def graph_form_matches(token, entities, edges, language, role):
    """Existing real labels only; unreviewed alias edges cannot grant identity."""
    from runtime5.TECHNIC import _attributes, ALIASES, _node
    from .explanation_contract import key
    blocked={key(e["source"]) for e in edges if _node(e["relation"]) in ALIASES}
    if key(token) in blocked:return ()
    labels={}
    for name,row in entities.items():
        if not isinstance(name,str):continue
        attrs=_attributes(row)
        if attrs.get("type")=="alias" or attrs.get("status") in _INACTIVE or key(name) in blocked:
            continue
        label=attrs.get("nazov") or attrs.get("name") or name
        labels[name]=label if isinstance(label,str) and spelling_equivalent(name,label) else name
    return resolve_entity_form(token,language,labels,role=role)[1]


def resolve_index_form(index, term, language, role, *, labels=None, graph=None):
    """Adapter for reviewed pack aliases; new forms also check local collisions."""
    from .explanation_contract import key
    from .topic_resolution import surface
    from runtime5.TECHNIC import _edges
    asked=surface(term,language)
    # Index already validates exact reviewed aliases. Preserve existing behavior.
    direct=index.get(key(asked))
    if direct:
        return direct
    if labels is None:
        labels={}
        for alias,identity in index.items():
            labels.setdefault(identity,identity if key(identity) in index else alias)
    tier,hits=resolve_entity_form(asked,language,labels,role=role)
    if len(hits)!=1:
        return None
    result=hits[0]
    if graph is not None:
        from .topic_resolution import has_alias_edge
        edges=_edges(graph)
        if has_alias_edge(asked,edges,language):
            return None
        local=graph_form_matches(asked,getattr(graph,"entities",{}),edges,language,role)
        if len(local)>1 or any(key(n)!=key(labels[result]) for n in local):
            return None
    return result
