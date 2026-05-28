"""Pydantic v2 schemas for REDLINE MCP server."""

from typing import Optional
from enum import Enum
from pydantic import BaseModel, Field


class ClientRole(str, Enum):
    BUYER = "buyer"
    SELLER = "seller"
    LICENSEE = "licensee"
    LICENSOR = "licensor"
    LENDER = "lender"
    BORROWER = "borrower"
    EMPLOYER = "employer"
    EMPLOYEE = "employee"
    SERVICE_PROVIDER = "service_provider"
    CLIENT = "client"


class RedlineAggressiveness(str, Enum):
    CONSERVATIVE = "conservative"
    BALANCED = "balanced"
    AGGRESSIVE = "aggressive"


class TermType(str, Enum):
    PARTIES = "parties"
    EFFECTIVE_DATE = "effective_date"
    TERM_LENGTH = "term_length"
    PAYMENT = "payment"
    TERMINATION = "termination"
    GOVERNING_LAW = "governing_law"
    INDEMNIFICATION = "indemnification"
    IP_ASSIGNMENT = "ip_assignment"
    CONFIDENTIALITY = "confidentiality"
    NON_COMPETE = "non_compete"
    ALL = "all"


class ComplianceFramework(str, Enum):
    HIPAA = "HIPAA"
    GDPR = "GDPR"
    CCPA = "CCPA"
    SOC2 = "SOC2"
    PCI_DSS = "PCI_DSS"
    FERPA = "FERPA"
    SOX = "SOX"


class SummaryDepth(str, Enum):
    ONE_PARAGRAPH = "one_paragraph"
    SECTION_BY_SECTION = "section_by_section"
    DETAILED_MEMO = "detailed_memo"


class Severity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ChangeType(str, Enum):
    ADDED = "added"
    REMOVED = "removed"
    MODIFIED = "modified"


class ComplianceStatus(str, Enum):
    COMPLIANT = "compliant"
    GAPS_PRESENT = "gaps_present"
    NON_COMPLIANT = "non_compliant"


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Recommendation(str, Enum):
    REDACT = "redact"
    WITHHOLD = "withhold"
    PROCEED_WITH_CONSENT = "proceed_with_consent"


# Input Schemas

class RedlineContractInput(BaseModel):
    """Input schema for redline_contract tool."""
    contract_text: str = Field(description="Full text of the contract to redline")
    client_role: ClientRole = Field(description="Which side the firm represents")
    jurisdiction: Optional[str] = Field(default=None, description="Primary jurisdiction (e.g. Delaware, California, New York)")
    redline_aggressiveness: RedlineAggressiveness = Field(default=RedlineAggressiveness.BALANCED)


class ExtractTermsInput(BaseModel):
    """Input schema for extract_terms tool."""
    contract_text: str = Field(description="Full text of the contract")
    term_types: list[TermType] = Field(default=[TermType.ALL])


class CheckComplianceInput(BaseModel):
    """Input schema for check_compliance tool."""
    contract_text: str = Field(description="Full text of the contract")
    framework: ComplianceFramework = Field(description="Compliance framework to check against")


class SummarizeChangesInput(BaseModel):
    """Input schema for summarize_changes tool."""
    before_text: str = Field(description="Original contract text")
    after_text: str = Field(description="Modified contract text")
    summary_depth: SummaryDepth = Field(default=SummaryDepth.SECTION_BY_SECTION)


class FlagPrivilegeRisksInput(BaseModel):
    """Input schema for flag_privilege_risks tool."""
    document_text: str = Field(description="Document text to scan for privilege risks")
    intended_recipients: list[str] = Field(description="Who the doc will be shared with (e.g. opposing_counsel, third_party_vendor, client_email)")


# Output Schemas

class Redline(BaseModel):
    """Individual redline suggestion."""
    clause_type: str
    original_text: str
    suggested_text: str
    rationale: str
    severity: Severity


class RedlineContractOutput(BaseModel):
    """Output schema for redline_contract tool."""
    redlines: list[Redline]
    summary: str
    human_review_required: bool = True


class ExtractTermsOutput(BaseModel):
    """Output schema for extract_terms tool."""
    extracted: dict[str, Optional[str]]
    confidence_scores: dict[str, float]


class ComplianceFinding(BaseModel):
    """Individual compliance finding."""
    clause_quote: str
    framework_section: str
    status: ComplianceStatus
    gap_description: Optional[str] = None


class CheckComplianceOutput(BaseModel):
    """Output schema for check_compliance tool."""
    framework: ComplianceFramework
    overall_status: ComplianceStatus
    findings: list[ComplianceFinding]
    remediation_suggestions: list[str]


class MaterialChange(BaseModel):
    """Individual material change between contract versions."""
    section: str
    change_type: ChangeType
    before_excerpt: str
    after_excerpt: str
    impact: str


class SummarizeChangesOutput(BaseModel):
    """Output schema for summarize_changes tool."""
    summary: str
    material_changes: list[MaterialChange]
    non_material_changes_count: int


class PrivilegeFlag(BaseModel):
    """Individual privilege risk flag."""
    excerpt: str
    risk_type: str
    recommendation: Recommendation


class FlagPrivilegeRisksOutput(BaseModel):
    """Output schema for flag_privilege_risks tool."""
    risk_level: RiskLevel
    flags: list[PrivilegeFlag]
    human_review_required: bool = True
