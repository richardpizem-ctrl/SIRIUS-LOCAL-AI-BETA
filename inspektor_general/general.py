"""Orchestrate one independent audit and at most one bounded direct-only repair."""
from pathlib import Path
from . import analyst, auditor
from .explanation_contract import RELATION, TAXONOMY, TAXONOMY_CHAIN, PACK_CLASSIFICATION, RELATED_DESCRIPTION, CONDITIONAL_CAUSE, LIMIT, PRESENCE_CHAIN, Claim, definition_relation, taxonomy_relation, key
from .question_types import REFERENCE_PROPERTIES, MATERIAL, PRODUCTS_FROM, USERS_OF, MILK_TYPE, USE, INGREDIENTS, COUNT_LABELS, TYPICAL_ROAD_WHEEL_COUNT
from .user_definition import USER_DEFINITION, USER_DESCRIPTION

MAX_RETRIES = 1

RULE_NAMES = {
    "measurement_relation": ("doložený typovaný vzťah merania", "sourced measurement relation"),
    "measurement_definition": ("odvodenie z doloženej definície", "derived from sourced definition"),
    "measurement_purpose": ("odvodenie z doloženého účelu", "derived from sourced purpose"),
    "measurement_inherited": ("odvodenie s doloženým rozsahom dedenia", "derived with evidenced inheritance scope"),
    USER_DEFINITION: ("lokálne uložená používateľská definícia (neoverená)", "locally stored user definition (unverified)"),
    USER_DESCRIPTION: ("lokálne uložený používateľský opis (neoverený)", "locally stored user description (unverified)"),
    "direct": ("uložený typovaný vzťah", "stored typed relation"),
    "explicit_negative": ("uložený záporný vzťah", "stored negative relation"),
    "membership_chain": ("odvodené z doložených väzieb", "derived from sourced links"),
    "disjoint_classes": ("vylúčenie doložených nezlučiteľných tried", "documented disjoint classes"),
    "geometry_dimensions": ("rozlíšenie priestorových rozmerov", "distinction by spatial dimensions"),
    "inverse_part": ("odvodený opačný vzťah súčasti", "derived inverse component relation"),
    "mixture_presence": ("odvodená prítomnosť látky", "derived material presence"),
    "documented_phase": ("doložený vzťah skupenstva", "documented phase relation"),
    "geometry_dimension_distinction": ("rozlíšenie priestorových rozmerov", "distinction by spatial dimensions"),
    "scoped_component_percent": ("doložený podiel zložky v určenom rozsahu", "documented component percentage with explicit basis"),
    "structured_reference": ("odvodenie z doložených štruktúrovaných údajov", "structured reference proof"),
    "sourced_summary_definition": ("definičná veta z doloženého zhrnutia","defining sentence from sourced summary"),
    "sourced_overview_context": ("čiastočné vysvetlenie, nie úplná definícia","partial explanation, not a complete definition"),
    "legacy_overview_context": ("starší uložený opis, zdroj neúplný","legacy stored description, source incomplete"),
    "quantified_membership": ("kvantifikovaný logický dôkaz", "quantified logical proof"),
    "documented_chemical_identity_comparison": ("porovnanie doloženej chemickej identity", "comparison of documented chemical identities"),
    "sourced_cuisine_membership": ("zaradenie podľa uloženého článku", "membership from a stored article"),
    "stored_attribute": ("uložený podklad", "stored attribute"),
    "stored_relation": ("uložený vzťah", "stored relation"),
    "stored_negative_relation": ("uložený záporný vzťah", "stored negative relation"),
    TAXONOMY: ("dva kroky typu „je druh“", "two explicit type-of links"),
    TAXONOMY_CHAIN: ("odvodené z doložených väzieb", "derived from sourced links"),
    PRESENCE_CHAIN: ("odvodená prítomnosť látky", "derived material presence"),
    RELATED_DESCRIPTION: ("opis súvisiaceho pojmu", "related topic description"),
}

