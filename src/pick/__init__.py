import curses
from collections import namedtuple
from collections.abc import Container, Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any, Generic, TypeVar

import cadule

from ._text import truncate, wrap
from .backend import Backend
from .blessed_backend import BlessedBackend
from .curses_backend import CursesBackend

__all__ = [
    "Picker",
    "pick",
    "Option",
    "Position",
    "Backend",
    "CursesBackend",
    "BlessedBackend",
    "__call__",
    "SYMBOL_CIRCLE_FILLED",
    "SYMBOL_CIRCLE_EMPTY",
]


@dataclass
class Option:
    label: str
    value: Any = None
    description: str | None = None
    enabled: bool = True


KEYS_ENTER = (curses.KEY_ENTER, ord("\n"), ord("\r"))
KEYS_UP = (curses.KEY_UP, ord("k"))
KEYS_DOWN = (curses.KEY_DOWN, ord("j"))
KEYS_SELECT = (curses.KEY_RIGHT, ord(" "))
KEYS_SELECT_ALL = (ord("a"),)
KEYS_DESELECT_ALL = (ord("d"),)

SYMBOL_CIRCLE_FILLED = "(x)"
SYMBOL_CIRCLE_EMPTY = "( )"

OPTION_T = TypeVar("OPTION_T", str, Option)
PICK_RETURN_T = tuple[OPTION_T, int]

Position = namedtuple('Position', ['y', 'x'])


