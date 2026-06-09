import json
import httpx

from app.core.settings import (
    OLLAMA_URL,
    MODEL_NAME,
)


async def get_completion(
    text: str,
) -> str:

    prompt = f"""
You are an autocomplete engine.

Rules:
- Continue the text.
- Maximum 10 words.
- No explanations.
- Return only completion.

Input:
{text}
"""

    async with httpx.AsyncClient() as client:

        response = await client.post(
            OLLAMA_URL,
            json={
                "model": MODEL_NAME,
                "prompt": prompt,
                "stream": False,
            },
            timeout=60,
        )

        response.raise_for_status()

        data = response.json()

        return data["response"].strip()


async def stream_completion(
    text: str,
):

    prompt = f"""
You are an autocomplete engine.

Continue:

{text}
"""

    async with httpx.AsyncClient(
        timeout=None,
    ) as client:

        async with client.stream(
            "POST",
            OLLAMA_URL,
            json={
                "model": MODEL_NAME,
                "prompt": prompt,
                "stream": True,
            },
        ) as response:

            async for line in response.aiter_lines():

                if not line:
                    continue

                try:
                    data = json.loads(
                        line,
                    )

                    token = data.get(
                        "response",
                        "",
                    )

                    yield token

                except Exception:
                    continue