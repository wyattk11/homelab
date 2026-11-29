# Scan Report

Generated: 2026-11-28 23:43:50

Inputs: `quick-sv.xml`, `web-scripts.xml`, `web-vulners.xml`, `nikto-web.txt.txt`

## Summary

| Host | OS guess | Open ports | Critical | High | Medium | Low | Info |
|---|---|---|---|---|---|---|---|
| 10.10.10.50 | Linux 5.0 - 5.14 | 3 | 0 | 1 | 5 | 2 | 2 |
| 10.10.10.154 | Linux 2.6.8 - 2.6.30 | 23 | 2 | 8 | 11 | 0 | 1 |

Severity reflects potential impact. Confidence says how well the finding is supported:

- **Confirmed**: a script or test observed the behavior directly
- **Exploit match (exact version)**: a public exploit names the exact detected version
- **Version match only**: CVE data matched the version string; not verified on the host
- **Manual review needed**: the tools could not decide; a person has to check

## 10.10.10.50

OS guess: Linux 5.0 - 5.14

| Port | Service | Version |
|---|---|---|
| 21/tcp | ftp | vsftpd 3.0.5 |
| 22/tcp | ssh | OpenSSH 8.9p1 Ubuntu 3ubuntu0.18 |
| 80/tcp | http | Apache httpd 2.4.52 |

### Findings

#### 1. Known CVEs for vsftpd 3.0.5

- **Severity:** High
- **Confidence:** Version match only
- **Location:** 21/tcp (vsftpd 3.0.5)
- **Evidence:**
  - CVE-2026-119568 (CVSS 9.1)
  - CVE-2026-119567 (CVSS 3.1)
  - 2 unique CVEs and 0 exploit references in total, from 2 raw vulners entries
- **Remediation:** Confirm each CVE against the installed package before reporting it; then patch or upgrade.

#### 2. Anonymous FTP login allowed

- **Severity:** Medium
- **Confidence:** Confirmed (ftp-anon script)
- **Location:** 21/tcp (vsftpd 3.0.5)
- **Evidence:**
  - Anonymous FTP login allowed (FTP code 230)
- **Remediation:** Set anonymous_enable=NO (vsftpd) or disable anonymous access.

#### 3. Cleartext protocol: ftp

- **Severity:** Medium
- **Confidence:** Confirmed (service detection)
- **Location:** 21/tcp (vsftpd 3.0.5)
- **Evidence:**
  - FTP sends credentials and file contents in cleartext.
  - ftp-syst: control and data connections are plain text
- **Remediation:** Disable FTP and use SFTP, or require FTPS.

#### 4. No HTTPS service

- **Severity:** Medium
- **Confidence:** Confirmed (port scan)
- **Location:** host-wide
- **Evidence:**
  - Web traffic is only offered over HTTP: 80/tcp
- **Remediation:** Serve the site over HTTPS and redirect HTTP to it.

#### 5. Known CVEs for Apache httpd 2.4.52

- **Severity:** Medium
- **Confidence:** Version match only - distro package, likely backported
- **Location:** 80/tcp (Apache httpd 2.4.52)
- **Evidence:**
  - CVE-2024-38475 (CVSS 9.1) - public exploit referenced
  - CVE-2026-59797 (CVSS 9.8)
  - CVE-2026-57941 (CVSS 9.8)
  - CVE-2026-56154 (CVSS 9.8)
  - CVE-2026-44631 (CVSS 9.8)
  - 85 unique CVEs and 41 exploit references in total, from 223 raw vulners entries
  - Version string shows a distro package. Distros backport security fixes without changing the upstream version, so many of these CVEs may already be fixed.
- **Remediation:** Check the package changelog on the host (for example `zgrep -c CVE-XXXX-XXXX /usr/share/doc/<package>/changelog.Debian.gz`) before reporting any CVE.

#### 6. Known CVEs for OpenSSH 8.9p1 Ubuntu 3ubuntu0.18

