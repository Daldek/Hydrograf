"""The command line of every script (Nogat AGI §3, ECO-134).

A script declares its options once, in ``build_parser()``, on a :class:`Parser`, and
its ``main`` hands them to :func:`run` with the function that does the work::

    def build_parser() -> Parser:
        parser = Parser("clean", tr("Usuwa ...", "Removes ..."), examples=("--check",))
        parser.option("--output-dir", tr("...", "..."), old=("--output",), kind=Path)
        return parser

    def main(argv: Sequence[str] | None = None) -> None:
        run(build_parser, _run, argv)

The name an option has now stands first and its former names in ``old``: that line is
the only place of a name. A former name works until the version :data:`REMOVED_IN` and
says so in the help, in ``notices`` and on stderr (AGI-3.20).

:func:`run` gives every script the same behaviour: ``--help``, ``--version``,
``--json``, ``--lang``, ``--verbose``, ``--quiet`` and ``--check``; one envelope
``hydrograf-result/1`` on stdout with ``--json`` and a line for a person without it;
everything else, what a print writes too, on stderr; an error as the document
``hydrograf-error/1`` on the last line of stderr with the exit code of the registry.
"""

import argparse
import contextlib
import json
import logging
import os
import shutil
import subprocess
import sys
import textwrap
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final, NoReturn, cast

from api.envelope import TOOL, Notice, Outcome, Status, envelope
from core._errors import BY_CODE, OUTCOMES
from core.config import nogat_table
from core.errors import (
    FileOperationError,
    HydrografError,
    InternalError,
    InvalidRequestError,
    NotFoundError,
    StoreUnavailableError,
)
from core.messages import Language
from core.version import get_version

REMOVED_IN: Final = "0.13.0"
"""The version that takes no former name of an option any more (AGI-3.20)."""

LISTED_LIMIT: Final = 20
"""How many pins or units an error lists for a person; the document holds them all."""

_LEVELS: Final = ("debug", "info", "warning", "error")
_LOGGERS: Final = ("__main__", "scripts", "core", "utils", "kartograf", "hydrolog")
"""Whose messages a run shows below a warning; those of other libraries drown them."""
_STDERR_FD: Final = 2

logger = logging.getLogger(__name__)

_language: Language = "pl"


def tr(pl: str, en: str) -> str:
    """Return the text in the language of this run (``--lang``, AGI-9.2)."""
    return pl if _language == "pl" else en


@dataclass(frozen=True)
class Remark:
    """A warning of a run: a notice of the envelope, a line of stderr for a person."""

    code: str
    pl: str
    en: str


@dataclass(frozen=True)
class Result:
    """What a run gives.

    Attributes
    ----------
    document : Mapping[str, Any]
        The result of ``--json``, without its ``schema``; JSON values and paths.
    text : str
        What a person reads instead, in the language of the run (:func:`tr`).
    remarks : Sequence[Remark]
        Warnings about the result.
    status : str
        ``ok``, or ``partial`` and ``failed`` with ``items`` (ERR §1).
    items : Sequence[Mapping[str, Any]]
        The outcome of each unit of a run that may fail in part (AGI-4.2).
    """

    document: Mapping[str, Any]
    text: str
    remarks: Sequence[Remark] = ()
    status: Status = "ok"
    items: Sequence[Mapping[str, Any]] = field(default=())


def files_result(files: Iterable[Path | str], *, check: bool, **more: Any) -> Result:
    """Return the result of a script that writes files, or with ``check`` its plan."""
    names = [str(name) for name in files]
    listed = ", ".join(names)
    return Result(
        {"files": names, **more},
        tr(f"Plan (--check): powstałyby {listed}", f"Plan (--check): {listed}")
        if check
        else tr(f"Zapisano: {listed}", f"Written: {listed}"),
    )


# --- the options ---------------------------------------------------------------------


