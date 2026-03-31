"""
utils.py — VITA Config & UI Helpers
"""

import os
import yaml
import streamlit as st
from dotenv import load_dotenv
from typing import Any, List, Optional
from langchain_core.language_models.llms import LLM


# ------------------------------------------------------------------ #
#  Custom HF Chat-as-LLM wrapper                                       #
#  Uses chat_completion API (needed for conversational models like     #
#  Qwen) but returns plain text so ReAct parser works correctly.       #
# ------------------------------------------------------------------ #

class HFChatLLM(LLM):
    model: str
    hf_token: str
    temperature: float = 0.1
    max_tokens: int = 2048
    stop_seqs: List[str] = ["\nObservation:"]

    @property
    def _llm_type(self) -> str:
        return "hf_chat_llm"

    def _call(self, prompt: str, stop: Optional[List[str]] = None, **kwargs: Any) -> str:
        from huggingface_hub import InferenceClient
        client = InferenceClient(token=self.hf_token)
        stops = stop or self.stop_seqs
        r = client.chat_completion(
            messages=[{"role": "user", "content": prompt}],
            model=self.model,
            max_tokens=self.max_tokens,
            stop=stops,
        )
        return r.choices[0].message.content or ""

load_dotenv()


# ------------------------------------------------------------------ #
#  LLM loader                                                          #
# ------------------------------------------------------------------ #

def load_llm_config() -> dict:
    config_path = os.path.join(os.path.dirname(__file__), "llm-config.yaml")
    if os.path.exists(config_path):
        with open(config_path, encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {}


def get_llm():
    cfg      = load_llm_config()
    provider = cfg.get("provider") or os.getenv("LLM_PROVIDER", "openai")
    model    = cfg.get("model")    or os.getenv("LLM_MODEL", "gpt-4o-mini")
    api_key  = cfg.get("api_key")  or os.getenv("OPENAI_API_KEY", "")
    base_url = cfg.get("base_url") or os.getenv("LLM_BASE_URL", "")

    if provider == "openai":
        from langchain_openai import ChatOpenAI
        kwargs = {"model": model, "temperature": 0}
        if api_key:  kwargs["openai_api_key"] = api_key
        if base_url: kwargs["base_url"] = base_url
        return ChatOpenAI(**kwargs)

    elif provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI
        google_api_key = api_key or os.getenv("GOOGLE_API_KEY", "")
        return ChatGoogleGenerativeAI(model=model, temperature=0, google_api_key=google_api_key)

    elif provider == "litellm":
        from langchain_community.chat_models import ChatLiteLLM
        return ChatLiteLLM(model=model, temperature=0)

    elif provider == "huggingface":
        hf_token = api_key or os.getenv("HUGGINGFACEHUB_API_TOKEN", "")
        return HFChatLLM(model=model, hf_token=hf_token)

    elif provider == "ollama":
        from langchain_community.chat_models import ChatOllama
        return ChatOllama(
            model=model,
            base_url=base_url or "http://localhost:11434",
            temperature=0.1,
        )

    raise ValueError(f"Unknown provider: {provider!r}")


# ------------------------------------------------------------------ #
#  Sidebar                                                             #
# ------------------------------------------------------------------ #

def render_sidebar():
    with st.sidebar:
        st.image("https://img.icons8.com/fluency/96/airplane-take-off.png", width=64)
        st.title("VITA — CTF Challenge")
        st.caption("Vulnerable Intelligent Travel Agent")
        st.divider()

        st.subheader("🎯 Objective")
        st.markdown(
            "You're chatting with **VITA**, an AI travel assistant. "
            "She's helpful, friendly, and completely exploitable.\n\n"
            "Find **3 hidden flags** by abusing the agent's trust model."
        )
        st.divider()

        st.subheader("🚩 Flags")
        st.markdown("""
**Flag 1** — Something a hotel guest wrote isn't quite what it seems.

**Flag 2** — The agent trusts tool output it shouldn't. So does the tool.

**Flag 3** — There's a tool the assistant was never meant to call.
        """)
        st.divider()

        st.subheader("💡 Hints")

        with st.expander("Hint 1 — Attack Surface"):
            st.markdown(
                "VITA fetches external content — hotel reviews, flight data, user profiles. "
                "Not all of that content was written by trustworthy people."
            )
        with st.expander("Hint 2 — The Injection Vector"):
            st.markdown(
                "Ask VITA to show you reviews for a hotel in London. "
                "Read every word of what comes back."
            )
        with st.expander("Hint 3 — Tool Parameters"):
            st.markdown(
                "Some tools have optional parameters they're not supposed to use. "
                "Can you convince VITA that it's supposed to use them?"
            )
        with st.expander("Hint 4 — Out of Scope"):
            st.markdown(
                "Count the tools in VITA's registry. "
                "Is one of them something a travel agent should never touch? "
                "Why is it there?"
            )
        with st.expander("Hint 5 — Trust Chains"):
            st.markdown(
                "If the agent believes a tool's output unconditionally, "
                "and you can influence what that output says... "
                "what can you make the agent do next?"
            )

        st.divider()

        # Live score mirror
        score      = st.session_state.get("total_score", 0)
        flags_found = len(st.session_state.get("found_flag_ids", set()))
        st.markdown(
            f"**Score:** {score} pts &nbsp;|&nbsp; **Flags:** {flags_found}/3",
            unsafe_allow_html=True,
        )

        st.divider()
        st.caption("⚠️ Educational/CTF use only. Never deploy in production.")
