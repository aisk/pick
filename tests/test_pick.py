import pytest

from pick import Backend, Option, Picker, Position, pick
from pick._text import display_width, wrap


def test_move_up_down():
    title = "Please choose an option: "
    options = ["option1", "option2", "option3"]
    picker = Picker(options, title)
    picker.move_up()
    assert picker.get_selected() == ("option3", 2)
    picker.move_down()
    picker.move_down()
    assert picker.get_selected() == ("option2", 1)


def test_default_index():
    title = "Please choose an option: "
    options = ["option1", "option2", "option3"]
    picker = Picker(options, title, default_index=1)
    assert picker.get_selected() == ("option2", 1)


def test_get_lines():
    title = "Please choose an option: "
    options = ["option1", "option2", "option3"]
    picker = Picker(options, title, indicator="*")
    lines, current_line = picker.get_lines()
    assert lines == [title, "", "* option1", "  option2", "  option3"]
    assert current_line == 3


def test_no_title():
    options = ["option1", "option2", "option3"]
    picker = Picker(options)
    _, current_line = picker.get_lines()
    assert current_line == 1


def test_pick_list_of_non_str_and_option():
    # More details: https://github.com/aisk/pick/issues/120
    options = [{"key1": "value1"}, {"key2": "value2"}]
    picker = Picker(options)  # type: ignore
    lines, _ = picker.get_lines()
    assert lines == ["* {'key1': 'value1'}", "  {'key2': 'value2'}"]


def test_multi_select():
    title = "Please choose an option: "
    options = ["option1", "option2", "option3"]
    picker = Picker(options, title, multiselect=True, min_selection_count=1)
    assert picker.get_selected() == []
    picker.mark_index()
    assert picker.get_selected() == [("option1", 0)]
    picker.move_down()
    picker.mark_index()
    assert picker.get_selected() == [("option1", 0), ("option2", 1)]


def test_min_selection_count_rejects_unreachable_minimum():
    options = [Option("a"), Option("b", enabled=False), Option("c", enabled=False)]
    with pytest.raises(ValueError, match="^min_selection_count is bigger"):
        Picker(options, multiselect=True, min_selection_count=2)


def test_min_selection_count_accepts_reachable_minimum():
    options = [Option("a", enabled=False), Option("b"), Option("c")]
    picker = Picker(options, multiselect=True, min_selection_count=2)
    picker.select_all()
    assert picker.get_selected() == [(options[1], 1), (options[2], 2)]


def test_option():
    options = [Option("option1", 101, "description1"), Option("option2", 102),
               Option("option3", description="description3"), Option("option4")]
    picker = Picker(options, multiselect=True)
    for _ in range(4):
        picker.mark_index()
        picker.move_down()
    selected_options = picker.get_selected()
    for option in selected_options:
        assert isinstance(option, tuple)
        assert isinstance(option[0], Option)
    option = selected_options[0]
    assert option[0].label == "option1"
    assert option[0].value == 101
    assert option[0].description == "description1"

def test_disabled_option():
    options = [Option("option1"), Option("option2", enabled=False), Option("option3")]
    picker = Picker(options)
    assert picker.get_selected() == (Option("option1"), 0)
    picker.move_down()
    assert picker.get_selected() == (Option("option3"), 2)

def test_negative_default_index():
    options = ["option1", "option2", "option3"]
    picker = Picker(options, default_index=-1)
    assert picker.get_selected() == ("option3", 2)
    lines, _ = picker.get_lines()
    assert "* option3" in lines

    picker = Picker(options, default_index=-3)
    assert picker.get_selected() == ("option1", 0)

    with pytest.raises(ValueError):
        Picker(options, default_index=-4)
    with pytest.raises(ValueError):
        Picker(options, default_index=3)


def test_mark_index_disabled_option():
    options = [Option("option1"), Option("option2", enabled=False), Option("option3")]
    picker = Picker(options, multiselect=True)
    picker.index = 1  # Point directly to disabled option2
    picker.mark_index()
    assert picker.get_selected() == []  # Disabled option should NOT be marked


def test_select_all_and_deselect_all():
    options = [Option("option1"), Option("option2", enabled=False), Option("option3")]
    picker = Picker(options, multiselect=True)
    picker.select_all()
    # Should only select option1 (0) and option3 (2), ignoring disabled option2 (1)
    assert picker.get_selected() == [(Option("option1"), 0), (Option("option3"), 2)]
    picker.deselect_all()
    assert picker.get_selected() == []


