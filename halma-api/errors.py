"""Every error of the API has a stable code, and an explanation for people."""

from pydantic import BaseModel


class ApiError(Exception):
    def __init__(self, status: int, code: str, detail: str):
        self.status, self.code, self.detail = status, code, detail


class Problem(BaseModel):
    code: str
    detail: str
