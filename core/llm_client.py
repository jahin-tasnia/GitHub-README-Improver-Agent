"""Single LLM client wrapping the Groq SDK."""

import logging
import os

from groq import Groq

logger = logging.getLogger(__name__)

MODEL = "llama-3.3-70b-versatile"


class LLMClient:
    """
    Thin wrapper around the Groq Python SDK.

    Usage::

        client = LLMClient()
        response = client.complete(
            system_prompt="You are a helpful assistant.",
            user_prompt="Explain FastAPI in one sentence.",
        )
    """

    def __init__(self, api_key: str | None = None) -> None:
        resolved_key = api_key or os.environ.get("GROQ_API_KEY")
        if not resolved_key:
            raise EnvironmentError(
                "GROQ_API_KEY is not set. "
                "Please add it to your environment or .env file."
            )
        self._client = Groq(api_key=resolved_key)
        logger.info("LLMClient initialised with model '%s'.", MODEL)

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        """
        Send a chat-completion request to Groq and return the assistant reply.

        Args:
            system_prompt: Instructions / role definition for the model.
            user_prompt:   The actual task or question.

        Returns:
            The model's text response as a plain string.

        Raises:
            RuntimeError: If the Groq API call fails.
        """
        logger.debug(
            "Sending completion request | system=%d chars | user=%d chars",
            len(system_prompt),
            len(user_prompt),
        )

        try:
            response = self._client.chat.completions.create(
                model=MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.4,
                max_tokens=4096,
            )
        except Exception as exc:
            logger.error("Groq API call failed: %s", exc, exc_info=True)
            raise RuntimeError(f"LLM completion failed: {exc}") from exc

        choice = response.choices[0]
        content: str = choice.message.content or ""

        # Log token usage when available
        if response.usage:
            usage = response.usage
            logger.info(
                "Token usage — prompt: %d | completion: %d | total: %d",
                usage.prompt_tokens,
                usage.completion_tokens,
                usage.total_tokens,
            )

        logger.debug("LLM response received (%d chars).", len(content))
        return content
