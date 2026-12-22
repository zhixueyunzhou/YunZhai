from importlib.metadata import PackageNotFoundError, version

from .client import (
    DatabaseDetails,
    DatabaseInfo,
    ModelDetails,
    ModelFile,
    ModelInfo,
    YunZhaiClient,
    YunZhaiError,
)

try:
    __version__ = version("yunzhai")
except PackageNotFoundError:
    __version__ = "0.1.0"

__all__ = [
    "DatabaseDetails",
    "DatabaseInfo",
    "ModelDetails",
    "ModelFile",
    "ModelInfo",
    "YunZhaiClient",
    "YunZhaiError",
    "__version__",
]

