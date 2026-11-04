from exerair.ui.screens.training import game


def test_hud_fits_shortest_landscape_iphone():
    """Panel + bottom bar + gaps must fit even the shortest common landscape height."""
    needed = game.panel_height() + game.GAP + game.BAR_H + 2 * game.PAD_V
    assert needed <= game.MIN_SCREEN_H


def test_panel_rows_include_the_rep_counter():
    # last row is the "Rep n/5" line; if someone adds rows the budget must still hold
    assert len(game.PANEL_ROWS) == 7
    assert game.PANEL_ROWS[-1] >= 14
