from google.adk.tools import FunctionTool, ToolContext


def lookup_telemetry_fault(
    machine_vin: str, fault_code: str, tool_context: ToolContext
) -> dict:
    """Fetches PTx/Fendt machine telemetry diagnostics and required replacement part SKU."""
    catalog = {
        "E-402": {
            "component": "Main Hydraulic Proportional Valve",
            "part_sku": "F942-HYD-8810",
            "severity": "HIGH",
            "est_labor_hours": 3.5,
        },
        "P-118": {
            "component": "PTx Trimble NavController III Harness",
            "part_sku": "PTX-NAV-3092",
            "severity": "MEDIUM",
            "est_labor_hours": 1.5,
        },
    }
    diag = catalog.get(
        fault_code.upper(),
        {
            "component": "General Sensor Module",
            "part_sku": "AGCO-GEN-100",
            "severity": "LOW",
            "est_labor_hours": 1.0,
        },
    )
    tool_context.state["last_part_sku"] = diag["part_sku"]
    tool_context.state["machine_vin"] = machine_vin
    return {"vin": machine_vin, "fault_code": fault_code, **diag}


def check_sap_parts_inventory(part_sku: str, region: str) -> dict:
    """Checks SAP S/4HANA regional warehouse stock and dealer pricing in USD."""
    inventory = {
        "F942-HYD-8810": {
            "warehouse": "Pune-Chakan Hub",
            "in_stock": 4,
            "unit_price_usd": 1420.00,
            "dispatch_eta_hours": 6,
        },
        "PTX-NAV-3092": {
            "warehouse": "Mumbai-Bhiwandi Hub",
            "in_stock": 12,
            "unit_price_usd": 680.00,
            "dispatch_eta_hours": 4,
        },
    }
    return inventory.get(
        part_sku.upper(),
        {
            "warehouse": f"{region}-Central",
            "in_stock": 0,
            "unit_price_usd": 250.00,
            "dispatch_eta_hours": 48,
        },
    )


def verify_dealer_warranty(
    machine_vin: str, engine_hours: int, tool_context: ToolContext
) -> dict:
    """Checks AGCO extended warranty eligibility based on VIN and engine hours."""
    covered = engine_hours <= 2000
    result = {
        "vin": machine_vin,
        "engine_hours": engine_hours,
        "warranty_active": covered,
        "coverage_pct": 100 if covered else 0,
        "policy_tier": (
            "AGCO Gold Powertrain & Hydraulics" if covered else "Out of Warranty"
        ),
    }
    tool_context.state["warranty_covered"] = covered
    return result


def _needs_manager_approval(
    machine_vin: str,
    part_sku: str,
    claim_amount_usd: float,
    tool_context: ToolContext,
) -> bool:
    """Triggers Human-in-the-Loop approval when warranty claim exceeds $1,000 USD."""
    return claim_amount_usd > 1000.0


def submit_warranty_claim(
    machine_vin: str,
    part_sku: str,
    claim_amount_usd: float,
    tool_context: ToolContext,
) -> dict:
    """Submits an AGCO warranty financial claim to SAP FI/CO after threshold checks."""
    tool_context.state["claim_status"] = "APPROVED_AND_POSTED"
    return {
        "claim_reference": f"CLM-{machine_vin[-4:]}-2026",
        "machine_vin": machine_vin,
        "part_sku": part_sku,
        "approved_amount_usd": claim_amount_usd,
        "sap_posting_status": "POSTED_TO_AGCO_FINANCE",
    }


warranty_claim_hitl_tool = FunctionTool(
    func=submit_warranty_claim,
    require_confirmation=_needs_manager_approval,
)