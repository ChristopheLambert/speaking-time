"""Estimate how much time each person spent speaking in a Zoom transcript."""

from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence


_TIMESTAMP = r"\d{1,2}:\d{2}(?::\d{2})?(?:[.,]\d{1,3})?"
_TIMESTAMP_LINE = re.compile(
    rf"^\s*\[?(?P<start>{_TIMESTAMP})\]?\s*"
    rf"(?:-->\s*\[?(?P<end>{_TIMESTAMP})\]?\s*)?"
    rf"(?P<content>.*)$"
)
_SPEAKER_TIMESTAMP_LINE = re.compile(
    rf"^\s*\[(?P<speaker>[^\]]+?)\]\s*(?P<start>{_TIMESTAMP})\s*$"
)
_SPEAKER_LINE = re.compile(r"^\s*(?P<speaker>[^:\n]+?)\s*:\s*(?P<text>.+?)\s*$")


@dataclass(frozen=True)
class Segment:
    """One transcript segment, with an optional explicit end timestamp."""

    start: float
    speaker: str
    end: float | None = None


def _timestamp_to_seconds(value: str) -> float:
    """Convert MM:SS, HH:MM:SS, and their fractional forms to seconds."""
    value = value.replace(",", ".")
    parts = value.split(":")
    if len(parts) == 2:
        hours = 0
        minutes, seconds = parts
    elif len(parts) == 3:
        hours, minutes, seconds = parts
    else:
        raise ValueError(f"Invalid timestamp: {value}")
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def _speaker_from_content(content: str) -> str | None:
    match = _SPEAKER_LINE.match(content)
    if not match:
        return None
    speaker = match.group("speaker").strip()
    return speaker or None


def parse_segments(lines: Iterable[str]) -> list[Segment]:
    """Parse timestamped Zoom text or WebVTT-style transcript lines.

    Supported examples include ``00:01:23 Alice: hello``, WebVTT cues
    where the timestamp range and ``Alice: hello`` appear on separate lines,
    and Zoom closed captions such as ``[Alice] 00:01:23`` followed by the
    spoken text. For a line with only a start timestamp, its duration is
    inferred from the next timestamp in the transcript.
    """
    segments: list[Segment] = []
    pending: tuple[float, float | None, str | None] | None = None

    for raw_line in lines:
        line = raw_line.strip().lstrip("\ufeff")
        if not line or line.upper() == "WEBVTT" or line.startswith("NOTE"):
            continue

        speaker_timestamp_match = _SPEAKER_TIMESTAMP_LINE.match(line)
        if speaker_timestamp_match:
            pending = (
                _timestamp_to_seconds(speaker_timestamp_match.group("start")),
                None,
                speaker_timestamp_match.group("speaker").strip(),
            )
            continue

        timestamp_match = _TIMESTAMP_LINE.match(line)
        if timestamp_match:
            start = _timestamp_to_seconds(timestamp_match.group("start"))
            end_text = timestamp_match.group("end")
            end = _timestamp_to_seconds(end_text) if end_text else None
            content = timestamp_match.group("content").strip()
            speaker = _speaker_from_content(content)
            if speaker:
                segments.append(Segment(start, speaker, end))
                pending = None
            else:
                pending = (start, end, None)
            continue

        if pending:
            start, end, pending_speaker = pending
            if pending_speaker:
                segments.append(Segment(start, pending_speaker, end))
                pending = None
            else:
                speaker = _speaker_from_content(line)
                if speaker:
                    segments.append(Segment(start, speaker, end))
                    pending = None

    return segments


def estimate_speaking_time(segments: Sequence[Segment]) -> tuple[dict[str, float], float]:
    """Return seconds per speaker and the estimated total meeting duration."""
    if not segments:
        return {}, 0.0

    speaking_time: defaultdict[str, float] = defaultdict(float)
    first_start = min(segment.start for segment in segments)
    last_end = max(
        segment.end if segment.end is not None else segment.start
        for segment in segments
    )

    for index, segment in enumerate(segments):
        end = segment.end
        if end is None and index + 1 < len(segments):
            end = segments[index + 1].start
        if end is None:
            end = segment.start
        speaking_time[segment.speaker] += max(0.0, end - segment.start)

    return dict(speaking_time), max(0.0, last_end - first_start)


def _format_duration(seconds: float) -> str:
    hours, remainder = divmod(max(0.0, seconds), 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{int(hours):02d}:{int(minutes):02d}:{seconds:06.3f}"


def format_report(
    speaking_time: dict[str, float], total_time: float, filename: str | None = None
) -> str:
    """Format results in alphabetical speaker order."""
    speaker_count = len(speaking_time)
    lines = []
    if filename is not None:
        lines.append(filename)
    lines.append(
        "Speaker\tTime speaking\tFraction of meeting\tNumber of speakers"
    )
    for speaker in sorted(
        speaking_time, key=lambda name: (-speaking_time[name], name.casefold())
    ):
        seconds = speaking_time[speaker]
        fraction = seconds / total_time if total_time else 0.0
        lines.append(
            f"{speaker}\t{_format_duration(seconds)}\t{fraction:.2%}\t{speaker_count}"
        )
    lines.append(f"Total meeting time\t{_format_duration(total_time)}")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Estimate speaking time from a timestamped Zoom transcript."
    )
    parser.add_argument("transcript", type=Path, help="Path to the transcript file")
    args = parser.parse_args(argv)

    try:
        text = args.transcript.read_text(encoding="utf-8", errors="replace")
    except OSError as error:
        parser.error(str(error))

    segments = parse_segments(text.splitlines())
    if not segments:
        parser.error("No timestamped speaker lines were found in the transcript")

    speaking_time, total_time = estimate_speaking_time(segments)
    print(format_report(speaking_time, total_time, str(args.transcript.resolve())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
