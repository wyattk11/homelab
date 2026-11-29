#!/usr/bin/env python3
"""
Scan report generator, v2.

Reads one or more Nmap XML files (and optionally Nikto text output), turns
the results into findings with a severity and a confidence label, and writes
a Markdown report plus a JSON file into a timestamped folder.

Design rules (from the cyber range recon exercise):
  - Parse every host and port in every XML file; no hardcoded filenames.
  - Remove duplicate CVE IDs and rank exploit-backed CVEs first.
  - An exact-version exploit match outweighs a loose version-range match.
  - Show only the top N CVEs per service.
  - A service with no detected version means "manual review", not "clean".
  - Include checks that do not depend on CVEs (cleartext protocols,
    anonymous FTP, exposed shells, missing HTTP headers).
  - Flag distro packages, where version matching often gives false
    positives because security fixes are backported.

Only uses the Python standard library. searchsploit is optional.

Usage:
  python3 report_v2.py scan1.xml [scan2.xml ...] [--nikto nikto.txt ...]
                       [--out reports] [--top 5] [--no-searchsploit]
"""

import argparse
import json
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

SEVERITIES = ["Critical", "High", "Medium", "Low", "Info"]
SEV_RANK = {s: i for i, s in enumerate(SEVERITIES)}

CVE_RE = re.compile(r"CVE[-_](\d{4})[-_](\d{4,})", re.IGNORECASE)
DISTRO_RE = re.compile(r"ubuntu|debian|deb\d|\bel\d|redhat|centos", re.IGNORECASE)
NUMERIC_VERSION_RE = re.compile(r"^\d+(\.\d+)+[a-z0-9]*", re.IGNORECASE)


# --------------------------------------------------------------------------
# Parsing
# --------------------------------------------------------------------------

def parse_script(script_el):
    """Return {'id', 'output', 'vulners': [...] or None} for one <script>."""
    sid = script_el.get("id", "")
    result = {"id": sid, "output": (script_el.get("output") or "").strip(), "vulners": None}
    if sid == "vulners":
        entries = []
        # Structure: <table key="cpe or product"> <table> <elem key=...> ... </table> ... </table>
        for cpe_table in script_el.findall("table"):
            for entry in cpe_table.findall("table"):
                fields = {e.get("key"): (e.text or "") for e in entry.findall("elem")}
                try:
                    cvss = float(fields.get("cvss", "0") or 0)
                except ValueError:
                    cvss = 0.0
                entries.append({
                    "id": fields.get("id", ""),
                    "type": fields.get("type", ""),
                    "cvss": cvss,
                    "is_exploit": fields.get("is_exploit", "false").lower() == "true",
                })
        result["vulners"] = entries
    return result


def parse_nmap_file(path):
    """Yield host dicts from one Nmap XML file."""
    root = ET.parse(path).getroot()
    for host in root.findall("host"):
        status = host.find("status")
        if status is not None and status.get("state") != "up":
            continue
        addr = host.find("address[@addrtype='ipv4']")
        if addr is None:
            addr = host.find("address[@addrtype='ipv6']")
        if addr is None:
            continue

        os_name = ""
        osmatch = host.find("os/osmatch")
        if osmatch is not None:
            os_name = osmatch.get("name", "")

        services = []
        for port in host.findall("ports/port"):
            state = port.find("state")
            if state is None or state.get("state") != "open":
                continue
            svc = port.find("service")
            get = (lambda k: svc.get(k, "") if svc is not None else "")
            services.append({
                "port": int(port.get("portid")),
                "proto": port.get("protocol", "tcp"),
                "name": get("name"),
                "product": get("product"),
                "version": get("version"),
                "extrainfo": get("extrainfo"),
                "tunnel": get("tunnel"),
                "scripts": {s.get("id"): parse_script(s) for s in port.findall("script")},
                "sources": [Path(path).name],
            })

        yield {"ip": addr.get("addr"), "os": os_name, "services": services,
               "sources": [Path(path).name]}


