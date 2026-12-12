"""MLflow experiment management — idempotent experiment setup.

Experiments are created once and reused. Never call mlflow.set_experiment()
inside evaluation code — use get_experiment() from here instead.
"""
from __future__ import annotations

import logging
from typing import Final

import mlflow

from core.config import settings

logger = logging.getLogger(__name__)

# Canonical experiment names — change here only
EXPERIMENTS: Final[dict[str, str]] = {
    "chunking": "rag-chunking-experiments",
    "evaluation": "rag-evaluation-experiments",
    "embedding": "embedding-experiments",
    "reranker": "reranker-experiments",
    "generation": "llm-generation-experiments",
    "agent_tools": "agent-tool-performance",
    "agent_quality": "agent-quality-evaluation",
    "production": "production-model-monitoring",
    # Legacy — kept for backward compatibility
    "default": settings.mlflow_experiment_name,
}

_initialized: set[str] = set()


def setup_mlflow() -> None:
    """Configure MLflow tracking URI (idempotent)."""
    mlflow.set_tracking_uri(settings.mlflow_tracking_uri)


def get_experiment(name: str) -> str:
    """Get or create a named experiment. Returns the experiment name."""
    exp_name = EXPERIMENTS.get(name, name)
    if exp_name not in _initialized:
        setup_mlflow()
        try:
            mlflow.set_experiment(exp_name)
            _initialized.add(exp_name)
        except Exception as e:
            logger.warning(f"MLflow experiment setup failed for {exp_name!r}: {e}")
    return exp_name
