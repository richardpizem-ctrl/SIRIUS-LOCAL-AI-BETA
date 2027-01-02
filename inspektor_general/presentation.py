"""Presentation only: distinguish answer support from transport status, and render bounded math.

Neither this module nor the display numbering changes a stored evidence record or a reasoning verdict.
"""
import re
from copy import deepcopy


def answer_state(result):
    """Return a conservative, language-neutral status for the actual answer, not HTTP delivery."""
    if not isinstance(result,dict):return "informational"
    status=str(result.get("status","")).upper()
    intent=(result.get("inspektor") or {}).get("intent")
    traces=[result.get("audit_trace")]+[p.get("audit_trace") for p in (result.get("comparison_audit") or ()) if isinstance(p,dict)]
    traces=[t for t in traces if isinstance(t,dict)]
    supported=any(t.get("verdict")=="audited" and t.get("claims") and t.get("evidence") for t in traces)
    if status=="NOT_SUPPORTED":return "unsupported"
    if status in {"ERROR","FAILED","DENIED","BLOCKED"}:return "error"
    if status in {"CANCELLED","CANCELED","EXPIRED"} or intent in {"ENVOY_WRITE_CANCELLED","ENVOY_MEANING_CANCELLED"}:return "cancelled"
    if status in {"ENVOY_PROPOSAL","PENDING_CONFIRMATION","NEEDS_CONFIRMATION","WAITING_CONFIRMATION"} or result.get("logical_confirmation") or result.get("cookbook_confirmation"):return "pending"
    if intent=="PROVENANCE":return "source_only"
    if result.get("claim_verdict")=="conflict" or any(t.get("verdict")!="audited" and "contradictory_evidence" in (t.get("gaps") or ()) for t in traces):return "conflict"
    if status in {"AMBIGUOUS","NEEDS_CLARIFICATION"}:return "clarify"
    if status=="PARTIAL" or result.get("knowledge_gap") is True or result.get("claim_verdict")=="unknown":return "partial" if supported else "missing"
    if status=="NOT_FOUND" or (traces and not supported):return "missing"
    if supported:return "supported"
    if result.get("private_cookbook") and result.get("recipe"):return "stored_recipe"
    if result.get("response_source") in {"local_first_aid_reference","wikipedia_envoy","wikipedia_envoy_count"}:return "source_only"
    return "informational"


def numbered_parts(parts):
    """Unique response-visible C/E identifiers, preserving raw traces and references.

    IDs are namespaced per original trace before renumbering. Different evidence
    with the same original E1 must never merge, even if its text is equal.
    """
    cnum=enum=0
    for part in parts:
        trace=deepcopy(part.get("audit_trace"))
        if not trace:
            yield part.get("label",""),trace
            continue
        mapping={}
        for item in [*trace.get("evidence",[]),*trace.get("conflict_evidence",[])]:
            old=item.get("evidence_id")
            if old not in mapping:
                enum+=1;mapping[old]=f"E{enum}"
            item["evidence_id"]=mapping[old]
        for claim in trace.get("claims",[]):
            cnum+=1;claim["claim_id"]=f"C{cnum}"
            claim["evidence_ids"]=[mapping.get(old,old) for old in claim["evidence_ids"]]
        yield part.get("label",""),trace


_GREEK={"alpha":"α","beta":"β","gamma":"γ","delta":"δ","Delta":"Δ","lambda":"λ","mu":"μ","pi":"π","rho":"ρ","sigma":"σ","omega":"ω","Omega":"Ω","theta":"θ","phi":"φ","times":"×","cdot":"·","pm":"±","leq":"≤","geq":"≥","neq":"≠"}
_SUB=str.maketrans("0123456789+-=()","₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎")
_SUP=str.maketrans("0123456789+-=()","⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾")


