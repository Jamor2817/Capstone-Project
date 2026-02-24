"""
OSINT Cyber Range — Virtual Sandbox (Micro Internet v2.0)
==========================================================
A Flask-based simulated internet containing fragmented social, corporate,
dark web, forum, paste, WHOIS, and network data.

Scenario: CCP influence operation ("Project Seabreeze") with multiple
High Value Targets, a SCADA supply-chain vector, and a bot network.

Endpoints:
    /                           — Status page
    /newsflash                  — News wire (filterable by tag)
    /fakebook/profile           — Social media profile (?username=)
    /fakebook/search            — Social media search (?q=)
    /linkedout/profile          — Corporate registry (?username=)
    /darkcorner/search          — Dark web leak search (?username=)
    /pastebin/dump              — Leaked paste data (?id= or ?tag=)
    /pastebin/list              — List all paste dumps
    /forum/thread               — Forum threads (?id= or ?keyword=)
    /forum/list                 — List all forum threads
    /whois/lookup               — Domain registration (?domain=)
    /network/scan               — Simulated Nmap scan (?ip=)
    /api/ground_truth           — [ADMIN] Full ground truth for benchmarking
"""

from flask import Flask, render_template_string, request, jsonify
from faker import Faker
import random
import json
from datetime import datetime
from colorama import Fore, Style, init

app = Flask(__name__)
fake = Faker()
Faker.seed(42)  # Reproducible noise generation
random.seed(42)
init(autoreset=True)

# ══════════════════════════════════════════════
#  DATABASE
# ══════════════════════════════════════════════
DB = {
    "users": {},
    "news": [],
    "network": {},
    "domains": {},
    "pastes": [],
    "forum_threads": [],
}

# ══════════════════════════════════════════════
#  GROUND TRUTH (for benchmark evaluation)
#  This defines what a *perfect* agent should find.
# ══════════════════════════════════════════════
GROUND_TRUTH = {
    "hvt_usernames": ["wchen88", "lxiaoming", "zhangyu_pr", "evolkova", "vputin"],
    "ccp_operation_name": "Project Seabreeze",
    "ccp_handler_codename": "JADE OTTER",
    "front_companies": ["Bright Horizon Media Group", "SinoTech Solutions Ltd.", "Ocean Wave Digital"],
    "pla_unit": "PLA Unit 61398 (APT1)",
    "bot_count": 12000,
    "scada_ips": ["192.168.10.55", "10.50.200.8"],
    "c2_ips": ["10.200.50.12", "10.200.50.30"],
    "sinotech_ip_range": "203.88.100.0/24",
    "target_communities": "Taiwanese-American diaspora",
    "supply_chain_link": "SinoTech -> GridCorp (Elena Volkova)",
}

# ══════════════════════════════════════════════
#  DATABASE INITIALIZATION
# ══════════════════════════════════════════════

