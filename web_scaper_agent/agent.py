import httpx
from bs4 import BeautifulSoup
from google.adk.agents import LlmAgent


async def scrape_webpage(url: str) -> dict:
    """Fetches a webpage and extracts its title, headings, and clean body text.

    Args:
        url: The full HTTP or HTTPS URL of the page to scrape.

    Returns:
        A dictionary containing the status, page title, extracted text, and links.
    """
    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; ADKResearchBot/1.0)"
    }
    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=15.0) as client:
            response = await client.get(url, headers=headers)
            response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")

        # Strip non-content elements to save context tokens
        for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()

        title = soup.title.string.strip() if soup.title and soup.title.string else "No title"
        text = " ".join(soup.get_text(separator=" ").split())

        # Extract top 15 unique links for multi-page navigation
        links = list({
            a["href"] for a in soup.find_all("a", href=True)
            if a["href"].startswith("http")
        })[:15]

        return {
            "status": "success",
            "url": str(response.url),
            "title": title,
            "content": text[:12000],  # Cap output to avoid blowing up context window
            "outgoing_links": links,
        }
    except Exception as e:
        return {"status": "error", "url": url, "error": str(e)}


root_agent = LlmAgent(
    name="web_scraper_agent",
    model="gemini-2.5-flash",
    description="Extracts and summarizes structured data from web pages.",
    instruction=(
        "You are a web research and data extraction assistant. "
        "When given a URL, call `scrape_webpage` to retrieve its content. "
        "Follow relevant `outgoing_links` only if the user explicitly asks you to crawl deeper. "
        "Present extracted facts cleanly in Markdown tables or bullet points."
    ),
    tools=[scrape_webpage],
)

#https://cloud.google.com/run/pricing and extract the CPU, memory, and request pricing tiers into a clean Markdown table comparing request-based vs. instance-based billing.

