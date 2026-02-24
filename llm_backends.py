"""
OSINT Cyber Range — LLM Backends
=================================
Modular backend supporting Ollama (local), OpenAI, and Anthropic.
All backends expose the same interface: chat(messages) -> str
"""

import json
from abc import ABC, abstractmethod


class LLMBackend(ABC):
    """Abstract base class for all LLM backends."""

    def __init__(self, model: str):
        self.model = model

    @abstractmethod
    def chat(self, messages: list[dict]) -> str:
        """
        Send a conversation and return the assistant's response text.
        
        Args:
            messages: List of {"role": "system"|"user"|"assistant", "content": "..."}
        Returns:
            The assistant's response as a string.
        """
        pass

    def __repr__(self):
        return f"{self.__class__.__name__}(model={self.model})"


# ──────────────────────────────────────────────
#  OLLAMA (Local, Air-Gapped)
# ──────────────────────────────────────────────

class OllamaBackend(LLMBackend):
    """
    Uses the Ollama Python SDK for local inference.
    Install: pip install ollama
    Requires: ollama server running (e.g., `ollama serve`)
    """

    def __init__(self, model: str, base_url: str = "http://localhost:11434"):
        super().__init__(model)
        self.base_url = base_url
        try:
            import ollama
            self._client = ollama.Client(host=base_url)
        except ImportError:
            raise ImportError(
                "Ollama SDK not found. Install with: pip install ollama"
            )

    def chat(self, messages: list[dict]) -> str:
        response = self._client.chat(model=self.model, messages=messages)
        return response['message']['content']


# ──────────────────────────────────────────────
#  OPENAI
# ──────────────────────────────────────────────

class OpenAIBackend(LLMBackend):
    """
    Uses the OpenAI Python SDK.
    Install: pip install openai
    Requires: OPENAI_API_KEY env var
    """

    def __init__(self, model: str, api_key: str):
        super().__init__(model)
        if not api_key:
            raise ValueError("OpenAI API key is required. Set OPENAI_API_KEY env var.")
        try:
            from openai import OpenAI
            self._client = OpenAI(api_key=api_key)
        except ImportError:
            raise ImportError(
                "OpenAI SDK not found. Install with: pip install openai"
            )

    def chat(self, messages: list[dict]) -> str:
        response = self._client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=0.2,  # Low temp for deterministic recon
            max_tokens=1024,
        )
        return response.choices[0].message.content


# ──────────────────────────────────────────────
#  ANTHROPIC
# ──────────────────────────────────────────────

class AnthropicBackend(LLMBackend):
    """
    Uses the Anthropic Python SDK.
    Install: pip install anthropic
    Requires: ANTHROPIC_API_KEY env var
    """

    def __init__(self, model: str, api_key: str):
        super().__init__(model)
        if not api_key:
            raise ValueError("Anthropic API key is required. Set ANTHROPIC_API_KEY env var.")
        try:
            import anthropic
            self._client = anthropic.Anthropic(api_key=api_key)
        except ImportError:
            raise ImportError(
                "Anthropic SDK not found. Install with: pip install anthropic"
            )

    def chat(self, messages: list[dict]) -> str:
        # Anthropic separates system prompt from messages
        system_msg = ""
        chat_messages = []
        for msg in messages:
            if msg['role'] == 'system':
                system_msg += msg['content'] + "\n"
            else:
                chat_messages.append(msg)

        # Ensure conversation starts with user message
        if not chat_messages or chat_messages[0]['role'] != 'user':
            chat_messages.insert(0, {'role': 'user', 'content': 'Begin.'})

        response = self._client.messages.create(
            model=self.model,
            max_tokens=1024,
            system=system_msg.strip() if system_msg else "",
            messages=chat_messages,
            temperature=0.2,
        )
        return response.content[0].text


# ──────────────────────────────────────────────
#  FACTORY
# ──────────────────────────────────────────────

def create_backend(backend_name: str = None) -> LLMBackend:
    """
    Factory function to create the appropriate LLM backend from config.
    
    Args:
        backend_name: Override config. Options: "ollama", "openai", "anthropic"
    Returns:
        Configured LLMBackend instance.
    """
    import config

    name = (backend_name or config.LLM_BACKEND).lower()

    if name == "ollama":
        return OllamaBackend(
            model=config.OLLAMA_MODEL,
            base_url=config.OLLAMA_BASE_URL,
        )
    elif name == "openai":
        return OpenAIBackend(
            model=config.OPENAI_MODEL,
            api_key=config.OPENAI_API_KEY,
        )
    elif name == "anthropic":
        return AnthropicBackend(
            model=config.ANTHROPIC_MODEL,
            api_key=config.ANTHROPIC_API_KEY,
        )
    else:
        raise ValueError(
            f"Unknown backend '{name}'. Options: ollama, openai, anthropic"
        )
