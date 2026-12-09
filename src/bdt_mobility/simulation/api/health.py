"""Operational probes, unauthenticated.

The backends are built in the FastAPI lifespan, before uvicorn accepts
connections: while the model builds, no probe answers at all, and a missing
data set stops the process. Once the server answers, ``/health/ready`` is
``200``; it is ``503`` only if a backend has not been built (not reachable in
the normal startup). In Kubernetes, use a startup probe (or a generous
initial delay) on ``/health/live`` to cover the model build.
"""

from __future__ import annotations

from fastapi import APIRouter, Response

from bdt_mobility.simulation.api import registry

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live")
def liveness() -> dict[str, str]:
    return {"status": "alive"}


@router.get("/ready")
def readiness(response: Response) -> dict[str, str]:
    if not registry.is_ready():
        response.status_code = 503
        return {"status": "not_ready"}
    return {"status": "ready"}