class _Option(argparse.Action):
    """An option with a value: one, given once (AGI-3.12)."""

    old_names: Mapping[str, str]

    def __call__(
        self,
        parser: argparse.ArgumentParser,
        namespace: argparse.Namespace,
        values: Any,
        option_string: str | None = None,
    ) -> None:
        cast(Parser, parser).take(self, option_string or "", once=True)
        setattr(namespace, self.dest, values)


class _List(_Option):
    """An option with a list: commas, the option again, or both (AGI-3.12).

    The values may still stand apart by spaces, the form before the convention.
    """

    split: bool

    def __call__(
        self,
        parser: argparse.ArgumentParser,
        namespace: argparse.Namespace,
        values: Any,
        option_string: str | None = None,
    ) -> None:
        own, flag = cast(Parser, parser), option_string or ""
        given = own.take(self, flag, once=False)
        if len(values) > 1:
            name = self.option_strings[0]
            own.renamed[f"{flag} A B"] = (
                f"{name} A,B" if self.split else f"{name} A {name} B"
            )
        before = getattr(namespace, self.dest) if given else []
        setattr(namespace, self.dest, [*before, *(v for part in values for v in part)])


class _Switch(_Option):
    """An option that is on or off: ``--x`` and ``--no-x``, or a flag of AGI-3.4."""

    def __init__(self, **settings: Any) -> None:
        super().__init__(nargs=0, **settings)

    def __call__(
        self,
        parser: argparse.ArgumentParser,
        namespace: argparse.Namespace,
        values: Any,
        option_string: str | None = None,
    ) -> None:
        flag = option_string or ""
        cast(Parser, parser).take(self, flag, once=False)
        now = self.old_names.get(flag, flag)
        setattr(namespace, self.dest, not now.startswith("--no-"))


class _Formatter(argparse.HelpFormatter):
    """The help of the options: current names alone, no break inside a name."""

    def _format_action_invocation(self, action: argparse.Action) -> str:
        old = getattr(action, "old_names", {})
        flags = ", ".join(flag for flag in action.option_strings if flag not in old)
        return flags if action.nargs == 0 else f"{flags} {action.metavar}"

    def _split_lines(self, text: str, width: int) -> list[str]:
        return textwrap.wrap(text, width, break_on_hyphens=False)


