import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.research.website import (
    InvalidWebsiteURLError,
    _clean_markdown,
    _clean_text,
    _validate_public_http_url,
)

client = TestClient(app)


def test_clean_text_removes_noise_and_preserves_metadata():
    html = """
    <html lang="en"><head><title>Example Co</title>
    <meta name="description" content="An example company."><style>hidden</style></head>
    <body><header>Menu</header><main><h1>Build faster</h1>
    <p>Useful company information.</p><script>bad()</script></main><footer>Legal</footer></body></html>
    """

    content, title, description, language, truncated = _clean_text(html, 1_000)

    assert content == "Build faster\nUseful company information."
    assert title == "Example Co"
    assert description == "An example company."
    assert language == "en"
    assert truncated is False


def test_clean_text_caps_output():
    content, _, _, _, truncated = _clean_text("<main>abcdefghij</main>", 5)
    assert content == "abcde"
    assert truncated is True


def test_clean_markdown_derives_title_and_caps_output():
    content, title, truncated = _clean_markdown("# Example Co\n\n\nUseful content", 20)
    assert content == "# Example Co\n\nUseful"
    assert title == "Example Co"
    assert truncated is True


@pytest.mark.parametrize("url", ["ftp://example.com", "not-a-url", "http://127.0.0.1"])
def test_invalid_or_non_public_urls_are_rejected(url):
    with pytest.raises(InvalidWebsiteURLError):
        _validate_public_http_url(url)


def test_endpoint_maps_invalid_url_to_validation_error():
    response = client.post("/website/extract", json={"url": "file:///etc/passwd"})
    assert response.status_code == 422
    assert response.json() == {"detail": "URL must use http or https."}
