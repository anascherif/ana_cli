"""LLM provider abstraction.

Supports:
    - gemini     (default) — requires GOOGLE_API_KEY
    - ollama                — requires local Ollama server
    - openai                — requires OPENAI_API_KEY
    - openrouter            — requires OPENROUTER_API_KEY
"""

from __future__ import annotations

import os
import sys

from langchain_core.language_models import BaseChatModel


def _import_chat_openai():
    try:
        from langchain_openai import ChatOpenAI  # type: ignore
    except ImportError:
        print(
            "[ana] ERROR: langchain-openai is not installed.\n"
            "  pip install langchain-openai\n"
        )
        sys.exit(1)
    return ChatOpenAI


def get_chat_model(provider: str = "gemini", model: str | None = None) -> BaseChatModel:
    """Return a LangChain BaseChatModel for the given provider."""
    provider = provider.lower()

    if provider == "gemini":
        api_key = os.getenv("GOOGLE_API_KEY")
        if not api_key:
            print(
                "\n[ana] ERROR: GOOGLE_API_KEY is not set.\n"
                "  Windows CMD    : set GOOGLE_API_KEY=AIza...\n"
                "  PowerShell     : $env:GOOGLE_API_KEY='AIza...'\n"
                "  .env file      : GOOGLE_API_KEY=AIza...\n"
                "Get a key at: https://aistudio.google.com/app/apikey\n"
            )
            sys.exit(1)
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI
        except ImportError:
            print(
                "[ana] ERROR: langchain-google-genai is not installed.\n"
                "  pip install langchain-google-genai\n"
            )
            sys.exit(1)
        model_name = model or "gemini-2.0-flash"
        return ChatGoogleGenerativeAI(
            model=model_name,
            google_api_key=api_key,
            temperature=0.4,
        )

    if provider == "ollama":
        try:
            from langchain_community.chat_models import ChatOllama  # type: ignore
        except ImportError:
            print(
                "[ana] ERROR: langchain-community is not installed.\n"
                "  pip install langchain-community\n"
            )
            sys.exit(1)
        model_name = model or "llama3"
        return ChatOllama(model=model_name)  # type: ignore[return-value]

    if provider == "openai":
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            print(
                "\n[ana] ERROR: OPENAI_API_KEY is not set.\n"
                "  Windows CMD : set OPENAI_API_KEY=sk-...\n"
                "  PowerShell  : $env:OPENAI_API_KEY='sk-...'\n"
            )
            sys.exit(1)
        ChatOpenAI = _import_chat_openai()
        model_name = model or "gpt-4o-mini"
        return ChatOpenAI(model=model_name, api_key=api_key, temperature=0.4)  # type: ignore[return-value]

    if provider == "openrouter":
        api_key = os.getenv("OPENROUTER_API_KEY")
        if not api_key:
            print(
                "\n[ana] ERROR: OPENROUTER_API_KEY is not set.\n"
                "  Windows CMD : set OPENROUTER_API_KEY=or-...\n"
                "  PowerShell  : $env:OPENROUTER_API_KEY='or-...'\n"
                "Get a key at: https://openrouter.ai\n"
            )
            sys.exit(1)
        ChatOpenAI = _import_chat_openai()
        # Use OpenRouter's auto-router as a resilient default across accounts.
        model_name = model or "openrouter/auto"
        referer = os.getenv("OPENROUTER_SITE_URL", "https://github.com/ana-agent/ana")
        title = os.getenv("OPENROUTER_APP_NAME", "ana-cli")
        return ChatOpenAI(  # type: ignore[return-value]
            model=model_name,
            api_key=api_key,
            temperature=0.4,
            base_url="https://openrouter.ai/api/v1",
            default_headers={
                "HTTP-Referer": referer,
                "X-Title": title,
            },
        )

    print(
        f"[ana] ERROR: Unknown provider '{provider}'.\n"
        "  Choose from: gemini, ollama, openai, openrouter\n"
    )
    sys.exit(1)
