from __future__ import annotations

import io
import json
import struct
from typing import Any

from app.repositories.model_repository import serialize_model
from app.services.model_service import ModelService
from app.utils.model_tags import (
    ModelTagProfile,
    extract_file_format_tags,
    extract_file_profile,
    parse_gguf_metadata,
    parse_safetensors_header,
    parse_safetensors_header_size,
    select_weight_file,
)


def _safetensors_bytes(header: dict[str, Any]) -> bytes:
    encoded = json.dumps(header).encode("utf-8")
    return struct.pack("<Q", len(encoded)) + encoded


def _gguf_string(value: str) -> bytes:
    encoded = value.encode("utf-8")
    return struct.pack("<Q", len(encoded)) + encoded


def _gguf_key_value(key: str, value_type: int, value: bytes) -> bytes:
    return _gguf_string(key) + struct.pack("<I", value_type) + value


def _gguf_bytes() -> bytes:
    string_values = [
        _gguf_key_value(
            "general.architecture",
            8,
            _gguf_string("qwen3"),
        ),
        _gguf_key_value(
            "general.basename",
            8,
            _gguf_string("Qwen3.5"),
        ),
        _gguf_key_value(
            "general.size_label",
            8,
            _gguf_string("0.8B"),
        ),
        _gguf_key_value(
            "general.finetune",
            8,
            _gguf_string("instruct"),
        ),
        _gguf_key_value(
            "general.file_type",
            4,
            struct.pack("<I", 15),
        ),
        _gguf_key_value(
            "general.license",
            8,
            _gguf_string("apache-2.0"),
        ),
        _gguf_key_value(
            "general.languages",
            9,
            struct.pack("<I", 8)
            + struct.pack("<Q", 2)
            + _gguf_string("en")
            + _gguf_string("zh"),
        ),
    ]
    tags_payload = (
        struct.pack("<I", 8)
        + struct.pack("<Q", 2)
        + _gguf_string("text-generation")
        + _gguf_string("transformers")
    )
    string_values.append(
        _gguf_key_value("general.tags", 9, tags_payload)
    )
    header = (
        b"GGUF"
        + struct.pack("<I", 3)
        + struct.pack("<Q", 0)
        + struct.pack("<Q", len(string_values))
    )
    return header + b"".join(string_values)


def test_parse_safetensors_header_builds_classified_facets() -> None:
    payload = _safetensors_bytes(
        {
            "__metadata__": {
                "format": "pt",
                "architecture": "Qwen3ForCausalLM",
                "quantization": "awq",
            },
            "model.embed_tokens.weight": {
                "dtype": "BF16",
                "shape": [100, 64],
                "data_offsets": [0, 12800],
            },
            "model.layers.0.self_attn.q_proj.weight": {
                "dtype": "BF16",
                "shape": [64, 64],
                "data_offsets": [12800, 20992],
            },
            "visual.proj.weight": {
                "dtype": "F32",
                "shape": [64, 64],
                "data_offsets": [20992, 37376],
            },
        }
    )

    header_size = parse_safetensors_header_size(payload[:64])
    assert header_size is not None
    profile = parse_safetensors_header(
        payload[8 : 8 + header_size],
        reference_names=["Qwen/Qwen3.5-0.8B"],
    )

    assert profile.to_facets() == {
        "tasks": ["image-text-to-text"],
        "architectures": ["qwen3forcausallm", "vision", "transformer"],
        "parameter_sizes": ["0.8b"],
        "quantizations": ["awq", "bf16"],
        "formats": ["pytorch"],
        "libraries": [],
        "languages": [],
        "licenses": [],
        "tags": [],
    }
    assert profile.parameter_count == 14592


def test_parse_gguf_metadata_builds_classified_facets() -> None:
    profile = parse_gguf_metadata(
        _gguf_bytes(),
        reference_names=["Qwen/Qwen3.5-0.8B"],
    )

    assert profile.to_facets() == {
        "tasks": ["text-generation"],
        "architectures": ["qwen3", "qwen3.5"],
        "parameter_sizes": ["0.8b"],
        "quantizations": ["q4_k_m"],
        "formats": [],
        "libraries": ["transformers"],
        "languages": ["en", "zh"],
        "licenses": ["apache-2.0"],
        "tags": ["instruct"],
    }


def test_safetensors_parameter_size_can_be_computed_from_tensor_shapes() -> None:
    payload = _safetensors_bytes(
        {
            "__metadata__": {"format": "pt"},
            "model.layers.0.linear.weight": {
                "dtype": "BF16",
                "shape": [1000, 800_000],
                "data_offsets": [0, 1],
            },
        }
    )

    profile = parse_safetensors_header(payload[8:])

    assert profile.parameter_count == 800_000_000
    assert profile.to_facets()["parameter_sizes"] == ["0.8b"]
    assert profile.to_facets()["tasks"] == ["text-generation"]


def test_parse_model_headers_tolerates_invalid_or_truncated_data() -> None:
    assert parse_safetensors_header(b"not-json") == ModelTagProfile()
    assert parse_safetensors_header_size(b"short") is None
    assert parse_gguf_metadata(b"GGUF\x03\x00\x00\x00") == ModelTagProfile()


