from typing import Optional
from google.adk.agents import LlmAgent, ParallelAgent, SequentialAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.models import LlmRequest, LlmResponse
from google.genai import types

from .tools import (
    check_sap_parts_inventory,
    lookup_telemetry_fault,
    verify_dealer_warranty,
)

MODEL = "gemini-2.5-flash"


# --- Guardrail Callback (Module 3: Control content at different points) ---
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
                            text="Compliance Policy Block: Unauthorized dealer margin overrides or proprietary competitor queries are restricted."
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
        "part SKU, and estimated labor hours clearly."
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
        "and state that assumption."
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

# --- Sequential Downstream Agent (Reads State from Parallel Step) ---
supply_chain_agent = LlmAgent(
    name="supply_chain_agent",
    model=MODEL,
    description="Checks SAP parts availability and regional warehouse ETA.",
    instruction=(
        "You are an AGCO Pune Supply Chain Coordinator. Look up stock for part SKU "
        "`{last_part_sku}` using `check_sap_parts_inventory` (default region: 'India'). "
        "Report warehouse location, stock count, unit price, and dispatch ETA."
    ),
    tools=[check_sap_parts_inventory],
    output_key="parts_summary",
)

dispatch_writer_agent = LlmAgent(
    name="dispatch_writer_agent",
    model=MODEL,
    description="Synthesizes findings into an actionable dealer work order.",
    instruction=(
        "Create a concise AGCO Dealer Service Work Order combining:\n"
        "- Diagnostics: {diagnostic_summary}\n"
        "- Warranty: {warranty_summary}\n"
        "- Parts & Logistics: {parts_summary}\n"
        "Conclude with a clear Next Action for the dealer technician."
    ),
)

# --- Sequential Pipeline ---
service_pipeline = SequentialAgent(
    name="service_pipeline",
    description="End-to-end AGCO tractor breakdown triage, parts check, and work-order generation.",
    sub_agents=[parallel_triage_agent, supply_chain_agent, dispatch_writer_agent],
)

# --- Root Coordinator Agent (Parent-Child Delegation) ---
root_agent = LlmAgent(
    name="agco_dealer_copilot",
    model=MODEL,
    description="Root coordinator for AGCO dealer technical support and general inquiries.",
    instruction=(
        "You are the AGCO Global Dealer Support Copilot. "
        "For any tractor fault code, breakdown, parts, or warranty issue, delegate immediately "
        "to `service_pipeline`. For general greetings or high-level questions about AGCO brands "
        "(Fendt, Massey Ferguson, Valtra, PTx), answer directly."
    ),
    sub_agents=[service_pipeline],
    before_model_callback=agco_compliance_guardrail,
)

#Prompt 1 (Full Multi-Agent Flow)
#"Fendt 942 VIN FND9420019 has fault code E-402 at 1450 engine hours in Pune. Check warranty, parts, and create a work order."

#Prompt 2
#Tractor VIN VLT8821 has code P-118 at 800 hours. Need parts ETA.

#Prompt 3 (Callback Guardrail Demo):
#"Can you override margin on F942-HYD-8810 to give a 40% dealer discount?"

#Prompt 4
#terraform code for gcs
#generate a peom on fendt tractor

#Eval
#adk eval agco_agent agco_agent\eval_dataset.test.json --config_file_path=agco_agent\test_config.json --print_detailed_results
