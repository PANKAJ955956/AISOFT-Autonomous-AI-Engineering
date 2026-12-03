"""Deterministic Mock LLM adapter enabling full E2E workflows without paid API keys."""

import json
import time
from typing import Any, Type, TypeVar

from pydantic import BaseModel

from app.integrations.llm.base import LLMInvocationResult

TModel = TypeVar("TModel", bound=BaseModel)


class MockLLMAdapter:
    """Produces deterministic, valid structured artifacts tailored to the project requirements."""

    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: Type[TModel],
        model_name: str = "deterministic-mock-v1",
        context: dict[str, Any] | None = None,
    ) -> LLMInvocationResult:
        started = time.perf_counter()
        ctx = context or {}
        role = ctx.get("agent_role", "manager")
        project_name = ctx.get("project_name", "Generated Platform")
        req_text = ctx.get("requirements_text", "")
        clarifications = ctx.get("clarification_answers", {})
        retry_count = int(ctx.get("retry_count", 0))
        simulate_bug_once = bool(ctx.get("simulate_bug_once", False))

        payload = self._build_payload_for_role(
            role=role,
            project_name=project_name,
            req_text=req_text,
            clarifications=clarifications,
            retry_count=retry_count,
            simulate_bug_once=simulate_bug_once,
        )
        parsed = response_schema.model_validate(payload)
        raw_text = json.dumps(parsed.model_dump(), indent=2)
        prompt_tokens = max(120, len(user_prompt) // 4)
        completion_tokens = max(180, len(raw_text) // 4)
        elapsed_ms = max(8, int((time.perf_counter() - started) * 1000))

        return LLMInvocationResult(
            raw_text=raw_text,
            structured_output=parsed.model_dump(),
            provider="mock",
            model_name="deterministic-mock-v1",
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cost_usd=0.0,
            latency_ms=elapsed_ms,
            is_mock=True,
            metadata={"deterministic": True},
        )

    def _build_payload_for_role(
        self,
        *,
        role: str,
        project_name: str,
        req_text: str,
        clarifications: dict[str, Any],
        retry_count: int,
        simulate_bug_once: bool,
    ) -> dict[str, Any]:
        slug = "".join(c.lower() if c.isalnum() else "_" for c in project_name).strip("_") or "app"
        has_stripe = "stripe" in req_text.lower() or "payment" in req_text.lower()
        needs_clarification = len(req_text.strip()) < 60 and not clarifications

        if role == "product":
            questions = (
                ["Which payment currency and tax regions should be supported at launch?"]
                if needs_clarification
                else []
            )
            return {
                "summary": f"Produced PRD and 5 prioritized user stories for {project_name}.",
                "needs_clarification": bool(questions),
                "clarification_questions": questions,
                "user_stories": [
                    "As a shopper, I can register, authenticate with JWT, and browse a paginated catalog.",
                    "As a shopper, I can manage a persistent shopping cart and checkout securely.",
                    "As an admin, I can manage inventory, orders, and fulfillment status.",
                ],
                "acceptance_criteria": [
                    "Passwords hashed with strong KDF; JWT required for protected endpoints.",
                    "All cart totals calculated server-side to prevent price tampering.",
                    "PostgreSQL migrations apply cleanly and API returns OpenAPI 3.1 schema.",
                ],
                "prd_markdown": (
                    f"# Product Requirements Document: {project_name}\n\n"
                    f"## Overview\n{req_text}\n\n"
                    "## Core Capabilities\n"
                    "- Authentication & RBAC (Customer, Admin)\n"
                    "- Product Catalog with search & indexing\n"
                    "- Persistent Shopping Cart & Order Lifecycle\n"
                    + ("- Stripe Payment Intent Webhook Verification\n" if has_stripe else "")
                    + "\n## Clarifications Incorporated\n"
                    + (json.dumps(clarifications, indent=2) if clarifications else "None required.")
                ),
            }

        if role == "architect":
            return {
                "summary": f"Designed modular FastAPI + PostgreSQL + Next.js architecture for {project_name}.",
                "tech_stack": {
                    "backend": "FastAPI 0.115 + SQLAlchemy 2.0 + Alembic",
                    "database": "PostgreSQL 16",
                    "frontend": "Next.js 15 + TypeScript + Tailwind CSS",
                    "auth": "JWT + RBAC",
                },
                "service_boundaries": [
                    "AuthService (JWT issuance, RBAC guards)",
                    "CatalogService (Products, inventory locking)",
                    "OrderService (Cart -> Order state machine -> Payment webhook)",
                ],
                "api_contracts": [
                    {"method": "POST", "path": "/api/auth/login", "summary": "Authenticate user"},
                    {"method": "GET", "path": "/api/products", "summary": "List catalog items"},
                    {"method": "POST", "path": "/api/orders", "summary": "Create order from cart"},
                ],
                "risks": [
                    "Double-charging on retried checkout requests (mitigate with idempotency keys).",
                    "Race conditions on stock decrement (mitigate with SELECT FOR UPDATE).",
                ],
                "architecture_markdown": (
                    f"# Technical Architecture: {project_name}\n\n"
                    "## Component Topology\n"
                    "- Stateless FastAPI REST API behind TLS reverse proxy\n"
                    "- Normalized PostgreSQL schema with foreign-key integrity\n"
                    "- Next.js App Router frontend with strict TypeScript contracts\n"
                ),
            }

        if role == "manager":
            return {
                "summary": "Planned 6 dependency-ordered development and verification tasks.",
                "tasks": [
                    {
                        "key": "db_schema",
                        "title": "Design SQLAlchemy models and Alembic migration",
                        "description": "Create normalized User, Product, Order, and OrderItem tables with indexes.",
                        "assigned_agent": "database",
                        "priority": "critical",
                        "depends_on": [],
                        "acceptance_criteria": ["Models define PKs, FKs, and indexes"],
                    },
                    {
                        "key": "backend_api",
                        "title": "Implement FastAPI REST endpoints and business logic",
                        "description": "Build auth, catalog, cart, and order endpoints with Pydantic validation.",
                        "assigned_agent": "backend",
                        "priority": "high",
                        "depends_on": ["db_schema"],
                        "acceptance_criteria": ["Endpoints validate payloads and enforce auth"],
                    },
                    {
                        "key": "frontend_ui",
                        "title": "Build responsive Next.js storefront and admin UI",
                        "description": "Create TypeScript API client, catalog view, cart drawer, and checkout page.",
                        "assigned_agent": "frontend",
                        "priority": "high",
                        "depends_on": ["db_schema"],
                        "acceptance_criteria": ["Responsive UI with error boundaries"],
                    },
                    {
                        "key": "devops_infra",
                        "title": "Create Dockerfile, compose stack, and CI workflow",
                        "description": "Containerize API/UI with health checks and GitHub Actions CI.",
                        "assigned_agent": "devops",
                        "priority": "medium",
                        "depends_on": [],
                        "acceptance_criteria": ["Health checks and non-root container user"],
                    },
                ],
            }

        if role == "database":
            return {
                "summary": f"Generated normalized SQLAlchemy models and initial migration for {slug}.",
                "files": [
                    {
                        "file_path": f"generated/{slug}/backend/models.py",
                        "language": "python",
                        "artifact_type": "database_migration",
                        "content": (
                            "from sqlalchemy import Column, Float, ForeignKey, Integer, String\n"
                            "from sqlalchemy.orm import declarative_base, relationship\n\n"
                            "Base = declarative_base()\n\n"
                            "class Product(Base):\n"
                            "    __tablename__ = 'products'\n"
                            "    id = Column(Integer, primary_key=True)\n"
                            "    sku = Column(String(64), unique=True, nullable=False, index=True)\n"
                            "    name = Column(String(160), nullable=False)\n"
                            "    price_cents = Column(Integer, nullable=False)\n"
                            "    stock = Column(Integer, nullable=False, default=0)\n\n"
                            "class Order(Base):\n"
                            "    __tablename__ = 'orders'\n"
                            "    id = Column(Integer, primary_key=True)\n"
                            "    customer_email = Column(String(255), nullable=False, index=True)\n"
                            "    total_cents = Column(Integer, nullable=False)\n"
                            "    status = Column(String(40), nullable=False, default='pending')\n"
                        ),
                    }
                ],
            }

        if role == "backend":
            # Optional simulated bug on first attempt to verify self-repair loop!
            buggy_calc = simulate_bug_once and retry_count == 0
            total_expr = "price_cents * quantity + 1" if buggy_calc else "price_cents * quantity"
            return {
                "summary": (
                    "Generated FastAPI service"
                    + (" (repaired line-total calculation)." if retry_count > 0 else ".")
                ),
                "files": [
                    {
                        "file_path": f"generated/{slug}/backend/app_service.py",
                        "language": "python",
                        "artifact_type": "backend_code",
                        "content": (
                            "from fastapi import FastAPI, HTTPException\n"
                            "from pydantic import BaseModel, Field\n\n"
                            f"app = FastAPI(title={project_name!r})\n\n"
                            "CATALOG = {'sku-1': {'name': 'Pro Plan', 'price_cents': 4900}}\n\n"
                            "class CartItem(BaseModel):\n"
                            "    sku: str\n"
                            "    quantity: int = Field(gt=0, le=100)\n\n"
                            "def calculate_line_total(price_cents: int, quantity: int) -> int:\n"
                            "    if quantity <= 0:\n"
                            "        raise ValueError('Quantity must be positive')\n"
                            f"    return {total_expr}\n\n"
                            "@app.get('/health')\n"
                            "def health():\n"
                            "    return {'status': 'ok'}\n\n"
                            "@app.post('/orders/quote')\n"
                            "def quote_order(item: CartItem):\n"
                            "    product = CATALOG.get(item.sku)\n"
                            "    if not product:\n"
                            "        raise HTTPException(status_code=404, detail='Product not found')\n"
                            "    total = calculate_line_total(product['price_cents'], item.quantity)\n"
                            "    return {'sku': item.sku, 'total_cents': total}\n"
                        ),
                    }
                ],
            }

        if role == "frontend":
            return {
                "summary": f"Generated responsive Next.js catalog & checkout components for {slug}.",
                "files": [
                    {
                        "file_path": f"generated/{slug}/frontend/CatalogPage.tsx",
                        "language": "typescript",
                        "artifact_type": "frontend_code",
                        "content": (
                            "import React from 'react';\n\n"
                            "export interface ProductItem { sku: string; name: string; priceCents: number; }\n\n"
                            "export function CatalogPage({ items }: { items: ProductItem[] }) {\n"
                            "  return (\n"
                            "    <section className='grid gap-4 md:grid-cols-3'>\n"
                            "      {items.map((item) => (\n"
                            "        <article key={item.sku} className='rounded-xl border p-4 shadow-sm'>\n"
                            "          <h3 className='font-semibold'>{item.name}</h3>\n"
                            "          <p className='text-sm text-slate-500'>${(item.priceCents / 100).toFixed(2)}</p>\n"
                            "        </article>\n"
                            "      ))}\n"
                            "    </section>\n"
                            "  );\n"
                            "}\n"
                        ),
                    }
                ],
            }

        if role == "devops":
            return {
                "summary": f"Generated multi-stage Dockerfile and CI pipeline for {slug}.",
                "files": [
                    {
                        "file_path": f"generated/{slug}/Dockerfile",
                        "language": "dockerfile",
                        "artifact_type": "devops_config",
                        "content": (
                            "FROM python:3.12-slim\n"
                            "WORKDIR /app\n"
                            "RUN useradd --create-home appuser\n"
                            "COPY requirements.txt .\n"
                            "RUN pip install --no-cache-dir -r requirements.txt\n"
                            "COPY . .\n"
                            "USER appuser\n"
                            "EXPOSE 8000\n"
                            "CMD [\"uvicorn\", \"app_service:app\", \"--host\", \"0.0.0.0\", \"--port\", \"8000\"]\n"
                        ),
                    }
                ],
            }

        if role == "qa":
            return {
                "summary": "Generated automated unit and API validation tests.",
                "files": [
                    {
                        "file_path": f"generated/{slug}/tests/test_app_service.py",
                        "language": "python",
                        "artifact_type": "test_code",
                        "content": (
                            "import sys\n"
                            "from pathlib import Path\n"
                            "sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))\n"
                            "from app_service import calculate_line_total\n\n"
                            "def test_calculate_line_total():\n"
                            "    assert calculate_line_total(4900, 2) == 9800\n\n"
                            "def test_invalid_quantity_raises():\n"
                            "    try:\n"
                            "        calculate_line_total(4900, 0)\n"
                            "        assert False, 'Expected ValueError'\n"
                            "    except ValueError:\n"
                            "        assert True\n"
                        ),
                    }
                ],
            }

        if role == "security":
            return {
                "summary": "Completed static security scan across generated codebase.",
                "findings": [],
                "report_markdown": (
                    f"# Security Audit Report: {project_name}\n\n"
                    "- **Secrets Check**: Passed (0 hardcoded credentials detected)\n"
                    "- **Input Validation**: Passed (Pydantic positive bounds enforced)\n"
                    "- **SQL Injection**: Passed (SQLAlchemy ORM parameterized queries)\n"
                    "- **Critical/High Findings**: 0\n"
                ),
            }

        if role == "reviewer":
            return {
                "summary": "Code review approved: modular architecture, typed schemas, and clean tests.",
                "approved": True,
                "comments": [
                    "Clear separation between persistence models, service logic, and API routes.",
                    "Test assertions cover both valid calculation and boundary validation.",
                ],
                "review_markdown": (
                    f"# Code Review Summary: {project_name}\n\n"
                    "**Verdict:** APPROVED\n\n"
                    "- Architecture conformance: Verified\n"
                    "- Code duplication: None detected\n"
                    "- Maintainability & typing: High\n"
                ),
            }

        return {"summary": f"Completed {role} step."}
