# Before I Wake (TextSurvivalHorror)

A text-based survival horror game with a small pyglet GUI. You type commands
(`look`, `get axe`, `go north`, `attack`, `exorcise demon`, ...) and the game
describes what happens. Enemies act after every turn that passes.

## Requirements

- Python 3 (tested with Python 3.14)
- The packages in `requirements.txt` (pyglet 1.5 and jsonpickle)

```
pip install -r requirements.txt
```

## Running the game

The game loads its sounds and sprites by relative path, so start it from the
`Main` folder:

```
cd Main
python __init__.py
```

Choose **Training** on the main menu for the combat tutorial, or **New Game**
for the story prologue. Type `help` in game for a list of commands.

## Running the tests

```
pip install -r requirements-dev.txt
pytest
```

The tests replace sound playback with a no-op, so they need no audio device
and do not open a window.

## Layout

- `Main/` - the game. `__init__.py` starts the GUI (`GUI.py`); `Parser.py`
  turns typed text into calls in `Commands.py`; the world is built in
  `Builder.py` from the classes in `AreasFeatures.py`, `Items.py`,
  `Enemies.py`, `NPCs.py` and their `Standard*` / `Unique*` subclasses;
  `StateControl.py` creates, saves and loads games.
- `Main/setup.py` - the original py2exe packaging script from the Python 2
  version. It is kept for reference and is not used to run or test the game.
- `tests/` - pytest suite.

## License

MIT. See `LICENSE`.
