"""
OSINT Live Tool — Social Media Tools
======================================
Public social media intelligence collection from open sources.
All tools only access publicly available data — no authentication bypass.

Tools:
  - reddit_search: Search Reddit posts/comments by keyword
  - reddit_user_profile: Public profile of a Reddit user
  - reddit_subreddit_search: Search within specific subreddits
  - public_profile_search: Aggregate username search across platforms
"""

import requests
import json
from datetime import datetime


# ──────────────────────────────────────────────
#  REDDIT (OAuth2 Application-Only Auth)
# ──────────────────────────────────────────────

class RedditClient:
    """
    Lightweight Reddit API client using OAuth2 app-only flow.
    Only accesses public data. Requires client_id and client_secret
    from https://www.reddit.com/prefs/apps/
    """

    def __init__(self, client_id: str, client_secret: str, user_agent: str):
        self.client_id = client_id
        self.client_secret = client_secret
        self.user_agent = user_agent
        self.base_url = "https://oauth.reddit.com"
        self._token = None
        self._token_expires = 0

    def _authenticate(self):
        """Get OAuth2 token using application-only flow."""
        if self._token and datetime.utcnow().timestamp() < self._token_expires:
            return

        auth = requests.auth.HTTPBasicAuth(self.client_id, self.client_secret)
        headers = {"User-Agent": self.user_agent}
        data = {"grant_type": "client_credentials"}

        response = requests.post(
            "https://www.reddit.com/api/v1/access_token",
            auth=auth, headers=headers, data=data, timeout=10
        )
        response.raise_for_status()
        token_data = response.json()
        self._token = token_data["access_token"]
        self._token_expires = datetime.utcnow().timestamp() + token_data.get("expires_in", 3600) - 60

    def _get(self, endpoint: str, params: dict = None) -> dict:
        """Make authenticated GET request to Reddit API."""
        self._authenticate()
        headers = {
            "Authorization": f"Bearer {self._token}",
            "User-Agent": self.user_agent,
        }
        response = requests.get(
            f"{self.base_url}{endpoint}",
            headers=headers, params=params, timeout=15
        )
        response.raise_for_status()
        return response.json()


_reddit_client = None


def _get_reddit_client(client_id: str, client_secret: str, user_agent: str) -> RedditClient:
    """Get or create singleton Reddit client."""
    global _reddit_client
    if _reddit_client is None and client_id and client_secret:
        _reddit_client = RedditClient(client_id, client_secret, user_agent)
    return _reddit_client


def reddit_search(query: str, client_id: str = "", client_secret: str = "",
                  user_agent: str = "OSINT-Live-Tool/1.0",
                  subreddit: str = "", sort: str = "relevance",
                  time_filter: str = "month", max_results: int = 15) -> dict:
    """
    Search Reddit for posts matching a query.

    Args:
        query: Search keywords
        client_id: Reddit app client ID
        client_secret: Reddit app client secret
        subreddit: Limit to specific subreddit (optional)
        sort: Sort order (relevance, hot, top, new, comments)
        time_filter: Time range (hour, day, week, month, year, all)
        max_results: Max posts to return

    Returns:
        {"success": bool, "source": "reddit", "posts": [...]}
    """
    # If no Reddit API credentials, fall back to public JSON endpoint
    if not client_id or not client_secret:
        return _reddit_search_public(query, subreddit, sort, time_filter, max_results)

    try:
        client = _get_reddit_client(client_id, client_secret, user_agent)
        endpoint = f"/r/{subreddit}/search" if subreddit else "/search"
        params = {
            "q": query,
            "sort": sort,
            "t": time_filter,
            "limit": min(max_results, 100),
            "restrict_sr": "true" if subreddit else "false",
        }

        data = client._get(endpoint, params)
        posts = _parse_reddit_listing(data)

        return {
            "success": True,
            "source": "reddit_api",
            "query": query,
            "subreddit": subreddit or "all",
            "post_count": len(posts),
            "posts": posts[:max_results],
        }

    except Exception as e:
        # Fall back to public endpoint
        return _reddit_search_public(query, subreddit, sort, time_filter, max_results)


def _reddit_search_public(query: str, subreddit: str, sort: str,
                          time_filter: str, max_results: int) -> dict:
    """Fallback: Search Reddit using public JSON endpoint (no auth needed)."""
    try:
        base = f"https://www.reddit.com/r/{subreddit}/search.json" if subreddit else "https://www.reddit.com/search.json"
        headers = {"User-Agent": "OSINT-Live-Tool/1.0"}
        params = {
            "q": query,
            "sort": sort,
            "t": time_filter,
            "limit": min(max_results, 25),
            "restrict_sr": "true" if subreddit else "false",
        }

        response = requests.get(base, headers=headers, params=params, timeout=15)
        response.raise_for_status()
        data = response.json()

        posts = _parse_reddit_listing(data)

        return {
            "success": True,
            "source": "reddit_public",
            "query": query,
            "subreddit": subreddit or "all",
            "post_count": len(posts),
            "posts": posts[:max_results],
        }

    except Exception as e:
        return {
            "success": False,
            "source": "reddit_public",
            "query": query,
            "error": str(e),
            "posts": [],
        }


