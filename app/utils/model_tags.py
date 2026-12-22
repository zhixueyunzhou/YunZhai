from __future__ import annotations

import json
import re
import struct
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

MODEL_METADATA_VERSION = 2
MAX_MODEL_TAGS = 24
MAX_SAFETENSORS_HEADER_BYTES = 8 * 1024 * 1024

FACET_KEYS = (
    "tasks",
    "architectures",
    "parameter_sizes",
    "quantizations",
    "formats",
    "libraries",
    "languages",
    "licenses",
    "tags",
)

_TAG_WHITESPACE_RE = re.compile(r"\s+")
_TAG_UNSAFE_RE = re.compile(r"[^\w./:+@-]+", re.UNICODE)
_TAG_DASH_RE = re.compile(r"-{2,}")
_PARAMETER_SIZE_RE = re.compile(
    r"(?<![a-z0-9])(?:(\d+)x)?(\d+(?:\.\d+)?)\s*([bmt])(?![a-z0-9])",
    re.IGNORECASE,
)

_KNOWN_TASKS = {
    "audio-classification",
    "automatic-speech-recognition",
    "conversational",
    "feature-extraction",
    "fill-mask",
    "image-classification",
    "image-segmentation",
    "image-text-to-text",
    "image-to-image",
    "object-detection",
    "question-answering",
    "reranking",
    "sentence-similarity",
    "summarization",
    "text-classification",
    "text-generation",
    "text-to-image",
    "text-to-speech",
    "token-classification",
    "translation",
    "zero-shot-classification",
}

_KNOWN_LIBRARIES = {
    "accelerate",
    "diffusers",
    "llama.cpp",
    "mlx",
    "onnxruntime",
    "peft",
    "sentence-transformers",
    "tensorflow",
    "timm",
    "transformers",
    "vllm",
}

_KNOWN_FORMATS = {
    "coreml",
    "flax",
    "gguf",
    "openvino",
    "onnx",
    "pytorch",
    "safetensors",
    "tensorflow",
    "tflite",
}

_WEIGHT_SUFFIX_TAGS: tuple[tuple[str, str], ...] = (
    (".safetensors", "safetensors"),
    (".gguf", "gguf"),
    (".onnx", "onnx"),
    (".tflite", "tflite"),
    (".mlmodel", "coreml"),
    (".mlpackage", "coreml"),
    (".msgpack", "flax"),
    (".ckpt", "pytorch"),
    (".pth", "pytorch"),
    (".pt", "pytorch"),
    (".bin", "pytorch"),
    (".h5", "tensorflow"),
    (".keras", "tensorflow"),
)

_GGUF_FILE_TYPE_TAGS: dict[int, str] = {
    0: "fp32",
    1: "fp16",
    2: "q4_0",
    3: "q4_1",
    4: "q4_1_some_f16",
    7: "q8_0",
    8: "q5_0",
    9: "q5_1",
    10: "q2_k",
    11: "q3_k_s",
    12: "q3_k_m",
    13: "q3_k_l",
    14: "q4_k_s",
    15: "q4_k_m",
    16: "q5_k_s",
    17: "q5_k_m",
    18: "q6_k",
    19: "iq2_xxs",
    20: "iq2_xs",
    21: "q2_k_s",
    22: "iq3_xs",
    23: "iq3_xxs",
    24: "iq1_s",
    25: "iq4_nl",
    26: "iq3_s",
    27: "iq3_m",
    28: "iq2_s",
    29: "iq2_m",
    30: "iq4_xs",
    31: "iq1_m",
    32: "bf16",
}

_GGUF_FIXED_VALUE_SIZES: dict[int, int] = {
    0: 1,
    1: 1,
    2: 2,
    3: 2,
    4: 4,
    5: 4,
    6: 4,
    7: 1,
    10: 8,
    11: 8,
    12: 8,
}


