import json
from asyncio import run
from pathlib import Path
from sys import argv
from typing import Annotated, Any

from npycli import Alias, Description, EmptyEntriesError

from . import config
from . import errors
from npycli.asyncio import CLI, Command
from npycli.parameters import BypassParse
from npycli.middlewares.global_help import use_global_help_flag
from npycli.middlewares.help_cmd import create_help_command
from npycli.middlewares.sub_clis import SubCLIError, causes, create_sub_cli_coalesce_command
from .parser import PARSER
from .sources import SourceList
from .ignore import ignore_cli
from . import ignore


PREAMBLE = "Utility commands for repositories."
main_cli: CLI = CLI("repo-util-2", parser=PARSER)


@main_cli.cmd("make-config", help=f"Generate a configuration file. Writes to path {config.CONFIG_PATH}")
async def make_config(
    *,
    write:
    Annotated[bool, Alias("w"),
              Description("Whether to write the configuration to the configuration file.")] = False,
    overwrite: Annotated[bool, Alias("o"),
                         Description("Whether to overwrite the configuration file.")] = False) -> str:
    default: config.Configuration = config.Configuration(SourceList([]), SourceList([]))
    if write:
        if config.CONFIG_PATH.exists() and not overwrite:
            raise errors.UserError("Configuration exists, use overwrite flag to overwrite.")
        await config.commit(default)
    return json.dumps(default.to_dict(), indent=2)


@main_cli.cmd("dump-config", help="Dump the configuration file to stdout.")
async def dump_config() -> str:
    return json.dumps((await config.get()).to_dict(), indent=2)


# @main_cli.cmd("ignore", help=create_help_command(ignore_cli).exec_with(()))
# async def ignore_coalesce(*args: BypassParse) -> Any:
#     return await ignore.main(*args)


async def main(*main_args: BypassParse, use: Path | None = None) -> Any:
    if use:
        await config.set(use)

    try:
        return await main_cli.exec(main_args)
    except EmptyEntriesError:
        return "Try -h"
    except SubCLIError as sub_cli_error:
        if isinstance(empty_entries_error := [*causes(sub_cli_error, False)][-1], EmptyEntriesError):
            if empty_entries_error.cli is not None:
                return f"Try {empty_entries_error.cli.title} -h"
            return None
        raise


main_cli.add_command(create_sub_cli_coalesce_command(main_cli, ignore_cli, "ignore", preamble=ignore.PREAMBLE))
use_global_help_flag(main_cli, create_help_command(main_cli, PREAMBLE))
main_command: Command = Command.create(main)


def entry() -> None:
    return_value: Any = run(main_command(argv[1:]))
    if return_value is not None:
        print(return_value)


if __name__ == "__main__":
    entry()