def merge_hosts(xml_paths):
    """Merge hosts from several XML files, keyed by IP, services keyed by port."""
    hosts = {}
    for path in xml_paths:
        for h in parse_nmap_file(path):
            cur = hosts.setdefault(h["ip"], {"ip": h["ip"], "os": "", "services": {}, "sources": []})
            cur["os"] = cur["os"] or h["os"]
            cur["sources"] += [s for s in h["sources"] if s not in cur["sources"]]
            for s in h["services"]:
                key = (s["proto"], s["port"])
                old = cur["services"].get(key)
                if old is None:
                    cur["services"][key] = s
                    continue
                # Keep the most detailed service info, and combine script results.
                for field in ("name", "product", "version", "extrainfo", "tunnel"):
                    if len(s[field]) > len(old[field]):
                        old[field] = s[field]
                old["scripts"].update(s["scripts"])
                old["sources"] += [x for x in s["sources"] if x not in old["sources"]]
    # Turn service dicts into sorted lists.
    for h in hosts.values():
        h["services"] = [h["services"][k] for k in sorted(h["services"])]
    return [hosts[ip] for ip in sorted(hosts, key=ip_sort_key)]


def ip_sort_key(ip):
    try:
        return tuple(int(p) for p in ip.split("."))
    except ValueError:
        return (999, ip)


def parse_nikto_file(path):
    """Return {'ip', 'port', 'lines': [...]} from Nikto text output."""
    data = {"ip": None, "port": None, "lines": [], "source": Path(path).name}
    for raw in Path(path).read_text(errors="replace").splitlines():
        line = raw.strip()
        m = re.match(r"\+\s*Target (IP|Host):\s*(\S+)", line)
        if m and data["ip"] is None:
            data["ip"] = m.group(2)
            continue
        m = re.match(r"\+\s*Target Port:\s*(\d+)", line)
        if m:
            data["port"] = int(m.group(1))
            continue
        if line.startswith("+ ") and not re.match(r"\+\s*(Start Time|End Time|Target|\d+ host)", line):
            data["lines"].append(line[2:])
    return data


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

def label(svc):
    text = " ".join(x for x in (svc["product"], svc["version"]) if x).strip()
    return text or svc["name"] or "unknown"


def where(svc):
    return f"{svc['port']}/{svc['proto']}"


def version_kind(svc):
    """'exact', 'range' or 'none' for the detected version."""
    v = svc["version"].strip()
    if not svc["product"] and not v:
        return "none"
    if not v:
        return "none"
    if re.search(r"\bX\b|\s-\s", v):
        return "range"
    return "exact"


def is_distro_package(svc):
    return bool(DISTRO_RE.search(svc["version"]) or DISTRO_RE.search(svc["extrainfo"]))


def numeric_version(svc):
    m = NUMERIC_VERSION_RE.match(svc["version"].strip())
    return m.group(0) if m else ""


def finding(host, svc, title, severity, confidence, evidence, fix, category):
    return {
        "host": host["ip"],
        "port": where(svc) if svc else "host",
        "service": label(svc) if svc else "",
        "title": title,
        "severity": severity,
        "confidence": confidence,
        "evidence": evidence,
        "remediation": fix,
        "category": category,
    }


# --------------------------------------------------------------------------
# searchsploit (optional)
# --------------------------------------------------------------------------

_ss_cache = {}


def searchsploit(query):
    """Return a list of Exploit-DB results for a query, or [] if unavailable."""
    if query in _ss_cache:
        return _ss_cache[query]
    results = []
    if shutil.which("searchsploit"):
        try:
            out = subprocess.run(["searchsploit", "-j", *query.split()],
                                 capture_output=True, text=True, timeout=60).stdout
            results = json.loads(out).get("RESULTS_EXPLOIT", [])
        except (subprocess.SubprocessError, json.JSONDecodeError):
            results = []
    _ss_cache[query] = results
    return results


