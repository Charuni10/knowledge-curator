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