@dataclass(frozen=True, slots=True)
class ModelTagProfile:
    tasks: tuple[str, ...] = ()
    architectures: tuple[str, ...] = ()
    parameter_sizes: tuple[str, ...] = ()
    quantizations: tuple[str, ...] = ()
    formats: tuple[str, ...] = ()
    libraries: tuple[str, ...] = ()
    languages: tuple[str, ...] = ()
    licenses: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()
    parameter_count: int | None = None

    def to_facets(self) -> dict[str, list[str]]:
        return {
            "tasks": merge_model_tags(self.tasks),
            "architectures": merge_model_tags(self.architectures),
            "parameter_sizes": merge_model_tags(self.parameter_sizes),
            "quantizations": merge_model_tags(self.quantizations),
            "formats": merge_model_tags(self.formats),
            "libraries": merge_model_tags(self.libraries),
            "languages": merge_model_tags(self.languages),
            "licenses": merge_model_tags(self.licenses),
            "tags": merge_model_tags(self.tags),
        }

    def flat_tags(self) -> list[str]:
        facets = self.to_facets()
        return merge_model_tags(*(facets[key] for key in FACET_KEYS))


def empty_model_facets() -> dict[str, list[str]]:
    return {key: [] for key in FACET_KEYS}


def normalize_model_tag(value: object) -> str:
    text = str(value or "").strip().lower()
    if not text:
        return ""
    text = _TAG_WHITESPACE_RE.sub("-", text)
    text = _TAG_UNSAFE_RE.sub("-", text)
    text = _TAG_DASH_RE.sub("-", text).strip("-.")
    return text[:64]


def merge_model_tags(*groups: Iterable[str]) -> list[str]:
    tags: list[str] = []
    seen: set[str] = set()
    for group in groups:
        for value in group:
            normalized = normalize_model_tag(value)
            if not normalized or normalized in seen:
                continue
            seen.add(normalized)
            tags.append(normalized)
            if len(tags) >= MAX_MODEL_TAGS:
                return tags
    return tags


def normalize_model_facets(raw: object) -> dict[str, list[str]]:
    facets = empty_model_facets()
    if not isinstance(raw, Mapping):
        return facets
    for key in FACET_KEYS:
        value = raw.get(key)
        if isinstance(value, (list, tuple)):
            facets[key] = merge_model_tags(value)
    return facets


def model_facets_to_tags(facets: Mapping[str, Iterable[str]]) -> list[str]:
    return merge_model_tags(*(facets.get(key, ()) for key in FACET_KEYS))


def merge_tag_profiles(*profiles: ModelTagProfile) -> ModelTagProfile:
    def collect(name: str) -> tuple[str, ...]:
        values: list[str] = []
        for profile in profiles:
            values.extend(getattr(profile, name))
        return tuple(merge_model_tags(values))

    parameter_count = next(
        (
            profile.parameter_count
            for profile in profiles
            if profile.parameter_count and profile.parameter_count > 0
        ),
        None,
    )
    return ModelTagProfile(
        tasks=collect("tasks"),
        architectures=collect("architectures"),
        parameter_sizes=collect("parameter_sizes"),
        quantizations=collect("quantizations"),
        formats=collect("formats"),
        libraries=collect("libraries"),
        languages=collect("languages"),
        licenses=collect("licenses"),
        tags=collect("tags"),
        parameter_count=parameter_count,
    )


def normalize_parameter_size_label(value: object) -> str:
    text = str(value or "").strip().lower().replace(" ", "")
    match = re.fullmatch(r"(?:(\d+)x)?(\d+(?:\.\d+)?)([bmt])", text)
    if not match:
        return normalize_model_tag(value)
    expert_prefix = f"{match.group(1)}x" if match.group(1) else ""
    number = _trim_decimal(match.group(2))
    return f"{expert_prefix}{number}{match.group(3)}"


def find_parameter_size(values: Iterable[object]) -> str:
    for value in values:
        match = _PARAMETER_SIZE_RE.search(str(value or ""))
        if not match:
            continue
        expert_prefix = f"{match.group(1)}x" if match.group(1) else ""
        number = _trim_decimal(match.group(2))
        return f"{expert_prefix}{number}{match.group(3).lower()}"
    return ""