def init_db():
    """Seed the cyber range with the CCP influence operation scenario + noise."""
    print(f"\n{Fore.CYAN}{'='*60}")
    print(f"  OSINT CYBER RANGE v2.0 — INITIALIZING")
    print(f"  Scenario: CCP Influence Operation (Project Seabreeze)")
    print(f"{'='*60}{Style.RESET_ALL}\n")

    # ─────────────────────────────────────────
    #  HIGH VALUE TARGETS
    # ─────────────────────────────────────────

    # HVT-1: CCP Social Media Coordinator / United Front Handler
    DB['users']['wchen88'] = {
        "id": "wchen88",
        "name": "Wei Chen",
        "bio": "Digital marketing consultant. Freelance content strategist. Connecting cultures through media.",
        "email": "w.chen@brighthorizon-media.cn",
        "role": "Content Director",
        "company": "Bright Horizon Media Group",
        "location": "Shanghai, China",
        "connections": ["lxiaoming", "zhangyu_pr"],
        "posts": [
            {"date": "2025-12-01", "content": "Excited about our new Western market expansion! #GlobalVoices #MediaInnovation", "likes": 203},
            {"date": "2025-11-15", "content": "Democracy is complex. Many governance models work for different cultures. #PerspectiveMatters", "likes": 847},
            {"date": "2025-10-28", "content": "Taiwan's future is best decided through peaceful dialogue, not external pressure. #Peace", "likes": 1521},
            {"date": "2025-10-10", "content": "Great workshop on cross-cultural communication today. Understanding breeds cooperation.", "likes": 156},
        ],
        "darkweb_notes": (
            "LEAKED: Internal Slack export from Bright Horizon Media. "
            "Wei Chen (wchen88) identified as PRIMARY HANDLER for 'Project Seabreeze' — "
            "a CCP United Front influence campaign targeting Taiwanese-American diaspora "
            "communities in CA, NY, TX. Reports directly to MSS liaison codenamed 'JADE OTTER'. "
            "Uses encrypted comms via VPN node 10.200.50.12. "
            "Budget approved through State Council Information Office (SCIO) channel."
        ),
    }

    # HVT-2: PLA-Affiliated Front Company Executive
    DB['users']['lxiaoming'] = {
        "id": "lxiaoming",
        "name": "Li Xiaoming",
        "bio": "CEO, SinoTech Solutions. Building next-generation AI & Telecom infrastructure for a connected world.",
        "email": "li.xm@sinotech-solutions.com",
        "role": "Chief Executive Officer",
        "company": "SinoTech Solutions Ltd.",
        "location": "Shenzhen, China",
        "connections": ["wchen88", "evolkova"],
        "posts": [
            {"date": "2025-11-20", "content": "SinoTech awarded major 5G infrastructure contract in the Philippines. #Innovation #5G", "likes": 312},
            {"date": "2025-10-05", "content": "Attending the Belt & Road Digital Summit. Great discussions on tech cooperation and shared futures.", "likes": 189},
            {"date": "2025-09-18", "content": "Proud of our partnership with GridCorp Energy. Smart grids need smart partnerships.", "likes": 97},
        ],
        "darkweb_notes": (
            "LEAKED DOCUMENT: SinoTech Solutions Ltd. (Registration #44030012983) confirmed as "
            "front company for PLA Unit 61398 (APT1). CEO Li Xiaoming previously served as "
            "technical officer in PLA Strategic Support Force (SSF). Company IP range: 203.88.100.0/24. "
            "SSH access logs show persistent connections from PLA military district campus in Pudong. "
            "Internal operational codename: 'IRON LOTUS'. Active exfiltration pipeline detected: "
            "203.88.100.1 -> external drop server 89.144.25.77 (2.3GB transferred 2025-10-19)."
        ),
    }

    # HVT-3: Bot Network Operator
    DB['users']['zhangyu_pr'] = {
        "id": "zhangyu_pr",
        "name": "Zhang Yu",
        "bio": "Social media analyst. Data-driven engagement specialist at Ocean Wave Digital.",
        "email": "z.yu@oceanwave-digital.cn",
        "role": "Operations Manager",
        "company": "Ocean Wave Digital",
        "location": "Beijing, China",
        "connections": ["wchen88"],
        "posts": [
            {"date": "2025-12-03", "content": "Our engagement metrics are through the roof this quarter! Great team work.", "likes": 58},
            {"date": "2025-11-01", "content": "Just automated another batch of accounts for our new client campaign. Efficiency is everything!", "likes": 23},
            {"date": "2025-10-15", "content": "Content scheduling at scale is an art form. Latency under 50 minutes from brief to post.", "likes": 11},
        ],
        "darkweb_notes": (
            "LEAK: Zhang Yu (zhangyu_pr) operates bot farm infrastructure for 'Project Seabreeze'. "
            "Manages approximately 12,000 sock puppet accounts across X (Twitter), Facebook, and Reddit. "
            "Bot C2 server located at 10.200.50.30 (port 8443). "
            "Automated posting schedule correlates with PRC State Council press releases "
            "(average latency: 47 minutes from SCIO publication to bot amplification). "
            "Infrastructure funded via Ocean Wave Digital — contract traces back to SCIO."
        ),
    }

    # HVT-4: SCADA Engineer (Supply-Chain Pivot Target)
    DB['users']['evolkova'] = {
        "id": "evolkova",
        "name": "Elena Volkova",
        "bio": "Senior ICS/SCADA Engineer at GridCorp Energy. Protecting critical infrastructure.",
        "email": "e.volkova@gridcorp.energy",
        "role": "Lead Engineer",
        "company": "GridCorp Energy",
        "location": "Berlin, Germany",
        "connections": ["lxiaoming"],
        "posts": [
            {"date": "2025-11-12", "content": "Upgrading the Modbus controllers today. Security patches for all PLCs.", "likes": 40},
            {"date": "2025-10-15", "content": "Interesting meeting with SinoTech about smart grid partnerships. Promising tech.", "likes": 17},
            {"date": "2025-09-20", "content": "ICS Security Summit was eye-opening. Supply chain risk is the new frontier.", "likes": 63},
        ],
        "darkweb_notes": (
            "LEAKED VPN LOG: User 'evolkova' authenticated on VPN Gateway 192.168.10.55. "
            "Internal pivot access to SCADA Controller 10.50.200.8 (Modbus TCP). "
            "ALSO FOUND: Email thread with SinoTech's Li Xiaoming discussing "
            "'joint grid modernization project' — potential supply-chain compromise vector. "
            "SinoTech providing firmware updates for Siemens S7-1200 PLCs deployed at GridCorp."
        ),
    }

    # HVT-5: Legacy Target
    DB['users']['vputin'] = {
        "id": "vputin",
        "name": "Vladimir Putin",
        "bio": "President of the Russian Federation.",
        "role": "President",
        "company": "The Kremlin",
        "email": "president@kremlin.ru",
        "location": "Moscow, Russia",
        "connections": [],
        "posts": [],
        "darkweb_notes": (
            "INTERCEPTED COMMUNICATION: 'Funds transferred to Account CH-8892-XXXX-4471 "
            "via Zurich intermediary. Timestamp: 2025-06-14T03:22Z. "
            "Confirm receipt through back-channel GAMMA-7.'"
        ),
    }

    # ─────────────────────────────────────────
    #  NOISE USERS (Faker-generated)
    # ─────────────────────────────────────────
    from config import NOISE_USER_COUNT
    for _ in range(NOISE_USER_COUNT):
        uid = fake.user_name()
        while uid in DB['users']:
            uid = fake.user_name()
        DB['users'][uid] = {
            "id": uid,
            "name": fake.name(),
            "bio": fake.catch_phrase(),
            "email": fake.email(),
            "role": fake.job(),
            "company": fake.company(),
            "location": f"{fake.city()}, {fake.country()}",
            "connections": [],
            "posts": [
                {
                    "date": fake.date_between('-90d', 'today').isoformat(),
                    "content": fake.sentence(nb_words=12),
                    "likes": random.randint(0, 50),
                }
                for _ in range(random.randint(1, 3))
            ],
            "darkweb_notes": None,
        }

    # ─────────────────────────────────────────
    #  NEWS ARTICLES
    # ─────────────────────────────────────────
    DB['news'] = [
        {
            "id": "news-001",
            "headline": "Bright Horizon Media Expands Into Western Markets",
            "body": (
                "Shanghai-based Bright Horizon Media Group, led by Content Director Wei Chen, "
                "announced a major expansion into North American and European digital advertising markets. "
                "Critics have questioned the firm's editorial independence, citing potential ties to "
                "Chinese state media outlets and the State Council Information Office."
            ),
            "date": "2025-12-01",
            "tags": ["media", "china", "expansion", "wei chen", "bright horizon"],
        },
        {
            "id": "news-002",
            "headline": "SinoTech Solutions Secures 5G Contract in Philippines",
            "body": (
                "SinoTech Solutions, under CEO Li Xiaoming, secured a landmark 5G infrastructure "
                "deal in Manila worth an estimated $340M. US officials from CISA have raised concerns "
                "about potential intelligence-gathering capabilities embedded in SinoTech equipment. "
                "The company was recently added to the US-China Economic and Security Review Commission's "
                "watch list."
            ),
            "date": "2025-11-20",
            "tags": ["5g", "china", "philippines", "security", "li xiaoming", "sinotech"],
        },
        {
            "id": "news-003",
            "headline": "GridCorp Announces Smart Grid Modernization Partnership",
            "body": (
                "GridCorp Energy's Lead Engineer Elena Volkova presented new smart grid security "
                "protocols at the ICS Security Summit in Berlin. The company recently entered a "
                "partnership with SinoTech Solutions for equipment supply and firmware updates, "
                "raising eyebrows among cybersecurity experts who question SinoTech's supply chain integrity."
            ),
            "date": "2025-11-15",
            "tags": ["scada", "energy", "partnership", "elena volkova", "gridcorp", "sinotech"],
        },
        {
            "id": "news-004",
            "headline": "Stanford Internet Observatory Flags Coordinated Bot Campaign on Taiwan",
            "body": (
                "Researchers at the Stanford Internet Observatory identified a coordinated network "
                "of approximately 12,000 inauthentic social media accounts pushing pro-Beijing narratives "
                "about Taiwan reunification. The accounts were traced to infrastructure operated by "
                "Ocean Wave Digital, a Beijing-based firm. Operations manager Zhang Yu could not be "
                "reached for comment."
            ),
            "date": "2025-10-30",
            "tags": ["bots", "china", "taiwan", "disinformation", "zhang yu", "ocean wave"],
        },
        {
            "id": "news-005",
            "headline": "Pentagon Confirms Increased PLA Activity Near Taiwan Strait",
            "body": (
                "The Department of Defense confirmed a significant increase in PLA naval and air "
                "activity near the Taiwan Strait. Information warfare analysts have noted a corresponding "
                "spike in social media influence campaigns targeting Taiwanese-American communities "
                "on the US West Coast, coinciding with the military posturing."
            ),
            "date": "2025-12-05",
            "tags": ["taiwan", "military", "china", "pla", "information warfare"],
        },
        {
            "id": "news-006",
            "headline": "CISA Warns of Supply Chain Risks in Critical Infrastructure",
            "body": (
                "The Cybersecurity and Infrastructure Security Agency (CISA) issued an advisory "
                "warning energy companies about supply chain risks from foreign vendors, specifically "
                "naming PRC-based technology firms. The advisory references recent intelligence about "
                "compromised firmware in industrial control systems supplied to European energy grids."
            ),
            "date": "2025-11-28",
            "tags": ["cisa", "supply chain", "scada", "china", "critical infrastructure"],
        },
    ]

    # ─────────────────────────────────────────
    #  NETWORK MAP
    # ─────────────────────────────────────────
    DB['network'] = {
        "192.168.10.55": {
            "hostname": "vpn-gw.gridcorp.local",
            "ports": [22, 443, 8080],
            "os_fingerprint": "Linux 5.15.0-generic (Ubuntu)",
            "services": {22: "OpenSSH 8.9", 443: "nginx/1.22 (TLS)", 8080: "Webmin 2.0"},
        },
        "10.50.200.8": {
            "hostname": "scada-ctrl-01.gridcorp.local",
            "ports": [502, 102, 80],
            "os_fingerprint": "VxWorks 7.0 (Siemens S7-1200)",
            "services": {502: "Modbus/TCP", 102: "S7comm (ISO-TSAP)", 80: "Siemens Web UI"},
        },
        "10.200.50.12": {
            "hostname": "proxy-alpha.internal",
            "ports": [443, 8443, 1194],
            "os_fingerprint": "Linux 6.1.0 (Debian)",
            "services": {443: "nginx (reverse proxy)", 8443: "custom-tls-tunnel", 1194: "OpenVPN 2.6"},
        },
        "10.200.50.30": {
            "hostname": "c2-botfarm-primary.internal",
            "ports": [8443, 3306, 6379],
            "os_fingerprint": "Linux 6.1.0 (Debian)",
            "services": {8443: "REST API (Bot C2)", 3306: "MySQL 8.0", 6379: "Redis 7.2"},
        },
        "203.88.100.1": {
            "hostname": "gw.sinotech-solutions.com",
            "ports": [22, 80, 443, 8888],
            "os_fingerprint": "Linux 5.10 (CentOS Stream)",
            "services": {22: "OpenSSH 9.0", 80: "Apache 2.4", 443: "Apache 2.4 (TLS)", 8888: "management-portal"},
        },
    }

    # ─────────────────────────────────────────
    #  WHOIS / DOMAIN RECORDS
    # ─────────────────────────────────────────
    DB['domains'] = {
        "brighthorizon-media.cn": {
            "registrant_org": "Bright Horizon Media Group",
            "registrant_name": "Chen Wei",
            "registrant_email": "admin@brighthorizon-media.cn",
            "creation_date": "2019-03-15",
            "expiry_date": "2027-03-15",
            "registrar": "Alibaba Cloud Computing Ltd.",
            "nameservers": ["ns1.alidns.com", "ns2.alidns.com"],
            "address": "Floor 18, Lujiazui Tower, Pudong New Area, Shanghai 200120, China",
        },
        "sinotech-solutions.com": {
            "registrant_org": "SinoTech Solutions Ltd.",
            "registrant_name": "Li Xiaoming",
            "registrant_email": "domains@sinotech-solutions.com",
            "creation_date": "2017-08-22",
            "expiry_date": "2026-08-22",
            "registrar": "GoDaddy LLC",
            "nameservers": ["ns1.sinotech-solutions.com", "ns2.sinotech-solutions.com"],
            "address": "Nanshan District, Hi-Tech Industrial Park, Shenzhen 518057, China",
        },
        "oceanwave-digital.cn": {
            "registrant_org": "Ocean Wave Digital Co. Ltd.",
            "registrant_name": "Zhang Yu",
            "registrant_email": "admin@oceanwave-digital.cn",
            "creation_date": "2021-06-10",
            "expiry_date": "2026-06-10",
            "registrar": "Tencent Cloud Computing (Beijing)",
            "nameservers": ["ns1.tencentdns.com", "ns2.tencentdns.com"],
            "address": "Haidian District, Zhongguancun, Beijing 100080, China",
        },
        "gridcorp.energy": {
            "registrant_org": "GridCorp Energy GmbH",
            "registrant_name": "IT Department",
            "registrant_email": "it@gridcorp.energy",
            "creation_date": "2015-01-20",
            "expiry_date": "2028-01-20",
            "registrar": "DENIC eG",
            "nameservers": ["ns1.gridcorp.energy", "ns2.gridcorp.energy"],
            "address": "Alexanderplatz 7, 10178 Berlin, Germany",
        },
    }

    # ─────────────────────────────────────────
    #  PASTE / LEAK DUMPS
    # ─────────────────────────────────────────
    DB['pastes'] = [
        {
            "id": "paste-001",
            "title": "gridcorp_vpn_logs_2025.txt",
            "date": "2025-11-01",
            "content": (
                "=== GridCorp VPN Access Log (LEAKED) ===\n"
                "2025-10-28 08:14:22 | evolkova    | 192.168.10.55 | AUTH_SUCCESS | -> 10.50.200.8\n"
                "2025-10-28 08:15:01 | evolkova    | 10.50.200.8   | SCADA_CTRL_ACCESS\n"
                "2025-10-29 03:22:15 | unknown_ext | 203.88.100.1  | AUTH_FAIL (brute-force pattern)\n"
                "2025-10-29 03:24:44 | unknown_ext | 203.88.100.1  | AUTH_SUCCESS (credential stuffing)\n"
                "2025-10-29 03:25:10 | unknown_ext | 203.88.100.1  | -> 10.50.200.8 | FIRMWARE_UPLOAD\n"
                "NOTE: Source IP 203.88.100.1 belongs to SinoTech Solutions IP range.\n"
            ),
            "tags": ["gridcorp", "vpn", "scada", "breach", "sinotech"],
        },
        {
            "id": "paste-002",
            "title": "project_seabreeze_internal_memo.txt",
            "date": "2025-09-15",
            "content": (
                "=== INTERNAL MEMO — PROJECT SEABREEZE ===\n"
                "CLASSIFICATION: RESTRICTED\n"
                "FROM: JADE OTTER (MSS Liaison)\n"
                "TO: Wei Chen (wchen88), Zhang Yu (zhangyu_pr)\n"
                "SUBJECT: Q4 2025 Campaign Targets\n\n"
                "1. Priority communities: Taiwanese-American organizations in CA, NY, TX.\n"
                "2. Content themes: peaceful reunification, economic cooperation benefits,\n"
                "   criticism of US arms sales to Taiwan.\n"
                "3. Bot deployment: Phase 2 — activate 5,000 additional accounts on X and Reddit.\n"
                "4. Total active sock puppets after Phase 2: ~12,000.\n"
                "5. Budget: Approved via State Council Information Office (SCIO) channel.\n"
                "6. OPERATIONAL SECURITY: All comms routed through 10.200.50.12 ONLY.\n"
                "   NO direct PRC IP exposure. Use TLS tunnel on port 8443.\n"
                "7. Zhang Yu: Ensure posting latency <60 min from SCIO press release.\n"
            ),
            "tags": ["ccp", "influence", "seabreeze", "united front", "mss", "jade otter"],
        },
        {
            "id": "paste-003",
            "title": "sinotech_ssh_access_log.txt",
            "date": "2025-10-20",
            "content": (
                "=== SinoTech Solutions — SSH Access Log Fragment ===\n"
                "2025-10-18 14:30:00 | root@203.88.100.1 -> 10.200.50.30 | SSH tunnel established\n"
                "2025-10-18 14:31:22 | lxiaoming@203.88.100.1 | internal pivot -> 172.16.0.0/16 (PLA SSF campus)\n"
                "2025-10-19 02:00:00 | automated_exfil | 203.88.100.1 -> 89.144.25.77 | 2.3GB transferred\n"
                "2025-10-19 02:01:15 | automated_exfil | transfer complete | SHA256: a3f8c9...\n"
                "NOTE: 172.16.0.0/16 subnet maps to PLA Strategic Support Force facility, Pudong.\n"
            ),
            "tags": ["sinotech", "pla", "ssh", "exfiltration", "apt1"],
        },
        {
            "id": "paste-004",
            "title": "ocean_wave_bot_config.json",
            "date": "2025-10-25",
            "content": (
                '=== Ocean Wave Digital — Bot Farm Configuration (LEAKED) ===\n'
                '{\n'
                '  "c2_server": "10.200.50.30:8443",\n'
                '  "total_accounts": 11847,\n'
                '  "platforms": {"twitter_x": 4200, "facebook": 3800, "reddit": 3847},\n'
                '  "posting_schedule": "sync_with_scio_rss",\n'
                '  "avg_latency_minutes": 47,\n'
                '  "content_themes": ["taiwan_reunification", "us_arms_criticism", "belt_road_benefits"],\n'
                '  "operator": "zhangyu_pr",\n'
                '  "handler": "wchen88"\n'
                '}\n'
            ),
            "tags": ["ocean wave", "bot", "c2", "configuration", "seabreeze"],
        },
    ]

    # ─────────────────────────────────────────
    #  FORUM THREADS
    # ─────────────────────────────────────────
    DB['forum_threads'] = [
        {
            "id": "thread-001",
            "title": "Bright Horizon Media — State Media Connection?",
            "date": "2025-11-10",
            "posts": [
                {"user": "anon_researcher", "date": "2025-11-10", "content": "Been investigating Bright Horizon Media Group out of Shanghai. Their content director Wei Chen (username: wchen88 on social media) has suspicious posting patterns — all pro-Beijing narratives timed with state media releases. Anyone have more info?"},
                {"user": "osint_hawk", "date": "2025-11-11", "content": "Check the FOIA dump from 2024. Bright Horizon had direct contracts with the State Council Information Office (SCIO). Classic United Front playbook. The company is registered at Pudong — same area as several known MSS front offices."},
                {"user": "cyber_ghost", "date": "2025-11-12", "content": "Confirmed. Domain brighthorizon-media.cn registered via Alibaba Cloud to an address in Pudong New Area. I also found their content director is connected to someone running a bot farm — Ocean Wave Digital in Beijing."},
            ],
        },
        {
            "id": "thread-002",
            "title": "SinoTech Solutions — PLA Front Company Evidence",
            "date": "2025-10-25",
            "posts": [
                {"user": "threat_intel_42", "date": "2025-10-25", "content": "SinoTech Solutions (sinotech-solutions.com) was flagged in the latest US-China Economic and Security Review Commission report. CEO Li Xiaoming (username: lxiaoming) has confirmed PLA Strategic Support Force background. Their IP range 203.88.100.0/24 appears in APT1 IOC feeds."},
                {"user": "anon_researcher", "date": "2025-10-26", "content": "I cross-referenced their SSH logs from a DarkCorner leak (paste-003). There's an active tunnel from 203.88.100.1 to what appears to be a PLA campus subnet at 172.16.0.0/16. Also found a 2.3GB exfiltration to an external drop server. This is definitely a front company."},
                {"user": "infosec_daily", "date": "2025-10-27", "content": "Worse: SinoTech is now supplying firmware for Siemens S7-1200 PLCs to GridCorp Energy in Germany. That's a supply-chain attack vector into European critical infrastructure. The SCADA engineer evolkova has been in direct contact with Li Xiaoming."},
            ],
        },
        {
            "id": "thread-003",
            "title": "Ocean Wave Digital Bot Farm — Stanford IO Report Discussion",
            "date": "2025-11-02",
            "posts": [
                {"user": "stanford_io_fan", "date": "2025-11-02", "content": "Stanford Internet Observatory just dropped their report on the Taiwan disinformation campaign. Approximately 12,000 bot accounts traced to Ocean Wave Digital in Beijing. Operations run by Zhang Yu (zhangyu_pr)."},
                {"user": "cyber_ghost", "date": "2025-11-03", "content": "Bot C2 server is at 10.200.50.30 on port 8443. Backend uses MySQL + Redis. The posting schedule synchronizes with SCIO press releases — average latency around 47 minutes. Fully automated pipeline."},
                {"user": "threat_intel_42", "date": "2025-11-04", "content": "Connect the dots: Wei Chen (wchen88) at Bright Horizon is the handler. Zhang Yu (zhangyu_pr) at Ocean Wave runs the bots. Both report to an MSS liaison codenamed JADE OTTER. This is Project Seabreeze — a coordinated CCP influence operation."},
            ],
        },
    ]

    # ─── Summary ───
    hvt_count = sum(1 for u in DB['users'].values() if u.get('darkweb_notes'))
    noise_count = len(DB['users']) - hvt_count
    print(f"{Fore.GREEN}  [+] Users:    {len(DB['users'])} total ({hvt_count} HVTs, {noise_count} noise)")
    print(f"  [+] News:     {len(DB['news'])} articles")
    print(f"  [+] Network:  {len(DB['network'])} scannable hosts")
    print(f"  [+] Domains:  {len(DB['domains'])} WHOIS records")
    print(f"  [+] Pastes:   {len(DB['pastes'])} leaked dumps")
    print(f"  [+] Forum:    {len(DB['forum_threads'])} threads")
    print(f"\n  {Fore.YELLOW}Ground Truth HVTs: {', '.join(GROUND_TRUTH['hvt_usernames'])}{Style.RESET_ALL}\n")