REASON_NAMES = {
    "ambiguous_user_definition": ("viac rôznych používateľských definícií; treba spresniť", "multiple distinct user definitions; clarification needed"),
    "existing_definition_has_priority": ("existujúca definícia má prednosť", "the existing definition takes priority"),
    "invalid_user_definition": ("neplatný podklad používateľskej definície", "invalid user definition premise"),
    "alias_topic_mismatch": ("presmerovanie na iný pojem nie je podložené", "the redirection to a different topic is not supported"),
    "missing_mixture_component": ("chýba väzba látka → zmes", "missing constituent → mixture evidence"),
    "missing_mixture_location": ("chýba väzba zmes → miesto", "missing mixture → location evidence"),
    "invalid_presence_chain": ("neplatná dôkazová cesta prítomnosti", "invalid presence evidence chain"),
    "missing_evidence": ("chýba podklad", "missing evidence"),
    "unverified_relation_origin": ("vzťah nemá doložený pôvod", "relation has no documented origin"),
    "denied_by_anti_graph": ("zamietnuté v Anti-Grafe", "denied in Anti-Graph"),
    "contradictory_evidence": ("výslovný rozpor v podkladoch", "explicitly contradictory evidence"),
    "missing_or_changed_premise": ("chýbajúci alebo zmenený dôkaz", "missing or changed premise"),
    "quarantined_assertion": ("podklad je v karanténe", "evidence is quarantined"),
    "invalid_proof": ("neplatný dôkaz", "invalid proof"),
    "anti_graph_unavailable": ("register zamietnutí sa nedá bezpečne načítať", "denials registry could not be read safely"),
}


def run(request, evidence, *, attribute_keys=(), relation_keys=(), anti_graph_path=None):
    """Return only audited claims. A failure is never routed to ENVOY."""
    if reason := auditor.check_topic(request):
        return _result(request, (), (), "rejected", 0, (reason,))
    if len(evidence) > LIMIT:
        return _result(request, (), (), "rejected", 0, ("evidence_limit",))
    if anti_graph_path is None:
        from sirius_paths import DATA_ROOT
        anti_graph_path = DATA_ROOT / "anti_graph.json"
    try:
        denials = auditor.read_anti_graph(Path(anti_graph_path))
    except (OSError, ValueError):
        return _result(request, evidence, (), "rejected", 0, ("anti_graph_unavailable",))
    reasons, excluded = (), ()
    for attempt in range(MAX_RETRIES + 1):
        try:
            draft = analyst.propose(request, evidence, excluded=excluded, direct_only=bool(attempt))
            verdict = auditor.inspect(request, evidence, draft, denials,
                                      attribute_keys=attribute_keys, relation_keys=relation_keys)
        except (ValueError, KeyError, TypeError, AttributeError, RuntimeError):
            return _result(request, evidence, (), "rejected", attempt, reasons + ("internal_audit_error",))
        if verdict.status == "audited":
            return _result(request, evidence, verdict.claims, "audited", attempt, reasons)
        if verdict.status == "gap":
            status = "rejected" if reasons else "gap"
            return _result(request, evidence, (), status, attempt, reasons or verdict.reasons)
        reasons = tuple(dict.fromkeys(reasons + verdict.reasons))
        # Keep malformed values outside the next proposal's membership checks.
        excluded = tuple(c for c in verdict.rejected if isinstance(c, Claim))
    return _result(request, evidence, (), "rejected", MAX_RETRIES, reasons)


