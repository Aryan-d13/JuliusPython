"""Storage Interface Port.

Declares contract for local disk and cloud object storage abstractions.
"""

from abc import ABC, abstractmethod
from pathlib import Path


class IStorageService(ABC):
    """Abstract port for asset storage, retrieval, and presigned delivery."""

    @abstractmethod
    async def upload(self, local_path: Path, storage_key: str) -> str:
        """Uploads a local file to durable storage and returns its canonical URI.

        Args:
            local_path: Path to the local file to upload.
            storage_key: Destination unique key/path in storage.

        Returns:
            Canonical storage URI or public URL.
        """

    @abstractmethod
    async def download(self, storage_key: str, destination_path: Path) -> Path:
        """Downloads an asset from durable storage to local disk.

        Args:
            storage_key: The storage key to download.
            destination_path: Local filesystem destination.

        Returns:
            Destination path on local disk.
        """

    @abstractmethod
    async def get_download_url(
        self, storage_key: str, expires_in_seconds: int = 3600
    ) -> str:
        """Generates a temporary signed URL or direct access URL for client streaming.

        Args:
            storage_key: Asset storage key.
            expires_in_seconds: URL validity lifetime in seconds.

        Returns:
            Secure accessible URL string.
        """

    @abstractmethod
    async def delete(self, storage_key: str) -> bool:
        """Deletes an asset from storage.

        Args:
            storage_key: The asset key to delete.

        Returns:
            True if deleted, False if not found.
        """
