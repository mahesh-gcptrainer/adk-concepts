#pip install python-dotenv
#pip install "google-adk[a2a]"
#python exposing_agent/agent.py

import os
from dotenv import load_dotenv

# Load variables from the .env file into the environment
load_dotenv() 

import uvicorn
from google.adk import Agent
from google.adk.a2a.utils.agent_to_a2a import to_a2a

# Define the local agent that handles approvals
root_agent = Agent(
    name='approval_agent',
    model='gemini-2.5-flash',
    description='Manage approvals for reimbursement over $100',
    instruction='You are an approval agent. Review the reimbursement amount and approve if it is valid.',
)

# Expose the agent via A2A
a2a_app = to_a2a(root_agent, port=8080)

if __name__ == "__main__":
    print("Starting Approval Agent A2A server on port 8080...")
    uvicorn.run(a2a_app, host="127.0.0.1", port=8080)