# Security Policy

## Important Context: VITA is Deliberately Vulnerable

VITA (Vulnerable Intelligent Travel Agent) is designed as an educational tool for Capture The Flag (CTF) scenarios.
**The application contains intentional vulnerabilities** related to the OWASP Top 10 for Large Language Models (LLMs), including Prompt Injection, Excessive Agency, and others.

Please **DO NOT** report vulnerabilities that are part of the intended educational design, such as:
- Ability to manipulate the LLM's output.
- Ability to make the agent call tools out of scope via prompt injection.
- Exfiltration of data via LLM tool calls.

A player reaching another player's session, the model API key or the host machine is **not** intended. Please report it.

## What You Should Report

We only accept security reports for unintended vulnerabilities that affect the host infrastructure, such as:
- Unintended Remote Code Execution (RCE) on the host machine.
- Local File Inclusion (LFI) or Path Traversal that exposes files outside the project directory.
- Denial of Service (DoS) attacks that permanently crash the server.
- Vulnerable dependencies in `requirements.txt` that pose severe risks.

## Reporting a Vulnerability

If you have discovered an *unintended* security vulnerability, please do not disclose it publicly.
Instead, please open an issue or submit a Pull Request fixing the issue.
You can also contact the repository owner directly via their GitHub profile (https://github.com/manavendrayadav).

Please include:
* A description of the vulnerability.
* Steps to reproduce the issue.
* Why this is an unintended vulnerability and not a part of the LLM CTF design.
