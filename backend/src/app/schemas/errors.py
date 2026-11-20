from pydantic import BaseModel


class ErrorOut(BaseModel):
    """The single error shape every non-2xx response uses; the frontend relies on it."""

    code: str
    detail: str
