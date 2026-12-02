"""Education reference workflow and schemas.

This integration requires the ``runtime`` extra. The default generator uses offline
rules; governance and watermark hooks must be supplied by trusted application code.
Create one ProtectionPipeline per authorized student session to preserve budgets.
Use run_protected_education for mandatory server sessions and final delivery checks.
"""

from cogniguard.applications.education.protected_access import run_protected_education
from cogniguard.integrations.profile_consent import (
    ProfileConsentPolicy,
    resolve_profile_consent,
    revoke_profile_consent,
)
from core.access import AccessScope
from core.domain import ProtectionResult
from core.pipeline import ProtectionPipeline
from core.teaching import TeachingInput
from protection.common.schemas import (
    ProfileRecord,
    ResourcePolicy,
    StudentProfile,
    TeacherResource,
)



def build_protected_education_pipeline(
    config,
    resources,
    *,
    disclosure_store,
    target_registry,
    coalition_k: int,
    meter=None,
    registry_holder=None,
    price_lambda: float = 0.0,
    **kwargs,
):
    """Education pipeline with compositional release control switched on (fails closed if any part is missing).

    ``price_lambda`` defaults to 0 (no residual-distance pricing; that rule is kept only as an ablation).
    """
    from copy import deepcopy

    cfg = deepcopy(config) if config is not None else {}
    cfg.setdefault("release_gate", {})["required"] = True
    return ProtectionPipeline(
        cfg,
        resources,
        disclosure_store=disclosure_store,
        target_registry=target_registry,
        coalition_k=coalition_k,
        meter=meter,
        registry_holder=registry_holder,
        price_lambda=price_lambda,
        **kwargs,
    )


__all__ = [
    "build_protected_education_pipeline",
    "AccessScope",
    "ProfileRecord",
    "ProtectionPipeline",
    "ProtectionResult",
    "ResourcePolicy",
    "StudentProfile",
    "TeacherResource",
    "TeachingInput",
    "run_protected_education",
    "ProfileConsentPolicy",
    "resolve_profile_consent",
    "revoke_profile_consent",
]