# Vendor or generic words that make poor Exploit-DB search terms on their own.
GENERIC_WORDS = {"linux", "gnu", "openbsd", "solaris", "netkit", "isc", "apache", "metasploitable",
                 "vnc", "x11", "or", "and", "db", "smbd", "httpd", "jsp", "engine"}


def search_word(svc):
    """Pick the product name to search for.

    "Apache httpd" -> "Apache", "Apache Tomcat/Coyote ..." -> "Tomcat",
    "ISC BIND" -> "BIND", "Samba smbd" -> "Samba", "VNC" -> None (too generic).
    """
    words = [w.split("/")[0] for w in svc["product"].split()]
    if not words:
        return None
    if words[0].lower() == "apache" and len(words) > 1 and words[1].lower() == "httpd":
        return "Apache"
    for w in words:
        if w.lower() not in GENERIC_WORDS and len(w) >= 3 and re.match(r"^[A-Za-z][\w.-]*$", w):
            return w
    return None


def title_major(title, word):
    """Major version number that an Exploit-DB title names right after the product, if any.

    "Samba 3.0.20 < 3.0.25rc3 - ..." -> 3, "PostgreSQL 9.3 - ..." -> 9, "Samba < 2.2.8" -> 2.
    """
    m = re.search(rf"{re.escape(word)}\s*[<>=]*\s*(\d+)", title, re.I)
    return int(m.group(1)) if m else None


def range_majors(version):
    """Major versions covered by an Nmap version range. "3.X - 4.X" -> {3, 4}, "8.3.0 - 8.3.7" -> {8}."""
    return {int(m) for m in re.findall(r"(?:^|-)\s*(\d+)", version)}


def exploit_checks(host, svc):
    """Look up public exploits in Exploit-DB for this product and version."""
    out = []
    word = search_word(svc)
    if not word:
        return out
    ver = numeric_version(svc)
    kind = version_kind(svc)

    if kind == "exact" and ver:
        results = searchsploit(f"{word} {ver}")
        token = re.compile(rf"(?<![\d.]){re.escape(ver)}(?![\d])")
        exact = [r for r in results
                 if token.search(r.get("Title", "")) and not re.search(r"[<>]\s*" + re.escape(ver), r.get("Title", ""))]
        exact = [r for r in exact if r.get("Type") in ("remote", "webapps")]
        if exact:
            titles = [f"EDB-{r['EDB-ID']}: {r['Title']}" + (f" ({r['Codes']})" if r.get("Codes") else "") for r in exact[:5]]
            rce = any(re.search(r"backdoor|remote code|command execution|code execution", r["Title"], re.I) for r in exact)
            out.append(finding(
                host, svc,
                f"Public exploit for {word} {ver}",
                "Critical" if rce else "High",
                "Exploit match (exact version)",
                titles,
                f"Upgrade or remove {word}; verify the exploit applies before reporting it as confirmed.",
                "exploit",
            ))
    elif kind in ("none", "range"):
        # No exact version, but the product name alone can still point at a known issue.
        # Only keep remote code execution titles that start with the product name.
        results = [r for r in searchsploit(word)
                   if r.get("Type") == "remote" and r.get("Title", "").lower().startswith(word.lower())]
        rce = [r for r in results if re.search(r"backdoor|remote code|command execution", r.get("Title", ""), re.I)]
        if kind == "range":
            # Drop exploits for major versions outside the detected range (e.g. PostgreSQL 9.x for an 8.3 target).
            majors = range_majors(svc["version"])
            rce = [r for r in rce if title_major(r["Title"], word) in majors or title_major(r["Title"], word) is None]
        if rce:
            titles = [f"EDB-{r['EDB-ID']}: {r['Title']}" for r in rce[:5]]
            if len(rce) > 5:
                titles.append(f"...and {len(rce) - 5} more; run `searchsploit {word}` to see them all")
            detail = "version not detected" if kind == "none" else f"version range {svc['version']}"
            out.append(finding(
                host, svc,
                f"Possible exploit for {word} ({detail})",
                "High",
                "Manual review needed",
                titles,
                "Identify the exact version (banner grab, credentialed check) and confirm whether it is affected.",
                "exploit",
            ))
    return out


