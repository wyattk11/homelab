# Scan Report Generator (v2)

A Python script that turns Nmap XML and Nikto output into a prioritized findings report. This is v2 of the report generator from my IS 4543 capstone, rebuilt around the problems I found when I redid the capstone's reconnaissance in my cyber range.

## About the Code

I did not write this code. It was generated with an AI assistant (Claude), as was v1 (ChatGPT).

My part was the security work around it:

- Ran the reconnaissance in the cyber range and triaged the raw scanner output by hand (see [Cyber Range Reconnaissance](../cyber-range-recon/README.md))
- Turned the problems I found in that triage into the requirements below
- Tested the script against my lab scans and checked its findings against what I had confirmed manually
- Reviewed the code so I understand how each check works and where it can be wrong

## Why v2

The v1 script had several problems:

- Hardcoded filenames, so it only worked for one scan
- A keyword-based severity guess that did not reflect real risk
- Nikto output from different targets appended together
- Broken HTML tables

Manual triage of the scan results also showed problems with relying on version lookups:

- `vulners` returned hundreds of entries for one service, many of them duplicates
- Ubuntu backports security fixes, so version matching flagged patched CVEs such as regreSSHion
- Some of the most serious issues (a root bindshell, the Samba usermap exploit, cleartext protocols) had no version-based CVE match at all

## Requirements

- Parse every host and port from any number of Nmap XML files and merge them by IP
- Remove duplicate CVE IDs and rank CVEs that have a public exploit first
- List only the top N CVEs per service
- Treat an exact-version Exploit-DB match as stronger evidence than a version-range match
- Lower the severity of version-only matches on distro packages and say why
- Report services with no exact version as "manual review", not as clean
- Include checks that do not depend on CVEs: cleartext protocols, anonymous FTP, exposed shells and databases, missing HTTPS, missing HTTP headers, version disclosure
- Give every finding a severity and a confidence label
- Write each run to its own timestamped folder

## Confidence Labels

Severity is the potential impact. Confidence is how well the finding is supported:

- **Confirmed**: a script or test observed the behavior directly, for example `ftp-anon` logging in
- **Exploit match (exact version)**: an Exploit-DB entry names the exact detected version
- **Likely**: based on a service banner
- **Version match only**: CVE data matched the version string, but nothing was verified on the host
- **Manual review needed**: the tools could not decide, so a person has to check

## Usage

Run on Kali. It needs only the Python standard library. `searchsploit` is used when installed.

```
nmap -sV -O 10.10.10.0/24 -oA quick-sv
nmap -sC -sV --script vulners -p <ports> <target> -oA web-vulners
nikto -h http://<target> -o nikto-web.txt

python3 report_v2.py quick-sv.xml web-vulners.xml --nikto nikto-web.txt
```

Options:

- `--out DIR`: parent folder for reports (default `reports`)
- `--top N`: CVEs to list per service (default 5)
- `--no-searchsploit`: skip the Exploit-DB lookups

Output:

```
reports/<timestamp>/report.md       findings by host, most severe first
reports/<timestamp>/findings.json   the same findings as data
```

## Results Against the Lab

Run against my saved scans of target-web (hardened Ubuntu, deliberately misconfigured) and target-msf (Metasploitable 2). See [sample-report.md](sample-report.md).

target-web:
- The confirmed misconfigurations (anonymous FTP, cleartext FTP, no HTTPS, missing headers, version disclosure) are reported as Confirmed
- The OpenSSH and Apache CVE lists are reduced from 177 and 223 raw entries to a ranked top 5 each, lowered to Medium and labeled "likely backported". This matches my manual check, which showed regreSSHion was already patched

target-msf:
- vsftpd 2.3.4 is ranked Critical, with the exact-version backdoor exploit and its CVE
- The root bindshell on port 1524 is reported as Critical, even though it has no CVE
- The Samba usermap script exploit is now surfaced for manual review. Neither lookup tool found it in my manual triage
- The UnrealIRCd backdoor is surfaced for manual review, because Nmap did not report a version

## Limitations

- It only reports what the scans show. Weak SSH credentials on target-web, the highest-impact issue I confirmed manually, cannot be found from these scans
- Version-based findings are leads, not proof. Each one still needs to be confirmed on the host
- The Exploit-DB matching is based on titles, so it can miss exploits or include ones that do not apply
- Severity values are my own judgment, not a formal scoring system such as CVSS environmental scores