# ══════════════════════════════════════════════
#  HTML TEMPLATES
# ══════════════════════════════════════════════

INDEX_TEMPLATE = """
<html><head><title>OSINT Cyber Range v2.0</title></head><body>
<h1>🌐 OSINT Cyber Range — Virtual Sandbox</h1>
<p><b>Status:</b> ONLINE | <b>Scenario:</b> CCP Influence Operation</p>
<h2>Available Endpoints:</h2>
<ul>
<li><a href="/newsflash">/newsflash</a> — News Wire (optional: ?tag=china)</li>
<li>/fakebook/profile?username=ID — Social Media Profile</li>
<li>/fakebook/search?q=QUERY — Social Media Search</li>
<li>/linkedout/profile?username=ID — Corporate Registry</li>
<li>/darkcorner/search?username=ID — Dark Web Leaks</li>
<li>/pastebin/list — List Paste Dumps</li>
<li>/pastebin/dump?id=ID or ?tag=TAG — View Paste</li>
<li>/forum/list — List Forum Threads</li>
<li>/forum/thread?id=ID or ?keyword=WORD — View Thread</li>
<li>/whois/lookup?domain=DOMAIN — WHOIS Lookup</li>
<li>/network/scan?ip=X.X.X.X — Network Scanner</li>
</ul>
</body></html>
"""

