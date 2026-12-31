"""Aggregates all /api/v1 routers."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import audios, auth, projects, rules, system, tts, users, voices

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(tts.router)
api_v1_router.include_router(voices.router)
api_v1_router.include_router(audios.router)
api_v1_router.include_router(projects.router)
api_v1_router.include_router(rules.router)
api_v1_router.include_router(users.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(system.router)
