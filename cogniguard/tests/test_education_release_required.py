"""G2: the education factory switches compositional release control on and fails closed without it."""

from __future__ import annotations

import pytest

from cogniguard.governance.targets import TargetRegistry
from cogniguard.integrations.education import build_protected_education_pipeline
from core.pipeline import ProtectionPipeline, load_inputs
from core.tests.test_focused import INPUTS


def _inputs():
    config, _profiles, _questions, resources = load_inputs(*INPUTS)
    return config, resources


def test_required_release_gate_fails_closed_without_store() -> None:
    config, resources = _inputs()
    config = dict(config)
    config["release_gate"] = {"required": True}
    with pytest.raises(ValueError):
        ProtectionPipeline(config, resources)


def test_factory_requires_every_part() -> None:
    config, resources = _inputs()
    with pytest.raises(ValueError):
        build_protected_education_pipeline(config, resources, disclosure_store=None,
                                           target_registry=TargetRegistry([]), coalition_k=1)


def test_factory_wires_store_registry_and_k() -> None:
    config, resources = _inputs()
    store, registry = object(), TargetRegistry([])
    p = build_protected_education_pipeline(config, resources, disclosure_store=store,
                                           target_registry=registry, coalition_k=2)
    assert p.disclosure_store is store and p.target_registry is registry and p.coalition_k == 2
    assert p.price_lambda == 0.0


def test_default_pipeline_is_unchanged_when_not_required() -> None:
    config, resources = _inputs()
    p = ProtectionPipeline(config, resources)
    assert p.disclosure_store is None and p.price_lambda == 0.0
