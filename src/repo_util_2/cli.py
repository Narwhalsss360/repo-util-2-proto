import json
from asyncio import run
from pathlib import Path
from sys import argv
from typing import Any

import config
from npycli.asyncio import CLI, Command
from npycli.abc.command import cmd
from npycli.parameters import BypassParse
from npycli.middlewares.global_help import use_global_help_flag
from npycli.middlewares.help_cmd import create_help_command
from sources import SourceList
from ignore import ignore_cli
import ignore


main_cli: CLI = CLI()


@main_cli.cmd("make-config")
def make_config() -> str:
    return json.dumps(config.Configuration(SourceList([])).to_dict(), indent=2)


@main_cli.cmd("dump-config")
async def dump_config() -> str:
    return json.dumps((await config.get()).to_dict(), indent=2)


@main_cli.cmd("ignore", help=create_help_command(ignore_cli).exec_with(()))
async def ignore_coalesce(*args: BypassParse) -> Any:
    return await ignore.main(*args)


async def main(*main_args: BypassParse, use: Path | None = None) -> None:
    if use:
        await config.set(use)
    return await main_cli.exec(main_args)


ignore_coalesce_command: Command = Command.create(ignore.main, "ignore", help=create_help_command(ignore_cli).exec_with(()))
use_global_help_flag(
    main_cli, create_help_command(main_cli), bypass_for=(cmd(ignore_coalesce),)
)

def entry() -> None:
    entry_cli: CLI = CLI()
    main_command: Command = Command.create(main)
    entry_cli.add_command(main_command)
    print(run(entry_cli.exec((main_command.name, "help", "ignore", "--extended"))))

if __name__ == "__main__":
    entry()