- **Severity:** Medium
- **Confidence:** Version match only - distro package, likely backported
- **Location:** 22/tcp (OpenSSH 8.9p1 Ubuntu 3ubuntu0.18)
- **Evidence:**
  - CVE-2026-123158 (CVSS 8.1) - public exploit referenced
  - CVE-2023-38408 (CVSS 9.8)
  - CVE-2023-28531 (CVSS 9.8)
  - CVE-2026-60002 (CVSS 9.4)
  - CVE-2026-35414 (CVSS 8.1)
  - 38 unique CVEs and 139 exploit references in total, from 177 raw vulners entries
  - Version string shows a distro package. Distros backport security fixes without changing the upstream version, so many of these CVEs may already be fixed.
- **Remediation:** Check the package changelog on the host (for example `zgrep -c CVE-XXXX-XXXX /usr/share/doc/<package>/changelog.Debian.gz`) before reporting any CVE.

#### 7. Missing HTTP security headers

- **Severity:** Low
- **Confidence:** Confirmed (Nikto)
- **Location:** 80/tcp (Apache httpd 2.4.52)
- **Evidence:**
  - Missing: content-security-policy, permissions-policy, referrer-policy, strict-transport-security, x-content-type-options
- **Remediation:** Add the headers in the web server config (Apache: `Header always set ...`).

#### 8. Web server version disclosed

- **Severity:** Low
- **Confidence:** Confirmed (http-server-header)
- **Location:** 80/tcp (Apache httpd 2.4.52)
- **Evidence:**
  - Server: Apache/2.4.52 (Ubuntu)
- **Remediation:** Hide version details (Apache: ServerTokens Prod and ServerSignature Off).

#### 9. ETag header leaks inode information

- **Severity:** Info
- **Confidence:** Confirmed (Nikto)
- **Location:** 80/tcp (Apache httpd 2.4.52)
- **Evidence:**
  - Low-risk information disclosure (CVE-2003-1418).
- **Remediation:** Apache: FileETag MTime Size.

#### 10. Nikto reports an outdated web server

- **Severity:** Info
- **Confidence:** Version match only - check for backports
- **Location:** 80/tcp (Apache httpd 2.4.52)
- **Evidence:**
  - Apache/2.4.52 appears to be outdated (current is at least 2.4.66).
- **Remediation:** Nikto compares the upstream version only. Check the distro package before reporting.

## 10.10.10.154

OS guess: Linux 2.6.8 - 2.6.30

| Port | Service | Version |
|---|---|---|
| 21/tcp | ftp | vsftpd 2.3.4 |
| 22/tcp | ssh | OpenSSH 4.7p1 Debian 8ubuntu1 |
| 23/tcp | telnet | Linux telnetd |
| 25/tcp | smtp | Postfix smtpd |
| 53/tcp | domain | ISC BIND 9.4.2 |
| 80/tcp | http | Apache httpd 2.2.8 |
| 111/tcp | rpcbind | 2 |
| 139/tcp | netbios-ssn | Samba smbd 3.X - 4.X |
| 445/tcp | netbios-ssn | Samba smbd 3.X - 4.X |
| 512/tcp | exec | netkit-rsh rexecd |
| 513/tcp | login | OpenBSD or Solaris rlogind |
| 514/tcp | tcpwrapped | tcpwrapped |
| 1099/tcp | java-rmi | GNU Classpath grmiregistry |
| 1524/tcp | bindshell | Metasploitable root shell |
| 2049/tcp | nfs | 2-4 |
| 2121/tcp | ftp | ProFTPD 1.3.1 |
| 3306/tcp | mysql | MySQL 5.0.51a-3ubuntu5 |
| 5432/tcp | postgresql | PostgreSQL DB 8.3.0 - 8.3.7 |
| 5900/tcp | vnc | VNC |
| 6000/tcp | X11 | X11 |
| 6667/tcp | irc | UnrealIRCd |
| 8009/tcp | ajp13 | Apache Jserv |
| 8180/tcp | http | Apache Tomcat/Coyote JSP engine 1.1 |

### Findings

#### 1. Public exploit for vsftpd 2.3.4

- **Severity:** Critical
- **Confidence:** Exploit match (exact version)
- **Location:** 21/tcp (vsftpd 2.3.4)
- **Evidence:**
  - EDB-17491: vsftpd 2.3.4 - Backdoor Command Execution (Metasploit) (OSVDB-73573;CVE-2011-2523)
  - EDB-49757: vsftpd 2.3.4 - Backdoor Command Execution (CVE-2011-2523)
- **Remediation:** Upgrade or remove vsftpd; verify the exploit applies before reporting it as confirmed.