def _group(text,start):
    if start>=len(text) or text[start]!="{":raise ValueError("unbalanced math")
    depth=0
    for i in range(start,len(text)):
        if text[i]=="{":depth+=1
        elif text[i]=="}":
            depth-=1
            if depth==0:return text[start+1:i],i+1
    raise ValueError("unbalanced math")


def _math(text,depth=0):
    if depth>8 or len(text)>300:raise ValueError("math limit")
    text=text.strip()
    if not text:raise ValueError("empty math")
    # TeX's \over applies within its group; split only at the same nesting level.
    level=0
    for i,ch in enumerate(text):
        if ch=="{":level+=1
        elif ch=="}":level-=1
        elif level==0 and text.startswith(r"\over",i) and (i+5==len(text) or not text[i+5].isalpha()):
            return _fraction(_math(text[:i],depth+1),_math(text[i+5:],depth+1))
    if level!=0:raise ValueError("unbalanced math")
    out=[];i=0
    while i<len(text):
        ch=text[i]
        if ch=="{":
            value,i=_group(text,i);out.append(_math(value,depth+1));continue
        if ch in "_^":
            i+=1
            if i>=len(text):raise ValueError("missing exponent")
            if text[i]=="{":value,i=_group(text,i)
            else:value=text[i];i+=1
            value=_math(value,depth+1)
            out.append(value.translate(_SUB if ch=="_" else _SUP) if re.fullmatch(r"[0-9+=()-]+",value) else ch+"("+value+")")
            continue
        if ch=="\\":
            m=re.match(r"\\([A-Za-z]+)",text[i:]);
            if not m:raise ValueError("unsupported math")
            cmd=m.group(1);i+=len(m.group())
            if cmd=="frac":
                while i<len(text) and text[i].isspace():i+=1
                a,i=_group(text,i)
                while i<len(text) and text[i].isspace():i+=1
                b,i=_group(text,i);out.append(_fraction(_math(a,depth+1),_math(b,depth+1)))
            elif cmd in _GREEK:out.append(_GREEK[cmd])
            else:raise ValueError("unsupported math command")
            continue
        if not (ch.isalnum() or ch in " =+-*/().,<>≤≥±·×−%") :raise ValueError("unsupported math character")
        out.append(ch);i+=1
    return re.sub(r"\s*=\s*"," = "," ".join("".join(out).split()))


def _fraction(a,b):
    atom=lambda v: bool(re.fullmatch(r"[\w.]+",v))
    return (a if atom(a) else "("+a+")")+"/"+(b if atom(b) else "("+b+")")


def display_math(text):
    """Only explicit, completely parsed displaystyle fragments are changed; URLs, data and unsupported TeX stay literal."""
    if not isinstance(text,str) or r"{\displaystyle" not in text:return text
    start=0;out=[]
    while True:
        i=text.find(r"{\displaystyle",start)
        if i<0:out.append(text[start:]);break
        try:
            raw,end=_group(text,i)
        except ValueError:
            out.append(text[start:]);break
        try:
            rendered=_math(raw[len(r"\displaystyle"):])
        except ValueError:
            out.append(text[start:end]);start=end;continue
        prefix=text[start:i]
        # Wikimedia flattened duplicate: only a complete simple equality with the same tokens may be replaced.
        match=re.fullmatch(r"([A-Za-z]) = ([A-Za-z0-9]+)/([A-Za-z0-9]+)",rendered)
        if match:
            a,b,c=map(re.escape,match.groups());dupe=re.search(r"(?<!\w)"+a+r"\s*=\s*"+b+r"\s+"+c+r"\s*$",prefix)
            if dupe:prefix=prefix[:dupe.start()]
        elif re.fullmatch(r"[A-Za-z]",rendered):
            dupe=re.search(r"(?<!\w)"+re.escape(rendered)+r"\s+$",prefix)
            if dupe:prefix=prefix[:dupe.start()]
        out.append(prefix+rendered)
        space=re.match(r"[ \t]+(?=[,.;:!?])",text[end:])
        start=end+(len(space.group()) if space else 0)
    return "".join(out)
