import pytest

from pick import Backend, Option, Picker, display_width, truncate_by_width, wrap_text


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
        col = x
        for ch in s[:n]:
            w = display_width(ch)
            if col + w > self.width:
                break
            self.grid[y][col] = ch
            for i in range(1, w):
                if col + i < self.width:
                    self.grid[y][col + i] = ""
            col += w

    def getch(self) -> int:
        return -1

    def refresh(self) -> None:
        pass

    def row(self, y: int) -> str:
        return "".join(self.grid[y]).rstrip()

    def row_cells(self, y: int) -> list[str]:
        return self.grid[y][:]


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

def test_display_width_ascii_cjk_mixed():
    assert display_width("hello") == 5
    assert display_width("你好世界") == 8
    assert display_width("a你b好") == 6
    assert display_width("") == 0


def test_truncate_by_width_ascii_cjk_mixed():
    assert truncate_by_width("hello", 3) == "hel"
    assert truncate_by_width("你好世界", 5) == "你好"  # 4 cols; 3rd char would overflow
    assert truncate_by_width("你好世界", 4) == "你好"
    assert truncate_by_width("a你b好", 4) == "a你b"
    assert truncate_by_width("a你b好", 3) == "a你"
    assert truncate_by_width("你好", 0) == ""
    assert truncate_by_width("abc", 10) == "abc"


def test_wrap_text_cjk_without_spaces():
    # 6 CJK chars = 12 columns; width 5 means 2 chars (4 cols) per line
    lines = wrap_text("你好世界呀哈", 5)
    assert lines == ["你好", "世界", "呀哈"]


def test_wrap_text_mixed():
    lines = wrap_text("hello 你好世界", 8)
    assert lines == ["hello", "你好世界"]


def test_get_title_lines_cjk_wraps_by_display_width():
    # 8 CJK chars = 16 display columns, max_width=10 => usable width 8 => 4 chars per line
    picker = Picker(["opt"], title="请选择一个选项")
    lines = picker.get_title_lines(max_width=10)
    assert lines == ["请选择一", "个选项", ""]


def test_get_title_lines_mixed_width():
    picker = Picker(["opt"], title="Hi 你好 OK")
    lines = picker.get_title_lines(max_width=8)
    assert lines == ["Hi", "你好", "OK", ""]
    for line in lines[:-1]:
        assert display_width(line) <= 6  # max_width - 2


def test_draw_cjk_options_alignment():
    options = ["苹果", "香蕉", "西瓜"]
    picker = Picker(options, title="请选择")
    screen = FakeScreen(height=10, width=20)
    picker.draw(screen)

    # title is displayed (not dropped/overflowed)
    assert "请选择" in screen.row(0)
    assert screen.row(1) == ""

    # options are rendered; CJK chars take 2 columns each
    row2 = screen.row_cells(2)
    assert row2[0] == "*"
    assert row2[1] == " "
    assert row2[2] == "苹"
    assert row2[3] == ""  # wide-char continuation
    assert row2[4] == "果"
    assert row2[5] == ""
    assert screen.row(2) == "* 苹果"
    assert screen.row(3) == "  香蕉"
    assert screen.row(4) == "  西瓜"


def test_draw_cjk_option_truncates_by_display_width():
    options = ["你好世界这是一个很长的选项"]
    picker = Picker(options, title="标题")
    screen = FakeScreen(height=5, width=10)
    picker.draw(screen)

    # width budget is max_x - 2 = 8 columns; "* " uses 2, leaving 6 for option
    # => 3 CJK chars fit (6 columns)
    assert screen.row(0) == "标题"
    assert screen.row(2) == "* 你好世"
    assert display_width(screen.row(2)) <= 8


def test_draw_mixed_ascii_cjk_with_description():
    options = [
        Option("苹果 apple", description="红色 fruit"),
        Option("banana 香蕉", description="yellow"),
    ]
    picker = Picker(options, title="Pick 水果")
    screen = FakeScreen(height=10, width=40)
    picker.draw(screen)

    assert screen.row(0) == "Pick 水果"
    # description present => option area is max_x//2 - 2 = 18 columns
    # "* 苹果 apple" = 2 + 4 + 1 + 5 = 12 display cols
    assert screen.row(2).startswith("* 苹果 apple")
    # description starts at column 20 (max_x // 2)
    row2 = screen.row_cells(2)
    # columns before 20 should not contain the description text
    assert "红色" not in "".join(row2[:20])
    assert "".join(row2[20:]).rstrip().startswith("红色")

def test_draw_cjk_description_wraps_by_display_width():
    options = [Option("苹果", description="这是一个很长的描述")]
    picker = Picker(options, title="标题")
    # width 20: option area gets 8 cols, description gets 8 cols (max_x - max_x//2 - 2)
    screen = FakeScreen(height=10, width=20)
    picker.draw(screen)

    # title and option visible
    assert screen.row(0) == "标题"
    assert screen.row(2).startswith("* 苹果")
    # description is wrapped by display width into 8-col chunks (4 CJK chars each)
    assert "".join(screen.row_cells(2)[10:]).rstrip() == "这是一个"
    assert "".join(screen.row_cells(3)[10:]).rstrip() == "很长的描"
    assert "".join(screen.row_cells(4)[10:]).rstrip() == "述"
