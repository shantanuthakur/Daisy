"""
Web search and page reading tools for the LangGraph agent.

These are stubs — replace with real implementations using
SerpAPI, Tavily, or similar services.
"""

from langchain_core.tools import tool


@tool
def web_search(query: str) -> str:
    """Search the web for information.
    
    Args:
        query: The search query string.
    """
    # Stub — replace with real search API
    return (
        f"Search results for: '{query}'\n\n"
        "1. [Placeholder] Connect a search API (SerpAPI, Tavily, Brave Search) "
        "to get real web search results.\n\n"
        "To enable: Install a search provider and update this tool."
    )


@tool
def read_webpage(url: str) -> str:
    """Read and extract text content from a web page.
    
    Args:
        url: The URL of the page to read.
    """
    # Stub — replace with real web scraper
    return (
        f"Content from: {url}\n\n"
        "[Placeholder] Connect a web scraping tool (requests + BeautifulSoup, "
        "Playwright, etc.) to read real web pages.\n\n"
        "To enable: Install requests and beautifulsoup4, then update this tool."
    )


def get_web_tools():
    """Return all web tools for the agent."""
    return [web_search, read_webpage]