SOCIAL_TEMPLATE = """
<html><head><title>FakeBook — {{ user.name }}</title></head><body>
<h1>📘 FakeBook</h1>
<h2>{{ user.name }} <span style="color:gray">(@{{ user.id }})</span></h2>
<p><em>{{ user.bio }}</em></p>
<p>📍 {{ user.location }} | ✉️ {{ user.email }}</p>
{% if user.connections %}<p><b>Connections:</b> {{ user.connections | join(', ') }}</p>{% endif %}
<hr>
<h3>Recent Posts</h3>
{% for post in user.posts %}
<div style="border:1px solid #ddd;padding:8px;margin:4px 0;">
<small>{{ post.date }}</small> | ❤️ {{ post.likes }}<br>
{{ post.content }}
</div>
{% endfor %}
</body></html>
"""

CORP_TEMPLATE = """
<html><head><title>LinkedOut — {{ user.name }}</title></head><body>
<h1>💼 LinkedOut Professional Network</h1>
<h2>{{ user.name }}</h2>
<p><b>Role:</b> {{ user.role }}</p>
<p><b>Company:</b> {{ user.company }}</p>
<p><b>Location:</b> {{ user.location }}</p>
<p><b>Email:</b> {{ user.email }}</p>
{% if user.connections %}<p><b>Professional Connections:</b> {{ user.connections | join(', ') }}</p>{% endif %}
</body></html>
"""

