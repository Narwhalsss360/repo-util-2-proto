from collections.abc import Sequence
from dataclasses import Field, dataclass, fields
from typing import Any, Self, cast, override

from dcbase import DataclassInstance, SerializableDataclass

type SourcePriority = int


@dataclass
class Source(SerializableDataclass):
    uri: str
    priority: SourcePriority = 0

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


type SourceSpec = int | str | Source


class SourceSpecError(Exception):
    def __init__(self, *args: object, what: SourceSpec | None = None) -> None:
        super().__init__(*args)
        self.what: SourceSpec | None = what


@dataclass
class SourceList(SerializableDataclass):
    sources: list[Source]

    def get_source(self, source_spec: SourceSpec) -> Source:
        self._validated()

        if isinstance(source_spec, Source):
            return source_spec

        if isinstance(source_spec, str):
            if (
                source := next(
                    filter(lambda spec: spec.uri == source_spec, self.sources), None
                )
            ) is None:
                raise SourceSpecError(
                    f"The source with the following URI does not exist: '{source_spec}'.",
                    what=source_spec,
                )
            return source

        if source_spec < 0:
            raise SourceSpecError(
                "SourceSpec of type priority must not be negative.", what=source_spec
            )

        if len(self.sources) <= source_spec:
            raise SourceSpecError(
                f"The SourceSpec priority '{source_spec}' was out of bounds.",
                what=source_spec,
            )
        return self.sources[source_spec]

    def set_source(self, source: Source) -> Self:
        self.sources.insert(0, source)
        return self._validated()

    def __getitem__(self, key: SourceSpec) -> Source:
        return self.get_source(key)

    def __setitem__(self, key: int, value: str) -> Self:
        self.set_source(Source(value, key))
        return self

    def _validated(self) -> Self:
        self.sources = sorted(self.sources, key=lambda source: source.priority)
        for i, source in enumerate(self.sources):
            source.priority = i
        return self

    @property
    @override
    def serialized_fields(
        self,
    ) -> Sequence[tuple[Field[Any], SerializableDataclass.Serializer | None]]:
        sources_field: Field[Any] = fields(self)[0]
        assert sources_field.name == "sources"
        sources_field = cast(Field[list[Source]], sources_field)

        def serializer[T](dc: DataclassInstance, field: Field[T], value: T) -> Any:
            assert field is sources_field and value is self.sources
            return [source.to_dict() for source in self.sources]

        return ((sources_field, serializer),)

    @classmethod
    @override
    def deserialized_fields(
        cls, for_data: dict[str, Any] | None
    ) -> Sequence[tuple[Field[Any], SerializableDataclass.Deserializer | None]]:
        sources_field: Field[Any] = fields(cls)[0]
        assert sources_field.name == "sources"
        sources_field = cast(Field[list[Source]], sources_field)

        def deserializer[T](
            current_args: dict[str, Any], field: Field[T], serialized: Any
        ) -> T:
            assert field is sources_field
            if not isinstance(serialized, list):
                raise TypeError("Expected type list")
            serialized = cast(list[Any], serialized)
            if not all(isinstance(data, dict) for data in serialized):
                raise TypeError("Expected type list of type of dict.")
            return cast(
                T,
                [
                    Source.from_dict(SerializableDataclass.require_str_dict(data))
                    for data in serialized
                ],
            )

        return ((sources_field, deserializer),)


data = SourceList([Source("http://google.com", 0), Source("https://youtube.com", 1)]).to_dict()
deser: SourceList = SourceList.from_dict(data)
print(data)
