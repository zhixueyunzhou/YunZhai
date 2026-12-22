from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from yunzhai import cli
from yunzhai.client import (
    DatabaseDetails,
    ModelDetails,
    ModelFile,
    ModelInfo,
    YunZhaiError,
)


def make_model(
    *,
    model_id: str = "model-1",
    name: str = "demo-model",
    status: str = "ready",
    file_count: int = 0,
    size_bytes: int = 0,
) -> ModelInfo:
    return ModelInfo(
        id=model_id,
        name=name,
        source_folder=name,
        bucket="yunzhai",
        prefix=f"models/{model_id}",
        status=status,
        file_count=file_count,
        size_bytes=size_bytes,
        error=None,
        created_at="2026-12-21T10:00:00+00:00",
        updated_at="2026-12-21T10:01:00+00:00",
    )


def test_cli_upload_folder_uploads_nested_files(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    folder = tmp_path / "Qwen" / "Qwen3.5-0.8B"
    (folder / "nested").mkdir(parents=True)
    (folder / "config.json").write_text("{}")
    (folder / "nested" / "weights.bin").write_bytes(b"weights")

    calls: dict[str, Any] = {"uploaded": []}

    class FakeClient:
        def __init__(self, endpoint: str | None = None) -> None:
            calls["endpoint"] = endpoint

        def __enter__(self) -> FakeClient:
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def list_models(self) -> list[ModelInfo]:
            return []

        def create_model(self, name: str, source_folder: str) -> ModelInfo:
            calls["create"] = (name, source_folder)
            return make_model(name=name)

        def upload_file(
            self,
            model_id: str,
            local_path: Path,
            relative_path: str,
            *,
            on_progress: Any = None,
        ) -> ModelInfo:
            calls["uploaded"].append((model_id, local_path, relative_path))
            return make_model(
                name="Qwen/Qwen3.5-0.8B",
                file_count=len(calls["uploaded"]),
            )

        def complete_model(self, model_id: str) -> ModelInfo:
            calls["complete"] = model_id
            return make_model(
                name="Qwen/Qwen3.5-0.8B",
                file_count=2,
                size_bytes=11,
            )

        def fail_model(self, model_id: str, reason: str) -> ModelInfo:
            calls["failed"] = (model_id, reason)
            return make_model(model_id=model_id, status="failed")

    monkeypatch.setattr(cli, "YunZhaiClient", FakeClient)

    exit_code = cli.main(
        ["upload", str(folder), "--endpoint", "http://yunzhai.test"]
    )

    assert exit_code == 0
    assert calls["endpoint"] == "http://yunzhai.test"
    assert calls["create"] == ("Qwen/Qwen3.5-0.8B", "Qwen3.5-0.8B")
    assert [item[2] for item in calls["uploaded"]] == ["config.json", "nested/weights.bin"]
    assert calls["complete"] == "model-1"
    assert "failed" not in calls
    output = capsys.readouterr().out
    assert "已创建仓库：Qwen/Qwen3.5-0.8B" in output
    assert "model-1" not in output


def test_cli_upload_model_flag_normalizes_repo_id(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    folder = tmp_path / "local-model"
    folder.mkdir()
    (folder / "config.json").write_text("{}")
    calls: dict[str, Any] = {}

    class FakeClient:
        def __init__(self, endpoint: str | None = None) -> None:
            return None

        def __enter__(self) -> FakeClient:
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def list_models(self) -> list[ModelInfo]:
            return []

        def create_model(self, name: str, source_folder: str) -> ModelInfo:
            calls["create"] = (name, source_folder)
            return make_model(name=name)

        def upload_file(
            self,
            model_id: str,
            local_path: Path,
            relative_path: str,
            *,
            on_progress: Any = None,
        ) -> ModelInfo:
            return make_model(name="Qwen/Qwen3.5-0.8B", file_count=1)

        def complete_model(self, model_id: str) -> ModelInfo:
            return make_model(name="Qwen/Qwen3.5-0.8B", file_count=1, size_bytes=2)

        def fail_model(self, model_id: str, reason: str) -> ModelInfo:
            return make_model(model_id=model_id, status="failed")

    monkeypatch.setattr(cli, "YunZhaiClient", FakeClient)

    exit_code = cli.main(
        [
            "upload",
            str(folder),
            "--model",
            r"Qwen\Qwen3.5-0.8B",
            "--endpoint",
            "http://yunzhai.test",
        ]
    )

    assert exit_code == 0
    assert calls["create"] == ("Qwen/Qwen3.5-0.8B", "local-model")


def test_cli_upload_replaces_failed_repository(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    folder = tmp_path / "Qwen" / "Qwen3.5-0.8B"
    folder.mkdir(parents=True)
    (folder / "config.json").write_text("{}")
    calls: dict[str, Any] = {}
    failed_model = make_model(
        model_id="failed-model",
        name="Qwen/Qwen3.5-0.8B",
        status="failed",
    )

    class FakeClient:
        def __init__(self, endpoint: str | None = None) -> None:
            return None

        def __enter__(self) -> FakeClient:
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def list_models(self) -> list[ModelInfo]:
            return [failed_model]

        def delete_model(
            self,
            reference: str,
            confirm_name: str | None = None,
        ) -> dict[str, Any]:
            calls["deleted"] = (reference, confirm_name)
            return {"id": reference, "name": confirm_name, "deleted_objects": 2}

        def create_model(self, name: str, source_folder: str) -> ModelInfo:
            calls["create"] = (name, source_folder)
            return make_model(model_id="model-new", name=name)

        def upload_file(
            self,
            model_id: str,
            local_path: Path,
            relative_path: str,
            *,
            on_progress: Any = None,
        ) -> ModelInfo:
            return make_model(model_id=model_id, name="Qwen/Qwen3.5-0.8B", file_count=1)

        def complete_model(self, model_id: str) -> ModelInfo:
            return make_model(
                model_id=model_id,
                name="Qwen/Qwen3.5-0.8B",
                file_count=1,
                size_bytes=2,
            )

        def fail_model(self, model_id: str, reason: str) -> ModelInfo:
            return make_model(model_id=model_id, status="failed")

    monkeypatch.setattr(cli, "YunZhaiClient", FakeClient)

    exit_code = cli.main(["upload", str(folder)])

    assert exit_code == 0
    assert calls["deleted"] == ("failed-model", "Qwen/Qwen3.5-0.8B")
    assert calls["create"] == ("Qwen/Qwen3.5-0.8B", "Qwen3.5-0.8B")
    assert "已清理上一次失败记录：Qwen/Qwen3.5-0.8B" in capsys.readouterr().out


def test_cli_upload_rejects_repo_id_without_namespace(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    folder = tmp_path / "local-model"
    folder.mkdir()
    (folder / "config.json").write_text("{}")
    monkeypatch.setattr(cli, "YunZhaiClient", lambda **_: None)

    exit_code = cli.main(
        ["upload", str(folder), "--repo-id", "Qwen3.5-0.8B"]
    )

    assert exit_code == 1
    assert "命名空间/仓库名" in capsys.readouterr().err


def test_cli_upload_updates_tqdm_progress(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    folder = tmp_path / "Qwen" / "Qwen3.5-0.8B"
    folder.mkdir(parents=True)
    (folder / "weights.bin").write_bytes(b"0123456789")
    progress_bars: list[Any] = []

    class FakeProgress:
        def __init__(self, **kwargs: Any) -> None:
            self.total = kwargs["total"]
            self.initial = kwargs.get("initial", 0)
            self.desc = kwargs.get("desc", "")
            self.n = self.initial
            self.updates: list[int] = []
            self.closed = False
            progress_bars.append(self)

        def update(self, amount: int) -> None:
            self.updates.append(amount)
            self.n += amount

        def close(self) -> None:
            self.closed = True

    class FakeClient:
        def __init__(self, endpoint: str | None = None) -> None:
            return None

        def __enter__(self) -> FakeClient:
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def list_models(self) -> list[ModelInfo]:
            return []

        def create_model(self, name: str, source_folder: str) -> ModelInfo:
            return make_model(name=name)

        def upload_file(
            self,
            model_id: str,
            local_path: Path,
            relative_path: str,
            *,
            on_progress: Any = None,
        ) -> ModelInfo:
            if on_progress:
                on_progress(4, 10)
                on_progress(10, 10)
            return make_model(name="Qwen/Qwen3.5-0.8B", file_count=1, size_bytes=10)

        def complete_model(self, model_id: str) -> ModelInfo:
            return make_model(name="Qwen/Qwen3.5-0.8B", file_count=1, size_bytes=10)

        def fail_model(self, model_id: str, reason: str) -> ModelInfo:
            return make_model(model_id=model_id, status="failed")

    monkeypatch.setattr(cli, "YunZhaiClient", FakeClient)
    monkeypatch.setattr(cli, "tqdm", FakeProgress)
    monkeypatch.setattr(cli, "_progress_enabled", lambda _args: True)

    exit_code = cli.main(["upload", str(folder)])

    assert exit_code == 0
    assert len(progress_bars) == 1
    assert progress_bars[0].total == 10
    assert progress_bars[0].n == 10
    assert progress_bars[0].updates == [4, 6]
    assert progress_bars[0].closed is True


def test_cli_pull_alias_downloads_to_local_dir(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    destination = tmp_path / "target"
    details = ModelDetails(
        model=make_model(name="Qwen/Qwen3.5-0.8B", file_count=2, size_bytes=11),
        files=(
            ModelFile("config.json", "models/model-1/config.json", 2, "application/json", None, None),
            ModelFile(
                "nested/weights.bin",
                "models/model-1/nested/weights.bin",
                9,
                "application/octet-stream",
                None,
                None,
            ),
        ),
    )
    downloads: list[tuple[str, str, Path, int | None]] = []

    class FakeClient:
        def __init__(self, endpoint: str | None = None) -> None:
            return None

        def __enter__(self) -> FakeClient:
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def get_model(self, reference: str) -> ModelDetails:
            assert reference == "Qwen/Qwen3.5-0.8B"
            return details

        def download_file(
            self,
            model_id: str,
            relative_path: str,
            target: Path,
            *,
            expected_size: int | None = None,
            on_progress: Any = None,
        ) -> int:
            downloads.append((model_id, relative_path, Path(target), expected_size))
            Path(target).parent.mkdir(parents=True, exist_ok=True)
            content = b"{}" if relative_path.endswith(".json") else b"weights!"
            Path(target).write_bytes(content)
            return len(content)

    monkeypatch.setattr(cli, "YunZhaiClient", FakeClient)

    exit_code = cli.main(
        ["pull", "Qwen/Qwen3.5-0.8B", "--local-dir", str(destination)]
    )

    assert exit_code == 0
    assert [item[1] for item in downloads] == ["config.json", "nested/weights.bin"]
    assert (destination / "config.json").read_bytes() == b"{}"
    assert (destination / "nested" / "weights.bin").read_bytes() == b"weights!"
    output = capsys.readouterr().out
    assert "下载模型：Qwen/Qwen3.5-0.8B" in output
    assert "model-1" not in output


def test_cli_download_defaults_to_repository_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    details = ModelDetails(
        model=make_model(name="Qwen/Qwen3.5-0.8B", file_count=1, size_bytes=2),
        files=(
            ModelFile("config.json", "models/model-1/config.json", 2, "application/json", None, None),
        ),
    )

    class FakeClient:
        def __init__(self, endpoint: str | None = None) -> None:
            return None

        def __enter__(self) -> FakeClient:
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def get_model(self, reference: str) -> ModelDetails:
            assert reference == "Qwen/Qwen3.5-0.8B"
            return details

        def download_file(
            self,
            model_id: str,
            relative_path: str,
            target: Path,
            *,
            expected_size: int | None = None,
            on_progress: Any = None,
        ) -> int:
            Path(target).parent.mkdir(parents=True, exist_ok=True)
            Path(target).write_bytes(b"{}")
            return 2

    monkeypatch.setattr(cli, "YunZhaiClient", FakeClient)
    monkeypatch.chdir(tmp_path)

    exit_code = cli.main(["download", "Qwen/Qwen3.5-0.8B"])

    assert exit_code == 0
    assert (tmp_path / "Qwen" / "Qwen3.5-0.8B" / "config.json").read_bytes() == b"{}"


def test_cli_list_outputs_filtered_json(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    models = [
        make_model(model_id="ready-id", name="ready-model", status="ready"),
        make_model(model_id="failed-id", name="failed-model", status="failed"),
    ]

    class FakeClient:
        def __init__(self, endpoint: str | None = None) -> None:
            return None

        def __enter__(self) -> FakeClient:
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def list_models(self) -> list[ModelInfo]:
            return models

    monkeypatch.setattr(cli, "YunZhaiClient", FakeClient)

    exit_code = cli.main(["ls", "--status", "ready", "--json"])

    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["total"] == 1
    assert payload["items"][0]["id"] == "ready-id"


def test_cli_reports_client_error(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeClient:
        def __init__(self, endpoint: str | None = None) -> None:
            return None

        def __enter__(self) -> FakeClient:
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def get_model(self, reference: str) -> ModelDetails:
            raise YunZhaiError(f"未找到模型：{reference}")

    monkeypatch.setattr(cli, "YunZhaiClient", FakeClient)

    exit_code = cli.main(["info", "missing-model"])

    assert exit_code == 1
    assert "未找到模型：missing-model" in capsys.readouterr().err


def test_cli_download_updates_tqdm_progress(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    destination = tmp_path / "target"
    details = ModelDetails(
        model=make_model(file_count=1, size_bytes=10),
        files=(
            ModelFile(
                "weights.bin",
                "models/model-1/weights.bin",
                10,
                "application/octet-stream",
                None,
                None,
            ),
        ),
    )
    progress_bars: list[Any] = []

    class FakeProgress:
        def __init__(self, **kwargs: Any) -> None:
            self.initial = kwargs["initial"]
            self.n = self.initial
            self.updates: list[int] = []
            self.closed = False
            progress_bars.append(self)

        def update(self, amount: int) -> None:
            self.updates.append(amount)
            self.n += amount

        def close(self) -> None:
            self.closed = True

    class FakeClient:
        def __init__(self, endpoint: str | None = None) -> None:
            return None

        def __enter__(self) -> FakeClient:
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def get_model(self, reference: str) -> ModelDetails:
            return details

        def download_file(
            self,
            model_id: str,
            relative_path: str,
            target: Path,
            *,
            expected_size: int | None = None,
            on_progress: Any = None,
        ) -> int:
            Path(target).parent.mkdir(parents=True, exist_ok=True)
            Path(target).write_bytes(b"0123456789")
            if on_progress:
                on_progress(5, 10)
                on_progress(10, 10)
            return 10

    partial = destination / ".weights.bin.part"
    partial.parent.mkdir(parents=True)
    partial.write_bytes(b"012")

    monkeypatch.setattr(cli, "YunZhaiClient", FakeClient)
    monkeypatch.setattr(cli, "tqdm", FakeProgress)
    monkeypatch.setattr(cli, "_progress_enabled", lambda _args: True)

    exit_code = cli.main(["download", "model-1", str(destination)])

    assert exit_code == 0
    assert len(progress_bars) == 1
    assert progress_bars[0].initial == 3
    assert progress_bars[0].n == 10
    assert progress_bars[0].closed is True


def test_cli_rejects_destination_and_local_dir_together(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(cli, "YunZhaiClient", lambda **_: None)

    with pytest.raises(SystemExit) as exc_info:
        cli.main(["download", "model-1", "one", "--local-dir", "two"])

    assert exc_info.value.code == 2


def test_cli_upload_database_uses_database_api(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    folder = tmp_path / "mysql" / "prod-backup"
    folder.mkdir(parents=True)
    (folder / "backup.sql").write_text("select 1;")
    calls: dict[str, Any] = {}

    class FakeClient:
        def __init__(self, endpoint: str | None = None) -> None:
            return None

        def __enter__(self) -> FakeClient:
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def list_databases(self) -> list[ModelInfo]:
            return []

        def create_database(self, name: str, source_folder: str) -> ModelInfo:
            calls["create"] = (name, source_folder)
            return make_model(
                model_id="db-1",
                name=name,
                file_count=0,
            )

        def upload_database_file(
            self,
            database_id: str,
            local_path: Path,
            relative_path: str,
            *,
            on_progress: Any = None,
        ) -> ModelInfo:
            calls["uploaded"] = (database_id, local_path, relative_path)
            return make_model(
                model_id=database_id,
                name="mysql/prod-backup",
                file_count=1,
            )

        def complete_database(self, database_id: str) -> ModelInfo:
            calls["complete"] = database_id
            return make_model(
                model_id=database_id,
                name="mysql/prod-backup",
                file_count=1,
                size_bytes=9,
            )

        def fail_database(self, database_id: str, reason: str) -> ModelInfo:
            calls["failed"] = (database_id, reason)
            return make_model(
                model_id=database_id,
                name="mysql/prod-backup",
                status="failed",
            )

    monkeypatch.setattr(cli, "YunZhaiClient", FakeClient)

    exit_code = cli.main(
        [
            "upload",
            str(folder),
            "--dataset",
            "mysql/prod-backup",
        ]
    )

    assert exit_code == 0
    assert calls["create"] == ("mysql/prod-backup", "prod-backup")
    assert calls["uploaded"][0] == "db-1"
    assert calls["uploaded"][2] == "backup.sql"
    assert calls["complete"] == "db-1"
    assert "failed" not in calls
    assert "已创建仓库：mysql/prod-backup" in capsys.readouterr().out


def test_cli_list_database_outputs_database_json(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database = make_model(
        model_id="db-1",
        name="mysql/prod-backup",
        file_count=1,
        size_bytes=9,
    )

    class FakeClient:
        def __init__(self, endpoint: str | None = None) -> None:
            return None

        def __enter__(self) -> FakeClient:
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def list_databases(self) -> list[ModelInfo]:
            return [database]

    monkeypatch.setattr(cli, "YunZhaiClient", FakeClient)

    exit_code = cli.main(["list", "--type", "database", "--json"])

    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["total"] == 1
    assert payload["items"][0]["name"] == "mysql/prod-backup"


def test_cli_upload_single_database_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    folder = tmp_path / "mysql"
    folder.mkdir()
    backup = folder / "prod-backup.sql"
    backup.write_text("select 1;")
    calls: dict[str, Any] = {}

    class FakeClient:
        def __init__(self, endpoint: str | None = None) -> None:
            return None

        def __enter__(self) -> FakeClient:
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def list_databases(self) -> list[ModelInfo]:
            return []

        def create_database(self, name: str, source_folder: str) -> ModelInfo:
            calls["create"] = (name, source_folder)
            return make_model(
                model_id="db-1",
                name=name,
                file_count=0,
            )

        def upload_database_file(
            self,
            database_id: str,
            local_path: Path,
            relative_path: str,
            *,
            on_progress: Any = None,
        ) -> ModelInfo:
            calls["uploaded"] = (
                database_id,
                local_path,
                relative_path,
            )
            return make_model(
                model_id=database_id,
                name="mysql/prod-backup",
                file_count=1,
            )

        def complete_database(self, database_id: str) -> ModelInfo:
            return make_model(
                model_id=database_id,
                name="mysql/prod-backup",
                file_count=1,
                size_bytes=9,
            )

        def fail_database(self, database_id: str, reason: str) -> ModelInfo:
            return make_model(
                model_id=database_id,
                name="mysql/prod-backup",
                status="failed",
            )

    monkeypatch.setattr(cli, "YunZhaiClient", FakeClient)

    exit_code = cli.main(["upload", str(backup), "--type", "database"])

    assert exit_code == 0
    assert calls["create"] == ("mysql/prod-backup", "prod-backup.sql")
    assert calls["uploaded"][2] == "prod-backup.sql"


def test_cli_download_dataset_flag_uses_local_dir(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    destination = tmp_path / "mysql" / "prod-backup"
    details = DatabaseDetails(
        database=make_model(
            model_id="db-1",
            name="mysql/prod-backup",
            file_count=1,
            size_bytes=9,
        ),
        files=(
            ModelFile(
                "backup.sql",
                "databases/db-1/backup.sql",
                9,
                "application/sql",
                None,
                None,
            ),
        ),
    )
    calls: dict[str, Any] = {}

    class FakeClient:
        def __init__(self, endpoint: str | None = None) -> None:
            return None

        def __enter__(self) -> FakeClient:
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def get_database(self, reference: str) -> DatabaseDetails:
            calls["reference"] = reference
            return details

        def download_database_file(
            self,
            database_id: str,
            relative_path: str,
            target: Path,
            *,
            expected_size: int | None = None,
            on_progress: Any = None,
        ) -> int:
            Path(target).parent.mkdir(parents=True, exist_ok=True)
            Path(target).write_bytes(b"select 1;")
            return 9

    monkeypatch.setattr(cli, "YunZhaiClient", FakeClient)

    exit_code = cli.main(
        [
            "download",
            "--dataset",
            "mysql/prod-backup",
            "--local_dir",
            str(destination),
        ]
    )

    assert exit_code == 0
    assert calls["reference"] == "mysql/prod-backup"
    assert (destination / "backup.sql").read_bytes() == b"select 1;"
    assert "下载数据库：mysql/prod-backup" in capsys.readouterr().out


def test_cli_download_model_flag_accepts_modelscope_style(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    destination = tmp_path / "target"
    details = ModelDetails(
        model=make_model(
            model_id="model-1",
            name="deepseek-ai/DeepSeek-V4.1-Flash-1214",
            file_count=1,
            size_bytes=2,
        ),
        files=(
            ModelFile(
                "config.json",
                "models/model-1/config.json",
                2,
                "application/json",
                None,
                None,
            ),
        ),
    )
    calls: dict[str, Any] = {}

    class FakeClient:
        def __init__(self, endpoint: str | None = None) -> None:
            return None

        def __enter__(self) -> FakeClient:
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def get_model(self, reference: str) -> ModelDetails:
            calls["reference"] = reference
            return details

        def download_file(
            self,
            model_id: str,
            relative_path: str,
            target: Path,
            *,
            expected_size: int | None = None,
            on_progress: Any = None,
        ) -> int:
            Path(target).parent.mkdir(parents=True, exist_ok=True)
            Path(target).write_bytes(b"{}")
            return 2

    monkeypatch.setattr(cli, "YunZhaiClient", FakeClient)

    exit_code = cli.main(
        [
            "download",
            "--model",
            "deepseek-ai/DeepSeek-V4.1-Flash-1214",
            "--local_dir",
            str(destination),
        ]
    )

    assert exit_code == 0
    assert calls["reference"] == "deepseek-ai/DeepSeek-V4.1-Flash-1214"
    assert (destination / "config.json").read_bytes() == b"{}"

