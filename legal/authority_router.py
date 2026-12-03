"""Authority and forum routing strictly grounded in retrieved corpus evidence."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List

from rag.retriever import RetrievedClause

_AUTHORITY_PATTERNS = [
    re.compile(
        r"\b((?:District|State|National)\s+Consumer\s+Disputes?\s+Redressal\s+(?:Commission|Forum))\b",
        re.I,
    ),
    re.compile(
        r"\b(Central\s+Consumer\s+Protection\s+Authority|CCPA|National\s+Consumer\s+Helpline)\b",
        re.I,
    ),
    re.compile(
        r"\b(Rent\s+(?:Authority|Controller|Tribunal|Court)|Housing\s+Board)\b",
        re.I,
    ),
    re.compile(
        r"\b(Student\s+Grievance\s+Redressal\s+Committee|SGRC|Ombudsperson|University\s+Grants\s+Commission|UGC)\b",
        re.I,
    ),
    re.compile(
        r"\b(Internal\s+Complaints?\s+Committee|ICC|Human\s+Resources|HR\s+Department|"
        r"Labour\s+Commissioner|Industrial\s+Tribunal|Grievance\s+Officer)\b",
        re.I,
    ),
]


@dataclass
class AuthorityRoutingResult:
    """Authorities explicitly supported by retrieved clauses without fabricating contact details."""

    authorities: List[str] = field(default_factory=list)
    supported_by_corpus: bool = False
    verification_note: str = ""


def route_authorities(clauses: List[RetrievedClause]) -> AuthorityRoutingResult:
    """Extract only authority/forum names actually present in retrieved clauses."""
    found: List[str] = []
    for clause in clauses:
        for pat in _AUTHORITY_PATTERNS:
            for match in pat.finditer(clause.text):
                name = " ".join(match.group(1).split())
                if name and not any(existing.lower() == name.lower() for existing in found):
                    found.append(name)

    if found:
        return AuthorityRoutingResult(
            authorities=found,
            supported_by_corpus=True,
            verification_note=(
                "Only authorities explicitly named in the retrieved source documents are listed. "
                "Verify current official contact addresses, portals, and filing fees externally."
            ),
        )

    return AuthorityRoutingResult(
        authorities=[],
        supported_by_corpus=False,
        verification_note=(
            "The retrieved clauses do not name a specific external authority, portal, or contact address. "
            "Please confirm the appropriate official authority/ombudsperson for your jurisdiction."
        ),
    )