class Parser(argparse.ArgumentParser):
    """The parser of a script.

    Parameters
    ----------
    script : str
        The module's name, ``clean`` of ``python -m scripts.clean``.
    about : str
        What the script does, in one sentence, in the language of the run.
    examples : Sequence[str]
        Calls that work, the words after the module's name.
    more : str
        Further explanation, below the first sentence.
    check : str
        What ``--check`` does, when it is more than a plan of what would be written.
    old_check : Sequence[str]
        The former names of ``--check``.
    """

    def __init__(
        self,
        script: str,
        about: str,
        *,
        examples: Sequence[str],
        more: str = "",
        check: str = "",
        old_check: Sequence[str] = (),
    ) -> None:
        super().__init__(
            prog=f"python -m scripts.{script}",
            description=about,
            formatter_class=_Formatter,
            add_help=False,
            allow_abbrev=False,
        )
        self.script = script
        self.more = more
        self.examples = tuple(examples)
        self.renamed: dict[str, str] = {}
        self._given: dict[str, str] = {}
        self._one_of: list[tuple[tuple[str, ...], bool]] = [
            (("--verbose", "--quiet"), False)
        ]
        self._needs: list[tuple[str, str]] = []
        self._inputs: list[argparse.Action] = []
        self._optionals.title = tr("opcje", "options")
        self._general = self.add_argument_group(tr("opcje ogólne", "general options"))
        self._section = self._optionals
        self._add_general_flags(check, old_check)

    def _add_general_flags(self, check: str, old_check: Sequence[str]) -> None:
        general = self._general
        general.add_argument(
            "--help",
            "-h",
            action="help",
            help=tr("pokaż tę pomoc i zakończ", "show this help and exit"),
        )
        general.add_argument(
            "--version",
            "-V",
            action="version",
            version=f"{TOOL} {get_version()}",
            help=tr("pokaż wersję i zakończ", "show the version and exit"),
        )
        self._section = general
        self.flag(
            "--check",
            check
            or tr(
                "pokaż, co zostałoby zapisane; niczego nie zapisuj",
                "show what would be written; write nothing",
            ),
            old=old_check,
        )
        self.flag(
            "--json",
            tr(
                f"wypisz na stdout tylko dokument {TOOL}-result/1, po angielsku",
                f"print only the document {TOOL}-result/1 on stdout",
            ),
        )
        self.option(
            "--lang",
            tr(
                "język pomocy i komunikatów (domyślnie z HYDROGRAF_LANG, NOGAT_LANG "
                "lub nogat.toml, inaczej pl)",
                "language of the help and the messages (default from HYDROGRAF_LANG, "
                "NOGAT_LANG or nogat.toml, else pl)",
            ),
            choices=("pl", "en"),
        )
        self.flag(
            "--verbose",
            tr("pokaż też komunikaty diagnostyczne", "show diagnostic messages too"),
            short="-v",
        )
        self.flag(
            "--quiet",
            tr(
                "pokaż na stderr tylko błędy, bez postępu i uwag",
                "show only errors on stderr, no progress and no notices",
            ),
            short="-q",
        )
        self._section = self._optionals

    def section(self, title: str) -> None:
        """Put the options declared after this under a title of the help."""
        self._section = self.add_argument_group(title)

    def option(
        self,
        name: str,
        text: str,
        *,
        old: Sequence[str] = (),
        short: str | None = None,
        kind: Callable[[str], Any] = str,
        default: Any = None,
        required: bool = False,
        choices: Sequence[Any] | None = None,
        unit: str | None = None,
        exists: bool = False,
        metavar: str | None = None,
    ) -> None:
        """Declare an option with one value.

        Parameters
        ----------
        name, short, old
            The option's name, its short form and its former names.
        text : str
            Its help, in the language of the run.
        kind : Callable[[str], Any]
            Makes the value from the word typed: ``str``, ``int``, ``float``, ``Path``.
        default, required, choices
            As in argparse.
        unit : str or None
            The unit of the value, a text of Nogat's ``UNITS`` (CMP-4.3).
        exists : bool
            Whether the value names a file or a directory that must exist.
        metavar : str or None
            What stands for the value in the help.
        """
        self._declare(
            _Option,
            name,
            text,
            old=old,
            short=short,
            type=kind,
            default=default,
            required=required,
            choices=choices,
            metavar=metavar or _metavar(name, kind, choices),
            unit=unit,
            exists=exists,
        )

    def many(
        self,
        name: str,
        text: str,
        *,
        old: Sequence[str] = (),
        kind: Callable[[str], Any] = str,
        choices: Sequence[Any] | None = None,
        unit: str | None = None,
        split: bool = True,
        exists: bool = False,
        metavar: str | None = None,
    ) -> None:
        """Declare an option with a list, empty by default.

        ``split``: whether a comma parts the values; a path keeps its commas. The
        other parameters are those of :meth:`option`.
        """
        action = self._declare(
            _List,
            name,
            text,
            old=old,
            nargs="+",
            type=kind,
            default=[],
            choices=choices,
            metavar=metavar or _metavar(name, kind, choices),
            unit=unit,
            exists=exists,
        )
        cast(_List, action).split = split

    def switch(
        self,
        name: str,
        text: str,
        *,
        default: bool | None = False,
        old: Mapping[str, str] | None = None,
    ) -> None:
        """Declare ``--x`` and ``--no-x`` (AGI-3.11).

        ``default`` None tells a call without either apart. ``old`` maps a former
        flag to the one of the pair that does the same.
        """
        self._declare(
            _Switch, name, text, f"--no-{name[2:]}", old=old or {}, default=default
        )

    def flag(
        self,
        name: str,
        text: str,
        *,
        old: Sequence[str] = (),
        short: str | None = None,
    ) -> None:
        """Declare a flag that is given or not, one of the shared names of AGI-3.4."""
        self._declare(_Switch, name, text, old=old, short=short, default=False)

    def _declare(
        self,
        action: type[argparse.Action],
        name: str,
        text: str,
        *flags: str,
        old: Sequence[str] | Mapping[str, str] = (),
        short: str | None = None,
        unit: str | None = None,
        exists: bool = False,
        **settings: Any,
    ) -> argparse.Action:
        former = dict(old) if isinstance(old, Mapping) else dict.fromkeys(old, name)
        notes = []
        if settings.get("required"):
            notes.append(tr("wymagana", "required"))
        if (default := settings.get("default")) not in (None, False, []):
            shown = tr("tak", "yes") if default is True else default
            notes.append(tr(f"domyślnie: {shown}", f"default: {shown}"))
        if former:
            names = ", ".join(former)
            notes.append(
                tr(
                    f"dawniej {names} (deprecated, do wersji {REMOVED_IN})",
                    f"formerly {names} (deprecated, until version {REMOVED_IN})",
                )
            )
        unit_text = f" [{unit}]" if unit else ""
        notes_text = f" ({'; '.join(notes)})" if notes else ""
        declared = self._section.add_argument(
            name,
            *([short] if short else []),
            *flags,
            *former,
            action=action,
            help=f"{text}{unit_text}{notes_text}".replace("%", "%%"),
            **settings,
        )
        declared.old_names = former  # type: ignore[attr-defined]
        if unit:
            declared.unit = unit  # type: ignore[attr-defined]
        if exists:
            self._inputs.append(declared)
        return declared

    def one_of(self, *names: str, required: bool = False) -> None:
        """Let at most one of these options be given; with ``required`` exactly one."""
        self._one_of.append((names, required))

    def needs(self, name: str, other: str) -> None:
        """Take an option only together with another one."""
        self._needs.append((name, other))

    # --- reading a command line ------------------------------------------------------

    def take(self, action: argparse.Action, flag: str, *, once: bool) -> bool:
        """Note an option as typed; return whether it was given before."""
        former = getattr(action, "old_names", {})
        if flag in former:
            self.renamed[flag] = former[flag]
        given = action.dest in self._given
        self._given.setdefault(action.dest, flag)
        if once and given:
            raise InvalidRequestError(
                "cli_repeated_option",
                reason="repeated_option",
                option=action.dest,
                flag=flag,
            )
        return given

    def typed(self, name: str) -> str:
        """Return an option's name as the user typed it, else its name now."""
        return self._given.get(_dest(name), name)

    def read(self, words: Sequence[str]) -> argparse.Namespace:
        """Return the options of a command line, or raise what is wrong with it."""
        args, extra = self.parse_known_args(words)
        if extra:
            self._refuse(extra[0])
        self._check_together()
        for action in self._actions:
            if action.required and action.dest not in self._given:
                raise missing_option(action.option_strings[0])
        for action in self._inputs:
            value = getattr(args, action.dest)
            for path in value if isinstance(value, list) else [value]:
                if path is not None:
                    name = action.option_strings[0]
                    require_path(name, Path(path), flag=self.typed(name))
        return args

    def _refuse(self, word: str) -> NoReturn:
        if word.startswith("-") and word != "-":
            flag = word.partition("=")[0]
            raise InvalidRequestError(
                "cli_unknown_option", reason="unknown_option", flag=flag
            )
        raise InvalidRequestError(
            "cli_unknown_command", reason="unknown_command", value=word
        )

    def _check_together(self) -> None:
        """Refuse options that exclude each other, or that lack another one."""
        for names, required in self._one_of:
            given = [self.typed(name) for name in names if _dest(name) in self._given]
            if len(given) > 1:
                raise InvalidRequestError(
                    "cli_exclusive_options", reason="exclusive_options", options=given
                )
            if required and not given:
                raise InvalidRequestError(
                    "cli_one_of_missing", reason="missing_option", options=list(names)
                )
        for name, other in self._needs:
            if _dest(name) in self._given and _dest(other) not in self._given:
                raise InvalidRequestError(
                    "cli_option_needs",
                    reason="missing_option",
                    option=_dest(other),
                    flag=self.typed(name),
                    needs=other,
                )

    def _get_value(self, action: argparse.Action, arg_string: str) -> Any:
        """Make the value of a word; the words of a list part at commas."""
        words = [arg_string]
        if isinstance(action, _List) and action.split:
            words = [word.strip() for word in arg_string.split(",") if word.strip()]
        kind = cast(Callable[[str], Any], action.type or str)
        try:
            values = [kind(word) for word in words]
        except ValueError as error:
            typed: dict[str, Any] = {
                "option": action.dest,
                "flag": self._flag(action),
                "value": arg_string,
            }
            if kind is int:
                raise InvalidRequestError(
                    "cli_not_integer", reason="wrong_type", **typed
                ) from error
            raise InvalidRequestError(
                "cli_not_number", reason="wrong_type", **typed
            ) from error
        return values if isinstance(action, _List) else values[0]

    def _check_value(self, action: argparse.Action, value: Any) -> None:
        """Refuse a value that is none of the option's choices."""
        if action.choices is None:
            return
        for item in value if isinstance(value, list) else [value]:
            if item not in action.choices:
                raise InvalidRequestError(
                    "cli_not_allowed",
                    reason="not_allowed",
                    option=action.dest,
                    flag=self._flag(action),
                    value=item,
                    allowed=list(action.choices),
                )

    def _match_argument(self, action: argparse.Action, arg_strings_pattern: str) -> int:
        """Refuse an option that needs a value and has none."""
        try:
            return super()._match_argument(action, arg_strings_pattern)
        except argparse.ArgumentError as error:
            raise InvalidRequestError(
                "cli_missing_value",
                reason="missing_value",
                option=action.dest,
                flag=self._flag(action),
            ) from error

    def _flag(self, action: argparse.Action) -> str:
        """Return the name of an option that was read last, as typed."""
        return next(
            (word for word in reversed(self._words) if word in action.option_strings),
            action.option_strings[0],
        )

    def parse_known_args(  # type: ignore[override]
        self,
        args: Sequence[str] | None = None,
        namespace: argparse.Namespace | None = None,
    ) -> tuple[argparse.Namespace, list[str]]:
        """Read the words; :meth:`read` names what is missing, after the unknown."""
        words = sys.argv[1:] if args is None else list(args)
        self._words = [word.partition("=")[0] for word in words]
        required = [action for action in self._actions if action.required]
        for action in required:
            action.required = False
        try:
            return super().parse_known_args(words, namespace)
        finally:
            for action in required:
                action.required = True

    def error(self, message: str) -> NoReturn:
        """Refuse a command line argparse cannot read."""
        raise InvalidRequestError("cli_usage", reason="usage", cause=message)

    # --- the help --------------------------------------------------------------------

    def format_help(self) -> str:
        """Return the help: what the script does, its options, examples (AGI-3.7)."""
        needed = [a for a in self._actions if a.required]
        usage = " ".join(
            [
                self.prog,
                *(f"{a.option_strings[0]} {a.metavar}" for a in needed),
                tr("[opcje]", "[options]"),
            ]
        )
        formatter = self._get_formatter()
        formatter.add_text(self.more)
        groups = [g for g in self._action_groups if g is not self._general]
        for group in (*groups, self._general):
            formatter.start_section(group.title)
            formatter.add_arguments(group._group_actions)
            formatter.end_section()
        examples = "\n".join(f"  {self.prog} {words}" for words in self.examples)
        heading = tr(
            "Przykłady (w katalogu backend/):", "Examples (in the directory backend/):"
        )
        return (
            f"{self.description}\n\n{tr('użycie', 'usage')}: {usage}\n\n"
            f"{formatter.format_help()}\n"
            f"{heading}\n{examples}\n"
        )


