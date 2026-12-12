from collections.abc import Sequence
from dataclasses import Field, dataclass, fields
import json
from pathlib import Path
from typing import Any, override
from dcbase import SerializableDataclass
from sources import SourceList
import aiofiles


CONFIG_PATH: Path = Path.home() / ".repo-util-2" / "config.json"


@dataclass
class Configuration(SerializableDataclass):
    ignore_source_list: SourceList

    @property
    @override
    def serialized_fields(
        self,
    ) -> Sequence[tuple[Field[Any], SerializableDataclass.Serializer | None]]:
        return tuple((field, None) for field in fields(self))

    @classmethod
    @override
    def deserialized_fields(
        cls, for_data: dict[str, Any] | None
    ) -> Sequence[tuple[Field[Any], SerializableDataclass.Deserializer | None]]:
        return tuple((field, None) for field in fields(cls))


__current_config__: Configuration | None = None


async def set(config_path: Path) -> Configuration:
    if not config_path.is_file():
        raise FileNotFoundError(f"Configuration file @ {config_path} not found.")
    async with aiofiles.open(config_path, "r", encoding="utf-8") as config_file:
        global __current_config__
        __current_config__ = Configuration.from_dict(
            json.loads(await config_file.read())
        )
    return __current_config__


async def get() -> Configuration:
    if __current_config__ is None:
        return await set(CONFIG_PATH)
    return __current_config__


async def commit(configuration: Configuration) -> Configuration:
    global __current_config__
    __current_config__ = configuration
    if not CONFIG_PATH.exists():
        CONFIG_PATH.parent.mkdir(parents=True)
    if CONFIG_PATH.is_dir():
        raise FileExistsError(f"The path @ {CONFIG_PATH} is a directory, not a file.")
    async with aiofiles.open(CONFIG_PATH, "w", encoding="utf-8") as config_file:
        await config_file.write(json.dumps(__current_config__.to_dict()))
    return configuration
