"""Definition relevance for the shared read-only text inventory.

Only a complete, explicitly topic-bound sentence can establish a definition
from a non-definition field. Context and legacy provenance remain separate.
"""
import re
from urllib.parse import urlsplit,unquote,parse_qs
from .explanation_contract import key
from .grammar_forms import entity_forms
from runtime5.envoy_normalizer_5 import complete_article_excerpt

SHARED_FIELDS=("zhrnutie","overview","summary","overview_intro","text")
SUMMARY_DEFINITION="sourced_summary_definition"
PARTIAL_CONTEXT="sourced_overview_context"
LEGACY_CONTEXT="legacy_overview_context"
RULES={SUMMARY_DEFINITION,PARTIAL_CONTEXT,LEGACY_CONTEXT}

def _first_sentence(value,limit=500):
    if not isinstance(value,str) or not value.strip() or len(value)>50000:return ""
    line=" ".join(value.split())
    for end in re.finditer(r"[.!?]+(?=\s|$)",line):
        s=line[:end.end()]
        if len(s)>limit:return ""
        if s.endswith(".") and complete_article_excerpt(s,len(s))==s:return s
        if s.endswith(("!","?")):return ""
    return ""

def _topic_predicate(sentence,entity,language,allow_alternate=False):
    # Same shared grammatical forms as the question resolver, not substrings.
    # Parenthetical qualifiers may follow the exact subject; do not strip an
    # arbitrary narrower name or a first mention of a different subject.
    label=key(entity)
    variants={label}
    variants.update(key(f) for f in entity_forms(entity,language,"definition"))
    if language=="EN":
        variants.update(prefix+v for v in tuple(variants) for prefix in ("a ","an ","the "))
    normalized=key(sentence)
    for name in sorted(variants,key=lambda t:(-len(t),t)):
        match=re.match(re.escape(name)+r"(?: \([^()]{0,150}\))? (.+)",normalized)
        if match:return match[1]
        if allow_alternate:
            # Explicit, delimited alternate name in a sourced article. Never
            # strip an unrestricted comma clause as though it were a subject.
            indicator=(r"also known as|also called" if language=="EN" else
                       r"znamy aj ako|znama aj ako|zname aj ako|nazyvany aj|nazyvana aj|nazyvane aj|tiez nazyvany|tiez nazyvana")
            alias=re.match(re.escape(name)+r", (?:"+indicator+r") [^,]{1,100}, (.+)",normalized)
            if alias:return alias[1]
    return ""

def _definition(tail,language):
    if not tail:return False
    if language=="SK":
        match=re.match(r"^(?:je|su) (.+)",tail)
        if not match:return False
        rest=match[1]
        if re.match(r"^(?:nie|len|iba|v kapitole|kapitola|poznamka|strana|sekcia|odkaz|zaznam)\b",rest):return False
        # Nominal class cues, not names of particular entities. Requiring a
        # type-bearing noun prevents a mere adjective, location or operation.
        return bool(re.match(r"^(?:(?:[a-z]+(?:a|y|e|i|ou|ym|ne|ny|na|ni)) ){0,3}(?:druh|typ|forma|skupina|trieda|kategoria|system|subor|velicina|jednotka|veda|nauka|odbor|disciplina|proces|poskodenie|jav|zariadenie|nastroj|organizmus|latka|material|zmes|zlucenina|prvok|teleso|predmet|produkt|kvapalina|plyn|miera|oznacenie|definicia|metoda|technologia|stroj|cicavec|vtak|plaz|hviezda|planeta|rastlina|zivocich|zviera|rastliny|zivocichy|telesa|pravidla|zakony|systemy)\b",rest))
    if language=="EN":
        match=re.match(r"^(?:is|are) (.+)",tail)
        if not match:return False
        rest=match[1]
        if re.match(r"^(?:not|never|often|usually|sometimes|measured|located|used|made|found|known|related|associated|(?:a |an |the )?(?:chapter|section|page|note|entry|link))\b",rest):return False
        if re.fullmatch(r"(?:a |an |the )?(?:red|blue|green|small|large|big|tall|short|hot|cold|new|old|good|bad|first|last)\.?",rest):
            return False
        if re.match(r"^(?:a |an |the )?(?:part|member) of ",rest):
            return False
        return bool(re.match(r"^(?:a |an |the )(?!bit\b|little\b|lot\b|few\b|couple\b|hour\b|minute\b|second\b)[a-z][a-z-]+(?: [a-z][a-z-]+)?",rest)
                    or re.match(r"^(?:a |an |the )?(?:kind|type|form|class|category|group|system|set|quantity|process|phenomenon|unit|device|instrument|organism|substance|material|mixture|compound|element|body|object|product|measure|method|star|planet|animal|plant|mammal|reptile|laws|rules|organisms|animals|plants|objects|devices)\b",rest))
    return False

def _intro(tail,language):
    # An explicitly applied role can be useful context, never a full definition.
    patterns={"SK":r"^(?:pouzivame na|pouziva sa na|sl[uú]zi na|opisuje|opisuju|vyjadruje|vyjadruju|oznacuje|oznacuju|umoznuje|umoznuju|urcuje|urcuju) ",
              "EN":r"^(?:is used to|are used to|describes?|express(?:es)?|denotes?|represents?|allows?|determines?|helps? (?:to )?|lets? us) "}
    return bool(re.match(patterns[language],tail))

