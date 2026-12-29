# Command:
#   uv run --env-file .env uvicorn tribunal.web.app:create_app --factory
# Run exactly one app process: every run lives in that process's memory.

"""Create the web app: server-made pages, one workflow, one process."""

from __future__ import annotations

import json
import logging
import secrets
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.datastructures import FormData

from ..compare import join_words, snapshot_differences
from ..model_client import ModelClient
from ..runs import WORKING_RUN_STATES, Run
from ..settings import Settings, load_settings
from ..workflow import StartRefused, Workflow
from .middleware import (
    BodyLimitMiddleware,
    CrossSitePostMiddleware,
    SecurityHeadersMiddleware,
)
from .views import (
    build_comparison_page,
    build_film_page,
    build_run_page,
    build_start_page,
    load_story,
)

WEB_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = WEB_DIR / "templates"
STATIC_DIR = WEB_DIR / "static"
FILM_DIR = WEB_DIR / "film"
EXAMPLE_VERSIONS = (1, 2)
APP_LOGGER_NAME = "tribunal"
REFUSAL_HEADING = "The hearing could not start"
COMPARISON_REFUSAL_HEADING = "These hearings cannot be compared"


def _configure_app_logger() -> None:
    """Give the app logger one stderr handler at INFO, only if it has none."""
    logger = logging.getLogger(APP_LOGGER_NAME)
    if logger.handlers:
        return
    handler = logging.StreamHandler(sys.stderr)
    handler.setLevel(logging.INFO)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


def _render(
    templates: Jinja2Templates,
    request: Request,
    name: str,
    context: dict[str, Any],
    *,
    status_code: int = 200,
) -> HTMLResponse:
    return templates.TemplateResponse(request, name, context, status_code=status_code)


async def _read_form(request: Request) -> FormData | Mapping[str, Any]:
    try:
        return await request.form()
    except Exception:
        return {}


def _sheet_text(form: Mapping[str, Any]) -> str:
    raw = form.get("sheet")
    return raw if isinstance(raw, str) else ""


def _version_value(form: Mapping[str, Any]) -> Any:
    raw = form.get("version")
    if isinstance(raw, str) and raw in ("1", "2"):
        return int(raw)
    return raw


def _start_token(form: Mapping[str, Any]) -> str:
    raw = form.get("start_token")
    if isinstance(raw, str) and raw.strip():
        return raw.strip()
    return secrets.token_urlsafe(24)


def _may_compare(first: Run, second: Run) -> bool:
    if {first.version, second.version} != {1, 2}:
        return False
    if first.state in WORKING_RUN_STATES or second.state in WORKING_RUN_STATES:
        return False
    return not snapshot_differences(first.snapshot, second.snapshot)


def _run_context(
    run: Run,
    settings: Settings,
    *,
    is_example: bool = False,
    download_url: str | None = None,
    partner: Run | None = None,
) -> dict[str, Any]:
    page = build_run_page(run, settings)
    page["is_example"] = is_example
    page["download_url"] = download_url or f"/runs/{run.id}.json"
    page["other_token"] = secrets.token_urlsafe(24)
    page["show_your_verdict"] = (
        not is_example and run.state not in WORKING_RUN_STATES
    )
    page["show_record"] = not is_example
    page["compare_url"] = None
    if not is_example and partner is not None and _may_compare(run, partner):
        page["compare_url"] = f"/compare/{run.id}/{partner.id}"
    return page


def _not_found(
    templates: Jinja2Templates,
    request: Request,
    *,
    message: str | None = None,
) -> HTMLResponse:
    sentence = message or (
        "This app no longer knows this run. A run lives only in memory, "
        "so a restart removes it, and nothing is repeated."
    )
    return _render(
        templates,
        request,
        "not_found.html",
        {"message": sentence},
        status_code=404,
    )


def _refused(
    templates: Jinja2Templates,
    request: Request,
    message: str,
    *,
    heading: str = REFUSAL_HEADING,
    link_url: str | None = None,
    link_text: str | None = None,
) -> HTMLResponse:
    return _render(
        templates,
        request,
        "refused.html",
        {
            "heading": heading,
            "message": message,
            "link_url": link_url,
            "link_text": link_text,
        },
        status_code=400,
    )


