import gzip
import json
import unittest
from unittest.mock import patch
from html.parser import HTMLParser

from runner import read
from phase21.trial import original,RESULT,clock
from phase21.render import OUT,STATE
from phase21 import dashboard


class EnduranceTests(unittest.TestCase):
    def test_hour_and_game_over(self):
        m=json.loads(gzip.decompress((RESULT/'replay.json.gz').read_bytes()))
        ref=original()
        self.assertEqual(m['weights'],ref['weights'])
        for key in ('actions','requested'):
            self.assertEqual(len(m[key]),233300)
            self.assertEqual(m[key][:216000],ref[key])
        self.assertEqual(m['replay']['ticks'],466600)
        self.assertTrue(m['replay']['ended'])
        self.assertEqual(m['replay']['score'],65708500)
        self.assertEqual(clock(432000),'1:00:00.000')

    def test_accounting(self):
        d=read(RESULT/'summary.json')
        self.assertEqual(sum(x['points'] for x in d['balls']),d['replay']['score'])
        self.assertEqual(sum(x['end']-x['begin'] for x in d['balls']),466600)
        self.assertEqual(len(d['drains']),27)
        self.assertEqual(len(d['missions']),14)
        self.assertEqual(d['rank'],5)
        self.assertEqual([x['goal'] for x in d['goals']],list(range(10000000,70000000,10000000)))
        self.assertIsNone(d['hundred_million'])

    def test_unbounded_display_has_no_eta(self):
        sim=dict(pid=1,stage='sim',start=0,now=5)
        with patch.object(dashboard,'get',return_value=sim),patch.object(dashboard,'alive',return_value=True):
            self.assertIsNone(dashboard.info()['eta'])

    @unittest.skipUnless(STATE.exists() and read(STATE)['stage']=='complete','Full export required')
    def test_all_preview_links(self):
        class Links(HTMLParser):
            def handle_starttag(parser,tag,attrs):
                for k,v in attrs:
                    if k in ('src','href','poster'):
                        self.assertTrue((OUT/v).is_file(),v)
        Links().feed((OUT/'index.html').read_text(encoding='utf8'))
