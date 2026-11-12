"""Advanced SubStation Alpha (ASS) Dynamic Subtitle Generator.

Constructs frame-accurate animated karaoke captions with word-by-word progressive
highlighting, safe-zone social UI margins, and native Devanagari script support.
"""

from pathlib import Path

from julius.core.logging import get_logger
from julius.domain.models.render import SubtitleStyle
from julius.domain.models.transcript import WordTiming

logger = get_logger("julius.media.subtitles")


class SubtitleGenerator:
    """Generates styled ASS karaoke subtitles from timestamped WordTiming arrays."""

    def __init__(self, default_style: SubtitleStyle | None = None):
        self.default_style = default_style or SubtitleStyle()

    def generate_ass(
        self,
        words: list[WordTiming],
        clip_start: float,
        clip_end: float,
        output_path: Path,
        style: SubtitleStyle | None = None,
        language: str = "en",
        copy_text: str | None = None,
        video_top_offset: float | None = None,
    ) -> Path:
        """Compiles word timings into an Advanced SubStation Alpha script file.

        Args:
            words: Array of word tokens with global audio start/end timestamps.
            clip_start: Beginning offset timestamp in source video (seconds).
            clip_end: Ending offset timestamp in source video (seconds).
            output_path: Target path where the .ass file will be persisted.
            style: Optional typography configuration override.
            language: Language ISO code (e.g. en, hi, hinglish).
            copy_text: Optional top hook copy / POV headline to overlay across the clip.
            video_top_offset: Vertical Y offset of the foreground video in the canvas (default 656.0).

        Returns:
            Path to the written .ass file.
        """
        active_style = style or self.default_style
        target_path = Path(output_path).resolve()
        target_path.parent.mkdir(parents=True, exist_ok=True)

        # 1. Filter words within clip boundaries and compute relative timings
        clip_words: list[WordTiming] = []
        for w in words:
            if w.end > clip_start and w.start < clip_end:
                # Clamp words to clip duration
                start_rel = max(0.0, w.start - clip_start)
                end_rel = max(start_rel + 0.05, min(w.end - clip_start, clip_end - clip_start))
                clip_words.append(
                    WordTiming(
                        word=w.word,
                        start=round(start_rel, 3),
                        end=round(end_rel, 3),
                        probability=w.probability,
                    )
                )

        # 2. Select font with Devanagari Unicode support when appropriate
        has_devanagari = (
            any("\u0900" <= c <= "\u097f" for w in clip_words for c in w.word)
            or (copy_text is not None and any("\u0900" <= c <= "\u097f" for c in copy_text))
        )
        is_hindi = language.lower() in ("hi", "hindi", "hinglish") or has_devanagari
        font_family = "Nirmala UI" if is_hindi else (active_style.font_name.split(",")[0].strip() or "Arial")
        copy_font = "Nirmala UI" if has_devanagari else "Arial"

        # 3. Assemble Header and Styles
        ass_lines = [
            "[Script Info]",
            "Title: Julius Dynamic Karaoke Subtitles",
            "ScriptType: v4.00+",
            "WrapStyle: 0",
            "ScaledBorderAndShadow: yes",
            "PlayResX: 1080",
            "PlayResY: 1920",
            "",
            "[V4+ Styles]",
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
            (
                f"Style: Default,{font_family},{active_style.font_size},"
                f"{active_style.primary_color},{active_style.highlight_color},"
                f"{active_style.outline_color},&H80000000,-1,0,0,0,100,100,0,0,1,"
                f"{active_style.outline_width},{active_style.shadow_depth},2,40,40,{active_style.bottom_margin},1"
            ),
        ]

        # Calculate POV vertical anchor
        # For standard 16:9 on 1080x1920: fg video height is 608px, centered at Y=656
        # Video top edge is at video_top_offset (default 656.0).
        # Bottom edge of POV headline should sit exactly 20px above video top.
        video_top = video_top_offset if video_top_offset is not None else 656.0
        pov_bottom_y = max(40, int(video_top - 20))
        pov_margin_v = max(10, 1920 - pov_bottom_y)

        if copy_text:
            ass_lines.append(
                f"Style: POVHeadline,{copy_font},52,&H00FFFFFF,&H00000000,&H00000000,&HB0000000,-1,0,0,0,100,100,0,0,3,10,0,2,60,60,{pov_margin_v},1"
            )

        ass_lines.extend([
            "",
            "[Events]",
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
        ])

        clip_duration = max(1.0, clip_end - clip_start)
        if copy_text:
            clip_end_ass = self._format_ass_time(clip_duration)
            clean_copy = copy_text.strip().replace("\n", " ").replace("{", "").replace("}", "")
            ass_lines.append(
                f"Dialogue: 2,0:00:00.00,{clip_end_ass},POVHeadline,,0,0,0,,{{\\an2\\pos(540,{pov_bottom_y})}}{clean_copy}"
            )

        if not clip_words:
            target_path.write_text("\n".join(ass_lines) + "\n", encoding="utf-8")
            logger.debug("Wrote empty ASS subtitle file", path=str(target_path))
            return target_path

        # 4. Group words into lines of 3 to 5 words (or sentence pauses)
        grouped_lines: list[list[WordTiming]] = []
        current_line: list[WordTiming] = []

        for w in clip_words:
            # If current line has words and pause between words is > 0.6s, flush line
            if (
                current_line
                and (w.start - current_line[-1].end > 0.6)
                or len(current_line) >= active_style.max_words_per_line
            ):
                grouped_lines.append(current_line)
                current_line = []

            current_line.append(w)

        if current_line:
            grouped_lines.append(current_line)

        # 5. Format Dialogue events with \k karaoke tags
        for line_words in grouped_lines:
            line_start_sec = line_words[0].start
            line_end_sec = line_words[-1].end

            line_start_ass = self._format_ass_time(line_start_sec)
            line_end_ass = self._format_ass_time(line_end_sec)

            # Build karaoke tokens
            karaoke_tokens = []
            for w in line_words:
                duration_cs = max(1, round((w.end - w.start) * 100))
                # Uppercase formatting for Latin alphabets, preserve Devanagari verbatim
                word_text = w.word.upper() if (active_style.uppercase and not is_hindi) else w.word
                karaoke_tokens.append(f"{{\\k{duration_cs}}}{word_text}")

            dialogue_text = " ".join(karaoke_tokens)
            ass_lines.append(
                f"Dialogue: 0,{line_start_ass},{line_end_ass},Default,,0,0,0,,{dialogue_text}"
            )

        content = "\n".join(ass_lines) + "\n"
        target_path.write_text(content, encoding="utf-8")

        logger.debug(
            "Generated ASS karaoke subtitles",
            path=str(target_path),
            total_lines=len(grouped_lines),
            total_words=len(clip_words),
            language=language,
        )
        return target_path

    @staticmethod
    def _format_ass_time(seconds: float) -> str:
        """Converts float seconds into ASS timecode: H:MM:SS.cs."""
        total_centis = round(max(0.0, seconds) * 100)
        hours = total_centis // (3600 * 100)
        remainder = total_centis % (3600 * 100)
        minutes = remainder // (60 * 100)
        remainder = remainder % (60 * 100)
        secs = remainder // 100
        centis = remainder % 100

        return f"{hours}:{minutes:02d}:{secs:02d}.{centis:02d}"