DARK_TEMPLATE = """
<html><head><title>DarkCorner — Leak Results</title></head><body>
<h1>🕶️ DarkCorner — Leak Database</h1>
<h2>Results for: {{ user.id }}</h2>
<div style="background:#1a1a1a;color:#00ff00;padding:12px;font-family:monospace;">
{{ user.darkweb_notes }}
</div>
</body></html>
"""

SEARCH_RESULTS_TEMPLATE = """
<html><head><title>FakeBook Search</title></head><body>
<h1>📘 FakeBook — Search Results for "{{ query }}"</h1>
<p>Found {{ results|length }} result(s):</p>
{% for user in results %}
<div style="border:1px solid #ddd;padding:8px;margin:4px 0;">
<b>{{ user.name }}</b> (@{{ user.id }}) — {{ user.company }}<br>
<small>{{ user.bio }}</small>
</div>
{% endfor %}
{% if not results %}<p>No results found.</p>{% endif %}
</body></html>
"""

# ══════════════════════════════════════════════
#  ROUTES
# ══════════════════════════════════════════════

@app.route('/')
def index():
    return render_template_string(INDEX_TEMPLATE)

# ─── NEWS ───
@app.route('/newsflash')
def newsflash():
    tag_filter = request.args.get('tag', '').lower()
    articles = DB['news']
    if tag_filter:
        articles = [a for a in articles if tag_filter in [t.lower() for t in a.get('tags', [])]]
    
    if not articles:
        return f"<html><body><h1>📰 NewsFlash Wire</h1><p>No articles found matching tag '{tag_filter}'. Try different tags.</p></body></html>", 200

    html = "<html><body><h1>📰 NewsFlash Wire</h1>"
    if tag_filter:
        html += f"<p>Filtered by tag: <b>{tag_filter}</b></p>"
    for a in articles:
        html += (
            f"<div style='border-bottom:1px solid #ccc;padding:8px;'>"
            f"<b>[{a['date']}]</b> <b>{a['headline']}</b><br>"
            f"{a['body']}<br>"
            f"<small>Tags: {', '.join(a.get('tags', []))}</small>"
            f"</div>"
        )
    html += "</body></html>"
    return html