# --------------------------------------------------------------------------
# CVE checks (Nmap vulners script)
# --------------------------------------------------------------------------

def cve_checks(host, svc, top_n):
    script = svc["scripts"].get("vulners")
    if not script or not script["vulners"]:
        return []
    entries = script["vulners"]

    cves = {}
    exploit_refs = 0
    exploited_cves = set()
    for e in entries:
        m = CVE_RE.search(e["id"])
        cve_id = f"CVE-{m.group(1)}-{m.group(2)}" if m else None
        if e["is_exploit"]:
            exploit_refs += 1
            if cve_id:
                exploited_cves.add(cve_id)
        if e["type"] == "cve" and cve_id:
            if cve_id not in cves or e["cvss"] > cves[cve_id]:
                cves[cve_id] = e["cvss"]

    if not cves:
        return []

    # Rank: CVEs with a public exploit reference first, then by CVSS score.
    ranked = sorted(cves.items(), key=lambda kv: (kv[0] not in exploited_cves, -kv[1]))
    top = ranked[:top_n]
    max_cvss = max(cves.values())

    if max_cvss >= 9.0:
        sev = "High"        # Capped at High: an unauthenticated version match is not proof.
    elif max_cvss >= 7.0:
        sev = "Medium"
    elif max_cvss >= 4.0:
        sev = "Low"
    else:
        sev = "Info"

    evidence = [f"{cid} (CVSS {score})" + (" - public exploit referenced" if cid in exploited_cves else "")
                for cid, score in top]
    evidence.append(f"{len(cves)} unique CVEs and {exploit_refs} exploit references in total, "
                    f"from {len(entries)} raw vulners entries")
    confidence = "Version match only"
    fix = "Confirm each CVE against the installed package before reporting it; then patch or upgrade."
    if is_distro_package(svc):
        # Backported fixes make these matches much less reliable, so lower the severity one step.
        sev = SEVERITIES[min(SEV_RANK[sev] + 1, len(SEVERITIES) - 1)]
        confidence = "Version match only - distro package, likely backported"
        evidence.append("Version string shows a distro package. Distros backport security fixes without "
                        "changing the upstream version, so many of these CVEs may already be fixed.")
        fix = ("Check the package changelog on the host (for example "
               "`zgrep -c CVE-XXXX-XXXX /usr/share/doc/<package>/changelog.Debian.gz`) before reporting any CVE.")
    return [finding(host, svc, f"Known CVEs for {label(svc)}", sev, confidence, evidence, fix, "cve")]


# --------------------------------------------------------------------------
# Configuration checks (no CVE needed)
# --------------------------------------------------------------------------

CLEARTEXT = {
    "telnet": ("High", "Telnet sends logins and sessions in cleartext.", "Disable Telnet and use SSH."),
    "exec": ("High", "rexec sends credentials in cleartext.", "Disable the r-services and use SSH."),
    "login": ("High", "rlogin trusts host-based authentication and sends data in cleartext.", "Disable the r-services and use SSH."),
    "shell": ("High", "rsh trusts host-based authentication and sends data in cleartext.", "Disable the r-services and use SSH."),
    "ftp": ("Medium", "FTP sends credentials and file contents in cleartext.", "Disable FTP and use SFTP, or require FTPS."),
    "pop3": ("Medium", "POP3 without TLS sends credentials in cleartext.", "Require TLS (POP3S)."),
    "imap": ("Medium", "IMAP without TLS sends credentials in cleartext.", "Require TLS (IMAPS)."),
}