def format_parameter_count(parameter_count: int | None) -> str:
    if not parameter_count or parameter_count <= 0:
        return ""
    if parameter_count >= 1_000_000_000:
        value = parameter_count / 1_000_000_000
        digits = 0 if value >= 100 else 1
        return f"{value:.{digits}f}".rstrip("0").rstrip(".") + "b"
    if parameter_count >= 100_000_000:
        return f"{parameter_count / 1_000_000_000:.1f}".rstrip("0").rstrip(".") + "b"
    if parameter_count >= 1_000_000:
        return f"{parameter_count / 1_000_000:.0f}m"
    return ""


def _trim_decimal(value: str) -> str:
    if "." not in value:
        return value
    return value.rstrip("0").rstrip(".")


def extract_file_profile(files: Iterable[Mapping[str, Any]]) -> ModelTagProfile:
    paths = [
        str(file.get("relative_path") or "").replace("\\", "/").lower()
        for file in files
    ]
    formats: list[str] = []
    libraries: list[str] = []
    tags: list[str] = []

    if any(path == "adapter_config.json" or "lora_" in path for path in paths):
        libraries.append("peft")
        tags.append("lora")

    for suffix, tag in _WEIGHT_SUFFIX_TAGS:
        if any(path.endswith(suffix) for path in paths):
            formats.append(tag)

    if any("openvino" in path and path.endswith(".xml") for path in paths):
        formats.append("openvino")

    return ModelTagProfile(
        formats=tuple(formats),
        libraries=tuple(libraries),
        tags=tuple(tags),
    )


def extract_file_format_tags(files: Iterable[Mapping[str, Any]]) -> list[str]:
    return merge_model_tags(extract_file_profile(files).formats)


def select_weight_file(
    files: Iterable[Mapping[str, Any]],
) -> Mapping[str, Any] | None:
    candidates = [
        file
        for file in files
        if str(file.get("relative_path") or "").lower().endswith(
            (".gguf", ".safetensors")
        )
    ]
    if not candidates:
        return None

    def priority(file: Mapping[str, Any]) -> tuple[int, int, str]:
        path = str(file.get("relative_path") or "").replace("\\", "/").lower()
        format_priority = 0 if path.endswith(".gguf") else 1
        is_shard = int("-0000" in path or "part" in path)
        return (format_priority, is_shard, path)

    return min(candidates, key=priority)


def parse_safetensors_header_size(prefix: bytes) -> int | None:
    if len(prefix) < 8:
        return None
    header_size = struct.unpack("<Q", prefix[:8])[0]
    if header_size <= 1 or header_size > MAX_SAFETENSORS_HEADER_BYTES:
        return None
    return int(header_size)


def _classify_values(values: Iterable[object]) -> ModelTagProfile:
    tasks: list[str] = []
    architectures: list[str] = []
    quantizations: list[str] = []
    formats: list[str] = []
    libraries: list[str] = []
    languages: list[str] = []
    licenses: list[str] = []
    tags: list[str] = []

    for raw in values:
        value = normalize_model_tag(raw)
        if not value:
            continue
        if value in _KNOWN_TASKS:
            tasks.append(value)
        elif value in _KNOWN_FORMATS:
            formats.append(value)
        elif value in _KNOWN_LIBRARIES:
            libraries.append(value)
        elif value.startswith(("q2_", "q3_", "q4_", "q5_", "q6_", "q8_", "iq")):
            quantizations.append(value)
        elif value in {"bf16", "fp16", "fp32", "fp8", "int4", "int8"}:
            quantizations.append(value)
        elif value.startswith("language:"):
            languages.append(value.removeprefix("language:"))
        elif value.startswith("license:"):
            licenses.append(value.removeprefix("license:"))
        else:
            tags.append(value)

    return ModelTagProfile(
        tasks=tuple(tasks),
        architectures=tuple(architectures),
        quantizations=tuple(quantizations),
        formats=tuple(formats),
        libraries=tuple(libraries),
        languages=tuple(languages),
        licenses=tuple(licenses),
        tags=tuple(tags),
    )


