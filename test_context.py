import unittest
from history import season_context
class Context(unittest.TestCase):
    def test_history(self):
        prev={'rows':'A|NY|PG|O|35||||31'}
        now={'cmp':2,'today':8,'rows':'A|MIL|PG||35||||31'}
        game=dict(matchupPeriodId=1,home=dict(teamId=1,totalPoints=40),away=dict(teamId=2,totalPoints=35))
        season_context(prev,now,{'schedule':[game,dict(game,away=None),dict(game,matchupPeriodId=2)]})
        self.assertEqual(now['completed'],[[1,1,40,2,35]])
        self.assertEqual(now['nbaChanges']['A'][1:3],['NY','MIL'])
        self.assertIn('A',now['recovered'])