def _dest(name: str) -> str:
    return name.removeprefix("--").replace("-", "_")


def _metavar(
    name: str, kind: Callable[[str], Any], choices: Sequence[Any] | None
) -> str:
    if choices is not None:
        return "{" + ",".join(map(str, choices)) + "}"
    if kind is int or kind is float:
        return "N"
    if name.endswith(("-dir", "--root")):
        return "DIR"
    return "FILE" if kind is Path else "TEXT"


# --- the errors ----------------------------------------------------------------------


def missing_option(name: str) -> HydrografError:
    """Return the error of a required option that is not given."""
    return InvalidRequestError(
        "cli_missing_option", reason="missing_option", option=_dest(name), flag=name
    )


def require_path(name: str, path: Path, *, flag: str | None = None) -> None:
    """Refuse a file or a directory of an option that does not exist."""
    if not path.exists():
        raise NotFoundError(
            "cli_path_missing",
            reason="path_missing",
            option=_dest(name),
            flag=flag or name,
            path=str(path),
        )


def refused(cause: object, name: str | None = None) -> HydrografError:
    """Return the error of an input that a script cannot take, by its cause."""
    where: dict[str, Any] = {}
    if name is not None:
        where = {"option": _dest(name), "flag": name}
    return InvalidRequestError(
        "cli_input_refused", reason="invalid_input", cause=str(cause), **where
    )


