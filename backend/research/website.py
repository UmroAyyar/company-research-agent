import ipaddress
import re
import socket
import ssl
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit

import httpx
from bs4 import BeautifulSoup
import truststore

DEFAULT_TIMEOUT_SECONDS = 10.0
MAX_DOWNLOAD_BYTES = 2_000_000
MAX_CONTENT_CHARS = 30_000
MAX_REDIRECTS = 5
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36 "
    "CompanyResearchAgent/0.1"
)


class WebsiteResearchError(Exception):
    """Base error raised by the website research component."""


class InvalidWebsiteURLError(WebsiteResearchError):
    pass


class WebsiteFetchError(WebsiteResearchError):
    pass


class WebsiteTimeoutError(WebsiteResearchError):
    pass


class UnsupportedContentError(WebsiteResearchError):
    pass


@dataclass(frozen=True)
class WebsiteExtraction:
    source_url: str
    final_url: str
    title: str | None
    description: str | None
    language: str | None
    content: str
    content_length: int
    truncated: bool
    http_status: int
    content_type: str


def _validate_public_http_url(url: str) -> str:
    candidate = url.strip()
    try:
        parsed = urlsplit(candidate)
        port = parsed.port
    except ValueError as exc:
        raise InvalidWebsiteURLError("URL is malformed.") from exc

    if parsed.scheme not in {"http", "https"}:
        raise InvalidWebsiteURLError("URL must use http or https.")
    if not parsed.hostname:
        raise InvalidWebsiteURLError("URL must include a hostname.")
    if parsed.username or parsed.password:
        raise InvalidWebsiteURLError("URLs containing credentials are not allowed.")
    if port is not None and not 1 <= port <= 65535:
        raise InvalidWebsiteURLError("URL contains an invalid port.")

    try:
        addresses = socket.getaddrinfo(parsed.hostname, port or 443, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise InvalidWebsiteURLError("URL hostname could not be resolved.") from exc

    for address in addresses:
        ip = ipaddress.ip_address(address[4][0])
        if not ip.is_global:
            raise InvalidWebsiteURLError("URL must resolve to a public internet address.")

    return candidate


def _clean_text(html: str, max_content_chars: int) -> tuple[str, str | None, str | None, str | None, bool]:
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else None
    description_tag = soup.find("meta", attrs={"name": re.compile(r"^description$", re.I)})
    description_value = description_tag.get("content") if description_tag else None
    language_value = soup.html.get("lang") if soup.html else None
    description = description_value.strip() if isinstance(description_value, str) else None
    language = language_value.strip() if isinstance(language_value, str) else None

    for tag in soup.select(
        "script, style, noscript, template, svg, canvas, nav, header, footer, aside, form"
    ):
        tag.decompose()

    root = soup.find("main") or soup.find("article") or soup.body or soup
    lines: list[str] = []
    for raw_line in root.get_text("\n").splitlines():
        line = re.sub(r"\s+", " ", raw_line).strip()
        if line and (not lines or line != lines[-1]):
            lines.append(line)

    content = "\n".join(lines)
    truncated = len(content) > max_content_chars
    if truncated:
        content = content[:max_content_chars].rstrip()
    return content, title or None, description or None, language or None, truncated


def _clean_markdown(markdown: str, max_content_chars: int) -> tuple[str, str | None, bool]:
    lines = [line.rstrip() for line in markdown.splitlines()]
    content = "\n".join(lines).strip()
    content = re.sub(r"\n{3,}", "\n\n", content)
    title_match = re.search(r"^#\s+(.+)$", content, flags=re.MULTILINE)
    title = title_match.group(1).strip() if title_match else None
    truncated = len(content) > max_content_chars
    if truncated:
        content = content[:max_content_chars].rstrip()
    return content, title, truncated


async def extract_website(
    source_url: str,
    *,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    max_download_bytes: int = MAX_DOWNLOAD_BYTES,
    max_content_chars: int = MAX_CONTENT_CHARS,
) -> WebsiteExtraction:
    """Fetch and extract readable content from one submitted webpage only."""
    current_url = _validate_public_http_url(source_url)

    try:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(timeout_seconds),
            verify=truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT),
            headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"},
        ) as client:
            for redirect_count in range(MAX_REDIRECTS + 1):
                async with client.stream("GET", current_url, follow_redirects=False) as response:
                    if response.is_redirect:
                        if redirect_count == MAX_REDIRECTS:
                            raise WebsiteFetchError("Website redirected too many times.")
                        location = response.headers.get("location")
                        if not location:
                            raise WebsiteFetchError("Website returned an invalid redirect.")
                        current_url = _validate_public_http_url(urljoin(str(response.url), location))
                        continue

                    if response.is_error:
                        raise WebsiteFetchError(
                            f"Website returned HTTP {response.status_code}."
                        )

                    content_type = response.headers.get("content-type", "")
                    media_type = content_type.partition(";")[0].strip().lower()
                    if media_type not in {
                        "text/html",
                        "application/xhtml+xml",
                        "text/markdown",
                    }:
                        raise UnsupportedContentError(
                            f"Expected an HTML page but received {media_type or 'an unknown content type'}."
                        )

                    body = bytearray()
                    async for chunk in response.aiter_bytes():
                        body.extend(chunk)
                        if len(body) > max_download_bytes:
                            raise WebsiteFetchError(
                                f"Website response exceeded the {max_download_bytes}-byte download limit."
                            )
                    html = body.decode(response.encoding or "utf-8", errors="replace")
                    if media_type == "text/markdown":
                        content, title, truncated = _clean_markdown(html, max_content_chars)
                        description = None
                        language = response.headers.get("content-language")
                    else:
                        content, title, description, language, truncated = _clean_text(
                            html, max_content_chars
                        )
                    return WebsiteExtraction(
                        source_url=source_url.strip(),
                        final_url=str(response.url),
                        title=title,
                        description=description,
                        language=language,
                        content=content,
                        content_length=len(content),
                        truncated=truncated,
                        http_status=response.status_code,
                        content_type=media_type,
                    )
    except httpx.TimeoutException as exc:
        raise WebsiteTimeoutError(
            f"Website request timed out after {timeout_seconds:g} seconds."
        ) from exc
    except httpx.RequestError as exc:
        raise WebsiteFetchError("Website could not be fetched.") from exc

    raise WebsiteFetchError("Website could not be fetched.")
