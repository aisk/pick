# pick

[![image](https://github.com/aisk/pick/actions/workflows/ci.yml/badge.svg)](https://github.com/aisk/pick/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/pick.svg)](https://pypi.python.org/pypi/pick)
[![PyPI](https://img.shields.io/pypi/dm/pick)](https://pypi.python.org/pypi/pick)
[![Python 3.10 - 3.14 support](https://img.shields.io/badge/Python-3.10_--_3.14-blue?logo=python&logoColor=ffd43b&labelColor=306998&color=ffe873)](https://docs.python.org/3/)

**pick** is a small python library to help you create interactive
selection list in the terminal.

|         Basic          |         Multiselect          |
| :--------------------: | :--------------------------: |
| ![](example/basic.gif) | ![](example/multiselect.gif) |

## Installation

    $ pip install pick

### Optional: `blessed` backend

`pick` uses the `curses` backend by default. If you prefer using
[`blessed`](https://github.com/jquast/blessed), install the optional extra:

    $ pip install "pick[blessed]"

Then pass `backend="blessed"` to `pick(...)`.

## Usage

**pick** comes with a simple api:

    >>> import pick
    >>> # You can also use `from pick import pick` if you do not want to use cadule's magic: https://github.com/aisk/cadule

    >>> title = 'Please choose your favorite programming language: '
    >>> options = ['Java', 'JavaScript', 'Python', 'PHP', 'C++', 'Erlang', 'Haskell']
    >>> option, index = pick(options, title)
    >>> print(option)
    >>> print(index)

**outputs**:

    >>> C++
    >>> 4

**pick** multiselect example:

    >>> from pick import pick

    >>> title = 'Please choose your favorite programming language (press SPACE to mark, ENTER to continue): '
    >>> options = ['Java', 'JavaScript', 'Python', 'PHP', 'C++', 'Erlang', 'Haskell']
    >>> selected = pick(options, title, multiselect=True, min_selection_count=1)
    >>> print(selected)

**outputs**:

    >>> [('Java', 0), ('C++', 4)]

### Cancelling a selection

Pass key codes in `quit_keys` to let the user leave without choosing an option.
For example, to cancel with **q**:

```python
from pick import pick

option, index = pick(['Java', 'Python'], quit_keys=[ord('q')])
if index == -1:
    print('Cancelled')
else:
    print(option)
```

In multiselect mode, quitting returns `[]` even if some options are marked.
If you need to distinguish cancellation from confirming an empty selection,
set `min_selection_count=1`. This requires a selection for ENTER but still
allows **q** to cancel.

## Options

- `options`: a list of options to choose from
- `title`: (optional) a title above options list
- `indicator`: (optional) custom the selection indicator, defaults to `*`
- `default_index`: (optional) set this if the default selected option
  is not the first one
- `multiselect`: (optional), if set to True its possible to select
  multiple items by hitting SPACE
- `min_selection_count`: (optional) for multi select feature to
  dictate a minimum of selected items before continuing
- `screen`: (optional), if you are using `pick` within an existing curses application set this to your existing `screen` object. It is assumed this has initialised in the standard way (e.g. via `curses.wrapper()`, or `curses.noecho(); curses.cbreak(); screen.kepad(True)`)
- `position`: (optional), if you are using `pick` within an existing curses application use this to set the first position to write to. e.g., `position=pick.Position(y=1, x=1)`
- `quit_keys`: (optional) key codes that cancel the menu and return `(None, -1)`
  in single-select mode or `[]` in multiselect mode.
- `backend`: (optional), the rendering backend to use. Accepts `"curses"` (default),
  `"blessed"` (requires `pip install pick[blessed]`), or a custom `Backend` instance.

## Community Projects

[pickpack](https://github.com/gc-av/pickpack): A fork of `pick` to select tree data.