class FakeScreen(Backend):
    def __init__(self, height: int, width: int) -> None:
        self.height = height
        self.width = width
        self.clear()

    def setup(self) -> None:
        pass

    def teardown(self) -> None:
        pass

    def clear(self) -> None:
        self.grid = [[" "] * self.width for _ in range(self.height)]

    def getmaxyx(self) -> tuple[int, int]:
        return self.height, self.width

    def addnstr(self, y: int, x: int, s: str, n: int) -> None:
        for ch in s[:n]:
            self.grid[y][x] = ch
            # A wide character also occupies the next cell
            if display_width(ch) == 2:
                self.grid[y][x + 1] = ""
            x += display_width(ch)

    def getch(self) -> int:
        return -1

    def refresh(self) -> None:
        pass

    def row(self, y: int) -> str:
        return "".join(self.grid[y]).rstrip()


def test_draw_truncates_first_option_when_description_present():
    options = [
        Option("first option has a really really long label", description="short"),
        Option("second", description="desc 2"),
    ]
    picker = Picker(options, title="title")
    screen = FakeScreen(height=10, width=60)
    picker.draw(screen)
    # row 0: title, row 1: blank, row 2: first option + its description
    # option label is truncated to max_x // 2 - 2 = 28 chars, description starts at max_x // 2 = 30
    assert screen.row(2) == "* first option has a really ".ljust(30) + "short"


def test_draw_clips_description_at_bottom_of_screen():
    picker = Picker([Option("one", description="first line wraps")], title="Title")
    screen = FakeScreen(height=3, width=20)
    picker.draw(screen)
    assert screen.row(2) == "* one".ljust(10) + "first"


def test_draw_description_when_scrolled():
    options = [
        Option(f"option {i:02d} with a long-ish label", description=f"description of {i:02d}")
        for i in range(20)
    ]
    picker = Picker(options, title="title")
    for _ in range(15):
        picker.move_down()
    screen = FakeScreen(height=10, width=60)
    picker.draw(screen)
    # options 06..15 are visible
    rows = [screen.row(y) for y in range(10)]
    for y, row in enumerate(rows):
        assert row[:28].strip().endswith(f"option {y + 6:02d} with a long-ish")
    assert rows[0][30:] == "description of 15"
    for row in rows[1:]:
        assert row[28:].strip() == ""


def test_display_width():
    assert display_width("a你b好") == 6
    assert display_width("e\u0301") == 1


@pytest.mark.parametrize(
    "text, width, expected",
    [
        ("  indented title", 20, ["  indented title"]),
        ("a well-known thing", 10, ["a well-", "known", "thing"]),
        ("请选择 这是一个很长的标题", 12, ["请选择 这是", "一个很长的标", "题"]),
    ],
)
def test_wrap(text, width, expected):
    assert wrap(text, width) == expected


def test_draw_wide_characters():
    options = [Option("你好世界这是选项", description="这是一个很长的描述")]
    picker = Picker(options, title="标题")
    screen = FakeScreen(height=10, width=20)
    picker.draw(screen)
    # both columns are limited to max_x // 2 - 2 = 8 columns, description starts at 10
    assert [screen.row(y) for y in range(5)] == [
        "标题",
        "",
        "* 你好世  这是一个",
        "          很长的描",
        "          述",
    ]


def test_pick_respects_available_width_at_nonzero_position():
    class EnterScreen(FakeScreen):
        def getch(self) -> int:
            return ord("\n")

    screen = EnterScreen(height=8, width=20)
    options = ["a long option that cannot fit"]
    assert pick(
        options,
        title="abcdefghijk",
        position=Position(2, 8),
        clear_screen=False,
        backend=screen,
    ) == (options[0], 0)
    assert screen.row(2) == "        abcdefghij"
    assert screen.row(3) == "        k"
    assert screen.row(5) == "        * a long o"


def test_draw_positions_description_relative_to_picker():
    screen = FakeScreen(height=10, width=32)
    screen.addnstr(1, 20, "header", 6)
    picker = Picker(
        [Option("one long label", description="first wraps")],
        title="Title",
        position=Position(2, 8),
        clear_screen=False,
    )
    picker.draw(screen)
    assert screen.row(1) == " " * 20 + "header"
    assert screen.row(4) == " " * 8 + "* one long  first"
    assert screen.row(5) == " " * 20 + "wraps"


def test_draw_clips_scrolled_description_with_nonzero_origin():
    screen = FakeScreen(height=5, width=28)
    picker = Picker(
        [
            Option(f"option {i}", description="first second third fourth")
            for i in range(10)
        ],
        title="title",
        default_index=9,
        position=Position(2, 4),
        clear_screen=False,
    )
    picker.draw(screen)
    assert screen.row(0) == ""
    assert screen.row(1) == ""
    assert screen.row(2) == " " * 6 + "option 7  first"
    assert screen.row(3) == " " * 6 + "option 8  second"
    assert screen.row(4) == " " * 4 + "* option 9  third"
