import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import train


class TestTrainer(unittest.TestCase):
    def test_selection(self):
        m,sd=[0.]*65,[1.]*65
        train.update([(v,[v]*65) for v in range(8)],m,sd)
        self.assertAlmostEqual(m[0],0.75*6.5)
        self.assertAlmostEqual(sd[0],0.7)

    def test_roundtrip(self):
        def mock_runner(*args,**kwargs):
            req = (train.GAME/'episode.in').read_text().split()
            self.assertEqual(len(req),68)
            points=1000+int(100*float(req[3]))
            (train.GAME/'episode.out').write_text(f'{points} 9000 2000 3 25 1')
            return type('Proc',(),{'returncode':0})()
        with tempfile.TemporaryDirectory() as td, contextlib.redirect_stdout(io.StringIO()):
            d=Path(td)
            with patch.multiple(train, GAME=d, RUNS=d, STATE=d/'state.json', CHAMP=d/'best.json',HIGH=d/'record.json'), patch.object(train.subprocess,'run',mock_runner):
                train.train(1,4,120)
                train.train(1,4,120)
                self.assertEqual(train.read(train.STATE)['generation'],2)
                self.assertEqual(len((d/'games.csv').read_text().splitlines()),23)
                for path in [train.HIGH,train.CHAMP]:
                    best=train.read(path)
                    self.assertEqual(train.game(best['weights'],best['replay']['seed'],120,True),best['replay'])

if __name__=='__main__':
    unittest.main()