def _compare_runs(
    templates: Jinja2Templates,
    request: Request,
    first: Run,
    second: Run,
    settings: Settings,
) -> HTMLResponse:
    for run in (first, second):
        if run.state in WORKING_RUN_STATES:
            return _refused(
                templates,
                request,
                f"The hearing for version {run.version} is still working. "
                "Wait until it finishes, then try the comparison again.",
                heading=COMPARISON_REFUSAL_HEADING,
                link_url=f"/runs/{run.id}",
                link_text="Open the hearing that is still working",
            )
    if first.version == second.version:
        if first.version in (1, 2):
            message = (
                f"These are both version {first.version} hearings. A comparison "
                "needs one version 1 hearing and one version 2 hearing."
            )
        else:
            message = (
                f"Both hearings have version {first.version!r}. A comparison "
                "needs one version 1 hearing and one version 2 hearing."
            )
        return _refused(
            templates,
            request,
            message,
            heading=COMPARISON_REFUSAL_HEADING,
        )
    if {first.version, second.version} != {1, 2}:
        return _refused(
            templates,
            request,
            "A comparison needs one version 1 hearing and one version 2 hearing.",
            heading=COMPARISON_REFUSAL_HEADING,
        )
    differences = snapshot_differences(first.snapshot, second.snapshot)
    if differences:
        message = (
            "These two hearings cannot be compared because these saved inputs "
            f"differ: {join_words(differences)}."
        )
        return _refused(
            templates,
            request,
            message,
            heading=COMPARISON_REFUSAL_HEADING,
        )
    context = build_comparison_page(first, second, settings)
    return _render(templates, request, "compare.html", context)


def _load_example(
    settings: Settings, number: int
) -> tuple[Run | None, str | None]:
    path = settings.root / "examples" / f"version-{number}.json"
    if not path.exists():
        return None, f"The saved example for version {number} does not exist yet."
    try:
        run = Run.from_json(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError, KeyError, IndexError):
        return (
            None,
            f"The saved example for version {number} could not be read.",
        )
    return run, None


