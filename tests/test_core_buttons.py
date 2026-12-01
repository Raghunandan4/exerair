"""Core firmware 0.2 sends its 4-key D-pad over the same Bluetooth link: BTN,<name>,<1|0> and BTNS,<4 bits>."""
from exerair.core import protocol as P
from exerair.ui.screens.training import game as G


def test_button_press_and_release():
    assert P.parse_line("BTN,UP,1") == P.Button("UP", True)
    assert P.parse_line("BTN,RIGHT,0") == P.Button("RIGHT", False)


def test_button_mask():
    msg = P.parse_line("BTNS,1001")
    assert isinstance(msg, P.Buttons)
    assert msg.held == {"UP": True, "DOWN": False, "LEFT": False, "RIGHT": True}


def test_bad_button_lines_are_unknown():
    assert isinstance(P.parse_line("BTN,UP"), P.Unknown)
    assert isinstance(P.parse_line("BTNS,10000001"), P.Unknown)


def test_button_lines_arrive_in_pieces():
    buf = P.LineBuffer()
    assert buf.feed(b"BTN,LE") == []
    assert buf.feed(b"FT,1\nBTN,LEFT,0\n") == ["BTN,LEFT,1", "BTN,LEFT,0"]


def test_core_dpad_matches_the_arrow_keys():
    for core_name, game_name in G.CORE_BUTTONS.items():
        assert G.KEYMAP["arrow" + core_name.lower()] == game_name