def as_error(
    error: Exception, refusals: tuple[type[Exception], ...] = ()
) -> HydrografError:
    """Return the error of the registry that an exception stands for.

    ``refusals`` are the exceptions by which a script's own functions refuse an
    input. Another exception without a code is a defect (``internal_error``).
    """
    if isinstance(error, HydrografError):
        return error
    # Here, not at the top: a wrong command line needs neither
    from kartograf import KartografError
    from sqlalchemy.exc import OperationalError

    cause = str(error) or type(error).__name__
    if isinstance(error, KartografError):
        known = BY_CODE.get(error.code)
        code = known.code if known and known.http_status else "internal_error"
        return HydrografError(
            "cli_kartograf_failed",
            reason=error.reason or "kartograf_failed",
            code=cast(Any, code),
            cause=f"{cause} {error.hint}" if error.hint else cause,
        )
    if isinstance(error, refusals):
        return refused(cause)
    if isinstance(error, OperationalError):
        return StoreUnavailableError(
            "cli_database_unavailable",
            reason="database_unavailable",
            cause=str(error.orig).strip(),
        )
    if isinstance(error, FileNotFoundError):
        return NotFoundError("cli_file_missing", reason="path_missing", cause=cause)
    if isinstance(error, ImportError):
        return HydrografError(
            "cli_module_missing",
            reason="module_missing",
            code="missing_dependency",
            cause=cause,
        )
    if isinstance(error, OSError):
        return FileOperationError("cli_io_failed", reason="io_failed", cause=cause)
    logger.error("%s", cause, exc_info=error)
    return InternalError("cli_internal_error", reason="unexpected", cause=cause)


