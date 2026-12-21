"""The processing limit (days) must follow the capture interval (timeStep).

Run from singlePlantAnalysis/: python -m unittest tests.test_processing_limit -v
"""
import unittest
from unittest import mock

import batch_setup
from analysis import plantAnalysis

N_FRAMES = 1000


def frames():
    return (['i%d.png' % n for n in range(N_FRAMES)],
            ['s%d.png' % n for n in range(N_FRAMES)])


def single_plant_count(conf):
    """Frames Analyze Plant would track (images and masks must agree)."""
    conf = dict(conf, **{'bounding box': [0, 10, 0, 10], 'seed': [1, 1]})
    with mock.patch.object(plantAnalysis, 'getImages', return_value=frames()):
        images, segs = plantAnalysis.setupPlantAnalysis(conf, True)[:2]
    assert len(images) == len(segs)
    return len(images)


def batch_count(conf):
    images, segs = batch_setup.apply_processing_limit(conf, *frames())
    assert len(images) == len(segs)
    return len(images)


class ProcessingLimitTests(unittest.TestCase):
    def check(self, conf, expected):
        for count in (single_plant_count, batch_count):
            with self.subTest(path=count.__name__, conf=conf):
                self.assertEqual(count(conf), expected)

    def test_frame_count_follows_capture_interval(self):
        for time_step, expected in ((15, 192), (180, 16), (5, 576)):
            self.check({'processingLimit': 2, 'timeStep': time_step}, expected)

    def test_matches_post_processing_count_when_not_a_whole_number(self):
        # run.py: Limit = int(days * 24 * 60 / timeStep) -> 2880 / 7 = 411.4
        self.check({'processingLimit': 2, 'timeStep': 7}, 411)

    def test_no_limit_keeps_everything(self):
        for conf in ({'processingLimit': 0, 'timeStep': 15},
                     {'processingLimit': None, 'timeStep': 15},
                     {'timeStep': 15}):
            self.check(conf, N_FRAMES)


if __name__ == '__main__':
    unittest.main()
