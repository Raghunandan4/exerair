from exerair.ui.screens.training import results


def test_results_fit_shortest_landscape_iphone():
    assert results.needed_height() <= results.MIN_SCREEN_H
