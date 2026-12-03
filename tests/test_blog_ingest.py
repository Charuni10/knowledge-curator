from knowledge_curator.ingest.blog import extract_blog_from_html

SAMPLE_HTML = """
<html>
<head><title>Understanding RAG</title></head>
<body>
<nav>Home | About | Contact</nav>
<article>
<h1>Understanding RAG</h1>
<p>Retrieval-augmented generation combines a retriever with a language model so that
responses are grounded in retrieved documents rather than relying purely on the model's
parametric memory.</p>
<p>This matters for factual accuracy and for letting the model use information that
was never in its training data.</p>
</article>
<footer>Copyright 2026</footer>
</body>
</html>
"""


def test_extract_blog_from_html_strips_boilerplate():
    article = extract_blog_from_html(SAMPLE_HTML)

    assert "Retrieval-augmented generation" in article.text
    assert "Home | About | Contact" not in article.text
    assert "Copyright 2026" not in article.text


def test_extract_blog_from_html_raises_on_empty_content():
    try:
        extract_blog_from_html("<html><body></body></html>")
    except ValueError:
        return
    assert False, "expected ValueError for HTML with no extractable content"
