import os
import unittest
os.environ.setdefault('ESPN_S2','test')
os.environ.setdefault('SWID','test')
from cloud import snapshot

class Sync(unittest.TestCase):
    def test_live(self):
        teams=[{'id':i,'transactionCounter':{'matchupAcquisitionTotals':{'4':1}},
                'roster':{'entries':[{'playerId':i*10, 'lineupSlotId':1,
                'playerPoolEntry':{'player':{'injuryStatus':'ACTIVE'}}}]}} for i in range(1,7)]
        league={'teams':teams,'status':{'currentMatchupPeriod':4,'latestScoringPeriod':23},
                'schedule':[{'matchupPeriodId':4,'home':{'teamId':1,'totalPointsLive':19},'away':{'teamId':2}}],
                'players':[{'player':{'id':7,'injuryStatus':'OUT'},'status':'FREEAGENT'}]}
        read=lambda *a,**k:league
        p,changed=snapshot({},read)
        self.assertTrue(changed)
        self.assertEqual(p['free'],[[7,0,'O',0]])
        self.assertEqual(p['scores'][0][2],19)
        self.assertFalse(snapshot(p,read)[1])
        teams[0]['transactionCounter']['matchupAcquisitionTotals']['4']=3
        q,changed=snapshot(p,read)
        self.assertTrue(changed)
        self.assertEqual(q['revision'],p['revision'])
        self.assertEqual(q['teams'][0][1],3)
        q['revision']=1
        teams[0]['roster']['entries'][0]['lineupSlotId']=12
        t,changed=snapshot(q,read)
        self.assertTrue(changed)
        self.assertGreater(t['revision'],1)
        teams.pop()
        self.assertRaises(ValueError,snapshot,t,read)
if __name__=='__main__':
    unittest.main()
