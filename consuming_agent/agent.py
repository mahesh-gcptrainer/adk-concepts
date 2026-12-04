from google.adk.agents.remote_a2a_agent import AGENT_CARD_WELL_KNOWN_PATH
from google.adk.agents.remote_a2a_agent import RemoteA2aAgent
from google.adk.agents.llm_agent import Agent

approval_agent = RemoteA2aAgent(
            name="approval_agent",
            description="Manage approvals for reimbursement over $100",
            agent_card=f"http://localhost:8080{AGENT_CARD_WELL_KNOWN_PATH}"
        )

root_agent = Agent(
    model='gemini-2.5-flash',
    name='root_agent',
    instruction="You are a reimbursement assistant. Route any claims above $100 to your approval_agent.",
    sub_agents=[approval_agent]
)

#To trigger the remote approval agent (above $100):
#I need to submit a reimbursement request for a $150 hotel stay during my business trip to Mumbai

#To test the root agent handling it directly (below $100):
#Please process a $45 claim for my cab ride to the airport.

#To test currency conversion reasoning:
#I have a team dinner bill of ₹12,000. Can you process this reimbursement?