def _infer_task_from_context(
    values: Iterable[object],
    *,
    allow_generation_default: bool = False,
    has_vision: bool = False,
    has_audio: bool = False,
) -> list[str]:
    context = " ".join(str(value or "") for value in values).lower()
    if "rerank" in context:
        return ["reranking"]
    if "embed" in context or "bge-" in context or "e5-" in context:
        return ["feature-extraction"]
    if any(word in context for word in ("stable-diffusion", "sdxl", "flux", "diffusion")):
        return ["text-to-image"]
    if has_audio or any(word in context for word in ("whisper", "speech", "audio")):
        return ["automatic-speech-recognition"]
    if has_vision:
        return ["image-text-to-text"]
    if any(word in context for word in ("-vl", "vision", "llava", "minicpm-v")):
        return ["image-text-to-text"]
    if any(word in context for word in ("tts", "text-to-speech")):
        return ["text-to-speech"]
    if allow_generation_default and "bert" not in context:
        return ["text-generation"]
    return []


def _extract_precision_tags(
    tensors: Iterable[Mapping[str, Any]],
) -> list[str]:
    dtype_counts: Counter[str] = Counter()
    for tensor in tensors:
        dtype = str(tensor.get("dtype") or "").upper()
        if dtype:
            dtype_counts[dtype] += 1

    if not dtype_counts:
        return []
    if any(dtype.startswith("F8") for dtype in dtype_counts):
        return ["fp8"]
    if "BF16" in dtype_counts:
        return ["bf16"]
    if "F16" in dtype_counts:
        return ["fp16"]
    if "F32" in dtype_counts:
        return ["fp32"]
    return []


def _safetensors_parameter_count(
    tensors: Iterable[Mapping[str, Any]],
) -> int | None:
    total = 0
    found = False
    for tensor in tensors:
        shape = tensor.get("shape")
        if not isinstance(shape, list):
            continue
        elements = 1
        for dimension in shape:
            if not isinstance(dimension, int) or dimension < 0:
                elements = 0
                break
            elements *= dimension
        if elements > 0:
            total += elements
            found = True
    return total if found and total > 0 else None