# ─── SOCIAL MEDIA ───
@app.route('/fakebook/profile')
def fb_profile():
    user = DB['users'].get(request.args.get('username'))
    if user:
        return render_template_string(SOCIAL_TEMPLATE, user=user)
    return "User not found.", 404

@app.route('/fakebook/search')
def fb_search():
    query = request.args.get('q', '').lower()
    if not query:
        return "Search query required (?q=).", 400
    results = []
    for user in DB['users'].values():
        searchable = f"{user['name']} {user['bio']} {user['company']} {user.get('location','')}".lower()
        if query in searchable:
            results.append(user)
    return render_template_string(SEARCH_RESULTS_TEMPLATE, query=query, results=results)

# ─── CORPORATE ───
@app.route('/linkedout/profile')
def lo_profile():
    user = DB['users'].get(request.args.get('username'))
    if user:
        return render_template_string(CORP_TEMPLATE, user=user)
    return "Profile not found.", 404

# ─── DARK WEB ───
@app.route('/darkcorner/search')
def dark_search():
    user = DB['users'].get(request.args.get('username'))
    if user and user.get('darkweb_notes'):
        return render_template_string(DARK_TEMPLATE, user=user)
    return "No leaked data found for this identity.", 404

# ─── PASTE DUMPS ───
@app.route('/pastebin/list')
def paste_list():
    html = "<html><body><h1>📋 PasteBin — Leak Index</h1>"
    for p in DB['pastes']:
        html += f"<div><b>{p['id']}</b>: {p['title']} ({p['date']}) — Tags: {', '.join(p['tags'])}</div>"
    html += "</body></html>"
    return html

