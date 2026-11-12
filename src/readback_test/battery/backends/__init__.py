"""Bundled backend adapters, by alias.

The docker-based adapters pin their images by digest and bring the backend up with docker-compose (kind for
Kubernetes). The toy adapters run an in-process HTTP backend and need nothing else.
"""
from __future__ import annotations

import importlib

ALIASES = {
    "toy": "readback_test.toy.backend:ToyTickets",
    "toy-strict": "readback_test.toy.backend:StrictToyTickets",
    "gitlab": "readback_test.battery.backends.b01_gitlab:GitLab",
    "plane": "readback_test.battery.backends.b02_plane:Plane",
    "rocketchat": "readback_test.battery.backends.b03_rocketchat:RocketChat",
    "owncloud": "readback_test.battery.backends.b04_owncloud:OwnCloud",
    "magento": "readback_test.battery.backends.b05_magento:Magento",
    "gitea": "readback_test.battery.backends.b07_gitea:Gitea",
    "kubernetes": "readback_test.battery.backends.b08_kubernetes:Kubernetes",
    "zammad": "readback_test.battery.backends.b09_zammad:Zammad",
    "odoo": "readback_test.battery.backends.b10_odoo:Odoo",
}


def load(spec: str):
    """An alias from ALIASES, or "package.module:ClassName"."""
    target = ALIASES.get(spec, spec)
    if ":" not in target:
        raise ValueError(f"unknown backend {spec!r}: use one of {sorted(ALIASES)} or module:Class")
    mod, _, attr = target.partition(":")
    return getattr(importlib.import_module(mod), attr)
