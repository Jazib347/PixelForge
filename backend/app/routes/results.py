from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path
from fastapi.responses import StreamingResponse
from starlette.background import BackgroundTask

from ..dependencies.auth import current_user_id
from ..services.results import ResultUnavailable, open_owned_result

router = APIRouter(tags=["results"])


@router.get("/jobs/{job_id}/result", response_class=StreamingResponse,
            responses={200: {"content": {"image/png": {}}}})
def result(job_id: Annotated[int, Path(ge=1, le=2**63 - 1)],
           owner: Annotated[int, Depends(current_user_id)]):
    try:
        stream = open_owned_result(owner, job_id)
    except ResultUnavailable:
        raise HTTPException(404, "Result not found") from None
    return StreamingResponse(iter(lambda: stream.read(65536), b""), media_type="image/png",
                             headers={"Cache-Control": "private, no-store",
                                      "X-Content-Type-Options": "nosniff"},
                             background=BackgroundTask(stream.close))