def run_program(
    command: Sequence[str], *, capture: bool = False, cwd: Path | None = None
) -> str:
    """Run another program and return what it printed with ``capture``.

    Without ``capture`` its output goes to stderr: stdout is the result's.

    Raises
    ------
    HydrografError
        ``missing_dependency`` when there is no such program, ``internal_error`` when
        it fails.
    """
    name = Path(command[0]).name
    try:
        done = subprocess.run(
            command,
            stdout=subprocess.PIPE if capture else _STDERR_FD,
            stderr=subprocess.PIPE if capture else None,
            text=True,
            cwd=cwd,
        )
    except FileNotFoundError as error:
        raise program_missing(name) from error
    if done.returncode != 0:
        said = (done.stderr or "").strip()
        raise InternalError(
            "cli_program_failed",
            reason="program_failed",
            program=name,
            cause=said or f"exit {done.returncode}",
        )
    return done.stdout or ""


def program_missing(name: str) -> HydrografError:
    """Return the error of a program that is not installed."""
    return HydrografError(
        "cli_program_missing",
        reason="program_missing",
        code="missing_dependency",
        program=name,
    )


def confirm(question: str, *, yes: bool) -> bool:
    """Ask before something is deleted; ``--yes`` answers (AGI-3.5).

    Raises
    ------
    InvalidRequestError
        ``confirmation_required`` without a terminal and without ``--yes``.
    """
    if yes:
        return True
    if not sys.stdin.isatty():
        raise InvalidRequestError(
            "cli_confirmation_required",
            reason="confirmation_required",
            option="yes",
            flag="--yes",
        )
    print(question, end=" ", file=sys.stderr, flush=True)
    return sys.stdin.readline().strip().lower() in ("t", "tak", "y", "yes")