#### 2. Unauthenticated shell listener

- **Severity:** Critical
- **Confidence:** Likely (service banner)
- **Location:** 1524/tcp (Metasploitable root shell)
- **Evidence:**
  - Nmap identified 1524/tcp as 'Metasploitable root shell'
- **Remediation:** Remove the backdoor listener and investigate how it was installed.

#### 3. Cleartext protocol: exec

- **Severity:** High
- **Confidence:** Confirmed (service detection)
- **Location:** 512/tcp (netkit-rsh rexecd)
- **Evidence:**
  - rexec sends credentials in cleartext.
- **Remediation:** Disable the r-services and use SSH.

#### 4. Cleartext protocol: login

- **Severity:** High
- **Confidence:** Confirmed (service detection)
- **Location:** 513/tcp (OpenBSD or Solaris rlogind)
- **Evidence:**
  - rlogin trusts host-based authentication and sends data in cleartext.
- **Remediation:** Disable the r-services and use SSH.

#### 5. Cleartext protocol: shell

- **Severity:** High
- **Confidence:** Confirmed (service detection)
- **Location:** 514/tcp (tcpwrapped)
- **Evidence:**
  - rsh trusts host-based authentication and sends data in cleartext.
- **Remediation:** Disable the r-services and use SSH.

#### 6. Cleartext protocol: telnet

- **Severity:** High
- **Confidence:** Confirmed (service detection)
- **Location:** 23/tcp (Linux telnetd)
- **Evidence:**
  - Telnet sends logins and sessions in cleartext.
- **Remediation:** Disable Telnet and use SSH.

#### 7. Exposed service: vnc

- **Severity:** High
- **Confidence:** Confirmed (port open)
- **Location:** 5900/tcp (VNC)
- **Evidence:**
  - VNC remote desktop exposed; often weak or no authentication.
- **Remediation:** Disable VNC or tunnel it over SSH; require strong authentication.

#### 8. Possible exploit for Samba (version range 3.X - 4.X)

- **Severity:** High
- **Confidence:** Manual review needed
- **Location:** 139/tcp (Samba smbd 3.X - 4.X)
- **Evidence:**
  - EDB-16320: Samba 3.0.20 < 3.0.25rc3 - 'Username' map script' Command Execution (Metasploit)
  - EDB-42060: Samba 3.5.0 - Remote Code Execution
  - EDB-37834: Samba 3.5.11/3.6.3 - Remote Code Execution
- **Remediation:** Identify the exact version (banner grab, credentialed check) and confirm whether it is affected.

#### 9. Possible exploit for Samba (version range 3.X - 4.X)

- **Severity:** High
- **Confidence:** Manual review needed
- **Location:** 445/tcp (Samba smbd 3.X - 4.X)
- **Evidence:**
  - EDB-16320: Samba 3.0.20 < 3.0.25rc3 - 'Username' map script' Command Execution (Metasploit)
  - EDB-42060: Samba 3.5.0 - Remote Code Execution
  - EDB-37834: Samba 3.5.11/3.6.3 - Remote Code Execution
- **Remediation:** Identify the exact version (banner grab, credentialed check) and confirm whether it is affected.

#### 10. Possible exploit for UnrealIRCd (version not detected)

- **Severity:** High
- **Confidence:** Manual review needed
- **Location:** 6667/tcp (UnrealIRCd)
- **Evidence:**
  - EDB-16922: UnrealIRCd 3.2.8.1 - Backdoor Command Execution (Metasploit)
- **Remediation:** Identify the exact version (banner grab, credentialed check) and confirm whether it is affected.

#### 11. Cleartext protocol: ftp

- **Severity:** Medium
- **Confidence:** Confirmed (service detection)
- **Location:** 21/tcp (vsftpd 2.3.4)
- **Evidence:**
  - FTP sends credentials and file contents in cleartext.
- **Remediation:** Disable FTP and use SFTP, or require FTPS.

#### 12. Cleartext protocol: ftp

- **Severity:** Medium
- **Confidence:** Confirmed (service detection)
- **Location:** 2121/tcp (ProFTPD 1.3.1)
- **Evidence:**
  - FTP sends credentials and file contents in cleartext.
- **Remediation:** Disable FTP and use SFTP, or require FTPS.

