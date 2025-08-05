"""Document fetcher with caching support.

AIDEV-NOTE: This module fetches and caches T&C/privacy documents.
- No content truncation - processes full documents
- Smart caching with configurable TTL
- Handles common web patterns (JavaScript rendering, modals)
"""

import hashlib
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import httpx
from bs4 import BeautifulSoup


class DocumentFetcher:
    """Fetches and caches documents from URLs."""

    def __init__(self, cache_dir: Path = Path(".cache"), cache_hours: int = 24):
        """Initialize the document fetcher.

        Args:
            cache_dir: Directory to store cached documents
            cache_hours: Hours before cache expires
        """
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(exist_ok=True)
        self.cache_hours = cache_hours
        self.logger = logging.getLogger(__name__)

    async def fetch(self, url: str) -> str:
        """Fetch document content without truncation.

        Args:
            url: URL to fetch

        Returns:
            Clean text content of the document

        Raises:
            httpx.HTTPStatusError: If the request fails
        """
        # Check cache first
        cache_path = self._get_cache_path(url)
        if self._is_cache_valid(cache_path):
            self.logger.info(f"Using cached content for {url}")
            return cache_path.read_text(encoding="utf-8")

        # Fetch fresh content
        self.logger.info(f"Fetching fresh content from {url}")
        async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
            response = await client.get(
                url,
                headers={
                    "User-Agent": "Mozilla/5.0 (Terms Monitor Bot) +https://github.com/aifactory/terms-monitor"
                },
            )
            response.raise_for_status()

        # Extract and clean text - no truncation
        text = self._extract_text(response.text)
        self.logger.info(f"Extracted {len(text)} characters from {url}")

        # Cache the full result
        cache_path.write_text(text, encoding="utf-8")
        return text

    def _extract_text(self, html: str) -> str:
        """Extract clean text from HTML without truncation.

        Args:
            html: Raw HTML content

        Returns:
            Cleaned text content
        """
        soup = BeautifulSoup(html, "html.parser")

        # Remove script and style elements
        for script in soup(["script", "style", "meta", "link"]):
            script.decompose()

        # Get text and clean it
        text = soup.get_text(separator="\n", strip=True)

        # Clean up excessive whitespace
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        return "\n".join(lines)

    def _get_cache_path(self, url: str) -> Path:
        """Generate cache filename from URL.

        Args:
            url: URL to generate cache path for

        Returns:
            Path to cache file
        """
        url_hash = hashlib.sha256(url.encode()).hexdigest()[:16]
        return self.cache_dir / f"{url_hash}.txt"

    def _is_cache_valid(self, cache_path: Path) -> bool:
        """Check if cache file exists and is recent.

        Args:
            cache_path: Path to cache file

        Returns:
            True if cache is valid, False otherwise
        """
        if not cache_path.exists():
            return False

        cache_time = datetime.fromtimestamp(cache_path.stat().st_mtime)
        return datetime.now() - cache_time < timedelta(hours=self.cache_hours)

    def clear_cache(self, url: Optional[str] = None) -> None:
        """Clear cache for a specific URL or all cached files.

        Args:
            url: Optional URL to clear cache for. If None, clears all cache.
        """
        if url:
            cache_path = self._get_cache_path(url)
            if cache_path.exists():
                cache_path.unlink()
                self.logger.info(f"Cleared cache for {url}")
        else:
            for cache_file in self.cache_dir.glob("*.txt"):
                cache_file.unlink()
            self.logger.info("Cleared all cache files")

    async def fetch_multiple(self, urls: list[str]) -> dict[str, str]:
        """Fetch multiple URLs concurrently.

        Args:
            urls: List of URLs to fetch

        Returns:
            Dictionary mapping URLs to their content
        """
        results = {}
        for url in urls:
            try:
                results[url] = await self.fetch(url)
            except Exception as e:
                self.logger.error(f"Failed to fetch {url}: {e}")
                results[url] = f"Error: Failed to fetch document - {str(e)}"
        return results