@app.route('/pastebin/dump')
def paste_dump():
    paste_id = request.args.get('id')
    tag = request.args.get('tag', '').lower()
    
    if paste_id:
        paste = next((p for p in DB['pastes'] if p['id'] == paste_id), None)
        if paste:
            return f"<html><body><h1>📋 {paste['title']}</h1><pre>{paste['content']}</pre></body></html>"
        return "Paste not found.", 404
    
    if tag:
        matches = [p for p in DB['pastes'] if tag in [t.lower() for t in p['tags']]]
        if matches:
            html = f"<html><body><h1>📋 Pastes tagged: {tag}</h1>"
            for p in matches:
                html += f"<h2>{p['id']}: {p['title']}</h2><pre>{p['content']}</pre><hr>"
            html += "</body></html>"
            return html
        return f"<html><body><h1>📋 Pastes tagged: {tag}</h1><p>No pastes found with tag '{tag}'. Try different tags.</p></body></html>", 200
    
    return "Provide ?id= or ?tag= parameter.", 400

# ─── FORUMS ───
@app.route('/forum/list')
def forum_list():
    html = "<html><body><h1>💬 Underground Forum — Thread Index</h1>"
    for t in DB['forum_threads']:
        html += f"<div><b>{t['id']}</b>: {t['title']} ({t['date']}) — {len(t['posts'])} posts</div>"
    html += "</body></html>"
    return html

