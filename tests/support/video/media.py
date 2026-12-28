"""FFmpegで場面を編集し、フレーム境界・実尺・デコードとチャプターを検査する。"""

import json
import subprocess
from fractions import Fraction
from pathlib import Path

from tests.support.video.layout import FPS, HEIGHT, WIDTH, Plate

ERROR = "映像の形式・再生時間・チャプターが一致しません"
FFMPEG = ("ffmpeg", "-v", "error", "-xerror", "-nostdin", "-threads", "2")
type Chapter = tuple[int, int, str]


def ffmpeg(root: Path, *args: str) -> None:
    subprocess.run([*FFMPEG, *args], cwd=root, check=True)


def measure(video: Path, chapters: tuple[Chapter, ...] = ()) -> int:
    """MP4の実際の時間軸からミリ秒を求め、全チャプターの境界を検査する。"""
    probe = json.loads(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_streams", "-show_chapters", "-of", "json", video]
        )
    )
    video_tracks = [s for s in probe["streams"] if s["codec_type"] == "video"]
    if len(video_tracks) != 1 or any(s["codec_type"] not in ("data", "video") for s in probe["streams"]):
        raise ValueError(ERROR)
    track = video_tracks[0]
    milliseconds = 1000 * track["duration_ts"] * Fraction(track["time_base"])
    if (
        track["codec_name"] != "h264"
        or track["width"] != WIDTH
        or track["height"] != HEIGHT
        or track["pix_fmt"] != "yuv420p"
        or track["start_pts"] != 0
        or Fraction(track["avg_frame_rate"]) != FPS
        or Fraction(track["r_frame_rate"]) != FPS
        or milliseconds <= 0
        or milliseconds.denominator != 1
        or milliseconds * FPS != 1000 * int(track["nb_frames"])
    ):
        raise ValueError(ERROR)
    actual = tuple(
        (
            1000 * c["start"] * Fraction(c["time_base"]),
            1000 * c["end"] * Fraction(c["time_base"]),
            c["tags"]["title"],
        )
        for c in probe["chapters"]
    )
    if actual != chapters:
        raise ValueError(ERROR)
    return int(milliseconds)


def animate(root: Path, plate: Plate) -> int:
    """最初の約0.6秒で対象に近づき、押下の波紋を残す。確認だけの場面には操作を重ねない。"""
    sources = ["-framerate", str(FPS), "-i", f"plate-{plate.key}.png"]
    graph = f"[0:v]format=yuv420p,loop=-1:1:0,setpts=N/({FPS}*TB)"
    if plate.cursor:
        sources.extend(["-framerate", str(FPS), "-i", f"{plate.cursor}%02d.png"])
        dx = 130 if plate.x < WIDTH / 2 else -130
        dy = 90 if plate.y < HEIGHT / 2 else -90
        ease = "pow(max(0,1-n/19),2)"
        graph += f"[image];[image][1:v]overlay=x='{plate.x - 72}+{dx}*{ease}':y='{plate.y - 72}+{dy}*{ease}':eof_action=pass"
    name = f"{plate.key}.mp4"
    ffmpeg(
        root,
        *sources,
        "-filter_complex_threads",
        "1",
        "-filter_complex",
        graph,
        "-frames:v",
        str(plate.frames),
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-preset",
        "veryfast",
        "-crf",
        "17",
        "-threads",
        "2",
        "-g",
        str(FPS * 2),
        "-bf",
        "0",
        "-video_track_timescale",
        "90000",
        name,
    )
    duration = measure(root / name)
    if duration * FPS != plate.frames * 1000:
        raise ValueError(ERROR)
    return duration


def assemble(root: Path, output: Path, items: list[str], chapters: tuple[Chapter, ...]) -> int:
    """同一仕様の場面を再圧縮せずにつなぎ、配布する映像は全フレームを復号する。"""
    playlist = output.stem + ".lst"
    metadata = output.stem + ".meta"
    (root / playlist).write_text("".join(f"file '{item}.mp4'\n" for item in items))
    lines = [";FFMETADATA1"]
    for start, end, title in chapters:
        if any(char in title for char in "\\;#=\n"):
            raise ValueError(ERROR)
        lines.append(f"[CHAPTER]\nTIMEBASE=1/1000\nSTART={start}\nEND={end}\ntitle={title}")
    (root / metadata).write_text("\n".join(lines) + "\n")
    ffmpeg(
        root,
        "-f",
        "concat",
        "-safe",
        "1",
        "-i",
        playlist,
        "-f",
        "ffmetadata",
        "-i",
        metadata,
        "-map",
        "0:v:0",
        "-map_metadata",
        "1",
        "-map_chapters",
        "1",
        "-c",
        "copy",
        "-movflags",
        "+faststart",
        str(output.resolve()),
    )
    duration = measure(output, chapters)
    if duration != chapters[-1][1]:
        raise ValueError(ERROR)
    ffmpeg(
        root, "-err_detect", "explode", "-i", str(output.resolve()), "-map", "0:v:0", "-f", "null", "-"
    )
    return duration