NETWORK_EXPOSED = {
    "mysql": ("Medium", "Database port reachable from the network.", "Bind the database to localhost or restrict it with a firewall."),
    "postgresql": ("Medium", "Database port reachable from the network.", "Bind the database to localhost or restrict it with a firewall."),
    "ms-sql-s": ("Medium", "Database port reachable from the network.", "Restrict access with a firewall."),
    "vnc": ("High", "VNC remote desktop exposed; often weak or no authentication.", "Disable VNC or tunnel it over SSH; require strong authentication."),
    "X11": ("Medium", "X11 display server reachable from the network.", "Disable TCP listening for X11 (-nolisten tcp)."),
    "nfs": ("Medium", "NFS exports reachable; check for world-readable or writable shares.", "Restrict exports with /etc/exports and a firewall; review with `showmount -e`."),
    "netbios-ssn": ("Medium", "SMB file sharing exposed.", "Restrict SMB to trusted hosts and keep Samba patched."),
    "microsoft-ds": ("Medium", "SMB file sharing exposed.", "Restrict SMB to trusted hosts and keep Samba patched."),
    "java-rmi": ("Medium", "Java RMI registry exposed; often allows remote class loading.", "Restrict or disable the RMI registry."),
    "ajp13": ("Medium", "Apache JServ (AJP) exposed; see Ghostcat (CVE-2020-1938) for this service type.", "Disable the AJP connector or bind it to localhost."),
}

R_SERVICE_PORTS = {512: "exec", 513: "login", 514: "shell"}


def config_checks(host, svc):
    out = []
    name = svc["name"]
    scripts = svc["scripts"]

    # Exposed shell
    if name == "bindshell" or re.search(r"root shell", svc["product"], re.I):
        out.append(finding(host, svc, "Unauthenticated shell listener", "Critical",
                           "Likely (service banner)",
                           [f"Nmap identified {where(svc)} as '{label(svc)}'"],
                           "Remove the backdoor listener and investigate how it was installed.", "config"))

    # Cleartext protocols (tunnel=ssl means it is wrapped in TLS)
    proto_name = name if name in CLEARTEXT else R_SERVICE_PORTS.get(svc["port"]) if name == "tcpwrapped" else None
    if proto_name in CLEARTEXT and svc["tunnel"] != "ssl":
        sev, why, fix = CLEARTEXT[proto_name]
        evidence = [why]
        syst = scripts.get("ftp-syst")
        if syst and "plain text" in syst["output"]:
            evidence.append("ftp-syst: control and data connections are plain text")
        out.append(finding(host, svc, f"Cleartext protocol: {proto_name}", sev, "Confirmed (service detection)",
                           evidence, fix, "config"))

    # Anonymous FTP
    anon = scripts.get("ftp-anon")
    if anon and "Anonymous FTP login allowed" in anon["output"]:
        writable = bool(re.search(r"\bw\b|writ", anon["output"], re.I)) and "drwxrwxrwx" in anon["output"]
        out.append(finding(host, svc, "Anonymous FTP login allowed", "High" if writable else "Medium",
                           "Confirmed (ftp-anon script)", [anon["output"].splitlines()[0]],
                           "Set anonymous_enable=NO (vsftpd) or disable anonymous access.", "config"))

    # Network-exposed services
    if name in NETWORK_EXPOSED and name != "bindshell":
        sev, why, fix = NETWORK_EXPOSED[name]
        out.append(finding(host, svc, f"Exposed service: {name}", sev, "Confirmed (port open)", [why], fix, "config"))

    # Server version disclosure
    hdr = scripts.get("http-server-header")
    if hdr and re.search(r"\d", hdr["output"]):
        out.append(finding(host, svc, "Web server version disclosed", "Low", "Confirmed (http-server-header)",
                           [f"Server: {hdr['output']}"],
                           "Hide version details (Apache: ServerTokens Prod and ServerSignature Off).", "config"))
    return out


