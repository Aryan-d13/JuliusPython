"""Video Rendering Interface Port.

Declares contract for video filtergraph compilation and hardware-accelerated rendering.
"""

from abc import ABC, abstractmethod
from collections.abc import Callable
from pathlib import Path

from julius.domain.models.render import RenderPlan


class IRenderEngine(ABC):
    """Abstract port for video composition, subtitle burning, and hardware encoding."""

    @abstractmethod
    async def render_clip(
        self,
        plan: RenderPlan,
        progress_callback: Callable[[float], None] | None = None,
    ) -> Path:
        """Executes the rendering plan to generate the final 9:16 vertical MP4.

        Args:
            plan: The complete RenderPlan specification.
            progress_callback: Optional callback reporting progress fraction (0.0 to 1.0).

        Returns:
            Path to the successfully rendered output video file.

        Raises:
            FileNotFoundError: If source video or subtitle asset is missing.
            RuntimeError: If FFmpeg execution exits with a non-zero return code.
        """