def test_file_and_weight_selection_prefers_gguf_metadata() -> None:
    files = [
        {
            "relative_path": "model.safetensors",
            "object_key": "models/model-1/model.safetensors",
            "size_bytes": 1000,
        },
        {
            "relative_path": "Qwen3.5-0.8B-Q4_K_M.gguf",
            "object_key": "models/model-1/Qwen3.5-0.8B-Q4_K_M.gguf",
            "size_bytes": 1000,
        },
        {
            "relative_path": "adapter_config.json",
            "object_key": "models/model-1/adapter_config.json",
            "size_bytes": 200,
        },
    ]

    profile = extract_file_profile(files)
    assert profile.to_facets()["formats"] == ["safetensors", "gguf"]
    assert profile.to_facets()["libraries"] == ["peft"]
    assert profile.to_facets()["tags"] == ["lora"]
    assert extract_file_format_tags(files) == ["safetensors", "gguf"]
    selected = select_weight_file(files)
    assert selected is not None
    assert str(selected["relative_path"]).endswith(".gguf")


def test_list_models_indexes_classified_facets_from_safetensors_header() -> None:
    payload = _safetensors_bytes(
        {
            "__metadata__": {"format": "pt"},
            "model.layers.0.mlp.weight": {
                "dtype": "BF16",
                "shape": [8, 8],
                "data_offsets": [0, 128],
            },
            "lm_head.weight": {
                "dtype": "BF16",
                "shape": [1, 8],
                "data_offsets": [128, 144],
            },
        }
    )

    class Repository:
        def __init__(self) -> None:
            self.saved_tags: list[str] | None = None
            self.saved_facets: dict[str, list[str]] | None = None
            self.saved_parameter_count: int | None = None
            self.model = {
                "id": "model-1",
                "name": "Qwen/Qwen3.5-0.8B",
                "source_folder": "Qwen3.5-0.8B",
                "bucket": "yunzhai",
                "prefix": "models/model-1",
                "status": "ready",
                "file_count": 1,
                "size_bytes": len(payload),
                "error": None,
                "tags": [],
                "facets": {},
                "parameter_count": None,
                "tags_indexed": True,
                "metadata_version": 1,
                "created_at": "2026-12-21T10:00:00+00:00",
                "updated_at": "2026-12-21T10:00:00+00:00",
            }

        def list_models(self) -> list[dict[str, Any]]:
            return [dict(self.model)]

        def get_model_files(self, model_id: str) -> list[dict[str, Any]]:
            assert model_id == "model-1"
            return [
                {
                    "relative_path": "model.safetensors",
                    "object_key": "models/model-1/model.safetensors",
                    "size_bytes": len(payload),
                }
            ]

        def set_model_metadata(
            self,
            model_id: str,
            tags: list[str],
            facets: dict[str, list[str]],
            parameter_count: int | None,
        ) -> dict[str, Any]:
            assert model_id == "model-1"
            self.saved_tags = tags
            self.saved_facets = facets
            self.saved_parameter_count = parameter_count
            self.model["tags"] = tags
            self.model["facets"] = facets
            self.model["parameter_count"] = parameter_count
            self.model["tags_indexed"] = True
            self.model["metadata_version"] = 2
            return dict(self.model)

    class Storage:
        bucket = "yunzhai"

        def __init__(self) -> None:
            self.requests: list[tuple[str, str]] = []

        def get_object(
            self,
            object_key: str,
            byte_range: str | None = None,
        ) -> dict[str, Any]:
            assert byte_range is not None
            self.requests.append((object_key, byte_range))
            start, end = (
                int(part)
                for part in byte_range.removeprefix("bytes=").split("-", 1)
            )
            return {"Body": io.BytesIO(payload[start : end + 1])}

    repository = Repository()
    storage = Storage()
    response = ModelService(repository, storage).list_models()

    model = response.items[0]
    assert model.tags == [
        "text-generation",
        "transformer",
        "0.8b",
        "bf16",
        "pytorch",
        "safetensors",
    ]
    assert model.facets.tasks == ["text-generation"]
    assert model.facets.parameter_sizes == ["0.8b"]
    assert model.facets.formats == ["pytorch", "safetensors"]
    assert model.parameter_count == 72
    assert repository.saved_tags == model.tags
    assert repository.saved_facets == model.facets.model_dump()
    assert repository.saved_parameter_count == 72
    assert storage.requests == [
        (
            "models/model-1/model.safetensors",
            f"bytes=0-{len(payload) - 1}",
        )
    ]


def test_serialize_model_keeps_facets_and_parameter_count() -> None:
    serialized = serialize_model(
        {
            "_id": "model-1",
            "name": "Qwen/Qwen3.5-0.8B",
            "bucket": "yunzhai",
            "prefix": "models/model-1",
            "tags": ["text-generation", "0.8b", "gguf"],
            "facets": {
                "tasks": ["text-generation"],
                "architectures": ["qwen3"],
                "parameter_sizes": ["0.8b"],
                "quantizations": ["q4_k_m"],
                "formats": ["gguf"],
                "libraries": [],
                "languages": ["zh"],
                "licenses": ["apache-2.0"],
                "tags": [],
            },
            "parameter_count": 800_000_000,
            "tags_indexed": True,
            "metadata_version": 2,
        }
    )

    assert serialized["parameter_count"] == 800_000_000
    assert serialized["facets"]["parameter_sizes"] == ["0.8b"]
    assert serialized["facets"]["tasks"] == ["text-generation"]
    assert serialized["metadata_version"] == 2
