"""FFmpeg Filtergraph Builder for Vertical Video Composition.

Compiles single-pass filtergraphs for 9:16 vertical layouts (blurred background,
center crop, and split-screen) with burned dynamic ASS subtitles and Windows path escaping.
"""

from pathlib import Path

from julius.domain.models.render import LayoutMode, RenderPlan


def escape_ffmpeg_filter_path(path: Path | str) -> str:
    """Escapes file path for FFmpeg filter arguments on Windows and POSIX systems.

    Converts backslashes to forward slashes and escapes drive colons with double backslashes
    (e.g. C\\:/) as required by FFmpeg complex filtergraphs.
    """
    p = Path(path)
    posix_str = p.as_posix()
    # In FFmpeg -filter_complex, two levels of escape are needed for drive colons
    return posix_str.replace(":", r"\\:")


class FFmpegFiltergraphBuilder:
    """Constructs complex filtergraphs for short-form video rendering."""

    def build_filtergraph(
        self,
        plan: RenderPlan,
        subtitle_path: Path | None = None,
    ) -> tuple[str, str]:
        """Assembles the complex filtergraph string and final video stream label.

        Args:
            plan: The complete RenderPlan specification.
            subtitle_path: Optional path to the rendered .ass subtitle file.

        Returns:
            Tuple of (filtergraph_string, final_output_label).
        """
        w = plan.target_width
        h = plan.target_height

        parts: list[str] = []

        if plan.layout == LayoutMode.CENTER_CROP:
            # 9:16 Center crop
            parts.append(f"[0:v]crop=ih*9/16:ih:(iw-ow)/2:0,scale={w}:{h}[base]")

        elif plan.layout == LayoutMode.SPLIT_SCREEN:
            # 50/50 vertical split
            half_h = h // 2
            parts.extend(
                [
                    "[0:v]split=2[top_src][bot_src]",
                    f"[top_src]crop=iw:ih/2:0:0,scale={w}:{half_h}[top]",
                    f"[bot_src]crop=iw:ih/2:0:ih/2,scale={w}:{half_h}[bot]",
                    "[top][bot]vstack[base]",
                ]
            )

        else:
            # Default: Blurred Background Canvas (Handles 16:9, 4:3, 1:1, 9:16 vertical, 21:9 ultrawide)
            parts.extend(
                [
                    "[0:v]split=2[bg_src][fg_src]",
                    f"[bg_src]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},boxblur=25:5,eq=brightness=-0.15:contrast=0.9[bg]",
                    f"[fg_src]scale={w}:{h}:force_original_aspect_ratio=decrease,scale=trunc(iw/2)*2:trunc(ih/2)*2[fg]",
                    "[bg][fg]overlay=(W-w)/2:(H-h)/2[base]",
                ]
            )

        # Burn subtitles if provided
        if subtitle_path is not None:
            escaped_sub = escape_ffmpeg_filter_path(subtitle_path)
            parts.append(f"[base]ass={escaped_sub}[final_v]")
        else:
            parts.append("[base]null[final_v]")

        filtergraph = ";".join(parts)
        return filtergraph, "[final_v]"
