import pytest

from dinrail._cli import main

PANEL = """
from dinrail import *

with BackPanel(width={width}, height=20) as {name}:
    with dinrail():
        device("CB1", part="GMCB-3D-1")
"""
DOOR = """
with Door(width=20, height=24) as {name}:
    device("PB1", part="GCX1100", at=(5, 5))
"""


@pytest.fixture
def write(tmp_path):
    def make(text, name="pump.py"):
        path = tmp_path / name
        path.write_text(text, encoding="utf-8")
        return str(path)

    return make


def made(folder):
    return {p.name for p in folder.iterdir() if p.is_file() and p.suffix != ".py"}


def files(name, *lists):
    return {f"{name}.svg", f"{name}.pdf", *(f"{name}-{each}.csv" for each in lists)}


PANEL_FILES = files("pump", "cuts", "parts", "holes")
DOOR_FILES = files("pump-door", "cutouts", "parts")


def test_build_writes_the_panel_and_the_door(write, tmp_path, capsys):
    file = write(PANEL.format(name="panel", width=16) + DOOR.format(name="front"))
    assert main(["build", file]) == 0
    assert made(tmp_path) == PANEL_FILES | DOOR_FILES
    assert capsys.readouterr().out.endswith("0 errors, 0 warnings, 1 note to read\n")


def test_two_panels_have_the_names_of_their_variables(write, tmp_path):
    text = PANEL.format(name="left", width=16) + PANEL.format(name="right", width=16)
    main(["build", write(text)])
    svgs = {name for name in made(tmp_path) if name.endswith(".svg")}
    assert svgs == {"pump-left.svg", "pump-right.svg"}


def test_a_second_name_for_a_panel_is_not_a_second_panel(write, tmp_path):
    main(["build", write(PANEL.format(name="panel", width=16) + "\nagain = panel\n")])
    assert made(tmp_path) == PANEL_FILES


def test_a_panel_from_another_file_is_drawn_only_there(write, tmp_path):
    write(PANEL.format(name="panel", width=16), "back.py")
    file = write("from dinrail import *\nfrom back import panel\n" + DOOR.format(name="door"))
    assert main(["build", file]) == 0
    assert made(tmp_path) == DOOR_FILES


def test_what_is_for_a_run_of_the_file_itself_does_not_run(write, tmp_path):
    text = PANEL.format(name="panel", width=16)
    main(["build", write(text + '\nif __name__ == "__main__":\n    panel.save("other.svg")\n')])
    assert made(tmp_path) == PANEL_FILES


def test_the_folder_and_the_dxf_are_options(write, tmp_path):
    file = write(PANEL.format(name="panel", width=16))
    assert main(["build", file, "--dxf", "--out", str(tmp_path / "shop" / "a")]) == 0
    assert made(tmp_path) == set()
    assert made(tmp_path / "shop" / "a") == PANEL_FILES | {"pump.dxf"}


def test_check_writes_nothing(write, tmp_path):
    assert main(["check", write(PANEL.format(name="panel", width=16))]) == 0
    assert made(tmp_path) == set()


def test_an_error_is_drawn_and_counted(write, tmp_path, capsys):
    # The breaker is 54 mm wide, and the panel has 1 in left between its margins.
    file = write(PANEL.format(name="panel", width=3))
    assert main(["build", file]) == 1
    assert made(tmp_path) == PANEL_FILES
    said = capsys.readouterr()
    assert "error: " in said.err and "1 error, " in said.out


def test_strict_fails_on_a_warning(write, capsys):
    part = "Relay(width=1, height=3)"  # with no center, the sheet asks to check it
    text = (
        "from dinrail import *\nfrom dinrail.hardware.generic import Relay\n"
        f'with BackPanel(width=16, height=20) as panel, dinrail():\n    device("K1", part={part})\n'
    )
    assert main(["check", write(text)]) == 0
    assert "1 warning" in capsys.readouterr().out
    assert main(["check", write(text), "--strict"]) == 1


def test_a_value_with_no_meaning_has_the_line_and_no_traceback(write, capsys):
    text = "from dinrail import *\nwith BackPanel(width=16, height=20) as panel:\n    duct('big')\n"
    file = write(text)
    assert main(["build", file]) == 1
    assert f"{file}:3: error: " in capsys.readouterr().err


@pytest.mark.parametrize(
    ("text", "said"),
    [(None, "there is no file"), ("from dinrail import *\n", "no BackPanel or Door with a name")],
)
def test_nothing_to_draw(write, tmp_path, capsys, text, said):
    file = write(text) if text else str(tmp_path / "none.py")
    assert main(["build", file]) == 2
    assert said in capsys.readouterr().err


def test_a_file_that_is_open_somewhere_else_does_not_stop_the_others(write, tmp_path, capsys):
    (tmp_path / "pump.pdf").mkdir()  # a folder can't be written either
    assert main(["build", write(PANEL.format(name="panel", width=16))]) == 1
    said = capsys.readouterr()
    assert "can't write" in said.err and "pump.pdf" in said.err
    assert made(tmp_path) == PANEL_FILES - {"pump.pdf"}


def test_the_drawing_alone_is_an_option(write, tmp_path):
    assert main(["build", write(PANEL.format(name="panel", width=16)), "--no-tables"]) == 0
    assert "Cut list" not in (tmp_path / "pump.svg").read_text(encoding="utf-8")