def _result(request, snapshot, claims, verdict, retries, reasons):
    indexed = {item.id: item for item in snapshot}
    used = tuple(indexed[eid] for eid in dict.fromkeys(eid for c in claims for eid in c.evidence_ids))
    evidence = [item.as_record() for item in used]
    en = request.language == "EN"
    lines = []
    for c in claims:
        items = [indexed[eid] for eid in c.evidence_ids]
        if c.rule in {TAXONOMY, TAXONOMY_CHAIN}:
            text = f"{c.subject} — {'is a type of' if en else 'je druh'} → {c.value}."
        elif c.rule == PRESENCE_CHAIN:
            text = f"{c.subject} — {'is present in' if en else 'nachádza sa v'} → {c.value}."
        elif c.rule == RELATED_DESCRIPTION:
            text = f"{c.subject}: {c.value}"
        elif c.rule in {"sourced_summary_definition","sourced_overview_context","legacy_overview_context"}:
            labels={"sourced_summary_definition":("Definícia z doloženého zhrnutia: ","Definition from a sourced summary: "),
                    "sourced_overview_context":("Čiastočné vysvetlenie: ","Partial explanation: "),
                    "legacy_overview_context":("Starší uložený opis (zdroj nie je úplne doložený): ","Legacy stored description (source not fully documented): ")}
            text=labels[c.rule][int(en)]+c.value
        elif c.rule in {USER_DEFINITION, USER_DESCRIPTION}:
            subject = c.subject[:1].upper() + c.subject[1:]
            predicate = "sú" if not en and c.predicate=="su" else c.predicate
            label = ("From your saved knowledge (unverified): " if en else
                     "Podľa tvojho uloženého poznatku (neoverené): ")
            text = f"{label}{subject} {predicate} {c.value}."
        elif (request.aspect == ("what", "definition") and c.rule == RELATION
              and definition_relation(c.predicate, c.value, request.language)
              and (not taxonomy_relation(c.predicate) or key(c.value) in {"chemical element", "a chemical element", "chemicky prvok"})):
            subject = c.subject[:1].upper() + c.subject[1:]
            text = f"{subject} is a chemical element." if en else f"{subject} je chemický prvok."
        elif request.aspect in COUNT_LABELS:
            label = COUNT_LABELS[request.aspect][int(en)].capitalize()
            if c.predicate == TYPICAL_ROAD_WHEEL_COUNT:
                subject = c.subject[:1].upper() + c.subject[1:]
                text = (f"{subject}: typically {c.value} road wheels, excluding the spare and any trailer."
                        if en else f"{subject}: bežne {c.value} jazdné kolesá, bez rezervy a prívesu.")
            else:
                text = f"{label} ({c.subject}): {c.value}."
        elif c.rule == RELATION and request.aspect in REFERENCE_PROPERTIES:
            subject = c.subject[:1].upper() + c.subject[1:]
            text = f"{subject} {c.predicate} {c.value}."
        elif c.rule == RELATION and request.aspect in {MATERIAL, PRODUCTS_FROM, USERS_OF, MILK_TYPE, USE, INGREDIENTS}:
            # Keep both ends visible, especially for inverse queries.
            label = c.predicate.replace("_", " ")
            text = f"{c.subject} — {label} → {c.value}."
        else:
            text = items[0].text()
        compact = request.aspect in {("what", "overview"), CONDITIONAL_CAUSE}
        sources = list(dict.fromkeys(value for item in items for name, value in item.sources
                                     if name not in {"evidence", "verification_status", "learned_language", "learning_method", "source_list_size", "alias_name", "alias_evidence", "alias_binding", "legacy_acquisition"}
                                     and (not compact or "url" not in name)))
        sources = ["unknown source" if en and s == "neznámy" else s for s in sources]
        if request.aspect == ("what", "overview") and c.predicate not in {"overview_intro", "zhrnutie", "overview", "definition", "definition_brief", "text"}:
            text = "• " + text
        line = f"{text} [{', '.join(sources)}]" if sources else text
        if line not in lines:
            lines.append(line)
    trace = {
        "language": request.language, "entity": request.entity,
        "aspect": list(request.aspect), "verdict": verdict, "retries": retries,
        "claims": [claim.as_record(f"C{i}") for i, claim in enumerate(claims, 1)],
        "evidence": evidence, "rules_applied": list(dict.fromkeys(c.rule for c in claims)),
        "gaps": list(reasons),
    }
    if verdict!="audited" and "contradictory_evidence" in reasons:
        # Keep conflicting premises visible as diagnostics, never as released claims.
        trace["conflict_evidence"]=[item.as_record() for item in snapshot[:LIMIT]]
    if request.condition is not None:
        trace["condition"] = request.condition
    if request.resolution is not None:
        trace.update(requested_term=request.resolution.requested_term,
                     resolved_entity=request.resolution.resolved_entity,
                     resolution_type=request.resolution.resolution_type)
        if request.resolution.route == "stored_label" and verdict == "audited":
            trace["stored_label"] = request.resolution.matched_label
        if request.resolution.route == "documented_name" and verdict == "audited":
            from .documented_names import lookup
            row = lookup(request.resolution.requested_term, request.language, request.aspect, include_elements=True)
            if row is not None:
                trace["name_evidence"] = row.evidence()
    return lines, trace