def parse_safetensors_header(
    raw_header: bytes | str,
    reference_names: Iterable[object] = (),
) -> ModelTagProfile:
    try:
        text = (
            raw_header.decode("utf-8", errors="replace")
            if isinstance(raw_header, bytes)
            else raw_header
        )
        payload = json.loads(text)
    except (UnicodeDecodeError, json.JSONDecodeError, TypeError):
        return ModelTagProfile()
    if not isinstance(payload, dict):
        return ModelTagProfile()

    tasks: list[str] = []
    architectures: list[str] = []
    parameter_sizes: list[str] = []
    quantizations: list[str] = []
    formats: list[str] = []
    libraries: list[str] = []
    languages: list[str] = []
    licenses: list[str] = []
    tags: list[str] = []

    metadata = payload.get("__metadata__")
    if isinstance(metadata, dict):
        for key in ("pipeline_tag", "pipeline-tag", "task", "task_type"):
            if key in metadata:
                tasks.extend(_split_metadata_values(metadata[key]))
        for key in (
            "architecture",
            "model_type",
            "model-type",
            "model_family",
            "family",
            "model-family",
        ):
            if key in metadata:
                architectures.extend(_split_metadata_values(metadata[key]))
        for key in ("library_name", "library", "framework"):
            if key in metadata:
                libraries.extend(_split_metadata_values(metadata[key]))
        for key in (
            "quantization",
            "quantization_method",
            "quant_method",
        ):
            if key in metadata:
                quantizations.extend(_split_metadata_values(metadata[key]))
        for key in ("language", "languages"):
            if key in metadata:
                languages.extend(_split_metadata_values(metadata[key]))
                break
        if metadata.get("license"):
            licenses.extend(_split_metadata_values(metadata["license"]))
        if metadata.get("size_label") or metadata.get("parameter_size"):
            parameter_sizes.append(
                normalize_parameter_size_label(
                    metadata.get("size_label") or metadata.get("parameter_size")
                )
            )
        if metadata.get("format"):
            raw_format = normalize_model_tag(metadata["format"])
            if raw_format in {"pt", "torch", "pytorch"}:
                formats.append("pytorch")
            elif raw_format in {"tf", "tensorflow"}:
                formats.append("tensorflow")
            elif raw_format == "flax":
                formats.append("flax")
        if metadata.get("tags"):
            classified = _classify_values(
                _split_metadata_values(metadata["tags"])
            )
            tasks.extend(classified.tasks)
            architectures.extend(classified.architectures)
            quantizations.extend(classified.quantizations)
            formats.extend(classified.formats)
            libraries.extend(classified.libraries)
            languages.extend(classified.languages)
            licenses.extend(classified.licenses)
            tags.extend(classified.tags)

    tensor_names = [
        str(name).lower()
        for name in payload
        if name != "__metadata__"
    ]
    tensor_payloads = [
        value
        for name, value in payload.items()
        if name != "__metadata__" and isinstance(value, dict)
    ]

    has_transformer = any(
        ".layers." in name
        or "transformer.h." in name
        or "transformer.wte" in name
        or name.startswith("layers.")
        or (name.startswith("h.") and (".attn." in name or ".mlp." in name))
        or ".blocks." in name
        for name in tensor_names
    )
    has_vision = any(
        "vision_tower" in name
        or "vision_model" in name
        or name.startswith("visual.")
        or ".visual." in name
        for name in tensor_names
    )
    has_audio = any(
        "audio_tower" in name
        or "audio_encoder" in name
        or "audio_model" in name
        for name in tensor_names
    )
    has_moe = any(
        "experts." in name
        or ".experts" in name
        or "moe_" in name
        for name in tensor_names
    )
    has_encoder = any("encoder" in name for name in tensor_names)
    has_decoder = any("decoder" in name for name in tensor_names)
    has_lora = any(
        "lora_a." in name or "lora_b." in name or "lora_embedding_" in name
        for name in tensor_names
    )
    has_lm_head = any(
        "lm_head." in name or name == "output.weight"
        for name in tensor_names
    )

    if has_vision:
        architectures.append("vision")
    if has_audio:
        architectures.append("audio")
    if has_moe:
        architectures.append("moe")
    if has_transformer:
        architectures.append("transformer")
    if has_encoder:
        architectures.append("encoder")
    if has_decoder:
        architectures.append("decoder")
    if has_lora:
        architectures.append("lora")

    if not tasks:
        if has_vision and has_transformer:
            tasks.append("image-text-to-text")
        elif has_audio and has_transformer:
            tasks.append("automatic-speech-recognition")
        elif has_lm_head or (has_transformer and has_decoder):
            tasks.append("text-generation")
        else:
            context_tasks = _infer_task_from_context(
                [*reference_names, *tensor_names[:16]],
                allow_generation_default=False,
                has_vision=has_vision,
                has_audio=has_audio,
            )
            tasks.extend(context_tasks)
            if (
                not context_tasks
                and has_transformer
                and (not has_encoder or has_decoder)
            ):
                tasks.append("text-generation")

    quantizations.extend(_extract_precision_tags(tensor_payloads))
    parameter_count = _safetensors_parameter_count(tensor_payloads)
    if not parameter_sizes:
        size_label = find_parameter_size(reference_names)
        if not size_label:
            size_label = format_parameter_count(parameter_count)
        if size_label:
            parameter_sizes.append(size_label)

    profile = ModelTagProfile(
        tasks=tuple(tasks),
        architectures=tuple(architectures),
        parameter_sizes=tuple(parameter_sizes),
        quantizations=tuple(quantizations),
        formats=tuple(formats),
        libraries=tuple(libraries),
        languages=tuple(languages),
        licenses=tuple(licenses),
        tags=tuple(tags),
        parameter_count=parameter_count,
    )
    return _normalize_profile(profile)


def _split_metadata_values(value: Any) -> list[str]:
    if isinstance(value, (list, tuple, set)):
        return [
            normalize_model_tag(item)
            for item in value
            if normalize_model_tag(item)
        ]
    text = str(value or "").strip()
    if not text:
        return []
    if "," in text:
        return [
            normalize_model_tag(item)
            for item in text.split(",")
            if normalize_model_tag(item)
        ]
    return [normalize_model_tag(text)]


