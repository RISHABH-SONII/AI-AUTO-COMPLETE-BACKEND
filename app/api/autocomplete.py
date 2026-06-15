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
    get_completion_list,
    correct_and_complete,
)

from app.services.vector_store import (
    save_memory,
)


from app.services.feedback_service import (
    save_feedback,
)

from app.services.vector_store import search_memory

from app.services.frequency_service import (
    increase_frequency,
)

router = APIRouter()


@router.post(
    "/autocomplete",
)
async def autocomplete(
    request: AutocompleteRequest,
):
    suggestions = await get_completion_list(request.text, request.context)

    return {
        "suggestions": suggestions,
    }


@router.post("/autocomplete/stream")
async def autocomplete_stream(
    request: AutocompleteRequest,
):

    return StreamingResponse(
        stream_completion(
            request.text,
        ),
        media_type="text/plain",
    )


@router.post("/autocomplete/correct-and-complete")
async def autocomplete_correct_and_complete(
    request: AutocompleteRequest,
):
    completed = await correct_and_complete(
        request.text,
    )
    return {
        "text": completed,
    }


@router.post("/feedback")
async def feedback(request: dict):
    save_feedback(request["input"], request["suggestion"])

    return {"status": "ok"}


@router.post("/memory")
async def add_memory(request: AutocompleteRequest):

    save_memory(request.text)

    return {"status": "saved"}


@router.post("/feedback")
async def feedback(request: dict):

    suggestion = request["suggestion"]

    save_feedback(request["input"], suggestion)

    increase_frequency(suggestion)

    return {"status": "ok"}
