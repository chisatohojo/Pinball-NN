import contextlib
import io
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import evolution as ev
import results
import runner


class TestTrainer(unittest.TestCase):
    def test_selection(self):
        mean, sd = [0.]*65, [1.]*65
        ev.update([(v,[v]*65) for v in range(8)], mean, sd)
        self.assertAlmostEqual(mean[0], .75*6.5)
        self.assertAlmostEqual(sd[0], .7)

    def test_widths(self):
        weights = runner.read(runner.REFERENCE)['weights']
        for width in (8,16,32):
            w = ev.expand(weights,width)
            self.assertEqual(len(w), 8*width+1)
            self.assertEqual(w[:56], weights[:56])
            self.assertEqual(w[7*width:7*width+8], weights[56:64])
            self.assertEqual(w[7*width+8:-1], [0.]*(width-8))
            self.assertEqual(w[-1], weights[-1])

    def test_resume(self):
        def simulate(weights, seed, seconds):
            return dict(score=10_000_000+int(weights[0]*1000), ticks=120, seed=seed,
                        ended=1, seconds=seconds), '0'*60

        with tempfile.TemporaryDirectory() as td, contextlib.redirect_stdout(io.StringIO()):
            d = Path(td)
            with (patch.multiple(ev,RUNS=d,STATUS=d/'progress.json'),
                  patch.multiple(results,RUNS=d,HIGH=d/'record.json',game=simulate,verify=lambda m:None),
                  ThreadPoolExecutor(2) as pool):
                records = results.Records()
                ev.train(pool, records, ev.METHODS, 8, 1, 3600, 2)
                with (d/'ga8/games.csv').open('a') as f:
                    f.write('train,2,1,123')
                ev.train(pool, records, ev.METHODS, 8, 2, 3600, 2)
                ev.train(pool, records, ev.METHODS, 8, 2, 3600, 2)
                for method in ev.METHODS:
                    folder = d/method
                    self.assertEqual(len((folder/'games.csv').read_text().splitlines()),33)
                    self.assertEqual(runner.read(folder/'state.json')['generation'],2)
                    self.assertEqual(len((folder/'generations.csv').read_text().splitlines()),3)
                self.assertTrue((d/'milestones/10000000.json').exists())
                self.assertEqual(results.Records().high,records.high)

    @unittest.skipUnless(runner.EXE.exists(), 'Build first for the native replay test')
    def test_native(self):
        model = runner.read(runner.BASE/'highlights/first-10m.json')
        runner.verify(model)
        weights = runner.read(runner.REFERENCE)['weights']
        with ThreadPoolExecutor(3) as pool:
            trials = list(pool.map(lambda h:runner.game(ev.expand(weights,h),31003), (8,16,32)))
        self.assertEqual(trials[0],trials[1])
        self.assertEqual(trials[0],trials[2])


if __name__ == '__main__':
    unittest.main()
