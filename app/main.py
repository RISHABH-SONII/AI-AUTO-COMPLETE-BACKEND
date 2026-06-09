from fastapi import FastAPI

from app.api.autocomplete import (
    router,
)

app = FastAPI(
    title="AI Autocomplete API",
)

app.include_router(router)