class _GGUFReader:
    def __init__(self, data: bytes) -> None:
        self._data = data
        self.offset = 0

    def read(self, size: int) -> bytes:
        end = self.offset + size
        if size < 0 or end > len(self._data):
            raise ValueError("GGUF 元数据不完整")
        chunk = self._data[self.offset:end]
        self.offset = end
        return chunk

    def unpack(self, fmt: str) -> int | float:
        size = struct.calcsize(fmt)
        return struct.unpack(fmt, self.read(size))[0]

    def read_string(self) -> str:
        length = int(self.unpack("<Q"))
        if length > len(self._data) - self.offset:
            raise ValueError("GGUF 字符串超出元数据范围")
        return self.read(length).decode("utf-8", errors="replace")

    def skip(self, size: int) -> None:
        if size < 0 or self.offset + size > len(self._data):
            raise ValueError("GGUF 元数据不完整")
        self.offset += size

    def read_value(self, value_type: int, depth: int = 0) -> Any:
        if depth > 3:
            raise ValueError("GGUF 数组嵌套过深")
        fixed_format = {
            0: "<B",
            1: "<b",
            2: "<H",
            3: "<h",
            4: "<I",
            5: "<i",
            6: "<f",
            7: "<?",
            10: "<Q",
            11: "<q",
            12: "<d",
        }
        if value_type in fixed_format:
            return self.unpack(fixed_format[value_type])
        if value_type == 8:
            return self.read_string()
        if value_type == 9:
            element_type = int(self.unpack("<I"))
            count = int(self.unpack("<Q"))
            if count > 1_000_000:
                raise ValueError("GGUF 数组过大")
            fixed_size = _GGUF_FIXED_VALUE_SIZES.get(element_type)
            if fixed_size is not None:
                self.skip(fixed_size * count)
                return []
            if count > 4096:
                raise ValueError("GGUF 复杂数组过大")
            return [
                self.read_value(element_type, depth + 1)
                for _ in range(count)
            ]
        raise ValueError(f"未知 GGUF 值类型：{value_type}")


