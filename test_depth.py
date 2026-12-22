import gzip
import json
import unittest
from pathlib import Path

import depth


class Profiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.games = json.loads(gzip.decompress(Path('season.gz').read_bytes()))
        cls.data = json.loads(Path('data.json').read_text())
        cls.players = depth.profiles(cls.games, cls.data)

    def test_seed(self):
        self.assertNotIn('401909456', self.games)
        self.assertEqual(len(self.games),434)
        for day, teams in self.games.values():
            self.assertEqual(len(teams),2)
            for team in teams.values():
                self.assertGreaterEqual(sum(row[0] for row in team.values()),230)

    def test_disjoint_samples(self):
        for p in self.players.values():
            n=p['all']['n']
            self.assertEqual(p['recent']['n'],min(n,7))
            self.assertEqual(sum(s[0] for s in p['role'] if s),n)
            self.assertEqual(sorted(p['range']),p['range'])
            if p['before']:
                self.assertEqual(p['before']['n'],n-7)
                self.assertAlmostEqual(p['all']['fp'],(p['recent']['fp']*7+p['before']['fp']*(n-7))/n,delta=.002)

    def test_incomplete_games(self):
        self.assertIsNone(depth.game({'header':{'competitions':[{'id':1,'status':{'type':{'completed':False}}}]}}))

    def test_cached_refresh(self):
        old=dict(depth=self.players,depthAt=1000,live_teams=[],boxCache='')
        new=dict(gen=3000,live_teams=[])
        depth.refresh(old,new,lambda *_:self.fail('unexpected fetch'))
        self.assertEqual(new['depth'],self.players)


if __name__=='__main__':
    unittest.main()
