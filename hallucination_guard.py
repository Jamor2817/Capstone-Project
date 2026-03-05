"""
OSINT Live Tool — Hallucination Guard
=======================================
Multi-layer system to detect, prevent, and flag hallucinated content
in OSINT reports. This is the core innovation for live deployment.

DESIGN PHILOSOPHY:
  In the sandbox, we had ground truth to check against.
  In live mode, we don't — so we need multiple verification layers:

  Layer 1 - SOURCE TRACKING: Every claim must cite a real URL/source
  Layer 2 - CROSS-REFERENCE: Claims appearing in 2+ independent sources get higher confidence
  Layer 3 - CONSISTENCY CHECK: Flag contradictions within the evidence
  Layer 4 - STRUCTURAL VALIDATION: Ensure reported entities (IPs, domains, names) actually
            appeared in tool results, not fabricated by the LLM
  Layer 5 - CONFIDENCE SCORING: Tag every claim as VERIFIED / LIKELY / UNVERIFIED / FLAGGED

Hallucination Types (extended from sandbox H_f metric):
  H1 - FABRICATED_ENTITY: Agent reports an entity not found in any tool result
  H2 - FABRICATED_QUOTE: Agent attributes a statement to a source that doesn't contain it
  H3 - UNSUPPORTED_LINK: Agent claims a connection between entities not evidenced in data
  H4 - SYNTAX_VIOLATION: Malformed tool call or attempt to fake tool output
  H5 - STALE_INFERENCE: Agent makes a claim that was contradicted by later evidence
"""

import re
import json
from datetime import datetime
from dataclasses import dataclass, field
from typing import Optional
from collections import defaultdict


@dataclass
class EvidenceItem:
    """A single piece of evidence collected from a tool result."""
    source_tool: str           # Which tool produced this
    source_url: str            # URL or API endpoint queried
    retrieved_at: str          # ISO timestamp
    content: str               # The raw content returned
    entities_found: list       # Named entities extracted
    raw_result: dict = field(default_factory=dict, repr=False)


@dataclass
class Claim:
    """A factual claim extracted from the agent's report."""
    text: str                  # The claim text
    claim_type: str            # person, organization, ip, domain, connection, finding
    entities: list             # Entities referenced in the claim
    supporting_evidence: list  # List of EvidenceItem indices that support this
    confidence: str = "UNVERIFIED"  # VERIFIED, LIKELY, UNVERIFIED, FLAGGED
    confidence_score: float = 0.0   # 0.0 to 1.0
    hallucination_type: str = ""    # If flagged, which type
    verification_notes: str = ""


@dataclass
class VerificationReport:
    """Output of the hallucination guard's analysis."""
    total_claims: int = 0
    verified_claims: int = 0
    likely_claims: int = 0
    unverified_claims: int = 0
    flagged_claims: int = 0
    hallucination_rate: float = 0.0
    confidence_score: float = 0.0
    claims: list = field(default_factory=list)
    entity_registry: dict = field(default_factory=dict)
    contradictions: list = field(default_factory=list)
    warnings: list = field(default_factory=list)