# --- a run ---------------------------------------------------------------------------


def _setting(name: str) -> tuple[str, str] | None:
    """Return a shared setting and where it stands (DEV-18.1), None when unset."""
    for variable in (f"{TOOL.upper()}_{name.upper()}", f"NOGAT_{name.upper()}"):
        if value := os.environ.get(variable, "").strip():
            return value, variable
    path = os.environ.get("NOGAT_CONFIG", "")
    for section in (TOOL, "nogat"):
        found = nogat_table(path, section).get(name)
        if isinstance(found, str) and found:
            return found, f"[{section}] {name}"
    return None


def _language_of(words: Sequence[str]) -> Language:
    """Return the language of a run: ``--lang``, else the setting ``lang``."""
    found = _setting("lang")
    chosen = found[0] if found else "pl"
    for word, following in zip(words, [*words, ""][1:], strict=True):
        if word == "--lang":
            chosen = following
        elif word.startswith("--lang="):
            chosen = word.partition("=")[2]
    return "en" if chosen == "en" else "pl"


def _set_up_logging(args: argparse.Namespace) -> None:
    """Log to stderr at the level of the run (AGI-3.18)."""
    level, source = _setting("log_level") or ("info", "")
    level = level.lower()
    if args.verbose:
        level = "debug"
    elif args.quiet:
        level = "error"
    elif level not in _LEVELS:
        raise InvalidRequestError(
            "cli_unknown_level",
            reason="invalid_level",
            value=level,
            name=source,
            allowed=list(_LEVELS),
        )
    logging.basicConfig(
        format="%(asctime)s - %(levelname)s - %(message)s", datefmt="%Y-%m-%d %H:%M:%S"
    )
    logging.getLogger().setLevel("ERROR" if level == "error" else "WARNING")
    for name in _LOGGERS:
        logging.getLogger(name).setLevel(level.upper())


def _former_names(parser: Parser) -> list[Remark]:
    return [
        Remark(
            "deprecated",
            f"„{old}” to dawna postać (deprecated): użyj „{new}”; "
            f"wersja {REMOVED_IN} już jej nie przyjmie",
            f"'{old}' is deprecated: use '{new}'; version {REMOVED_IN} removes it",
        )
        for old, new in parser.renamed.items()
    ]


def _warn(remarks: Iterable[Remark]) -> None:
    for remark in remarks:
        label = tr("Uwaga", "Warning")
        print(f"{label}: {tr(remark.pl, remark.en)}", file=sys.stderr)


def _fail(parser: Parser, document: dict[str, Any], message: str) -> NoReturn:
    """End a run: the text for a person, then the document of the error (AGI-3.3)."""
    print(message, file=sys.stderr)
    document["command"] = _command(parser)
    print(_json(document), file=sys.stderr, flush=True)
    sys.exit(document["exit_code"])


