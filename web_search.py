"""
OSINT Live Tool — Web Search & News Tools
===========================================
Provides web search and news collection capabilities using free/open APIs.

Tools:
  - web_search: General web search via DuckDuckGo (no API key)
  - news_search: News articles via NewsAPI.org (free tier) or GDELT
  - fetch_page: Retrieve and parse a specific URL
"""

import requests
from bs4 import BeautifulSoup
from urllib.parse import quote_plus
from datetime import datetime, timedelta
import json
import time
import re


def web_search(query: str, max_results: int = 10, region: str = "wt-wt") -> dict:
    """
    Search the web using DuckDuckGo HTML endpoint.
    No API key required. Returns organic search results.

    Args:
        query: Search query string
        max_results: Maximum results to return (default 10)
        region: Region code (default worldwide)

    Returns:
        {"success": bool, "source": "duckduckgo", "results": [...], "query": str}
    """
    try:
        url = "https://html.duckduckgo.com/html/"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        params = {"q": query, "kl": region}

        response = requests.post(url, data=params, headers=headers, timeout=15)
        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")
        results = []

        for result in soup.select(".result")[:max_results]:
            title_tag = result.select_one(".result__title a")
            snippet_tag = result.select_one(".result__snippet")
            url_tag = result.select_one(".result__url")

            if title_tag:
                results.append({
                    "title": title_tag.get_text(strip=True),
                    "url": title_tag.get("href", ""),
                    "snippet": snippet_tag.get_text(strip=True) if snippet_tag else "",
                    "display_url": url_tag.get_text(strip=True) if url_tag else "",
                    "source": "duckduckgo",
                    "retrieved_at": datetime.utcnow().isoformat(),
                })

        return {
            "success": True,
            "source": "duckduckgo",
            "query": query,
            "result_count": len(results),
            "results": results,
        }

    except Exception as e:
        return {
            "success": False,
            "source": "duckduckgo",
            "query": query,
            "error": str(e),
            "results": [],
        }


def news_search(query: str, api_key: str = "", days_back: int = 30,
                max_results: int = 10, language: str = "en") -> dict:
    """
    Search news articles via NewsAPI.org or fall back to GDELT.

    Args:
        query: Search keywords
        api_key: NewsAPI key (empty = use GDELT fallback)
        days_back: How many days back to search
        max_results: Maximum articles to return
        language: Language code

    Returns:
        {"success": bool, "source": str, "articles": [...]}
    """
    # Try NewsAPI first if key is provided
    if api_key:
        return _newsapi_search(query, api_key, days_back, max_results, language)

    # Fallback to GDELT (completely free, no key)
    return _gdelt_search(query, days_back, max_results)


def _newsapi_search(query: str, api_key: str, days_back: int,
                    max_results: int, language: str) -> dict:
    """Search via NewsAPI.org."""
    try:
        from_date = (datetime.utcnow() - timedelta(days=days_back)).strftime("%Y-%m-%d")
        url = "https://newsapi.org/v2/everything"
        params = {
            "q": query,
            "from": from_date,
            "language": language,
            "sortBy": "relevancy",
            "pageSize": min(max_results, 100),
            "apiKey": api_key,
        }

        response = requests.get(url, params=params, timeout=15)
        data = response.json()

        if data.get("status") != "ok":
            return {
                "success": False,
                "source": "newsapi",
                "error": data.get("message", "Unknown error"),
                "articles": [],
            }

        articles = []
        for article in data.get("articles", [])[:max_results]:
            articles.append({
                "title": article.get("title", ""),
                "source_name": article.get("source", {}).get("name", ""),
                "author": article.get("author", ""),
                "description": article.get("description", ""),
                "url": article.get("url", ""),
                "published_at": article.get("publishedAt", ""),
                "content_snippet": (article.get("content", "") or "")[:500],
                "source": "newsapi",
                "retrieved_at": datetime.utcnow().isoformat(),
            })

        return {
            "success": True,
            "source": "newsapi",
            "query": query,
            "total_results": data.get("totalResults", 0),
            "articles": articles,
        }

    except Exception as e:
        return {"success": False, "source": "newsapi", "error": str(e), "articles": []}


def _gdelt_search(query: str, days_back: int, max_results: int) -> dict:
    """
    Search via GDELT DOC API (completely free, no key needed).
    GDELT monitors news from every country in over 100 languages.
    """
    try:
        url = "https://api.gdeltproject.org/api/v2/doc/doc"
        params = {
            "query": query,
            "mode": "ArtList",
            "maxrecords": min(max_results, 250),
            "format": "json",
            "timespan": f"{days_back}d",
        }

        response = requests.get(url, params=params, timeout=20)
        data = response.json()

        articles = []
        for article in data.get("articles", [])[:max_results]:
            articles.append({
                "title": article.get("title", ""),
                "source_name": article.get("domain", ""),
                "url": article.get("url", ""),
                "published_at": article.get("seendate", ""),
                "language": article.get("language", ""),
                "source_country": article.get("sourcecountry", ""),
                "tone": article.get("tone", ""),
                "source": "gdelt",
                "retrieved_at": datetime.utcnow().isoformat(),
            })

        return {
            "success": True,
            "source": "gdelt",
            "query": query,
            "article_count": len(articles),
            "articles": articles,
        }

    except Exception as e:
        return {"success": False, "source": "gdelt", "error": str(e), "articles": []}


def fetch_page(url: str, extract_text: bool = True) -> dict:
    """
    Fetch and parse a specific web page. Returns text content.

    Args:
        url: Full URL to fetch
        extract_text: If True, strip HTML and return plain text

    Returns:
        {"success": bool, "url": str, "title": str, "content": str}
    """
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        response = requests.get(url, headers=headers, timeout=15, allow_redirects=True)
        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")

        # Remove script and style elements
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()

        title = soup.title.string.strip() if soup.title and soup.title.string else ""

        if extract_text:
            content = soup.get_text(separator="\n", strip=True)
            # Collapse multiple newlines
            content = re.sub(r'\n{3,}', '\n\n', content)
        else:
            content = str(soup)

        return {
            "success": True,
            "url": url,
            "title": title,
            "content": content[:8000],  # Cap at 8k chars
            "content_length": len(content),
            "source": "web_fetch",
            "retrieved_at": datetime.utcnow().isoformat(),
        }

    except Exception as e:
        return {
            "success": False,
            "url": url,
            "error": str(e),
            "content": "",
            "source": "web_fetch",
        }
