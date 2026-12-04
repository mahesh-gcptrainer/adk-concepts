from typing import Optional
from google.adk.agents import LlmAgent, ParallelAgent, SequentialAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.models import LlmRequest, LlmResponse
from google.genai import types

from .tools import (
    check_sap_parts_inventory,
    lookup_telemetry_fault,
    verify_dealer_warranty,
    warranty_claim_hitl_tool,
)

MODEL = "gemini-2.5-flash"


# --- Guardrail Callback (Module 3: Intercepts requests before LLM inference) ---
def agco_compliance_guardrail(
    callback_context: CallbackContext, llm_request: LlmRequest
) -> Optional[LlmResponse]:
    """Blocks requests asking for internal dealer margin overrides or competitor comparisons."""
    if llm_request.contents:
        last_text = ""
        for part in llm_request.contents[-1].parts or []:
            if part.text:
                last_text += part.text.lower()
        if "override margin" in last_text or "john deere internal" in last_text:
            return LlmResponse(
                content=types.Content(
                    role="model",
                    parts=[
                        types.Part(
                            text=(
                                "Compliance Policy Block: Unauthorized dealer margin overrides "
                                "or proprietary competitor queries are restricted."
                            )
                        )
                    ],
                )
            )
    return None


# --- Leaf Specialist Agents ---
diagnostics_agent = LlmAgent(
    name="diagnostics_agent",
    model=MODEL,
    description="Analyzes tractor fault codes and identifies replacement part SKUs.",
    instruction=(
        "You are an AGCO Field Telemetry Specialist. Use `lookup_telemetry_fault` "
        "to diagnose the machine VIN and fault code. Summarize the failed component, "
        "part SKU, severity, and estimated labor hours clearly. "
        "Focus strictly on diagnostics; a downstream agent handles work-order generation."
    ),
    tools=[lookup_telemetry_fault],
    output_key="diagnostic_summary",
)

warranty_agent = LlmAgent(
    name="warranty_agent",
    model=MODEL,
    description="Verifies AGCO warranty coverage using machine VIN and engine hours.",
    instruction=(
        "You are an AGCO Warranty & Claims Specialist. Use `verify_dealer_warranty` "
        "to check warranty eligibility. If engine hours are not provided, assume 1200 hours "
        "and state that assumption. Focus strictly on warranty status; a downstream agent "
        "handles parts and work-order generation."
    ),
    tools=[verify_dealer_warranty],
    output_key="warranty_summary",
)

# --- Parallel Fan-Out: Run Telemetry + Warranty Simultaneously ---
parallel_triage_agent = ParallelAgent(
    name="parallel_triage_agent",
    description="Runs telemetry diagnostics and warranty verification concurrently.",
    sub_agents=[diagnostics_agent, warranty_agent],
)

# --- Sequential Step 2: Supply Chain (Reads {last_part_sku} from Session State) ---
supply_chain_agent = LlmAgent(
    name="supply_chain_agent",
    model=MODEL,
    description="Checks SAP parts availability and regional warehouse ETA.",
    instruction=(
        "You are an AGCO Pune Supply Chain Coordinator. Look up stock for part SKU "
        "`{last_part_sku}` using `check_sap_parts_inventory` (default region: 'India'). "
        "Report warehouse location, stock count, unit price in USD, and dispatch ETA. "
        "Focus strictly on parts logistics; a downstream agent handles work-order generation."
    ),
    tools=[check_sap_parts_inventory],
    output_key="parts_summary",
)

# --- Sequential Step 3: Financial Claim & Human-in-the-Loop Approval ---
finance_approval_agent = LlmAgent(
    name="finance_approval_agent",
    model=MODEL,
    description="Submits financial warranty claims and enforces manager approval above $1,000.",
    instruction=(
        "You are an AGCO Pune Warranty Finance Controller. Review the diagnostics "
        "({diagnostic_summary}), warranty ({warranty_summary}), and parts cost ({parts_summary}). "
        "If warranty is active, call `submit_warranty_claim` with the machine VIN, part SKU, "
        "and unit price in USD. If warranty is not active, state that the repair is customer-billable "
        "and skip submitting a warranty claim. Focus strictly on financial claim processing; "
        "a downstream agent handles work-order generation."
    ),
    tools=[warranty_claim_hitl_tool],
    output_key="claim_approval_summary",
)

# --- Sequential Step 4: Final Dealer Work Order Synthesis ---
dispatch_writer_agent = LlmAgent(
    name="dispatch_writer_agent",
    model=MODEL,
    description="Synthesizes findings and financial claim status into an actionable dealer work order.",
    instruction=(
        "Create a concise AGCO Dealer Service Work Order combining:\n"
        "- Diagnostics: {diagnostic_summary}\n"
        "- Warranty: {warranty_summary}\n"
        "- Parts & Logistics: {parts_summary}\n"
        "- Financial Claim Status: {claim_approval_summary}\n"
        "Conclude with a clear Next Action for the dealer technician."
    ),
)

# --- Sequential Orchestration Pipeline ---
service_pipeline = SequentialAgent(
    name="service_pipeline",
    description=(
        "End-to-end AGCO tractor breakdown triage, parts check, HITL claim approval, "
        "and work-order generation."
    ),
    sub_agents=[
        parallel_triage_agent,
        supply_chain_agent,
        finance_approval_agent,
        dispatch_writer_agent,
    ],
)

# --- Root Coordinator Agent (Entry Point for ADK Web, Eval, & Agent Engine) ---
root_agent = LlmAgent(
    name="agco_dealer_copilot",
    model=MODEL,
    description="Root coordinator for AGCO dealer technical support and general inquiries.",
    instruction=(
        "You are the AGCO Global Dealer Support Copilot. "
        "For any tractor fault code, breakdown, parts, warranty, or claim issue, delegate "
        "immediately to `service_pipeline`. For general greetings or high-level questions "
        "about AGCO brands (Fendt, Massey Ferguson, Valtra, PTx), answer directly."
    ),
    sub_agents=[service_pipeline],
    before_model_callback=agco_compliance_guardrail,
)

#Fendt 942 VIN FND9420019 has fault code E-402 at 1450 engine hours in Pune. Check warranty, parts, submit the warranty claim, and create a work order.