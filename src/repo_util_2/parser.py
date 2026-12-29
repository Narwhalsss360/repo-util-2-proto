from typing import Any

from npycli import CommandParameter, CommandParameterParser, ValueParsers
from npycli.parameters import CommandParameterArgumentType
from npycli.parsing import create_enum_parser
from .config import SourceSpec, get_source_list_for_source_spec_annotation
from .sources import SchemeDomain, SourceList, SourceSpecError


def source_spec_value_parser(entry: str, argument_type: CommandParameterArgumentType, parameter: CommandParameter,
                             value_parsers: ValueParsers) -> Any:
    try:
        from . import config
        source_list: SourceList = get_source_list_for_source_spec_annotation(config.get_sync(), argument_type)
        try:
            return source_list[entry]
        except SourceSpecError:
            pass

        try:
            return source_list[int(entry)]
        except (ValueError, SourceSpecError):
            pass
    except FileNotFoundError:
        pass

    try:
        return int(entry)
    except ValueError:
        pass

    return entry


PARSER: CommandParameterParser = CommandParameterParser(value_parsers={
    SourceSpec: source_spec_value_parser,
    SchemeDomain: create_enum_parser(SchemeDomain)
})
