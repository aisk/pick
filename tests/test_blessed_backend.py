import curses
from unittest.mock import Mock, patch

import pytest

from pick import BlessedBackend


@pytest.mark.parametrize(
    "name, expected",
    [("KEY_ENTER", curses.KEY_ENTER), ("KEY_KP_ENTER", curses.KEY_ENTER), (None, -1)],
)
def test_sequence_keys(name, expected):
    blessed = Mock()
    key = blessed.Terminal.return_value.inkey.return_value
    key.is_sequence = True
    key.name = name
    with patch.dict("sys.modules", blessed=blessed):
        assert BlessedBackend().getch() == expected
