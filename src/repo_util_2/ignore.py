from typing import Any

from npycli.asyncio import CLI
from npycli.parameters import BypassParse
from sources import SourceSpec, Source, SourceSpecError

from npycli.middlewares.global_help import use_global_help_flag
from npycli.middlewares.help_cmd import create_help_command
import config


ignore_cli: CLI = CLI()

@ignore_cli.cmd("source")
async def source(source_spec: SourceSpec | None = None) -> str:
    def fmt_source(source: Source) -> str:
        return f"{source.priority}:{source.uri}"
    current_config: config.Configuration = await config.get()
    if source_spec is None:
        return "\n".join(f"  {fmt_source(source)}" for source in current_config.ignore_source_list.sources)

    try:
        return fmt_source(current_config.ignore_source_list[source_spec])
    except SourceSpecError:
        pass

    return f"<todo: add source {source_spec}>"


async def main(*args: BypassParse) -> Any:
    return await ignore_cli.exec(args)


use_global_help_flag(ignore_cli, create_help_command(ignore_cli))