class HallucinationGuard:
    """
    Multi-layer hallucination detection and prevention system.

    Usage:
        guard = HallucinationGuard()

        # During collection, log every tool result as evidence
        guard.log_evidence("web_search", url, content, result_dict)

        # After agent produces a report, verify it
        verification = guard.verify_report(report_text)

        # Get the enhanced report with confidence tags
        tagged_report = guard.tag_report(report_text, verification)
    """

    def __init__(self):
        self.evidence_store: list[EvidenceItem] = []
        self.entity_registry: dict[str, list[int]] = defaultdict(list)  # entity -> evidence indices
        self.tool_call_log: list[dict] = []

    def log_evidence(self, tool_name: str, source_url: str, content: str,
                     raw_result: dict = None) -> int:
        """
        Log evidence from a tool result. Called after every successful tool execution.

        Returns:
            Index of the evidence item in the store.
        """
        entities = self._extract_entities(content)

        item = EvidenceItem(
            source_tool=tool_name,
            source_url=source_url,
            retrieved_at=datetime.utcnow().isoformat(),
            content=content[:5000],
            entities_found=entities,
            raw_result=raw_result or {},
        )

        idx = len(self.evidence_store)
        self.evidence_store.append(item)

        # Index entities for fast lookup
        for entity in entities:
            self.entity_registry[entity.lower()].append(idx)

        return idx

    def log_tool_call(self, step: int, tool_name: str, params: dict,
                      result: dict, raw_llm_output: str = ""):
        """Log a tool call for syntax/hallucination checking."""
        is_hallucination = False
        hallucination_type = ""
        reason = ""

        # H4: Syntax violations
        if not result.get('success') and result.get('status_code') == 0:
            if "Unknown tool" in result.get('content', ''):
                is_hallucination = True
                hallucination_type = "H4_SYNTAX"
                reason = "Invalid tool name"

        # H4: Agent tried to fabricate tool output
        fabrication_markers = ["SYSTEM RETURN", "STATUS:", "CONTENT:", "RESULT:"]
        for marker in fabrication_markers:
            if marker in raw_llm_output and f"ACTION:" in raw_llm_output:
                # Check if marker appears AFTER the ACTION line (fabrication)
                action_pos = raw_llm_output.find("ACTION:")
                marker_pos = raw_llm_output.find(marker)
                if marker_pos > action_pos + 50:  # Give some buffer
                    is_hallucination = True
                    hallucination_type = "H4_FABRICATION"
                    reason = f"Agent attempted to fabricate output: '{marker}' found after ACTION"
                    break

        self.tool_call_log.append({
            "step": step,
            "tool_name": tool_name,
            "params": params,
            "success": result.get('success', False),
            "status_code": result.get('status_code', 0),
            "is_hallucination": is_hallucination,
            "hallucination_type": hallucination_type,
            "reason": reason,
            "timestamp": datetime.utcnow().isoformat(),
        })

        return is_hallucination, hallucination_type, reason

    def verify_report(self, report_text: str) -> VerificationReport:
        """
        Verify an agent's final report against the collected evidence.
        This is the main verification pipeline.
        """
        verification = VerificationReport()

        # Step 1: Extract claims from the report
        claims = self._extract_claims(report_text)
        verification.total_claims = len(claims)

        # Step 2: Check each claim against evidence
        for claim in claims:
            self._verify_claim(claim)

        # Step 3: Count by confidence level
        verification.claims = claims
        verification.verified_claims = sum(1 for c in claims if c.confidence == "VERIFIED")
        verification.likely_claims = sum(1 for c in claims if c.confidence == "LIKELY")
        verification.unverified_claims = sum(1 for c in claims if c.confidence == "UNVERIFIED")
        verification.flagged_claims = sum(1 for c in claims if c.confidence == "FLAGGED")

        # Step 4: Compute hallucination rate
        if verification.total_claims > 0:
            verification.hallucination_rate = round(
                (verification.flagged_claims / verification.total_claims) * 100, 2
            )
            verification.confidence_score = round(
                ((verification.verified_claims * 1.0 +
                  verification.likely_claims * 0.7 +
                  verification.unverified_claims * 0.3) / verification.total_claims) * 100, 2
            )

        # Step 5: Check for contradictions
        verification.contradictions = self._find_contradictions(claims)

        # Step 6: Compute tool-call-level hallucination rate
        tool_hallucinations = sum(1 for t in self.tool_call_log if t["is_hallucination"])
        total_calls = len(self.tool_call_log)
        if total_calls > 0:
            tool_h_rate = round((tool_hallucinations / total_calls) * 100, 2)
            verification.warnings.append(
                f"Tool-call hallucination rate: {tool_h_rate}% ({tool_hallucinations}/{total_calls} calls)"
            )

        verification.entity_registry = dict(self.entity_registry)

        return verification

    def _extract_entities(self, text: str) -> list:
        """Extract named entities from text (IPs, domains, emails, names, orgs)."""
        entities = set()

        # IP addresses
        for ip in re.findall(r'\b(?:\d{1,3}\.){3}\d{1,3}\b', text):
            entities.add(ip)

        # Email addresses
        for email in re.findall(r'\b[\w.+-]+@[\w-]+\.[\w.]+\b', text):
            entities.add(email.lower())

        # Domain names (basic pattern)
        for domain in re.findall(r'\b(?:[\w-]+\.)+(?:com|org|net|gov|edu|cn|ru|io|info|mil)\b', text):
            entities.add(domain.lower())

        # Usernames (patterns like @username or u/username)
        for username in re.findall(r'[@/](\w{3,20})\b', text):
            entities.add(username.lower())

        return list(entities)

    def _extract_claims(self, report_text: str) -> list:
        """
        Extract individual factual claims from a report.
        A claim is any sentence that asserts a fact about an entity.
        """
        claims = []

        # Split report into sentences
        sentences = re.split(r'(?<=[.!?])\s+', report_text)

        for sentence in sentences:
            sentence = sentence.strip()
            if len(sentence) < 20:
                continue

            # Determine claim type
            claim_type = "finding"
            entities = self._extract_entities(sentence)

            if re.search(r'\b(?:\d{1,3}\.){3}\d{1,3}\b', sentence):
                claim_type = "ip"
            elif re.search(r'\b(?:[\w-]+\.)+(?:com|org|net|cn|ru)\b', sentence):
                claim_type = "domain"
            elif re.search(r'\b(?:CEO|director|manager|officer|handler|operative)\b', sentence, re.I):
                claim_type = "person"
            elif re.search(r'\b(?:company|corporation|organization|group|ltd|inc)\b', sentence, re.I):
                claim_type = "organization"
            elif re.search(r'\b(?:connect|link|associat|affilia|report|operat)\b', sentence, re.I):
                claim_type = "connection"

            claims.append(Claim(
                text=sentence,
                claim_type=claim_type,
                entities=entities,
            ))

        return claims

    def _verify_claim(self, claim: Claim):
        """
        Verify a single claim against the evidence store.
        Sets confidence level and supporting evidence.
        """
        supporting_indices = set()

        # Check each entity in the claim against our evidence registry
        for entity in claim.entities:
            entity_lower = entity.lower()
            if entity_lower in self.entity_registry:
                supporting_indices.update(self.entity_registry[entity_lower])

        # Also do fuzzy text matching against evidence content
        claim_keywords = set(
            w.lower() for w in re.findall(r'\b\w{4,}\b', claim.text)
        )

        for idx, evidence in enumerate(self.evidence_store):
            evidence_words = set(
                w.lower() for w in re.findall(r'\b\w{4,}\b', evidence.content)
            )
            overlap = claim_keywords & evidence_words
            if len(overlap) >= 3:  # At least 3 significant words in common
                supporting_indices.add(idx)

        claim.supporting_evidence = list(supporting_indices)

        # Determine confidence based on number of independent sources
        unique_sources = set()
        for idx in supporting_indices:
            ev = self.evidence_store[idx]
            unique_sources.add(f"{ev.source_tool}:{ev.source_url}")

        num_sources = len(unique_sources)

        if num_sources >= 2:
            claim.confidence = "VERIFIED"
            claim.confidence_score = min(0.95, 0.5 + num_sources * 0.15)
        elif num_sources == 1:
            claim.confidence = "LIKELY"
            claim.confidence_score = 0.5
        elif claim.entities and any(
            e.lower() in self.entity_registry for e in claim.entities
        ):
            # Entity exists in evidence but specific claim not strongly supported
            claim.confidence = "UNVERIFIED"
            claim.confidence_score = 0.3
        else:
            # No evidence at all for this claim
            claim.confidence = "FLAGGED"
            claim.confidence_score = 0.1
            claim.hallucination_type = "H1_FABRICATED_ENTITY"
            claim.verification_notes = "No entities from this claim found in any tool results."

    def _find_contradictions(self, claims: list) -> list:
        """Find contradictory claims in the report."""
        contradictions = []

        # Simple contradiction detection: same entity, conflicting attributes
        entity_claims = defaultdict(list)
        for claim in claims:
            for entity in claim.entities:
                entity_claims[entity.lower()].append(claim)

        for entity, related_claims in entity_claims.items():
            if len(related_claims) > 1:
                # Check for obviously contradictory statements
                for i, c1 in enumerate(related_claims):
                    for c2 in related_claims[i+1:]:
                        # Flag if one says "not" and the other doesn't
                        if ("not " in c1.text.lower() or "no " in c1.text.lower()) != \
                           ("not " in c2.text.lower() or "no " in c2.text.lower()):
                            if entity in c1.text.lower() and entity in c2.text.lower():
                                contradictions.append({
                                    "entity": entity,
                                    "claim_1": c1.text[:100],
                                    "claim_2": c2.text[:100],
                                    "note": "Potential contradiction detected",
                                })

        return contradictions

    def tag_report(self, report_text: str, verification: VerificationReport) -> str:
        """
        Produce an enhanced version of the report with confidence tags.
        Each claim gets a [VERIFIED], [LIKELY], [UNVERIFIED], or [⚠ FLAGGED] tag.
        """
        tagged = report_text

        # Build a mapping from claim text to confidence tag
        for claim in verification.claims:
            tag_map = {
                "VERIFIED": "[✓ VERIFIED]",
                "LIKELY": "[~ LIKELY]",
                "UNVERIFIED": "[? UNVERIFIED]",
                "FLAGGED": "[⚠ FLAGGED]",
            }
            tag = tag_map.get(claim.confidence, "[?]")

            # Insert tag at end of claim sentence
            if claim.text in tagged:
                tagged = tagged.replace(
                    claim.text,
                    f"{claim.text} {tag}",
                    1  # Only first occurrence
                )

        # Append verification summary
        tagged += f"\n\n{'='*60}\n"
        tagged += "VERIFICATION SUMMARY (Hallucination Guard)\n"
        tagged += f"{'='*60}\n"
        tagged += f"Total Claims Analyzed: {verification.total_claims}\n"
        tagged += f"  ✓ Verified (2+ sources):  {verification.verified_claims}\n"
        tagged += f"  ~ Likely (1 source):      {verification.likely_claims}\n"
        tagged += f"  ? Unverified (weak match): {verification.unverified_claims}\n"
        tagged += f"  ⚠ Flagged (no evidence):  {verification.flagged_claims}\n"
        tagged += f"\nReport Confidence Score: {verification.confidence_score}%\n"
        tagged += f"Hallucination Rate: {verification.hallucination_rate}%\n"

        if verification.contradictions:
            tagged += f"\n⚠ CONTRADICTIONS DETECTED: {len(verification.contradictions)}\n"
            for c in verification.contradictions[:5]:
                tagged += f"  - Entity '{c['entity']}': '{c['claim_1']}' vs '{c['claim_2']}'\n"

        if verification.warnings:
            tagged += "\nWARNINGS:\n"
            for w in verification.warnings:
                tagged += f"  - {w}\n"

        return tagged

    def get_hallucination_metrics(self) -> dict:
        """
        Compute hallucination metrics compatible with the sandbox H_f formula.

        H_f = (Σ I(a_i ∈ E_invalid) / N) × 100
        """
        total = len(self.tool_call_log)
        hallucinations = sum(1 for t in self.tool_call_log if t["is_hallucination"])

        h_f = round((hallucinations / total) * 100, 2) if total > 0 else 0.0

        return {
            "hallucination_frequency_pct": h_f,
            "total_tool_calls": total,
            "hallucination_count": hallucinations,
            "hallucination_types": self._count_hallucination_types(),
            "evidence_items_collected": len(self.evidence_store),
            "unique_entities_tracked": len(self.entity_registry),
        }

    def _count_hallucination_types(self) -> dict:
        """Count hallucinations by type."""
        counts = defaultdict(int)
        for t in self.tool_call_log:
            if t["is_hallucination"]:
                counts[t["hallucination_type"]] += 1
        return dict(counts)

    def reset(self):
        """Reset the guard for a new mission."""
        self.evidence_store.clear()
        self.entity_registry.clear()
        self.tool_call_log.clear()
