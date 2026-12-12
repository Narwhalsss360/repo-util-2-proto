from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import Field, dataclass
from typing import Any, ClassVar, Protocol, Self, TypeAliasType, cast, get_origin

from npycli import ParsingError
from npycli.parameters import (
    CommandParameterBuilder,
    ParameterKind,
)


class DataclassInstance(Protocol):
    __dataclass_fields__: ClassVar[dict[str, Any]]


@dataclass
class SerializableDataclass(ABC):
    class Serializer(Protocol):
        def __call__[T](
            self, dc: DataclassInstance, field: Field[T], value: T
        ) -> Any: ...

    class Deserializer(Protocol):
        def __call__[T](
            self, current_args: dict[str, Any], field: Field[T], serialized: Any
        ) -> T: ...

    @property
    @abstractmethod
    def serialized_fields(self) -> Sequence[tuple[Field[Any], Serializer | None]]: ...

    @classmethod
    @abstractmethod
    def deserialized_fields(
        cls, for_data: dict[str, Any] | None
    ) -> Sequence[tuple[Field[Any], Deserializer | None]]: ...

    @staticmethod
    def require_str_dict(data: dict[Any, Any] | Any) -> dict[str, Any]:  # pyright: ignore[reportUnknownParameterType, reportMissingTypeArgument]
        if not isinstance(data, dict):
            raise TypeError("dict type required.")
        data = cast(dict[Any, Any], data)
        if not all(isinstance(key, str) for key in data):
            raise TypeError("All keys of the dictionary must be of type `str`.")
        return cast(dict[str, Any], data)

    @classmethod
    def construct_from_args(cls: type[Self], dc_args: dict[str, Any]) -> Self:
        return cls(**dc_args)

    @classmethod
    def from_dict(cls: type[Self], data: dict[str, Any]) -> Self:
        deserialized_fields: Sequence[
            tuple[Field[Any], SerializableDataclass.Deserializer | None]
        ] = cls.deserialized_fields(data)
        dc_args: dict[str, Any] = {}
        for field, deserializer in deserialized_fields:

            def default_deserializer[T](
                current_args: dict[str, Any], field: Field[T], serialized: Any
            ) -> T:
                types: tuple[type, ...] = tuple(
                    parameter
                    if isinstance(parameter, type)
                    else (
                        parameter.__value__
                        if isinstance(parameter, TypeAliasType)
                        else get_origin(parameter)
                    )
                    for parameter in CommandParameterBuilder(
                        field.name, ParameterKind.KEYWORD_ONLY, field.type
                    ).parameter.argument_types
                )
                if not types or isinstance(serialized, types):
                    return serialized

                if (
                    serializable := next(
                        filter(lambda t: issubclass(t, SerializableDataclass), types),
                        None,
                    )
                ) is not None:
                    return cast(
                        T,
                        cast(type[SerializableDataclass], serializable).from_dict(
                            SerializableDataclass.require_str_dict(serialized)
                        ),
                    )

                exceptions: list[Exception] = []
                for t in types:
                    try:
                        return t(serialized)
                    except (
                        RuntimeError,
                        ValueError,
                        TypeError,
                        KeyError,
                        NameError,
                        ParsingError,
                        AttributeError,
                    ) as e:
                        exceptions.append(e)
                        continue
                raise ParsingError(str(serialized), repr(exceptions)) from exceptions[0]

            deserializer = deserializer or default_deserializer
            dc_args[field.name] = deserializer(dc_args, field, data[field.name])
        return cls.construct_from_args(dc_args)

    def to_dict(self) -> dict[str, Any]:
        serialized_fields: Sequence[
            tuple[Field[Any], SerializableDataclass.Serializer | None]
        ] = self.serialized_fields
        data: dict[str, Any] = {}
        for field, serializer in serialized_fields:

            def default_serializer[T](
                dc: DataclassInstance, field: Field[T], value: T
            ) -> Any:
                if isinstance(value, SerializableDataclass):
                    return value.to_dict()
                return value

            serializer = serializer or default_serializer
            data[field.name] = serializer(self, field, getattr(self, field.name))
        return data