@dataclass
class Picker(Generic[OPTION_T]):
    options: Sequence[OPTION_T]
    title: str | None = None
    indicator: str = "*"
    default_index: int = 0
    multiselect: bool = False
    min_selection_count: int = 0
    selected_indexes: list[int] = field(init=False, default_factory=list)
    index: int = field(init=False, default=0)
    screen: curses.window | None = None
    position: Position = Position(0, 0)
    clear_screen: bool = True
    quit_keys: Container[int] | Iterable[int] | None = None
    backend: str | Backend = "curses"

    def __post_init__(self) -> None:
        if len(self.options) == 0:
            raise ValueError("options should not be an empty list")

        if self.default_index < -len(self.options) or self.default_index >= len(self.options):
            raise ValueError("default_index is out of range of options")

        if self.default_index < 0:
            self.default_index += len(self.options)

        selectable_count = sum(
            not isinstance(option, Option) or option.enabled for option in self.options
        )
        if selectable_count == 0:
            raise ValueError(
                "all given options are disabled, you must at least have one enabled option."
            )

        if self.multiselect and self.min_selection_count > selectable_count:
            raise ValueError(
                "min_selection_count is bigger than the available options, you will not be able to make any selection"
            )

        self.index = self.default_index
        option = self.options[self.index]
        if isinstance(option, Option) and not option.enabled:
            self.move_down()

    def move_up(self) -> None:
        while True:
            self.index -= 1
            if self.index < 0:
                self.index = len(self.options) - 1
            option = self.options[self.index]
            if not isinstance(option, Option) or option.enabled:
                break

    def move_down(self) -> None:
        while True:
            self.index += 1
            if self.index >= len(self.options):
                self.index = 0
            option = self.options[self.index]
            if not isinstance(option, Option) or option.enabled:
                break

    def mark_index(self) -> None:
        if self.multiselect:
            option = self.options[self.index]
            if isinstance(option, Option) and not option.enabled:
                return
            if self.index in self.selected_indexes:
                self.selected_indexes.remove(self.index)
            else:
                self.selected_indexes.append(self.index)

    def select_all(self) -> None:
        """Select all enabled options in multiselect mode."""
        if not self.multiselect:
            return
        self.selected_indexes = [
            i for i, option in enumerate(self.options)
            if not isinstance(option, Option) or option.enabled
        ]

    def deselect_all(self) -> None:
        """Deselect all options in multiselect mode."""
        if not self.multiselect:
            return
        self.selected_indexes.clear()

    def get_selected(self) -> list[PICK_RETURN_T] | PICK_RETURN_T:
        """return the current selected option as a tuple: (option, index)
        or as a list of tuples (in case multiselect==True)
        """
        if self.multiselect:
            return_tuples = []
            for selected in self.selected_indexes:
                return_tuples.append((self.options[selected], selected))
            return return_tuples
        else:
            return self.options[self.index], self.index

    def get_title_lines(self, *, max_width: int = 80) -> list[str]:
        if not self.title:
            return []

        if "\n" in self.title:
            lines = self.title.split("\n")
        else:
            lines = wrap(self.title, max_width - 2, drop_whitespace=False)
        return lines + [""]

    def get_option_lines(self) -> list[str]:
        lines: list[str] = []
        for index, option in enumerate(self.options):
            if index == self.index:
                prefix = self.indicator
            else:
                prefix = len(self.indicator) * " "

            if self.multiselect:
                symbol = (
                    SYMBOL_CIRCLE_FILLED
                    if index in self.selected_indexes
                    else SYMBOL_CIRCLE_EMPTY
                )
                prefix = f"{prefix} {symbol}"

            option_as_str = option.label if isinstance(option, Option) else option
            lines.append(f"{prefix} {option_as_str}")

        return lines

    def get_lines(self, *, max_width: int = 80) -> tuple[list[str], int]:
        title_lines = self.get_title_lines(max_width=max_width)
        option_lines = self.get_option_lines()
        lines = title_lines + option_lines
        current_line = self.index + len(title_lines) + 1
        return lines, current_line

    def draw(self, screen: Backend) -> None:
        """draw the UI on the screen, handle scroll if needed"""
        if self.clear_screen:
            screen.clear()

        start_y, x = self.position  # start point
        y = start_y

        max_y, max_x = screen.getmaxyx()
        max_rows = max_y - y  # the max rows we can draw
        max_width = max_x - x
        if max_rows <= 0 or max_width <= 0:
            screen.refresh()
            return

        lines, current_line = self.get_lines(max_width=max_width)

        # calculate how many lines we should scroll, relative to the top
        scroll_top = 0
        if current_line > max_rows:
            scroll_top = current_line - max_rows

        lines_to_draw = lines[scroll_top : scroll_top + max_rows]

        description_present = False
        for option in self.options:
            if isinstance(option, Option) and option.description is not None:
                description_present = True
                break

        title_length = len(self.get_title_lines(max_width=max_width))

        for i, line in enumerate(lines_to_draw):
            if description_present and scroll_top + i >= title_length:
                line = truncate(line.expandtabs(), max_width // 2 - 2)
            else:
                line = truncate(line.expandtabs(), max_width - 2)
            # Already truncated. curses may count n in bytes or UTF-16 units,
            # so pass an upper bound (at most 4 per character).
            screen.addnstr(y, x, line, len(line) * 4)
            y += 1

        option = self.options[self.index]
        if (
            isinstance(option, Option)
            and option.description is not None
            and max_width // 2 - 2 > 0
        ):
            description_lines = wrap(option.description, max_width // 2 - 2)
            description_top = start_y + max(title_length - scroll_top, 0)

            for i, line in enumerate(description_lines[: max_y - description_top]):
                screen.addnstr(i + description_top, x + max_width // 2, line, len(line) * 4)

        screen.refresh()

    def run_loop(
        self, screen: Backend, position: Position
    ) -> list[PICK_RETURN_T] | PICK_RETURN_T:
        while True:
            self.draw(screen)
            c = screen.getch()
            if self.quit_keys is not None and c in self.quit_keys:
                if self.multiselect:
                    return []
                else:
                    return None, -1
            elif c in KEYS_UP:
                self.move_up()
            elif c in KEYS_DOWN:
                self.move_down()
            elif c in KEYS_ENTER:
                if (
                    self.multiselect
                    and len(self.selected_indexes) < self.min_selection_count
                ):
                    continue
                return self.get_selected()
            elif c in KEYS_SELECT and self.multiselect:
                self.mark_index()
            elif c in KEYS_SELECT_ALL and self.multiselect:
                self.select_all()
            elif c in KEYS_DESELECT_ALL and self.multiselect:
                self.deselect_all()

    def _resolve_backend(self) -> Backend:
        if isinstance(self.backend, Backend):
            return self.backend
        if self.backend == "curses":
            return CursesBackend(screen=self.screen)
        if self.backend == "blessed":
            return BlessedBackend()
        raise ValueError(
            f"Unknown backend: {self.backend!r}. "
            "Use 'curses', 'blessed', or a Backend instance."
        )

    def config_curses(self) -> None:
        try:
            # use the default colors of the terminal
            curses.use_default_colors()
            # hide the cursor
            curses.curs_set(0)
        except Exception:
            # Curses failed to initialize color support, eg. when TERM=vt100
            curses.initscr()

    def _start(self, screen: curses.window):
        self.config_curses()
        return self.run_loop(CursesBackend(screen=screen), self.position)

    def start(self):
        backend = self._resolve_backend()
        if isinstance(backend, CursesBackend) and backend._screen is not None:
            # Embedded in an existing curses application (backward-compatible)
            last_cur = curses.curs_set(0)
            ret = self.run_loop(backend, self.position)
            if last_cur:
                curses.curs_set(last_cur)
            return ret
        elif isinstance(backend, CursesBackend):
            # Standalone curses mode
            def _curses_main(screen: curses.window):
                backend._screen = screen
                backend.setup()
                return self.run_loop(backend, self.position)
            return curses.wrapper(_curses_main)
        else:
            # Other backends (e.g. blessed)
            backend.setup()
            try:
                return self.run_loop(backend, self.position)
            finally:
                backend.teardown()


def pick(
    options: Sequence[OPTION_T],
    title: str | None = None,
    indicator: str = "*",
    default_index: int = 0,
    multiselect: bool = False,
    min_selection_count: int = 0,
    screen: curses.window | None = None,
    position: Position = Position(0, 0),
    clear_screen: bool = True,
    quit_keys: Container[int] | Iterable[int] | None = None,
    backend: str | Backend = "curses",
):
    picker: Picker = Picker(
        options,
        title,
        indicator,
        default_index,
        multiselect,
        min_selection_count,
        screen,
        position,
        clear_screen,
        quit_keys,
        backend,
    )
    return picker.start()


@cadule
def __call__(
    options: Sequence[OPTION_T],
    title: str | None = None,
    indicator: str = "*",
    default_index: int = 0,
    multiselect: bool = False,
    min_selection_count: int = 0,
    screen: curses.window | None = None,
    position: Position = Position(0, 0),
    clear_screen: bool = True,
    quit_keys: Container[int] | Iterable[int] | None = None,
    backend: str | Backend = "curses",
):
    return pick(
        options,
        title,
        indicator,
        default_index,
        multiselect,
        min_selection_count,
        screen,
        position,
        clear_screen,
        quit_keys,
        backend,
    )
