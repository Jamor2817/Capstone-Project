"""
OSINT Live Tool — Domain & IP Intelligence Tools
==================================================
Passive reconnaissance tools for domain and IP investigation.
All tools use passive data sources — no active scanning.

Tools:
  - whois_lookup: Domain WHOIS registration data
  - crtsh_search: Certificate Transparency log search (subdomains, certs)
  - shodan_host: Passive host intelligence from Shodan
  - shodan_search: Search Shodan for hosts matching a query
  - dns_resolve: Basic DNS resolution
  - reverse_dns: Reverse DNS lookup
"""

import requests
import json
import socket
from datetime import datetime


def whois_lookup(domain: str) -> dict:
    """
    Perform WHOIS lookup on a domain. Uses python-whois library.
    No API key required.

    Args:
        domain: Domain name (e.g., "example.com")

    Returns:
        {"success": bool, "domain": str, "registrant": {...}, ...}
    """
    try:
        import whois
        w = whois.whois(domain)

        # Normalize fields (whois lib can return lists or strings)
        def first_or_val(v):
            if isinstance(v, list):
                return v[0] if v else None
            return v

        result = {
            "success": True,
            "source": "whois",
            "domain": domain,
            "registrar": first_or_val(w.registrar),
            "creation_date": str(first_or_val(w.creation_date)) if w.creation_date else None,
            "expiration_date": str(first_or_val(w.expiration_date)) if w.expiration_date else None,
            "updated_date": str(first_or_val(w.updated_date)) if w.updated_date else None,
            "name_servers": w.name_servers if isinstance(w.name_servers, list) else [w.name_servers] if w.name_servers else [],
            "registrant": {
                "name": first_or_val(w.get("name")),
                "organization": first_or_val(w.get("org")),
                "country": first_or_val(w.get("country")),
                "state": first_or_val(w.get("state")),
                "city": first_or_val(w.get("city")),
                "email": first_or_val(w.get("emails")),
            },
            "status": w.status if isinstance(w.status, list) else [w.status] if w.status else [],
            "dnssec": first_or_val(w.get("dnssec")),
            "raw_text": (str(w.text) if hasattr(w, 'text') else "")[:2000],
            "retrieved_at": datetime.utcnow().isoformat(),
        }

        return result

    except Exception as e:
        return {
            "success": False,
            "source": "whois",
            "domain": domain,
            "error": str(e),
        }


def crtsh_search(domain: str, include_expired: bool = False) -> dict:
    """
    Search Certificate Transparency logs via crt.sh.
    Discovers subdomains and SSL/TLS certificates for a domain.
    No API key required.

    Args:
        domain: Domain to search (e.g., "example.com")
        include_expired: Include expired certificates

    Returns:
        {"success": bool, "domain": str, "certificates": [...], "subdomains": [...]}
    """
    try:
        url = "https://crt.sh/"
        params = {"q": f"%.{domain}", "output": "json"}
        if not include_expired:
            params["exclude"] = "expired"

        response = requests.get(url, params=params, timeout=20)
        response.raise_for_status()
        certs = response.json()

        # Extract unique subdomains
        subdomains = set()
        cert_list = []

        for cert in certs[:100]:  # Limit to 100 most recent
            common_name = cert.get("common_name", "")
            name_value = cert.get("name_value", "")

            # Collect subdomains from CN and SAN
            for name in [common_name] + name_value.split("\n"):
                name = name.strip().lower()
                if name and name.endswith(domain.lower()) and "*" not in name:
                    subdomains.add(name)

            cert_list.append({
                "id": cert.get("id"),
                "common_name": common_name,
                "name_value": name_value,
                "issuer_name": cert.get("issuer_name", ""),
                "not_before": cert.get("not_before", ""),
                "not_after": cert.get("not_after", ""),
                "serial_number": cert.get("serial_number", ""),
            })

        return {
            "success": True,
            "source": "crt.sh",
            "domain": domain,
            "certificate_count": len(cert_list),
            "certificates": cert_list[:25],  # Top 25 in output
            "unique_subdomains": sorted(subdomains),
            "subdomain_count": len(subdomains),
            "retrieved_at": datetime.utcnow().isoformat(),
        }

    except Exception as e:
        return {
            "success": False,
            "source": "crt.sh",
            "domain": domain,
            "error": str(e),
            "certificates": [],
            "unique_subdomains": [],
        }