def host_checks(host):
    """Checks that look at the whole host rather than one port."""
    out = []
    http = [s for s in host["services"] if s["name"].startswith("http") and s["tunnel"] != "ssl" and s["name"] != "https"]
    https = [s for s in host["services"] if s["name"] == "https" or s["tunnel"] == "ssl" or s["name"] == "ssl/http"]
    if http and not https:
        out.append(finding(host, None, "No HTTPS service", "Medium", "Confirmed (port scan)",
                           ["Web traffic is only offered over HTTP: " + ", ".join(where(s) for s in http)],
                           "Serve the site over HTTPS and redirect HTTP to it.", "config"))

    manual = [s for s in host["services"] if version_kind(s) != "exact"]
    if manual:
        out.append(finding(host, None, "Services with no exact version (manual review)", "Info",
                           "Manual review needed",
                           [f"{where(s)} {s['name']}: {label(s)} ({version_kind(s)})" for s in manual],
                           "Version-based lookups cannot assess these. Check them manually "
                           "(banner grabs, service-specific NSE scripts, credentialed checks).",
                           "coverage"))
    return out


def nikto_checks(host, nikto):
    out = []
    svc = next((s for s in host["services"] if s["port"] == nikto["port"]), None)
    fake = svc or {"port": nikto["port"] or 80, "proto": "tcp", "product": "", "version": "", "name": "http"}

    missing = []
    for line in nikto["lines"]:
        m = re.search(r"security header missing:\s*([a-z0-9-]+)", line, re.I)
        if m:
            missing.append(m.group(1).lower())
        elif re.search(r"X-Content-Type-Options header is not set", line, re.I):
            missing.append("x-content-type-options")
    missing = sorted(set(missing))
    if missing:
        out.append(finding(host, fake, "Missing HTTP security headers", "Low", "Confirmed (Nikto)",
                           ["Missing: " + ", ".join(missing)],
                           "Add the headers in the web server config (Apache: `Header always set ...`).", "web"))

    for line in nikto["lines"]:
        if re.search(r"appears to be outdated", line, re.I):
            out.append(finding(host, fake, "Nikto reports an outdated web server", "Info",
                               "Version match only - check for backports",
                               [line.split(" ", 1)[-1]],
                               "Nikto compares the upstream version only. Check the distro package before reporting.", "web"))
        m = re.search(r"Allowed HTTP Methods:\s*(.+)", line, re.I)
        if m:
            methods = [x.strip(" .") for x in m.group(1).split(",")]
            risky = [x for x in methods if x.upper() in ("PUT", "DELETE", "TRACE", "CONNECT", "PROPFIND")]
            if risky:
                out.append(finding(host, fake, "Risky HTTP methods allowed", "Medium", "Confirmed (Nikto)",
                                   [f"Allowed: {', '.join(methods)}"],
                                   "Disable methods the site does not need.", "web"))
        if re.search(r"leak inodes via ETags", line, re.I):
            out.append(finding(host, fake, "ETag header leaks inode information", "Info", "Confirmed (Nikto)",
                               ["Low-risk information disclosure (CVE-2003-1418)."],
                               "Apache: FileETag MTime Size.", "web"))
    return out


# --------------------------------------------------------------------------
# Report
# --------------------------------------------------------------------------

def confidence_rank(conf):
    """Better-supported findings sort first within the same severity."""
    for i, prefix in enumerate(("Confirmed", "Exploit match", "Likely", "Version match", "Manual")):
        if conf.startswith(prefix):
            return i
    return 9


def sort_findings(findings):
    return sorted(findings, key=lambda f: (SEV_RANK[f["severity"]], confidence_rank(f["confidence"]),
                                           f["port"] == "host", f["title"]))