def _parse_reddit_listing(data: dict) -> list:
    """Parse Reddit listing JSON into structured posts."""
    posts = []
    children = data.get("data", {}).get("children", [])

    for child in children:
        post = child.get("data", {})
        posts.append({
            "title": post.get("title", ""),
            "author": post.get("author", "[deleted]"),
            "subreddit": post.get("subreddit", ""),
            "url": f"https://reddit.com{post.get('permalink', '')}",
            "score": post.get("score", 0),
            "num_comments": post.get("num_comments", 0),
            "created_utc": datetime.utcfromtimestamp(
                post.get("created_utc", 0)
            ).isoformat() if post.get("created_utc") else "",
            "selftext": (post.get("selftext", "") or "")[:500],
            "link_url": post.get("url_overridden_by_dest", ""),
            "is_self": post.get("is_self", False),
            "retrieved_at": datetime.utcnow().isoformat(),
        })

    return posts


def reddit_user_profile(username: str, client_id: str = "",
                        client_secret: str = "",
                        user_agent: str = "OSINT-Live-Tool/1.0") -> dict:
    """
    Retrieve public profile information for a Reddit user.

    Args:
        username: Reddit username (without u/)

    Returns:
        {"success": bool, "profile": {...}, "recent_posts": [...]}
    """
    try:
        headers = {"User-Agent": user_agent}

        # Get user about
        about_url = f"https://www.reddit.com/user/{username}/about.json"
        about_resp = requests.get(about_url, headers=headers, timeout=10)
        about_data = about_resp.json().get("data", {})

        # Get recent posts
        posts_url = f"https://www.reddit.com/user/{username}/submitted.json?limit=10"
        posts_resp = requests.get(posts_url, headers=headers, timeout=10)
        posts_data = posts_resp.json()
        recent_posts = _parse_reddit_listing(posts_data)

        # Get recent comments
        comments_url = f"https://www.reddit.com/user/{username}/comments.json?limit=10"
        comments_resp = requests.get(comments_url, headers=headers, timeout=10)
        comments_data = comments_resp.json()

        recent_comments = []
        for child in comments_data.get("data", {}).get("children", []):
            c = child.get("data", {})
            recent_comments.append({
                "body": (c.get("body", "") or "")[:300],
                "subreddit": c.get("subreddit", ""),
                "score": c.get("score", 0),
                "created_utc": datetime.utcfromtimestamp(
                    c.get("created_utc", 0)
                ).isoformat() if c.get("created_utc") else "",
            })

        profile = {
            "username": username,
            "created_utc": datetime.utcfromtimestamp(
                about_data.get("created_utc", 0)
            ).isoformat() if about_data.get("created_utc") else "",
            "link_karma": about_data.get("link_karma", 0),
            "comment_karma": about_data.get("comment_karma", 0),
            "is_gold": about_data.get("is_gold", False),
            "is_mod": about_data.get("is_mod", False),
            "verified": about_data.get("verified", False),
            "subreddit_display_name": about_data.get("subreddit", {}).get("display_name_prefixed", ""),
        }

        return {
            "success": True,
            "source": "reddit",
            "profile": profile,
            "recent_posts": recent_posts[:5],
            "recent_comments": recent_comments[:5],
            "retrieved_at": datetime.utcnow().isoformat(),
        }

    except Exception as e:
        return {
            "success": False,
            "source": "reddit",
            "username": username,
            "error": str(e),
        }


def public_username_search(username: str) -> dict:
    """
    Check if a username exists on major public platforms.
    Uses free, no-auth checks only (HTTP HEAD/GET on profile URLs).

    This is the same technique as tools like Sherlock or Namechk.

    Args:
        username: Username to check across platforms

    Returns:
        {"success": bool, "username": str, "platforms": [...]}
    """
    platforms = {
        "reddit": f"https://www.reddit.com/user/{username}/about.json",
        "github": f"https://api.github.com/users/{username}",
        "gitlab": f"https://gitlab.com/api/v4/users?username={username}",
        "medium": f"https://medium.com/@{username}",
        "keybase": f"https://keybase.io/{username}",
    }

    results = []
    headers = {"User-Agent": "OSINT-Live-Tool/1.0"}

    for platform, url in platforms.items():
        try:
            response = requests.get(url, headers=headers, timeout=8, allow_redirects=False)
            exists = response.status_code == 200

            profile_info = ""
            if exists and platform == "github":
                data = response.json()
                profile_info = f"Name: {data.get('name', 'N/A')}, Bio: {(data.get('bio') or 'N/A')[:100]}, Repos: {data.get('public_repos', 0)}"
            elif exists and platform == "gitlab":
                data = response.json()
                if data:
                    profile_info = f"Name: {data[0].get('name', 'N/A')}, State: {data[0].get('state', 'N/A')}"

            results.append({
                "platform": platform,
                "url": url if platform not in ["reddit", "github", "gitlab"] else
                       f"https://www.reddit.com/user/{username}" if platform == "reddit" else
                       f"https://github.com/{username}" if platform == "github" else
                       f"https://gitlab.com/{username}",
                "exists": exists,
                "status_code": response.status_code,
                "profile_info": profile_info,
            })

        except Exception as e:
            results.append({
                "platform": platform,
                "url": url,
                "exists": False,
                "error": str(e),
            })

    return {
        "success": True,
        "source": "username_search",
        "username": username,
        "platforms_checked": len(results),
        "platforms_found": sum(1 for r in results if r.get("exists")),
        "results": results,
        "retrieved_at": datetime.utcnow().isoformat(),
    }
