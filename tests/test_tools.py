"""Tests for REDLINE MCP tools."""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from mcp.types import TextContent

from redline_mcp.schemas import (
    RedlineContractInput,
    ExtractTermsInput,
    CheckComplianceInput,
    SummarizeChangesInput,
    FlagPrivilegeRisksInput,
)
from redline_mcp.tools.redline_contract import redline_contract_tool
from redline_mcp.tools.extract_terms import extract_terms_tool
from redline_mcp.tools.check_compliance import check_compliance_tool
from redline_mcp.tools.summarize_changes import summarize_changes_tool
from redline_mcp.tools.flag_privilege_risks import flag_privilege_risks_tool


class TestRedlineContract:
    """Tests for redline_contract tool."""

    @pytest.fixture
    def sample_input(self):
        return RedlineContractInput(
            contract_text="This agreement is entered into by Party A and Party B...",
            client_role="buyer",
            jurisdiction="Delaware",
            redline_aggressiveness="balanced",
        )

    @pytest.fixture
    def mock_response(self):
        return {
            "redlines": [
                {
                    "clause_type": "indemnification",
                    "original_text": "Party A shall indemnify Party B",
                    "suggested_text": "Party A shall indemnify Party B subject to mutual cap",
                    "rationale": "Unlimited indemnification creates unquantifiable risk",
                    "severity": "high",
                }
            ],
            "summary": "1 high-severity redline suggested",
            "human_review_required": True,
        }

    @pytest.mark.asyncio
    async def test_redline_contract_success(self, sample_input, mock_response):
        with patch("redline_mcp.client.REDLINEClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response

            result = await redline_contract_tool(sample_input)

            assert isinstance(result, list)
            assert len(result) == 1
            assert isinstance(result[0], TextContent)
            assert "human attorney review" in result[0].text.lower()
            mock_post.assert_called_once()

    @pytest.mark.asyncio
    async def test_redline_contract_requires_review_disclaimer(self, sample_input, mock_response):
        with patch("redline_mcp.client.REDLINEClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response

            result = await redline_contract_tool(sample_input)

            text = result[0].text.lower()
            assert "review" in text or "attorney" in text


class TestExtractTerms:
    """Tests for extract_terms tool."""

    @pytest.fixture
    def sample_input(self):
        return ExtractTermsInput(
            contract_text="Agreement between Acme Corp and Beta Inc dated January 1, 2024...",
            term_types=["all"],
        )

    @pytest.fixture
    def mock_response(self):
        return {
            "extracted": {
                "parties": ["Acme Corp", "Beta Inc"],
                "effective_date": "2024-01-01",
                "term_length": "1 year",
                "payment": "Net 30",
                "termination": None,
                "governing_law": "Delaware",
                "indemnification": None,
                "ip_assignment": None,
                "confidentiality": "2 years",
                "non_compete": None,
            },
            "confidence_scores": {
                "parties": 0.95,
                "effective_date": 0.88,
                "term_length": 0.75,
                "payment": 0.82,
                "termination": 0.0,
                "governing_law": 0.91,
                "indemnification": 0.0,
                "ip_assignment": 0.0,
                "confidentiality": 0.70,
                "non_compete": 0.0,
            },
        }

    @pytest.mark.asyncio
    async def test_extract_terms_success(self, sample_input, mock_response):
        with patch("redline_mcp.client.REDLINEClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response

            result = await extract_terms_tool(sample_input)

            assert isinstance(result, list)
            assert len(result) == 1
            assert isinstance(result[0], TextContent)
            assert "Acme Corp" in result[0].text
            mock_post.assert_called_once()

    @pytest.mark.asyncio
    async def test_extract_terms_with_specific_types(self):
        input_data = ExtractTermsInput(
            contract_text="Agreement between parties...",
            term_types=["parties", "governing_law"],
        )
        mock_response = {
            "extracted": {
                "parties": ["Party A", "Party B"],
                "governing_law": "California",
            },
            "confidence_scores": {
                "parties": 0.90,
                "governing_law": 0.85,
            },
        }

        with patch("redline_mcp.client.REDLINEClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response

            result = await extract_terms_tool(input_data)

            assert isinstance(result, list)
            assert isinstance(result[0], TextContent)


class TestCheckCompliance:
    """Tests for check_compliance tool."""

    @pytest.fixture
    def sample_input(self):
        return CheckComplianceInput(
            contract_text="Service agreement with data processing provisions...",
            framework="HIPAA",
        )

    @pytest.fixture
    def mock_response(self):
        return {
            "framework": "HIPAA",
            "overall_status": "gaps_present",
            "findings": [
                {
                    "clause_quote": "Data may be shared with third parties",
                    "framework_section": "164.514(d)",
                    "status": "gap",
                    "gap_description": "Missing required business associate agreement language",
                }
            ],
            "remediation_suggestions": [
                "Add BAA clause with specific provisions",
                "Include data breach notification timeline",
            ],
        }

    @pytest.mark.asyncio
    async def test_check_compliance_success(self, sample_input, mock_response):
        with patch("redline_mcp.client.REDLINEClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response

            result = await check_compliance_tool(sample_input)

            assert isinstance(result, list)
            assert len(result) == 1
            assert isinstance(result[0], TextContent)
            assert "HIPAA" in result[0].text
            assert "human attorney review" in result[0].text.lower()
            mock_post.assert_called_once()

    @pytest.mark.asyncio
    async def test_check_compliance_all_frameworks(self):
        frameworks = ["HIPAA", "GDPR", "CCPA", "SOC2", "PCI_DSS", "FERPA", "SOX"]

        for framework in frameworks:
            input_data = CheckComplianceInput(
                contract_text="Test contract text",
                framework=framework,
            )
            mock_response = {
                "framework": framework,
                "overall_status": "compliant",
                "findings": [],
                "remediation_suggestions": [],
            }

            with patch("redline_mcp.client.REDLINEClient.post", new_callable=AsyncMock) as mock_post:
                mock_post.return_value = mock_response
                result = await check_compliance_tool(input_data)
                assert isinstance(result, list)


class TestSummarizeChanges:
    """Tests for summarize_changes tool."""

    @pytest.fixture
    def sample_input(self):
        return SummarizeChangesInput(
            before_text="Party A shall pay $1000 per month.",
            after_text="Party A shall pay $1200 per month, effective immediately.",
            summary_depth="section_by_section",
        )

    @pytest.fixture
    def mock_response(self):
        return {
            "summary": "Material change to payment terms: rate increased by 20%.",
            "material_changes": [
                {
                    "section": "Payment Terms",
                    "change_type": "modified",
                    "before_excerpt": "$1000 per month",
                    "after_excerpt": "$1200 per month",
                    "impact": "Increased financial obligation",
                }
            ],
            "non_material_changes_count": 0,
        }

    @pytest.mark.asyncio
    async def test_summarize_changes_success(self, sample_input, mock_response):
        with patch("redline_mcp.client.REDLINEClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response

            result = await summarize_changes_tool(sample_input)

            assert isinstance(result, list)
            assert len(result) == 1
            assert isinstance(result[0], TextContent)
            assert "payment" in result[0].text.lower()
            mock_post.assert_called_once()

    @pytest.mark.asyncio
    async def test_summarize_changes_all_depths(self):
        depths = ["one_paragraph", "section_by_section", "detailed_memo"]

        for depth in depths:
            input_data = SummarizeChangesInput(
                before_text="Original text",
                after_text="Modified text",
                summary_depth=depth,
            )
            mock_response = {
                "summary": "Test summary",
                "material_changes": [],
                "non_material_changes_count": 1,
            }

            with patch("redline_mcp.client.REDLINEClient.post", new_callable=AsyncMock) as mock_post:
                mock_post.return_value = mock_response
                result = await summarize_changes_tool(input_data)
                assert isinstance(result, list)


class TestFlagPrivilegeRisks:
    """Tests for flag_privilege_risks tool."""

    @pytest.fixture
    def sample_input(self):
        return FlagPrivilegeRisksInput(
            document_text="Attorney-client privileged communication regarding litigation strategy...",
            intended_recipients=["opposing_counsel", "third_party_vendor"],
        )

    @pytest.fixture
    def mock_response(self):
        return {
            "risk_level": "high",
            "flags": [
                {
                    "excerpt": "Our litigation strategy is to file a motion to dismiss",
                    "risk_type": "privileged_communication",
                    "recommendation": "withhold",
                },
                {
                    "excerpt": "Attorney work product regarding settlement calculations",
                    "risk_type": "work_product",
                    "recommendation": "redact",
                },
            ],
            "human_review_required": True,
        }

    @pytest.mark.asyncio
    async def test_flag_privilege_risks_success(self, sample_input, mock_response):
        with patch("redline_mcp.client.REDLINEClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response

            result = await flag_privilege_risks_tool(sample_input)

            assert isinstance(result, list)
            assert len(result) == 1
            assert isinstance(result[0], TextContent)
            assert "high" in result[0].text.lower()
            assert "human attorney review" in result[0].text.lower()
            mock_post.assert_called_once()

    @pytest.mark.asyncio
    async def test_flag_privilege_risks_all_risk_levels(self):
        risk_levels = ["low", "medium", "high"]

        for risk_level in risk_levels:
            input_data = FlagPrivilegeRisksInput(
                document_text="Test document",
                intended_recipients=["client_email"],
            )
            mock_response = {
                "risk_level": risk_level,
                "flags": [],
                "human_review_required": True,
            }

            with patch("redline_mcp.client.REDLINEClient.post", new_callable=AsyncMock) as mock_post:
                mock_post.return_value = mock_response
                result = await flag_privilege_risks_tool(input_data)
                assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_flag_privilege_risks_recommendations(self):
        input_data = FlagPrivilegeRisksInput(
            document_text="Document with various privilege risks",
            intended_recipients=["opposing_counsel"],
        )
        mock_response = {
            "risk_level": "high",
            "flags": [
                {
                    "excerpt": "Privileged content",
                    "risk_type": "attorney_client",
                    "recommendation": "withhold",
                },
                {
                    "excerpt": "Work product",
                    "risk_type": "work_product",
                    "recommendation": "redact",
                },
                {
                    "excerpt": "Shared info",
                    "risk_type": "none",
                    "recommendation": "proceed_with_consent",
                },
            ],
            "human_review_required": True,
        }

        with patch("redline_mcp.client.REDLINEClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response
            result = await flag_privilege_risks_tool(input_data)
            text = result[0].text
            assert "withhold" in text.lower() or "redact" in text.lower()


class TestSchemaValidation:
    """Tests for schema validation."""

    def test_redline_contract_input_valid(self):
        input_data = RedlineContractInput(
            contract_text="Test contract",
            client_role="buyer",
        )
        assert input_data.contract_text == "Test contract"
        assert input_data.client_role == "buyer"
        assert input_data.redline_aggressiveness == "balanced"  # default

    def test_redline_contract_input_all_roles(self):
        roles = ["buyer", "seller", "licensee", "licensor", "lender", "borrower", "employer", "employee", "service_provider", "client"]
        for role in roles:
            input_data = RedlineContractInput(
                contract_text="Test",
                client_role=role,
            )
            assert input_data.client_role == role

    def test_redline_contract_input_all_aggressiveness(self):
        levels = ["conservative", "balanced", "aggressive"]
        for level in levels:
            input_data = RedlineContractInput(
                contract_text="Test",
                client_role="buyer",
                redline_aggressiveness=level,
            )
            assert input_data.redline_aggressiveness == level

    def test_extract_terms_input_default_types(self):
        input_data = ExtractTermsInput(contract_text="Test")
        assert input_data.term_types == ["all"]

    def test_extract_terms_input_specific_types(self):
        input_data = ExtractTermsInput(
            contract_text="Test",
            term_types=["parties", "governing_law"],
        )
        assert input_data.term_types == ["parties", "governing_law"]

    def test_check_compliance_input_all_frameworks(self):
        frameworks = ["HIPAA", "GDPR", "CCPA", "SOC2", "PCI_DSS", "FERPA", "SOX"]
        for framework in frameworks:
            input_data = CheckComplianceInput(
                contract_text="Test",
                framework=framework,
            )
            assert input_data.framework == framework

    def test_summarize_changes_input_default_depth(self):
        input_data = SummarizeChangesInput(
            before_text="Before",
            after_text="After",
        )
        assert input_data.summary_depth == "section_by_section"  # default

    def test_flag_privilege_risks_input(self):
        input_data = FlagPrivilegeRisksInput(
            document_text="Test document",
            intended_recipients=["opposing_counsel", "client_email"],
        )
        assert len(input_data.intended_recipients) == 2


class TestErrorHandling:
    """Tests for error handling."""

    @pytest.mark.asyncio
    async def test_api_error_handling(self):
        from redline_mcp.client import REDLINEAPIError

        input_data = RedlineContractInput(
            contract_text="Test",
            client_role="buyer",
        )

        with patch("redline_mcp.client.REDLINEClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.side_effect = REDLINEAPIError("API request failed")

            with pytest.raises(REDLINEAPIError):
                await redline_contract_tool(input_data)

    @pytest.mark.asyncio
    async def test_network_error_handling(self):
        import httpx

        input_data = ExtractTermsInput(contract_text="Test")

        with patch("redline_mcp.client.REDLINEClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.side_effect = httpx.ConnectError("Connection failed")

            with pytest.raises(httpx.ConnectError):
                await extract_terms_tool(input_data)
