"""API service facade and optional FastAPI application factory."""

from agentops_toolkit.api.app import create_app
from agentops_toolkit.api.service import AgentOpsService

__all__ = ["AgentOpsService", "create_app"]
