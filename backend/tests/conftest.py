import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.models  # noqa: F401  (registers models on Base.metadata)
from app.db.base_model import Base
from app.db.session import get_db
from app.main import app as fastapi_app


@pytest.fixture
async def client(tmp_path):
    db_path = tmp_path / "test.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}")
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async def override_get_db():
        async with session_factory() as session:
            yield session

    fastapi_app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=fastapi_app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    fastapi_app.dependency_overrides.clear()
    await engine.dispose()


class FakeLLMClient:
    def __init__(self, response: str = ""):
        self.response = response
        self.prompts: list[str] = []

    def complete(self, prompt: str, system: str | None = None) -> str:
        self.prompts.append(prompt)
        return self.response


class FakeEmbeddingClient:
    def embed(self, text: str) -> list[float]:
        # Deterministic, content-sensitive "embedding" so similarity ranking is meaningful.
        return [float(len(text) % 7), float(sum(ord(c) for c in text) % 13), 1.0]


@pytest.fixture
def enrichment_response():
    import json

    def _make(category: str = "RAG", summary: str = "a summary"):
        return json.dumps(
            {
                "summary": summary,
                "key_points": ["point one"],
                "category": category,
                "is_new_category": False,
            }
        )

    return _make


@pytest.fixture
def patched_clients(monkeypatch, tmp_path):
    """Swap the LLM/embedding clients the resources/ask routers use for fakes, and
    redirect the per-user topic graph storage to a tmp dir instead of the repo."""
    fake_llm = FakeLLMClient()
    fake_embeddings = FakeEmbeddingClient()

    monkeypatch.setattr("app.api.resources_router.get_llm_client", lambda: fake_llm)
    monkeypatch.setattr(
        "app.api.resources_router.get_embedding_client_singleton", lambda: fake_embeddings
    )
    monkeypatch.setattr("app.services.resource_service.GRAPH_DIR", tmp_path / "graphs")

    return fake_llm, fake_embeddings


@pytest.fixture
async def auth_headers(client):
    payload = {
        "email": "resource-user@example.com",
        "password": "supersecret123",
        "first_name": "Res",
        "last_name": "User",
    }
    await client.post("/api/v1/auth/register", json=payload)
    login_resp = await client.post(
        "/api/v1/auth/login", json={"email": payload["email"], "password": payload["password"]}
    )
    token = login_resp.json()["data"]["tokens"]["access_token"]
    return {"Authorization": f"Bearer {token}"}