def shodan_host(ip: str, api_key: str = "") -> dict:
    """
    Query Shodan for passive intelligence on an IP address.
    Returns open ports, services, banners, OS, and vulnerabilities.
    Requires Shodan API key (free tier available).

    Args:
        ip: Target IP address
        api_key: Shodan API key

    Returns:
        {"success": bool, "ip": str, "ports": [...], "services": [...], ...}
    """
    if not api_key:
        return {
            "success": False,
            "source": "shodan",
            "ip": ip,
            "error": "Shodan API key required. Get free key at https://account.shodan.io/",
        }

    try:
        url = f"https://api.shodan.io/shodan/host/{ip}"
        params = {"key": api_key}

        response = requests.get(url, params=params, timeout=15)

        if response.status_code == 404:
            return {
                "success": True,
                "source": "shodan",
                "ip": ip,
                "found": False,
                "message": "No Shodan data available for this IP.",
            }

        response.raise_for_status()
        data = response.json()

        services = []
        for svc in data.get("data", []):
            services.append({
                "port": svc.get("port"),
                "transport": svc.get("transport", "tcp"),
                "product": svc.get("product", ""),
                "version": svc.get("version", ""),
                "banner": (svc.get("data", "") or "")[:300],
                "module": svc.get("_shodan", {}).get("module", ""),
            })

        return {
            "success": True,
            "source": "shodan",
            "ip": ip,
            "found": True,
            "hostnames": data.get("hostnames", []),
            "country": data.get("country_name", ""),
            "city": data.get("city", ""),
            "org": data.get("org", ""),
            "isp": data.get("isp", ""),
            "asn": data.get("asn", ""),
            "os": data.get("os", ""),
            "ports": data.get("ports", []),
            "vulns": data.get("vulns", []),
            "services": services,
            "last_update": data.get("last_update", ""),
            "retrieved_at": datetime.utcnow().isoformat(),
        }

    except Exception as e:
        return {
            "success": False,
            "source": "shodan",
            "ip": ip,
            "error": str(e),
        }


def shodan_search(query: str, api_key: str = "", max_results: int = 10) -> dict:
    """
    Search Shodan for hosts matching a query.
    Example queries: "org:SinoTech", "port:8443 country:CN", "hostname:example.com"

    Args:
        query: Shodan search query
        api_key: Shodan API key
        max_results: Max results to return

    Returns:
        {"success": bool, "query": str, "hosts": [...]}
    """
    if not api_key:
        return {
            "success": False,
            "source": "shodan",
            "error": "Shodan API key required.",
        }

    try:
        url = "https://api.shodan.io/shodan/host/search"
        params = {
            "key": api_key,
            "query": query,
            "page": 1,
        }

        response = requests.get(url, params=params, timeout=15)
        response.raise_for_status()
        data = response.json()

        hosts = []
        for match in data.get("matches", [])[:max_results]:
            hosts.append({
                "ip": match.get("ip_str", ""),
                "port": match.get("port"),
                "hostnames": match.get("hostnames", []),
                "org": match.get("org", ""),
                "country": match.get("location", {}).get("country_name", ""),
                "product": match.get("product", ""),
                "version": match.get("version", ""),
                "os": match.get("os", ""),
                "banner_snippet": (match.get("data", "") or "")[:200],
            })

        return {
            "success": True,
            "source": "shodan",
            "query": query,
            "total_results": data.get("total", 0),
            "hosts": hosts,
            "retrieved_at": datetime.utcnow().isoformat(),
        }

    except Exception as e:
        return {
            "success": False,
            "source": "shodan",
            "query": query,
            "error": str(e),
        }


def dns_resolve(domain: str) -> dict:
    """
    Perform basic DNS resolution for a domain.
    No API key required.

    Args:
        domain: Domain to resolve

    Returns:
        {"success": bool, "domain": str, "addresses": [...]}
    """
    try:
        addresses = socket.getaddrinfo(domain, None)
        unique_ips = set()
        results = []

        for addr in addresses:
            family, _, _, _, sockaddr = addr
            ip = sockaddr[0]
            if ip not in unique_ips:
                unique_ips.add(ip)
                family_name = "IPv4" if family == socket.AF_INET else "IPv6"
                results.append({"ip": ip, "family": family_name})

        return {
            "success": True,
            "source": "dns",
            "domain": domain,
            "addresses": results,
            "retrieved_at": datetime.utcnow().isoformat(),
        }

    except Exception as e:
        return {
            "success": False,
            "source": "dns",
            "domain": domain,
            "error": str(e),
        }


def reverse_dns(ip: str) -> dict:
    """
    Perform reverse DNS lookup on an IP address.

    Args:
        ip: IP address to look up

    Returns:
        {"success": bool, "ip": str, "hostnames": [...]}
    """
    try:
        hostname, aliases, _ = socket.gethostbyaddr(ip)
        all_names = [hostname] + aliases

        return {
            "success": True,
            "source": "reverse_dns",
            "ip": ip,
            "hostname": hostname,
            "aliases": aliases,
            "all_hostnames": all_names,
            "retrieved_at": datetime.utcnow().isoformat(),
        }

    except Exception as e:
        return {
            "success": False,
            "source": "reverse_dns",
            "ip": ip,
            "error": str(e),
        }