def classify(e,entity,language):
    if e.kind!="attribute" or e.language!=language or e.subject!=entity or key(e.predicate) not in SHARED_FIELDS:return None
    source=dict(e.sources)
    if key(source.get("verification_status","")) in {"user_asserted","unverified_input","pending","proposed","rejected","quarantined","draft"}:return None
    origin=source.get("origin") or source.get("entity_source") or source.get("entity_origin") or source.get("zdroj") or ""
    if not isinstance(origin,str) or key(origin) in {"","unknown","unknown source","neznamy","pouzivatel","user"}:return None
    # Old stored acquisition metadata is not a traceable URL or new evidence.
    url=source.get("source_url","")
    try:
        site=urlsplit(url)
        traceable=bool(source.get("origin") and site.scheme=="https" and site.hostname and not site.username and not site.password)
    except (TypeError,ValueError):return None
    if url and not traceable:return None
    topic_label=entity
    stored_envoy=(source.get("legacy_acquisition")=="stored_envoy" and key(origin)=="wikipedia / envoy")
    historical_scope=False
    if traceable and (site.hostname.endswith(".wikipedia.org") or source.get("article_title")):
        title=source.get("article_title")
        if not isinstance(title,str):return None
        if key(title)!=key(entity):
            if not stored_envoy:return None
            from runtime5.envoy_execution_layer_5 import EnvoyExecutionLayer5
            maps=EnvoyExecutionLayer5.PHONETIC_AND_ACCENT_MAP_SK if language=="SK" else {}
            a,b=key(entity).split(),key(title).split()
            if (len(a)==len(b)>=2 and a[:-1]==b[:-1] and a[-1].startswith(b[-1])
                    and 0<len(a[-1])-len(b[-1])<=2 and key(maps.get(key(entity),""))==key(title)):
                topic_label=title
            else:
                # Restore previously accepted explicit scope via the exact
                # same read-only qualifier parser. No network or new alias.
                from types import SimpleNamespace
                parser=SimpleNamespace(_strip_accents=key)
                qualification=EnvoyExecutionLayer5._qualified_lookup(parser,entity,language.lower())
                if qualification:
                    topic,domain,container=qualification
                    if key(title)==key(f"{topic} ({domain})") or (container and key(title)==key(container)):
                        topic_label=topic
                        historical_scope=True
                    else:return None
                elif len(b)>len(a) and b[:len(a)]==a and "(" not in title:
                    # Historical redirects with subject-bound lead are
                    # context only, never a new proof of identity.
                    historical_scope=True
                else:return None
        if site.hostname.endswith(".wikipedia.org"):
            if site.hostname!=language.lower()+".wikipedia.org":return None
            if site.path.startswith("/wiki/"):
                if key(unquote(site.path.removeprefix("/wiki/")).replace("_"," "))!=key(title):return None
            elif site.path=="/w/index.php":
                params=parse_qs(site.query)
                if not any(k in params for k in ("curid","oldid","title")):return None
                if "title" in params and key(params["title"][0].replace("_"," "))!=key(title):return None
            else:return None
    # An explicitly qualified article title is a scoped identity; its
    # opening sentence often uses the bare label within that article.
    if stored_envoy and traceable and key(source.get("article_title",""))==key(entity):
        match=re.fullmatch(r"(.+) \([^()]+\)",entity)
        if match:
            topic_label=match[1]
            historical_scope=True
    first=_first_sentence(e.value,750 if stored_envoy else 500)
    if not first:return None
    tail=_topic_predicate(first,topic_label,language,allow_alternate=stored_envoy and traceable)
    if traceable:
        if not historical_scope and _definition(tail,language):return SUMMARY_DEFINITION,first
        if _intro(tail,language):return PARTIAL_CONTEXT,first
        # Previously consented Envoy lead, already validated for storage:
        # reuse a complete topic-bound passage as historical context only.
        # This preserves offline readback without promoting a loose sentence
        # into a reliable definition or typed graph edge.
        if stored_envoy and tail and not re.match(
                r"^(?:is measured|are measured|is located|are located|sa meria|sa nachadza|je v kapitole|je kapitola|is a chapter|is a note|je poznamka|is not|are not|nie je|nie su|je nie)\b",tail):
            if re.match(r"^(?:je|su|is|are|tvori|tvoria|meni|menia|obsahuje|zahrna|pouziva|patri medzi|patria medzi|includes?|contains?|uses?|belongs? to|consists? of|denotes?|represents?|describes?) ",tail):
                return PARTIAL_CONTEXT,first
        return None
    # The previously imported local/Envoy summary may be displayed as
    # unverified context, but never promoted to a complete definition.
    # A mere note or unsourced new overview_intro is not eligible.
    if re.match(r"^(?:kapitola|poznamka|strana|sekcia|odkaz|chapter|section|note|page|link)\b",key(first)):
        return None
    if e.predicate in {"zhrnutie","text","summary"} and (tail or source.get("legacy_acquisition")=="stored_envoy" or "envoy" in key(origin)):
        return LEGACY_CONTEXT,e.value
    return None

def overview_requires_context(e):
    """A shared descriptive field without a recorded HTTPS source cannot
    use the ordinary stored-attribute proof in an overview. The existing
    legacy classifier independently decides whether it may be shown at all.
    User-provided evidence takes its separate verified-local-input path.
    """
    if e.kind!="attribute" or key(e.predicate) not in SHARED_FIELDS:
        return False
    source=dict(e.sources)
    for field in ("source_url","envoy_source_url"):
        try:
            site=urlsplit(source.get(field,""))
            if site.scheme=="https" and site.hostname and not site.username and not site.password:
                return False
        except (TypeError,ValueError):
            pass
    return True


def partial(rule):return rule in {PARTIAL_CONTEXT,LEGACY_CONTEXT}