#### 13. Exposed service: X11

- **Severity:** Medium
- **Confidence:** Confirmed (port open)
- **Location:** 6000/tcp (X11)
- **Evidence:**
  - X11 display server reachable from the network.
- **Remediation:** Disable TCP listening for X11 (-nolisten tcp).

#### 14. Exposed service: ajp13

- **Severity:** Medium
- **Confidence:** Confirmed (port open)
- **Location:** 8009/tcp (Apache Jserv)
- **Evidence:**
  - Apache JServ (AJP) exposed; see Ghostcat (CVE-2020-1938) for this service type.
- **Remediation:** Disable the AJP connector or bind it to localhost.

#### 15. Exposed service: java-rmi

- **Severity:** Medium
- **Confidence:** Confirmed (port open)
- **Location:** 1099/tcp (GNU Classpath grmiregistry)
- **Evidence:**
  - Java RMI registry exposed; often allows remote class loading.
- **Remediation:** Restrict or disable the RMI registry.

#### 16. Exposed service: mysql

- **Severity:** Medium
- **Confidence:** Confirmed (port open)
- **Location:** 3306/tcp (MySQL 5.0.51a-3ubuntu5)
- **Evidence:**
  - Database port reachable from the network.
- **Remediation:** Bind the database to localhost or restrict it with a firewall.

#### 17. Exposed service: netbios-ssn

- **Severity:** Medium
- **Confidence:** Confirmed (port open)
- **Location:** 139/tcp (Samba smbd 3.X - 4.X)
- **Evidence:**
  - SMB file sharing exposed.
- **Remediation:** Restrict SMB to trusted hosts and keep Samba patched.

#### 18. Exposed service: netbios-ssn

- **Severity:** Medium
- **Confidence:** Confirmed (port open)
- **Location:** 445/tcp (Samba smbd 3.X - 4.X)
- **Evidence:**
  - SMB file sharing exposed.
- **Remediation:** Restrict SMB to trusted hosts and keep Samba patched.

#### 19. Exposed service: nfs

- **Severity:** Medium
- **Confidence:** Confirmed (port open)
- **Location:** 2049/tcp (2-4)
- **Evidence:**
  - NFS exports reachable; check for world-readable or writable shares.
- **Remediation:** Restrict exports with /etc/exports and a firewall; review with `showmount -e`.

#### 20. Exposed service: postgresql

- **Severity:** Medium
- **Confidence:** Confirmed (port open)
- **Location:** 5432/tcp (PostgreSQL DB 8.3.0 - 8.3.7)
- **Evidence:**
  - Database port reachable from the network.
- **Remediation:** Bind the database to localhost or restrict it with a firewall.

#### 21. No HTTPS service

- **Severity:** Medium
- **Confidence:** Confirmed (port scan)
- **Location:** host-wide
- **Evidence:**
  - Web traffic is only offered over HTTP: 80/tcp, 8180/tcp
- **Remediation:** Serve the site over HTTPS and redirect HTTP to it.

#### 22. Services with no exact version (manual review)

- **Severity:** Info
- **Confidence:** Manual review needed
- **Location:** host-wide
- **Evidence:**
  - 23/tcp telnet: Linux telnetd (none)
  - 25/tcp smtp: Postfix smtpd (none)
  - 139/tcp netbios-ssn: Samba smbd 3.X - 4.X (range)
  - 445/tcp netbios-ssn: Samba smbd 3.X - 4.X (range)
  - 512/tcp exec: netkit-rsh rexecd (none)
  - 513/tcp login: OpenBSD or Solaris rlogind (none)
  - 514/tcp tcpwrapped: tcpwrapped (none)
  - 1099/tcp java-rmi: GNU Classpath grmiregistry (none)
  - 1524/tcp bindshell: Metasploitable root shell (none)
  - 5432/tcp postgresql: PostgreSQL DB 8.3.0 - 8.3.7 (range)
  - 5900/tcp vnc: VNC (none)
  - 6000/tcp X11: X11 (none)
  - 6667/tcp irc: UnrealIRCd (none)
  - 8009/tcp ajp13: Apache Jserv (none)
- **Remediation:** Version-based lookups cannot assess these. Check them manually (banner grabs, service-specific NSE scripts, credentialed checks).
