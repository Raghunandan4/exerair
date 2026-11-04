from exerair.ui.screens.training import countdown


def test_countdown_runs_five_to_one():
    assert countdown.COUNTDOWN == (5, 4, 3, 2, 1)


def test_countdown_fits_shortest_landscape_iphone():
    assert countdown.needed_height() <= countdown.MIN_SCREEN_H
