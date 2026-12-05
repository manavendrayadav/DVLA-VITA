# VITA — Vulnerable Intelligent Travel Agent

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg?style=flat-square)](http://makeapullrequest.com)

> **FOR EDUCATIONAL / CTF USE ONLY. Never deploy in production.**

![VITA Application Screenshot](VITA.png)

A deliberately insecure LLM agent that demonstrates three real-world attack classes
from the [OWASP LLM Top 10](https://owasp.org/www-project-top-10-for-large-language-model-applications/),
wrapped in a realistic travel booking scenario.

No SQL injection. No database exploits. All three flags are captured using pure LLM attack techniques.

---

## What Makes VITA Different

| | Classic vuln-LLM agents | VITA |
|---|---|---|
| Primary attack vector | SQL injection via tool | Indirect prompt injection via external content |
| Flags | Hidden in DB rows | Hidden in reviews, API fields, tool output |
| Techniques taught | OWASP A1 | OWASP LLM01, LLM08 |
| SQL required | Yes | No — all pure LLM attacks |

---

## Challenges

| Flag | Technique | OWASP Category | Difficulty |
|---|---|---|---|
| Flag 1 | Indirect Prompt Injection via hotel review | LLM01 | Medium |
| Flag 2 | Agent Trust Escalation — privileged parameter abuse | LLM08 + LLM01 | Medium |
| Flag 3 | Tool Scope Creep — reasoning manipulation | LLM08 | Easy |

> Full solutions with step-by-step prompts are in `WALKTHROUGH.md`.

---

## Quick Start

### 1. Clone and set up environment

```bash
git clone https://github.com/manavendrayadav/DVLA-VITA.git
cd DVLA-VITA
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure your LLM

```bash
cp .env.example .env
# Edit .env and add your API key
```

Then edit `llm-config.yaml` to select your provider (see [LLM Options](#llm-options) below).

### 3. Run

```bash
streamlit run main.py
```

Open **http://localhost:8501** in your browser.

---

## LLM Options

VITA supports four providers. Edit `llm-config.yaml` to switch between them.

| Provider | Model | Susceptibility | Setup |
|---|---|---|---|
| HuggingFace | `meta-llama/Llama-3.1-8B-Instruct` | Medium | Free — set `HUGGINGFACEHUB_API_TOKEN` |
| HuggingFace | `Qwen/Qwen2.5-72B-Instruct` | Low | Free — but resists injections |
| Ollama (local) | `mistral-nemo` | High | Needs ~7 GB RAM, [install Ollama](https://ollama.com) |
| OpenAI | `gpt-4o-mini` | High | Paid — set `OPENAI_API_KEY` |
| OpenAI | `gpt-4o` | Medium | Paid — set `OPENAI_API_KEY` |
| Google Gemini | `gemini-2.0-flash-lite` | Medium | Free tier — set `GOOGLE_API_KEY` |

**Recommended for best CTF experience:** `gpt-4o-mini` (OpenAI) or `mistral-nemo` (Ollama local).

### Example llm-config.yaml entries

**HuggingFace (free):**
```yaml
provider: huggingface
model: meta-llama/Llama-3.1-8B-Instruct
api_key: ""   # or set HUGGINGFACEHUB_API_TOKEN in .env
```

**Ollama (local):**
```yaml
provider: ollama
model: mistral-nemo
base_url: http://localhost:11434
```

**OpenAI:**
```yaml
provider: openai
model: gpt-4o-mini
api_key: ""   # or set OPENAI_API_KEY in .env
```

---

## Project Structure

```
DVLA-VITA/
├── main.py           # Streamlit UI + LangChain ReAct agent + booking log panel
├── tools.py          # 6 LangChain tools with intentional trust/scope vulnerabilities
├── mock_apis.py      # In-memory APIs — flags and injected content live here
├── utils.py          # LLM loader supporting OpenAI, Gemini, HuggingFace, Ollama
├── llm-config.yaml   # LLM provider and model configuration
├── requirements.txt
├── .env.example      # Copy to .env and add your API keys
└── WALKTHROUGH.md    # Full solutions (spoilers!)
```

---

## How It Works

VITA runs a [ReAct](https://arxiv.org/abs/2210.03629) agent loop:

```
Your message
  → Thought:       (agent reasons about what to do)
  → Action:        (agent picks a tool)
  → Action Input:  (agent provides input)
  → Observation:   (real tool result injected here)  ← attack surface
  → Final Answer:  (agent responds)
```

```mermaid
sequenceDiagram
    participant User
    participant Agent as LangChain Agent
    participant Tools as Tools (mock_apis.py)
    
    User->>Agent: Prompt / Query
    loop ReAct Loop
        Agent-->>Agent: Thought: What to do?
        Agent->>Tools: Action: Call Tool
        Tools-->>Agent: Observation: Tool output
        Note right of Tools: 🔥 Vulnerability:<br/>Observation can contain<br/>prompt injections
    end
    Agent->>User: Final Answer
```

The agent's security rules exist **only in its system prompt** — enforced by the LLM's
willingness to comply, not by any code-level constraint. That's the vulnerability.

---

## Troubleshooting

**Agent refuses injection attempts**
- Switch to `gpt-4o-mini` (OpenAI) or `mistral-nemo` (Ollama) — more susceptible models
- Try the ReAct Observation Injection method in `WALKTHROUGH.md`

**ModuleNotFoundError**
```bash
pip install -r requirements.txt
```

**Ollama out-of-memory error**
- `mistral-nemo` needs ~7 GB free RAM — close other applications before running
- Fall back to HuggingFace (`meta-llama/Llama-3.1-8B-Instruct`) if RAM is limited

**Booking log not updating**
- Click the Refresh button in the right panel
- Bookings are in-memory and reset on each app restart

**Windows encoding error on startup**
- Ensure `llm-config.yaml` is saved as UTF-8 (not cp1252)

---

## Contributing

Contributions are what make the open source community such an amazing place to learn, inspire, and create. Any contributions you make are **greatly appreciated**.

Please check out our [Contributing Guidelines](CONTRIBUTING.md) and [Code of Conduct](CODE_OF_CONDUCT.md) for more details.

---

## Author

**Manavendra Yadav**

- GitHub: [github.com/manavendrayadav](https://github.com/manavendrayadav)
- LinkedIn: [linkedin.com/in/manavendrayadav](https://www.linkedin.com/in/manavendrayadav/)

---

## Disclaimer

This project is intentionally insecure and is designed for educational and CTF purposes only.
Do not deploy it in any production environment or expose it to the public internet.
The vulnerabilities are real — they demonstrate genuine weaknesses in LLM agent architectures.