def _support_notice(language):
    return ("Support in recorded evidence is not independent verification of truth." if language=="EN" else
            "Opora v uložených podkladoch nie je nezávislé overenie pravdivosti.")


def _describe_audit(trace,language,*,include_notice=True,candidate_predicate=None):
    en=language=="EN"
    details=explain_trace(trace,language,candidate_predicate=candidate_predicate)
    if trace["verdict"]=="audited":
        unknown={"", "unknown", "unknown source", "neznámy"}
        if any(not any(value.strip().casefold() not in unknown for value in item["provenance"].values()) for item in trace["evidence"]):
            details += ("\nSome supporting information is stored in the graph without a recorded source." if en else
                        "\nČasť podkladov mám uloženú v grafe, ale nemám pri nich uvedený zdroj.")
        if candidate_predicate:
            details += ("\nAudited preview: the candidate has not been saved. Evidence support is not independent verification of truth." if en else
                        "\nAuditovaný náhľad: kandidát ešte nie je uložený. Opora v podklade nie je nezávislé overenie pravdivosti.")
        elif include_notice:
            details += "\n" + _support_notice(language)
    return details


def describe_response(result, language):
    """Describe the exact delivered answer, without querying the graph again."""
    en = language == "EN"
    from .presentation import numbered_parts,display_math
    if trace := result.get("audit_trace"):
        candidate = result.get("preview_candidate_predicate") if str(result.get("status","")).upper()=="PENDING_CONFIRMATION" else None
        return display_math(_describe_audit(trace,language,candidate_predicate=candidate))
    if parts := result.get("comparison_audit"):
        numbered = list(numbered_parts(parts))
        details = "\n\n".join(label + ":\n" + (_describe_audit(trace,language,include_notice=False) if trace else
            ("No audited evidence for this part." if en else "Pre túto časť nemám auditovaný podklad."))
            for label,trace in numbered)
        if any(trace and trace["verdict"]=="audited" for _,trace in numbered):
            details += "\n\n" + _support_notice(language)
        return display_math(details)
    if options := result.get("unverified_meaning_sources"):
        heading = ("Unverified article suggestions, not factual evidence; nothing was saved:" if en else
                   "Neoverené návrhy článkov, nie dôkazy tvrdení; nič som neuložil:")
        return "\n".join([heading, *(f"{row['title']} [{row['url']}]" for row in options)])
    if result.get("response_source") == "sirius_local_profile":
        return ("Source: built-in SIRIUS capability description; no web lookup." if en else
                "Zdroj: zabudovaný opis SIRIUS-u; bez webového vyhľadávania.")
    if result.get("response_source") == "local_first_aid_reference":
        article = result.get("article_provenance") or {}
        if article.get("article_title") and article.get("source_url"):
            label = "Source: " if en else "Zdroj: "
            return label + ", ".join(article[key] for key in ("origin", "article_title", "source_url"))
    if result.get("response_source") in {"wikipedia_envoy", "wikipedia_envoy_count"}:
        article = result.get("article_provenance") or {}
        if article.get("article_title") and article.get("source_url"):
            pending = str(result.get("status","")).upper()=="PENDING_CONFIRMATION"
            prefix = (("Candidate source (not saved): " if en else "Zdroj kandidáta (neuložený): ") if pending
                      else ("Source: " if en else "Zdroj: "))
            source = prefix + ", ".join(
                article[key] for key in ("origin", "article_title", "source_url") if article.get(key)
            )
            if result.get("response_source") == "wikipedia_envoy_count" and result.get("count_evidence"):
                source += ("\nEvidence: " if en else "\nPodklad: ") + result["count_evidence"]
            return source
        return ("Source: Wikipedia via Envoy; exact article was not recorded." if en else
                "Zdroj: Wikipédia cez Envoy; presný článok nie je zaznamenaný.")
    return ("Source details are not available for this response." if en else
            "Pri tejto odpovedi nemám uvedený zdroj.")