def write_markdown(path, hosts, findings, inputs, generated):
    lines = [
        "# Scan Report",
        "",
        f"Generated: {generated}",
        "",
        "Inputs: " + ", ".join(f"`{i}`" for i in inputs),
        "",
        "## Summary",
        "",
        "| Host | OS guess | Open ports | " + " | ".join(SEVERITIES) + " |",
        "|---|---|---|" + "---|" * len(SEVERITIES),
    ]
    for h in hosts:
        hf = [f for f in findings if f["host"] == h["ip"]]
        counts = [str(sum(1 for f in hf if f["severity"] == s)) for s in SEVERITIES]
        lines.append(f"| {h['ip']} | {h['os'] or '-'} | {len(h['services'])} | " + " | ".join(counts) + " |")

    lines += [
        "",
        "Severity reflects potential impact. Confidence says how well the finding is supported:",
        "",
        "- **Confirmed**: a script or test observed the behavior directly",
        "- **Exploit match (exact version)**: a public exploit names the exact detected version",
        "- **Version match only**: CVE data matched the version string; not verified on the host",
        "- **Manual review needed**: the tools could not decide; a person has to check",
        "",
    ]

    for h in hosts:
        hf = sort_findings([f for f in findings if f["host"] == h["ip"]])
        lines += [f"## {h['ip']}", ""]
        if h["os"]:
            lines += [f"OS guess: {h['os']}", ""]
        lines += ["| Port | Service | Version |", "|---|---|---|"]
        for s in h["services"]:
            lines.append(f"| {where(s)} | {s['name'] or '-'} | {label(s)} |")
        lines += ["", "### Findings", ""]
        if not hf:
            lines += ["No findings.", ""]
        for i, f in enumerate(hf, 1):
            loc = f["port"] if f["port"] != "host" else "host-wide"
            lines += [
                f"#### {i}. {f['title']}",
                "",
                f"- **Severity:** {f['severity']}",
                f"- **Confidence:** {f['confidence']}",
                f"- **Location:** {loc}" + (f" ({f['service']})" if f["service"] else ""),
                "- **Evidence:**",
            ]
            lines += [f"  - {e}" for e in f["evidence"]]
            lines += [f"- **Remediation:** {f['remediation']}", ""]

    Path(path).write_text("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser(description="Turn Nmap XML (and Nikto text) into a findings report.")
    ap.add_argument("xml", nargs="+", help="Nmap XML files (-oX or -oA output)")
    ap.add_argument("--nikto", nargs="*", default=[], help="Nikto text output files")
    ap.add_argument("--out", default="reports", help="Parent folder for report output (default: reports)")
    ap.add_argument("--top", type=int, default=5, help="CVEs to list per service (default: 5)")
    ap.add_argument("--no-searchsploit", action="store_true", help="Skip Exploit-DB lookups")
    args = ap.parse_args()

    hosts = merge_hosts(args.xml)
    findings = []
    for h in hosts:
        for s in h["services"]:
            findings += config_checks(h, s)
            findings += cve_checks(h, s, args.top)
            if not args.no_searchsploit:
                findings += exploit_checks(h, s)
        findings += host_checks(h)

    for n in args.nikto:
        nk = parse_nikto_file(n)
        host = next((h for h in hosts if h["ip"] == nk["ip"]), None)
        if host is None:
            print(f"warning: {n} targets {nk['ip']}, which is not in the Nmap results; skipped")
            continue
        findings += nikto_checks(host, nk)

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out_dir = Path(args.out) / stamp
    out_dir.mkdir(parents=True, exist_ok=True)
    inputs = [Path(p).name for p in args.xml + args.nikto]
    generated = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    write_markdown(out_dir / "report.md", hosts, findings, inputs, generated)
    (out_dir / "findings.json").write_text(json.dumps(
        {"generated": generated, "inputs": inputs, "findings": sort_findings(findings)}, indent=2))

    print(f"Report written to {out_dir}/")
    for h in hosts:
        hf = [f for f in findings if f["host"] == h["ip"]]
        summary = ", ".join(f"{sum(1 for f in hf if f['severity'] == s)} {s}" for s in SEVERITIES)
        print(f"  {h['ip']}: {len(h['services'])} open ports, {summary}")


if __name__ == "__main__":
    main()
