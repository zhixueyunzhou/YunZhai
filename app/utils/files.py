from __future__ import annotations

from typing import BinaryIO
from urllib.parse import quote


def normalize_relative_path(value: str) -> str:
    normalized = value.replace("\\", "/").strip()
    segments: list[str] = []

    for segment in normalized.split("/"):
        if segment in {"", "."}:
            continue
        if segment == ".." or "\x00" in segment:
            raise ValueError("文件相对路径不合法")
        segments.append(segment)

    if not segments:
        raise ValueError("文件相对路径不能为空")

    result = "/".join(segments)
    if len(result) > 1000:
        raise ValueError("文件相对路径过长")
    return result


def stream_size(file_object: BinaryIO) -> int:
    file_object.seek(0, 2)
    size = file_object.tell()
    file_object.seek(0)
    return size


def attachment_disposition(filename: str) -> str:
    ascii_filename = "".join(
        character
        if 32 <= ord(character) < 127 and character not in {'"', "\\"}
        else "_"
        for character in filename
    ) or "download.bin"
    encoded_filename = quote(filename, safe="")
    return (
        f"attachment; filename=\"{ascii_filename}\"; "
        f"filename*=UTF-8''{encoded_filename}"
    )
