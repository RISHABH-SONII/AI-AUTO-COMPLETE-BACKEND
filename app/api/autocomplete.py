from fastapi import APIRouter
from fastapi.responses import (
    StreamingResponse,
)

from app.models.autocomplete_model import (
    AutocompleteRequest,
)

from app.services.ollama_service import (
    get_completion,
    stream_completion,
)

router = APIRouter()


@router.post(
    "/autocomplete",
)
async def autocomplete(
    request: AutocompleteRequest,
):
    suggestion = await get_completion(
        request.text,
    )

    return {
        "suggestion": suggestion,
    }


@router.post(
    "/autocomplete/stream"
)
async def autocomplete_stream(
    request: AutocompleteRequest,
):

    return StreamingResponse(
        stream_completion(
            request.text,
        ),
        media_type="text/plain",
    )