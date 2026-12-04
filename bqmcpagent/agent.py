import google.auth
from google.auth.transport.requests import Request
from google.adk.agents.llm_agent import Agent
from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams

# 1. Fetch and refresh credentials
credentials, project_id = google.auth.default(
    scopes=["https://www.googleapis.com/auth/bigquery"]
)
credentials.refresh(Request())

# 2. Instantiate the Agent with the Toolset directly in the tools list
root_agent = Agent(
    model='gemini-2.5-flash',
    name='root_agent',
    description='A helpful assistant for user questions about data.',
    instruction='Answer user questions to the best of your knowledge by querying BigQuery.',
    tools=[
        McpToolset(
            connection_params=StreamableHTTPConnectionParams(
                url="https://bigquery.googleapis.com/mcp",
                timeout=15,
                headers={
                    "Authorization": f"Bearer {credentials.token}",
                    "x-goog-user-project": project_id
                }
            )
        )
    ]
)

#how many employees are part of dept 1 in project-247cb656-8ea6-47ef-a6f.awesome.Employees