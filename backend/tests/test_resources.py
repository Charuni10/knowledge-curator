async def test_add_resource_via_manual_text(client, auth_headers, patched_clients, enrichment_response):
    fake_llm, _ = patched_clients
    fake_llm.response = enrichment_response(category="RAG")

    resp = await client.post(
        "/api/v1/resources",
        json={"text": "RAG combines retrieval with generation.", "title": "RAG notes"},
        headers=auth_headers,
    )

    assert resp.status_code == 201
    data = resp.json()["data"]
    assert data["title"] == "RAG notes"
    assert data["category"] == "RAG"
    assert data["summary"] == "a summary"
    assert data["key_points"] == ["point one"]


async def test_add_resource_requires_auth(client, patched_clients):
    resp = await client.post("/api/v1/resources", json={"text": "x", "title": "x"})
    assert resp.status_code == 401


async def test_list_resources_scoped_to_user(client, patched_clients, enrichment_response):
    fake_llm, _ = patched_clients
    fake_llm.response = enrichment_response()

    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "a@example.com",
            "password": "supersecret123",
            "first_name": "A",
            "last_name": "A",
        },
    )
    login_a = await client.post(
        "/api/v1/auth/login", json={"email": "a@example.com", "password": "supersecret123"}
    )
    headers_a = {
        "Authorization": f"Bearer {login_a.json()['data']['tokens']['access_token']}"
    }

    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "b@example.com",
            "password": "supersecret123",
            "first_name": "B",
            "last_name": "B",
        },
    )
    login_b = await client.post(
        "/api/v1/auth/login", json={"email": "b@example.com", "password": "supersecret123"}
    )
    headers_b = {
        "Authorization": f"Bearer {login_b.json()['data']['tokens']['access_token']}"
    }

    await client.post(
        "/api/v1/resources", json={"text": "user a's note", "title": "A"}, headers=headers_a
    )

    resp_a = await client.get("/api/v1/resources", headers=headers_a)
    resp_b = await client.get("/api/v1/resources", headers=headers_b)

    assert len(resp_a.json()["data"]) == 1
    assert len(resp_b.json()["data"]) == 0


async def test_update_category(client, auth_headers, patched_clients, enrichment_response):
    fake_llm, _ = patched_clients
    fake_llm.response = enrichment_response(category="RAG")

    add_resp = await client.post(
        "/api/v1/resources", json={"text": "note", "title": "t"}, headers=auth_headers
    )
    resource_id = add_resp.json()["data"]["id"]

    resp = await client.patch(
        f"/api/v1/resources/{resource_id}",
        json={"category": "AI Agents"},
        headers=auth_headers,
    )

    assert resp.status_code == 200
    assert resp.json()["data"]["category"] == "AI Agents"


async def test_update_category_not_found(client, auth_headers, patched_clients):
    resp = await client.patch(
        "/api/v1/resources/does-not-exist",
        json={"category": "RAG"},
        headers=auth_headers,
    )
    assert resp.status_code == 404


async def test_study_path_groups_resources_by_topic(
    client, auth_headers, patched_clients, enrichment_response
):
    fake_llm, _ = patched_clients
    fake_llm.response = enrichment_response(category="RAG")

    await client.post(
        "/api/v1/resources", json={"text": "about rag", "title": "RAG doc"}, headers=auth_headers
    )

    resp = await client.get("/api/v1/resources/study-path", headers=auth_headers)

    assert resp.status_code == 200
    topics = resp.json()["data"]
    rag_topic = next(t for t in topics if t["topic"] == "RAG")
    assert any(r["title"] == "RAG doc" for r in rag_topic["resources"])


async def test_ask_answers_from_saved_resources(
    client, auth_headers, patched_clients, enrichment_response
):
    fake_llm, _ = patched_clients
    fake_llm.response = enrichment_response(category="RAG")

    await client.post(
        "/api/v1/resources",
        json={"text": "Retrieval augmented generation grounds answers in documents.", "title": "RAG"},
        headers=auth_headers,
    )

    fake_llm.response = "RAG grounds answers in retrieved documents."

    resp = await client.post(
        "/api/v1/resources/ask",
        json={"question": "What is RAG?"},
        headers=auth_headers,
    )

    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["text"] == "RAG grounds answers in retrieved documents."
    assert any(s["title"] == "RAG" for s in data["sources"])


async def test_ask_with_no_resources_saved(client, auth_headers, patched_clients):
    resp = await client.post(
        "/api/v1/resources/ask", json={"question": "anything?"}, headers=auth_headers
    )
    assert resp.status_code == 200
    assert "Nothing saved" in resp.json()["data"]["text"]
