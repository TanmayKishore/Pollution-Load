"""
LLM Client Wrapper for Pollution Load Extraction Pipeline.
Supports OpenAI API with automatic .env loading, model configuration,
timeout, retry limits, and fallback to local deterministic pattern parsing.
"""

import os
import json
import logging
from typing import Optional, Dict, Any

# Auto-load .env if available
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

logger = logging.getLogger("LLMClient")

class LLMClient:
    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        timeout: Optional[int] = None,
        retries: Optional[int] = None,
    ):
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY")
        
        # Support model configuration from environment
        # Checks POLLUTION_LLM_MODEL, then PRESENTATION_LLM_MODEL (from doc_forge setup), then default gpt-4o-mini
        self.model = (
            model
            or os.environ.get("POLLUTION_LLM_MODEL")
            or os.environ.get("PRESENTATION_LLM_MODEL")
            or "gpt-4o-mini"
        )
        
        # Timeout and retries from env
        self.timeout = int(timeout or os.environ.get("POLLUTION_LLM_TIMEOUT") or os.environ.get("PRESENTATION_LLM_TIMEOUT") or 60)
        self.retries = int(retries or os.environ.get("POLLUTION_LLM_RETRIES") or os.environ.get("PRESENTATION_LLM_RETRIES") or 1)

        self.client = None

        if self.api_key and self.api_key.strip():
            try:
                from openai import OpenAI
                self.client = OpenAI(
                    api_key=self.api_key.strip(),
                    timeout=self.timeout,
                    max_retries=self.retries
                )
                logger.info(f"OpenAI Client initialized successfully (model='{self.model}', timeout={self.timeout}s).")
            except Exception as e:
                logger.warning(f"Could not initialize OpenAI client ({e}). Operating in local fallback mode.")
        else:
            logger.info("No OPENAI_API_KEY found in environment or .env. Operating in local fallback mode.")

    @property
    def is_available(self) -> bool:
        return self.client is not None

    def complete(self, prompt: str, system_prompt: Optional[str] = None) -> Optional[str]:
        """Calls the OpenAI Chat Completion API if available."""
        if not self.is_available:
            return None

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0.0,
                response_format={"type": "json_object"}
            )
            return response.choices[0].message.content
        except Exception as e:
            logger.error(f"OpenAI API call failed: {e}. Falling back to local parser.")
            return None