def _message(error: HydrografError) -> str:
    """Return what a person reads of an error: the text, the hint, the first units."""
    lines = [f"{tr('Błąd', 'Error')}: {error.text(_language)}"]
    if (hint := error.hint_text(_language)) is not None:
        lines.append(f"{tr('Wskazówka', 'Hint')}: {hint}")
    for key in ("pins", "units"):
        items = error.details.get(key) or []
        lines += [f"  {item}" for item in items[:LISTED_LIMIT]]
        if (left := len(items) - LISTED_LIMIT) > 0:
            lines.append(tr(f"  … i {left} więcej", f"  … and {left} more"))
    return "\n".join(lines)


def _json(document: Mapping[str, Any]) -> str:
    """Return a document as one compact line; NumPy's numbers as numbers."""

    def plain(value: Any) -> Any:
        return value.item() if hasattr(value, "item") else str(value)

    return json.dumps(
        document, ensure_ascii=False, separators=(",", ":"), default=plain
    )


def _command(parser: Parser) -> str:
    return f"scripts {parser.script.replace('_', '-')}"


def _envelope(
    parser: Parser, result: Result, remarks: Sequence[Remark], *, check: bool
) -> dict[str, Any]:
    notices = [Notice(level="warning", code=r.code, message=r.en) for r in remarks]
    document = envelope(
        _command(parser),
        f"{TOOL}-{parser.script.replace('_', '-')}/1",
        Outcome(result.document, notices),
        status=result.status,
        check=check,
    )
    if result.items:
        document["items"] = list(result.items)
    return document


def run(
    build_parser: Callable[[], Parser],
    work: Callable[[argparse.Namespace], Result],
    argv: Sequence[str] | None = None,
    *,
    refusals: tuple[type[Exception], ...] = (),
) -> None:
    """Run a script; end the process when it fails.

    Parameters
    ----------
    build_parser : Callable[[], Parser]
        The parser of the script, built in the language of the run.
    work : Callable[[argparse.Namespace], Result]
        The script's work.
    argv : Sequence[str] or None
        The words after the module's name; None: those of the process.
    refusals : tuple of exception types
        The exceptions by which the script's functions refuse an input.
    """
    global _language
    words = sys.argv[1:] if argv is None else list(argv)
    _language = _language_of(words)
    parser = build_parser()
    warned = False
    try:
        args = parser.read(words)
        _set_up_logging(args)
        former = _former_names(parser)
        if former and not args.quiet and not args.json:
            _warn(former)
            warned = True
        with (
            open(os.devnull, "w", encoding="utf-8") as nowhere,
            contextlib.redirect_stdout(nowhere if args.quiet else sys.stderr),
        ):
            result = work(args)
    except (Exception, KeyboardInterrupt) as error:
        if not warned:
            _warn(_former_names(parser))
        if isinstance(error, KeyboardInterrupt):
            entry = BY_CODE["cancelled"]
            document = {
                "schema": f"{TOOL}-error/1",
                "code": entry.code,
                "title": entry.title,
                "message": "The run was interrupted.",
                "details": {"reason": "interrupted"},
                "exit_code": entry.exit_code,
            }
            _fail(parser, document, tr("Przerwano.", "Interrupted."))
        known = as_error(error, refusals)
        _fail(parser, known.document(), _message(known))
    remarks = [*former, *result.remarks]
    if args.json:
        print(_json(_envelope(parser, result, remarks, check=args.check)))
    else:
        if not args.quiet:
            _warn(result.remarks)
        print(result.text)
    sys.stdout.flush()
    if code := OUTCOMES[result.status]:
        sys.exit(code)


def on_path(program: str) -> str | None:
    """Return the path of a program of the environment or of the system, or None."""
    beside = Path(sys.executable).parent
    return shutil.which(program) or shutil.which(program, path=str(beside))