def create_app(
    settings: Settings | None = None,
    client: ModelClient | None = None,
) -> FastAPI:
    """Build the app from settings and a model client, with fakes allowed."""
    _configure_app_logger()
    resolved_settings = load_settings() if settings is None else settings
    resolved_client = (
        ModelClient(resolved_settings.api_key) if client is None else client
    )
    workflow = Workflow(resolved_settings, resolved_client)
    templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.state.settings = resolved_settings
    app.state.client = resolved_client
    app.state.workflow = workflow
    app.state.templates = templates

    app.add_middleware(BodyLimitMiddleware)
    app.add_middleware(CrossSitePostMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    app.mount(
        "/assets", StaticFiles(directory=str(FILM_DIR / "assets")), name="assets"
    )
    app.mount("/css", StaticFiles(directory=str(FILM_DIR / "css")), name="css")
    app.mount("/js", StaticFiles(directory=str(FILM_DIR / "js")), name="js")

    @app.get("/health")
    async def health() -> JSONResponse:
        return JSONResponse({"status": "ok"})

    @app.get("/", response_class=HTMLResponse)
    async def film_page(request: Request) -> HTMLResponse:
        context = build_film_page(resolved_settings)
        return _render(templates, request, "film.html", context)

    @app.get("/hearing", response_class=HTMLResponse)
    async def start_page(request: Request) -> HTMLResponse:
        context = build_start_page(
            resolved_settings,
            start_token=secrets.token_urlsafe(24),
        )
        return _render(templates, request, "start.html", context)

    @app.post("/runs", response_class=HTMLResponse)
    async def create_run(request: Request) -> Response:
        form = await _read_form(request)
        sheet_text = _sheet_text(form)
        version = _version_value(form)
        token = _start_token(form)
        try:
            run = await workflow.start(sheet_text, version, token)
        except StartRefused as exc:
            context = build_start_page(
                resolved_settings,
                sheet_text=sheet_text,
                selected_version=version,
                message=exc.message,
                start_token=token,
            )
            return _render(
                templates, request, "start.html", context, status_code=400
            )
        return RedirectResponse(f"/runs/{run.id}", status_code=303)

    @app.get("/runs/{run_id}.json")
    async def run_file(run_id: str, request: Request) -> Response:
        run = workflow.register.get(run_id)
        if run is None:
            return JSONResponse(
                {"error": "This app no longer knows this run."}, status_code=404
            )
        return Response(
            content=run.to_json(),
            media_type="application/json",
            headers={
                "Content-Disposition": 'attachment; filename="tribunal-run.json"'
            },
        )

    @app.get("/runs/{run_id}/status", response_class=HTMLResponse)
    async def run_status(run_id: str, request: Request) -> Response:
        run = workflow.register.get(run_id)
        if run is None:
            return _not_found(templates, request)
        page = _run_context(run, resolved_settings)
        return _render(
            templates,
            request,
            "_status.html",
            {
                "page": page,
                "status_url": f"/runs/{run.id}/status",
                "status_only": True,
            },
        )

    @app.post("/runs/{run_id}/other", response_class=HTMLResponse)
    async def run_other(run_id: str, request: Request) -> Response:
        run = workflow.register.get(run_id)
        if run is None:
            return _not_found(templates, request)
        form = await _read_form(request)
        token = _start_token(form)
        target = 2 if run.version == 1 else 1 if run.version == 2 else None
        if target is None:
            return _refused(
                templates,
                request,
                f"Version {run.version!r} is not a version this app offers, "
                "so no run was started.",
            )
        sheet = run.snapshot.get("sheet")
        sheet_text = (
            json.dumps(sheet, ensure_ascii=False)
            if isinstance(sheet, Mapping)
            else ""
        )
        try:
            new_run = await workflow.start(sheet_text, target, token)
        except StartRefused as exc:
            return _refused(templates, request, exc.message)
        return RedirectResponse(
            f"/runs/{new_run.id}?with={run.id}", status_code=303
        )

    @app.get("/compare/{first_id}/{second_id}", response_class=HTMLResponse)
    async def compare_page(
        first_id: str, second_id: str, request: Request
    ) -> Response:
        first = workflow.register.get(first_id)
        second = workflow.register.get(second_id)
        if first is None or second is None:
            return _not_found(templates, request)
        return _compare_runs(
            templates, request, first, second, resolved_settings
        )

    @app.get("/runs/{run_id}", response_class=HTMLResponse)
    async def run_page(run_id: str, request: Request) -> Response:
        run = workflow.register.get(run_id)
        if run is None:
            return _not_found(templates, request)
        with_id = request.query_params.get("with")
        partner = (
            workflow.register.get(with_id)
            if isinstance(with_id, str) and with_id.strip()
            else None
        )
        page = _run_context(run, resolved_settings, partner=partner)
        return _render(
            templates,
            request,
            "run.html",
            {
                "page": page,
                "status_url": f"/runs/{run.id}/status",
            },
        )

    @app.get("/example", response_class=HTMLResponse)
    async def example_page(request: Request) -> HTMLResponse:
        examples: list[dict[str, Any]] = []
        for number in EXAMPLE_VERSIONS:
            run, missing = _load_example(resolved_settings, number)
            if run is None:
                examples.append({"number": number, "missing": missing, "page": None})
                continue
            page = _run_context(
                run,
                resolved_settings,
                is_example=True,
                download_url=f"/example/version-{number}.json",
            )
            examples.append({"number": number, "missing": None, "page": page})
        loaded_count = sum(
            1 for entry in examples if entry["page"] is not None
        )
        has_finished = any(
            entry["page"] is not None and not entry["page"]["is_working"]
            for entry in examples
        )
        return _render(
            templates,
            request,
            "example.html",
            {
                "examples": examples,
                "story": load_story(resolved_settings.root),
                "example_compare_url": (
                    "/example/compare"
                    if loaded_count == len(EXAMPLE_VERSIONS)
                    else None
                ),
                "has_finished": has_finished,
            },
        )

    @app.get("/example/compare", response_class=HTMLResponse)
    async def example_compare(request: Request) -> Response:
        first, first_missing = _load_example(resolved_settings, 1)
        second, second_missing = _load_example(resolved_settings, 2)
        if first is None or second is None:
            return _not_found(
                templates,
                request,
                message=first_missing or second_missing,
            )
        return _compare_runs(
            templates, request, first, second, resolved_settings
        )

    @app.get("/example/version-{version}.json")
    async def example_file(version: str, request: Request) -> Response:
        if version not in ("1", "2"):
            return _not_found(templates, request)
        run, missing = _load_example(resolved_settings, int(version))
        if run is None:
            return _not_found(templates, request, message=missing)
        return Response(
            content=run.to_json(),
            media_type="application/json",
            headers={
                "Content-Disposition": (
                    f'attachment; filename="version-{version}.json"'
                )
            },
        )

    return app