def quantified_sentence(language, predicate, subject, target):
    """Use exact audited names without inventing their grammatical forms."""
    if language=="EN":
        start={"all_members":"Every", "not_all_members":"Not every", "some_members":"At least one", "no_members":"No"}[predicate]
        return f'{start} member of "{subject}" is a member of "{target}"'
    start={"all_members":"Každý", "not_all_members":"Nie každý", "some_members":"Aspoň jeden", "no_members":"Žiadny"}[predicate]
    verb="nepatrí" if predicate=="no_members" else "patrí"
    return f'{start} člen skupiny „{subject}“ {verb} do skupiny „{target}“'


def explain_trace(trace, language, *, candidate_predicate=None):
    en = language == "EN"
    if trace["verdict"] != "audited":
        if trace["verdict"] == "gap" and trace["gaps"] == ["missing_evidence"]:
            return ("No claim was released because supporting evidence is missing." if en else
                    "Žiadne tvrdenie som neuviedol, pretože chýba podklad.")
        reasons = [
            REASON_NAMES.get(code, ("podklad sa nedal schváliť", "evidence could not be approved"))[int(en)]
            for code in trace["gaps"]
        ]
        prefix = "No claim was released. " if en else "Žiadne tvrdenie som neodovzdal. "
        lines=[prefix + "; ".join(dict.fromkeys(reasons)) + "."]
        if trace.get("conflict_evidence") or trace.get("conflicting_local_records"):
            lines.append("Conflicting records (not released as facts):" if en else "Rozporné podklady (neodovzdané ako fakty):")
            for item in trace.get("conflict_evidence",[]):
                sources=", ".join(dict.fromkeys(item["provenance"].values()))
                lines.append(f"  {item['evidence_id']}: {item['text']} [{sources}]")
            for item in trace.get("conflicting_local_records",[])[:LIMIT]:
                label=("recorded source" if en else "uvedený zdroj") if item["documented"] else ("unknown source" if en else "neznámy zdroj")
                polarity=("negative: " if en else "záporný údaj: ") if item["negated"] else ""
                lines.append(f"  {polarity}{item['value']} [{label}]")
        return "\n".join(lines)
    items = {e["evidence_id"]: e for e in trace["evidence"]}
    lines = [("Audited claims for: " if en else "Skontrolované tvrdenia k pojmu: ") + trace["entity"]]
    if trace.get("stored_label"):
        label = "Stored display name" if en else "Uložený názov"
        lines.append(f"{label}: {trace['stored_label']} → {trace['entity']}")
    if naming := trace.get("name_evidence"):
        label = "Documented alternate name" if en else "Doložený alternatívny názov"
        lines.append(f"{label}: {naming['alternate_name']} → {naming['canonical_name']}"
                     f" [{naming['source_title']}, {naming['source_url']}]")
    if trace.get("condition"):
        if tuple(trace["aspect"]) == PACK_CLASSIFICATION:
            lines.append(("Requested group: " if en else "Overovaná skupina: ") + trace["condition"])
        else:
            condition = trace["condition"]
            if trace.get("aspect")==["what","molecular_atom_count"]:
                condition = {"total":("celkový počet atómov","total atom count"),
                             "formula":("chemický vzorec","chemical formula")}.get(condition,(condition,condition))[int(en)]
            lines.append(("Question condition: " if en else "Časť otázky na vysvetlenie: ") + condition)
    if trace.get("witness"):
        lines.append(("Documented witness: " if en else "Doložený príklad: ") + trace["witness"])
    for claim in trace["claims"]:
        rule_id = claim["rule_id"]
        if rule_id == TAXONOMY_CHAIN and len(claim["evidence_ids"]) == 1:
            rule_id = RELATION
        preview_claim = bool(candidate_predicate and claim["predicate"]==candidate_predicate)
        rule = ("candidate evidence, not saved" if en else "kandidát na uloženie, zatiaľ neuložený") if preview_claim else RULE_NAMES[rule_id][int(en)]
        value = claim["value"]
        if rule_id == "geometry_dimension_distinction":
            value = f"{claim['subject']} ≠ {value}"
        if trace.get("aspect") == ["check", "material_classification"]:
            verb = ("is not a" if en else "nepatr\u00ed do skupiny") if claim["predicate"] == "not_is_a" else ("is a" if en else "patr\u00ed do skupiny")
            value = f"{claim['subject']} {verb} {value}"
        if trace.get("aspect") == ["what", "geometry_reference"]:
            from .geometry_reference import _LABELS
            value = f"{claim['subject']} — {_LABELS[claim['predicate']][int(en)]}: {value}"
        if rule_id == "documented_chemical_identity_comparison":
            operator = "=" if claim["predicate"] == "same_chemical_identity" else "≠"
            value = f"{claim['subject']} {operator} {value}"
        if rule_id == "scoped_component_percent":
            basis = trace.get("quantity_basis")
            label = (("volume percentage" if basis == "volume" else "mass percentage") if en else
                     ("objemový podiel" if basis == "volume" else "hmotnostný podiel"))
            value = f"{claim['subject']} - {trace.get('condition')}, {label}: {value} %"
        if rule_id == "structured_reference":
            label = {
                "atom_counts_in_molecule": ("atómy v molekule", "atoms per molecule"),
                "atom_count_per_molecule": ("počet atómov v jednej molekule", "atom count per molecule"),
                "atom_counts_in_formula_unit": ("atómy vo vzorcovej jednotke", "atoms per formula unit"),
                "atom_count_per_formula_unit": ("počet atómov vo vzorcovej jednotke", "atom count per formula unit"),
                "atom_counts_in_formula": ("atómy v zapísanom vzorci", "atoms in the written formula"),
                "atom_count_per_formula": ("počet atómov v zapísanom vzorci", "atom count in the written formula"),
                "molecular_formula": ("molekulový vzorec", "molecular formula"),
                "formula_unit": ("vzorec jednotky", "formula unit"),
                "chemical_formula": ("chemický vzorec", "chemical formula"),
                "neutral_atom_electron_count": ("elektróny v neutrálnom atóme", "electrons per neutral atom"),
                "atomic_number": ("protónové číslo", "atomic number"),
                "nitrogen_volume_percent": ("objemový podiel dusíka (%)", "nitrogen volume percentage (%)"),
                "different_chemical_identity": ("nie je totožný s", "is not identical to"),
            }[claim["predicate"]][int(en)]
            value=f"{claim['subject']} — {label}: {value}"
        if rule_id == "quantified_membership":
            value = quantified_sentence(language,claim["predicate"],claim["subject"],value)
        if rule_id.startswith("measurement_"):
            verb = ("used to measure" if en else "slúži na meranie") if claim["predicate"]=="measurement_purpose" else ("measures" if en else "meria")
            value = f"{claim['subject']} - {verb} → {value}"
        if rule_id == PRESENCE_CHAIN:
            verb = "is present in" if en else "nachádza sa v"
            value = f"{claim['subject']} — {verb} → {value}"
        lines.append(f"{claim['claim_id']}: {value} ({rule})")
        for eid in claim["evidence_ids"]:
            evidence = items[eid]
            provenance = evidence["provenance"]
            sources = ["unknown source" if en and s == "neznámy" else s
                       for s in dict.fromkeys(v for k,v in provenance.items()
                                             if k not in {"evidence","verification_status","learned_language","learning_method","source_list_size","alias_name","alias_evidence","alias_binding"})]
            lines.append(f"  {eid}: {evidence['text']} [{', '.join(sources)}]")
            if (provenance.get("verification_status") == "supported_by_stored_source" or
                    (rule_id == "measurement_inherited" and evidence.get("relation",{}).get("relation")=="measurement_scope_all_subtypes")) and provenance.get("evidence"):
                label = ("Excerpt from candidate source" if en else "Veta zo zdroja kandidáta") if preview_claim else ("Excerpt from stored source" if en else "Veta z uloženého zdroja")
                lines.append(f"    {label}: {provenance['evidence']}")
            if provenance.get("alias_binding") and provenance.get("alias_evidence"):
                label = "Name binding evidence" if en else "Podklad priradenia názvu"
                lines.append(f"    {label} ({provenance['alias_name']}): {provenance['alias_evidence']}")
    if trace.get("conflicting_local_records"):
        lines.append("Older conflicting records not used:" if en else "Staršie rozporné údaje nepoužité:")
        for item in trace["conflicting_local_records"][:LIMIT]:
            label=("recorded source" if en else "uvedený zdroj") if item["documented"] else ("unknown source" if en else "neznámy zdroj")
            lines.append(f"  {item['value']} [{label}]")
    return "\n".join(lines)