def parse_gguf_metadata(
    header: bytes,
    reference_names: Iterable[object] = (),
) -> ModelTagProfile:
    if len(header) < 24 or header[:4] != b"GGUF":
        return ModelTagProfile()

    reader = _GGUFReader(header)
    reader.skip(4)
    version = int(reader.unpack("<I"))
    if version not in {2, 3}:
        return ModelTagProfile()

    reader.skip(8)
    metadata_count = int(reader.unpack("<Q"))
    metadata: dict[str, Any] = {}

    for _ in range(min(metadata_count, 4096)):
        try:
            key = reader.read_string()
            value_type = int(reader.unpack("<I"))
            if value_type == 9 and key.startswith("tokenizer."):
                break
            metadata[key] = reader.read_value(value_type)
        except (ValueError, struct.error):
            break

    architectures: list[str] = []
    parameter_sizes: list[str] = []
    quantizations: list[str] = []
    languages: list[str] = []
    licenses: list[str] = []
    tags: list[str] = []

    architecture = normalize_model_tag(metadata.get("general.architecture"))
    if architecture:
        architectures.append(architecture)
    basename = normalize_model_tag(metadata.get("general.basename"))
    if basename and basename != architecture:
        architectures.append(basename)

    size_label = metadata.get("general.size_label")
    if size_label:
        normalized_size = normalize_parameter_size_label(size_label)
        if normalized_size:
            parameter_sizes.append(normalized_size)

    raw_parameter_count = metadata.get("general.parameter_count")
    parameter_count = (
        int(raw_parameter_count)
        if isinstance(raw_parameter_count, (int, float))
        and raw_parameter_count > 0
        else None
    )
    if not parameter_sizes:
        inferred_size = find_parameter_size(reference_names)
        if not inferred_size:
            inferred_size = format_parameter_count(parameter_count)
        if inferred_size:
            parameter_sizes.append(inferred_size)

    raw_file_type = metadata.get("general.file_type")
    if isinstance(raw_file_type, (int, float)):
        file_type_tag = _GGUF_FILE_TYPE_TAGS.get(int(raw_file_type))
        if file_type_tag:
            quantizations.append(file_type_tag)

    raw_license = metadata.get("general.license")
    if raw_license:
        licenses.extend(_split_metadata_values(raw_license))

    raw_languages = metadata.get("general.languages")
    if isinstance(raw_languages, list):
        languages.extend(normalize_model_tag(item) for item in raw_languages)
    elif raw_languages:
        languages.extend(_split_metadata_values(raw_languages))

    has_moe = any(
        key.endswith(".expert_count")
        and isinstance(value, (int, float))
        and value > 0
        for key, value in metadata.items()
    )
    if has_moe:
        architectures.append("moe")

    raw_general_tags = metadata.get("general.tags")
    general_tag_values: list[str] = []
    if isinstance(raw_general_tags, list):
        general_tag_values = _split_metadata_values(raw_general_tags)
    elif raw_general_tags:
        general_tag_values = _split_metadata_values(raw_general_tags)
    classified = _classify_values(general_tag_values)
    tags.extend(classified.tags)
    quantizations.extend(classified.quantizations)

    finetune = normalize_model_tag(metadata.get("general.finetune"))
    if finetune:
        tags.append(finetune)

    tasks = list(classified.tasks)
    if not tasks:
        tasks.extend(
            _infer_task_from_context(
                [
                    *reference_names,
                    metadata.get("general.name"),
                    metadata.get("general.basename"),
                    metadata.get("general.architecture"),
                    metadata.get("general.finetune"),
                    *general_tag_values,
                ],
                allow_generation_default=bool(architecture),
            )
        )

    profile = ModelTagProfile(
        tasks=tuple(tasks),
        architectures=tuple(architectures),
        parameter_sizes=tuple(parameter_sizes),
        quantizations=tuple(quantizations),
        formats=(),
        libraries=tuple(classified.libraries),
        languages=tuple(languages),
        licenses=tuple(licenses),
        tags=tuple(tags),
        parameter_count=parameter_count,
    )
    return _normalize_profile(profile)


def build_model_metadata_profile(
    files: Iterable[Mapping[str, Any]],
    weight_profile: ModelTagProfile | None,
    reference_names: Iterable[object],
) -> ModelTagProfile:
    file_profile = extract_file_profile(files)
    profile = merge_tag_profiles(weight_profile or ModelTagProfile(), file_profile)

    parameter_sizes = list(profile.parameter_sizes)
    if not parameter_sizes:
        inferred_size = find_parameter_size(reference_names)
        if not inferred_size:
            inferred_size = format_parameter_count(profile.parameter_count)
        if inferred_size:
            parameter_sizes.append(inferred_size)
    if not profile.tasks:
        inferred_tasks = _infer_task_from_context(
            reference_names,
            allow_generation_default=False,
            has_vision="vision" in profile.architectures,
            has_audio="audio" in profile.architectures,
        )
    else:
        inferred_tasks = []

    return merge_tag_profiles(
        ModelTagProfile(
            tasks=tuple(inferred_tasks),
            parameter_sizes=tuple(parameter_sizes),
        ),
        profile,
    )


def _normalize_profile(profile: ModelTagProfile) -> ModelTagProfile:
    return ModelTagProfile(
        tasks=tuple(merge_model_tags(profile.tasks)),
        architectures=tuple(merge_model_tags(profile.architectures)),
        parameter_sizes=tuple(merge_model_tags(profile.parameter_sizes)),
        quantizations=tuple(merge_model_tags(profile.quantizations)),
        formats=tuple(merge_model_tags(profile.formats)),
        libraries=tuple(merge_model_tags(profile.libraries)),
        languages=tuple(merge_model_tags(profile.languages)),
        licenses=tuple(merge_model_tags(profile.licenses)),
        tags=tuple(merge_model_tags(profile.tags)),
        parameter_count=profile.parameter_count,
    )
