from knowledge_curator.models import ResourceStore


def test_add_and_list_roundtrip(tmp_path):
    db_path = tmp_path / "test.db"
    store = ResourceStore(db_path)

    store.add("https://example.com/a", "blog", "Title A", "content a")
    store.add("https://example.com/b", "youtube", None, "content b")

    resources = store.list()
    store.close()

    assert [r.url for r in resources] == ["https://example.com/a", "https://example.com/b"]
    assert resources[0].title == "Title A"
    assert resources[1].title is None


def test_add_is_idempotent_on_url(tmp_path):
    db_path = tmp_path / "test.db"
    store = ResourceStore(db_path)

    store.add("https://example.com/a", "blog", "Original", "v1")
    store.add("https://example.com/a", "blog", "Updated", "v2")

    resources = store.list()
    store.close()

    assert len(resources) == 1
    assert resources[0].title == "Updated"
    assert resources[0].content == "v2"


def test_set_enrichment_stores_summary_and_category(tmp_path):
    db_path = tmp_path / "test.db"
    store = ResourceStore(db_path)

    resource = store.add("https://example.com/a", "blog", "Title A", "content a")
    store.set_enrichment(
        resource.id,
        summary="a short summary",
        key_points=["point one", "point two"],
        category="RAG",
        is_new_category=False,
    )

    (enriched,) = store.list()
    store.close()

    assert enriched.summary == "a short summary"
    assert enriched.key_points == ["point one", "point two"]
    assert enriched.category == "RAG"
    assert enriched.is_new_category is False


def test_unenriched_resource_has_empty_defaults(tmp_path):
    db_path = tmp_path / "test.db"
    store = ResourceStore(db_path)

    store.add("https://example.com/a", "blog", "Title A", "content a")

    (resource,) = store.list()
    store.close()

    assert resource.summary is None
    assert resource.key_points == []
    assert resource.category is None
    assert resource.is_new_category is False


def test_migrates_schema_missing_enrichment_columns(tmp_path):
    """A Week-1 database (no enrichment columns) should open and gain them transparently."""
    import sqlite3

    db_path = tmp_path / "legacy.db"
    conn = sqlite3.connect(db_path)
    conn.execute(
        "CREATE TABLE resources ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, url TEXT NOT NULL UNIQUE, "
        "source_type TEXT NOT NULL, title TEXT, content TEXT NOT NULL, added_at TEXT NOT NULL)"
    )
    conn.execute(
        "INSERT INTO resources (url, source_type, title, content, added_at) VALUES (?, ?, ?, ?, ?)",
        ("https://example.com/legacy", "blog", "Legacy", "old content", "2026-01-01T00:00:00+00:00"),
    )
    conn.commit()
    conn.close()

    store = ResourceStore(db_path)
    (resource,) = store.list()
    store.close()

    assert resource.title == "Legacy"
    assert resource.summary is None
    assert resource.key_points == []
