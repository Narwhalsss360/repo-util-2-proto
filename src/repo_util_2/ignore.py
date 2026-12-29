from typing import Annotated, Any
from urllib.parse import urlparse

from npycli import Alias, AnnotationPreview, DefaultPreview, Description
from npycli.asyncio import CLI
from npycli.parameters import BypassParse
from npycli.ansi.sequences import SGR
from npycli.ansi.const.sgr import BOLD_OR_INCREASED_INTENSITY, DEFAULT_RENDITION, GREEN_DISPLAY, RED_DISPLAY, SLOWLY_BLINKING
from .parser import PARSER
from .console import TaskStatusPrinter
from .sources import SchemeDomain, SourceSpec, Source, SourceSpecError, IgnoreSource
from .resolver import NameNotFoundError, ResolveStep, Resolver, ResolvingState, SchemeHandler, create_file_handler, create_http_handler

from npycli.middlewares.global_help import use_global_help_flag
from npycli.middlewares.help_cmd import create_help_command
from . import config


PREAMBLE: str = "The sub-cli for templating ignore source templates."
ignore_cli: CLI = CLI("ignore-cli", parser=PARSER)


scheme_handlers: dict[str, tuple[SchemeDomain, SchemeHandler]] = {
    "file": (SchemeDomain.Local, create_file_handler()),
    "http": (SchemeDomain.Internet, create_http_handler(["text/plain"])),
    "https": (SchemeDomain.Internet, create_http_handler(["text/plain"])),
}


@ignore_cli.cmd("source")
async def source(source_spec: SourceSpec[IgnoreSource] | None = None) -> str:
    def fmt_source(source: Source) -> str:
        return f"{source.priority}:{source.uri}"
    current_config: config.Configuration = await config.get()
    if source_spec is None:
        return "\n".join(f"  {fmt_source(source)}" for source in current_config.ignore_source_list.sources)

    try:
        return fmt_source(current_config.ignore_source_list[source_spec])
    except SourceSpecError:
        pass

    if isinstance(source_spec, Source):
        return fmt_source(source_spec)

    if isinstance(source_spec, int):
        return f"Source with priority {source_spec} does not exist."

    current_config.ignore_source_list[len(current_config.ignore_source_list)] = source_spec
    await config.commit(current_config)
    return fmt_source(current_config.ignore_source_list[-1])


@ignore_cli.cmd()
async def template(
    *templates: str,
    source: Annotated[
        list[SourceSpec[IgnoreSource]] | None,
        Alias("s"),
        DefaultPreview("<configured>"),
    ] = None,
    strict: Annotated[
        bool,
        Description(
            "Whether to strictly use sources listed along with this command (False -> exented configured)."
        ),
    ] = False,
    domain: Annotated[
        list[SchemeDomain] | None,
        Alias("d"),
        AnnotationPreview("SchemeDomain..."),
        DefaultPreview("*"),
    ] = None,
    separator: Annotated[str, Description("The separator between templates")] = "\n",
    header: Annotated[
        str,  Description("The header for the template. Use {} for the template name")
    ] = "# > {}",
    footer: Annotated[
        str, Description("The footer for the template. Use {} for the template name")
    ] = "# < {}",
) -> str:
    current_config: config.Configuration = await config.get()
    domain = domain or list(SchemeDomain)
    source_formats: list[str] = [
        str(src) for src in (*(source or []), *([] if strict else current_config.ignore_source_list.sources))
        if isinstance(src, str) and scheme_handlers[urlparse(src).scheme][0] in domain or
        isinstance(src, Source) and scheme_handlers[urlparse(src.uri).scheme][0] in domain
    ]

    printer: TaskStatusPrinter = TaskStatusPrinter()
    status_print_recieved: str = printer.ansi_guard(
        SGR(GREEN_DISPLAY, BOLD_OR_INCREASED_INTENSITY)
    )
    status_print_fetching: str = printer.ansi_guard(SGR(SLOWLY_BLINKING))
    status_print_scr_reset: str = printer.ansi_guard(SGR(DEFAULT_RENDITION))
    status_print_error_print_red: str = printer.ansi_guard(
        SGR(RED_DISPLAY, SLOWLY_BLINKING)
    )
    error_print_red: str = printer.ansi_guard(
        SGR(RED_DISPLAY, BOLD_OR_INCREASED_INTENSITY)
    )
    error_print_scr_reset: str = printer.ansi_guard(SGR(DEFAULT_RENDITION))

    printer.final_print(
        f"Using sources:\n{'\n'.join(f'{i + 1}:{source}' for i, source in enumerate(source_formats))}"
    )

    def on_step(resolve_step: ResolveStep) -> None:
        if resolve_step.exception_raised:
            printer.error_print(
                f"{error_print_red}{resolve_step.exception_raised.name}: {resolve_step.exception_raised.task.exception().__class__.__name__}"
                f" from source {resolve_step.exception_raised.current_source_index + 1}{error_print_scr_reset}"
                f": {resolve_step.exception_raised.task.exception()}"
            )
        current_status_string: str = "Current Status:\n"
        for i, resolving in enumerate(resolve_step.all):
            current_status_string += f"{resolving.name}: "
            if not resolving.task.done():
                current_status_string += f"Fetching from {resolving.current_source_index + 1}{status_print_fetching}...{status_print_scr_reset}"
            elif resolving.task.exception():
                current_status_string += f"{status_print_error_print_red}Error fetching from {resolving.current_source_index + 1}.{status_print_scr_reset}"
            else:
                current_status_string += f"{status_print_recieved}Received from {resolving.current_source_index + 1}!{status_print_scr_reset}"
            if i != len(resolve_step.all) - 1:
                current_status_string += "\n"

        printer.status_print(current_status_string)

    resolver = Resolver(source_formats, {scheme: handler for scheme, (_, handler) in scheme_handlers.items()}, on_step)

    try:
        resolved_templates: list[ResolvingState] = await resolver.resolve(templates)
    except NameNotFoundError:
        on_step(ResolveStep(None, resolver.partial_states))
        raise

    built: str = separator.join(
        f"{(f'{header.format(resolved.name)}\n' if header else '')}{resolved.task.result()}{(f'{footer.format(resolved.name)}\n' if footer else '')}"
        for resolved in resolved_templates
    )

    return built


async def main(*args: BypassParse) -> Any:
    return await ignore_cli.exec(args)


use_global_help_flag(ignore_cli, create_help_command(ignore_cli, PREAMBLE))