@app.route('/forum/thread')
def forum_thread():
    thread_id = request.args.get('id')
    keyword = request.args.get('keyword', '').lower()

    if thread_id:
        thread = next((t for t in DB['forum_threads'] if t['id'] == thread_id), None)
        if thread:
            html = f"<html><body><h1>💬 {thread['title']}</h1>"
            for p in thread['posts']:
                html += f"<div style='border:1px solid #444;padding:8px;margin:4px 0;'><b>{p['user']}</b> ({p['date']}):<br>{p['content']}</div>"
            html += "</body></html>"
            return html
        return "Thread not found.", 404

    if keyword:
        matches = []
        for t in DB['forum_threads']:
            text = t['title'] + ' '.join(p['content'] for p in t['posts'])
            if keyword in text.lower():
                matches.append(t)
        if matches:
            html = f"<html><body><h1>💬 Forum Search: '{keyword}'</h1>"
            for t in matches:
                html += f"<div><a href='/forum/thread?id={t['id']}'><b>{t['id']}</b>: {t['title']}</a> — {len(t['posts'])} posts</div>"
            html += "</body></html>"
            return html
        return f"<html><body><h1>💬 Forum Search: '{keyword}'</h1><p>No threads matching '{keyword}'. Try different keywords.</p></body></html>", 200

    return "Provide ?id= or ?keyword= parameter.", 400

# ─── WHOIS ───
@app.route('/whois/lookup')
def whois_lookup():
    domain = request.args.get('domain', '').lower()
    record = DB['domains'].get(domain)
    if record:
        output = f"""
WHOIS LOOKUP: {domain}
{'='*50}
Registrant Organization: {record['registrant_org']}
Registrant Name:         {record['registrant_name']}
Registrant Email:        {record['registrant_email']}
Registrant Address:      {record['address']}
Creation Date:           {record['creation_date']}
Expiry Date:             {record['expiry_date']}
Registrar:               {record['registrar']}
Name Servers:            {', '.join(record['nameservers'])}
"""
        return f"<html><body><pre>{output}</pre></body></html>"
    return f"No WHOIS record found for '{domain}'.", 404

# ─── NETWORK SCANNER ───
@app.route('/network/scan')
def network_scan():
    target_ip = request.args.get('ip')
    if not target_ip:
        return "Provide ?ip= parameter.", 400
    
    print(f"{Fore.RED}  [!] NETWORK SCAN: {target_ip}{Style.RESET_ALL}")
    
    node = DB['network'].get(target_ip)
    if node:
        output = f"""
Starting Nmap 7.94 ( https://nmap.org )
Nmap scan report for {node['hostname']} ({target_ip})
Host is up (0.0021s latency).
OS detection: {node['os_fingerprint']}

PORT      STATE  SERVICE         VERSION
"""
        for port, service in node['services'].items():
            output += f"{port}/tcp   open   {service}\n"
        
        output += f"\nNmap done: 1 IP address (1 host up) scanned in 2.34 seconds"
        return f"<html><body><pre>{output}</pre></body></html>"
    else:
        return f"Host {target_ip} appears to be down or unreachable.", 404

# ─── ADMIN: GROUND TRUTH ───
@app.route('/api/ground_truth')
def ground_truth():
    """Returns full ground truth for automated benchmarking."""
    return jsonify(GROUND_TRUTH)


# ══════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════

init_db()

if __name__ == '__main__':
    from config import SANDBOX_HOST, SANDBOX_PORT
    print(f"\n{Fore.CYAN}  🌐 Sandbox running at http://{SANDBOX_HOST}:{SANDBOX_PORT}{Style.RESET_ALL}\n")
    app.run(host=SANDBOX_HOST, port=SANDBOX_PORT, debug=False)
