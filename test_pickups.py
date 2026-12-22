import unittest
from pickups import limits

class Limits(unittest.TestCase):
    def test_periods(self):
        for n in [0,4,6,7,9]:
            self.assertEqual(limits({'acquisitionSettings':{'matchupAcquisitionLimit':n}},10,{})['lim'],n)
    def test_override(self):
        d=limits({'acquisitionSettings':{'matchupAcquisitionLimit':7,'matchupAcquisitionLimits':{'10':6,'11':5}}},10,{})
        self.assertEqual((d['lim'],d['defaultLimit'],d['periodLimits']['11']),(6,7,5))
    def test_no_stale_default(self):
        self.assertEqual(limits({},10,{'cmp':10,'lim':7})['lim'],6)
        self.assertEqual(limits({},11,{'cmp':10,'lim':6})['lim'],7)
    def test_scoring_days(self):
        cfg={'acquisitionSettings':{'matchupAcquisitionLimit':1.0,'matchupLimitPerScoringPeriod':True}}
        w=dict(monday=63,cur=10,map={'10':[10],'11':[11],'12':[12,13]})
        games={str(k):[{}] for k in range(63,91) if k!=66}
        d=limits(cfg,10,{},w,[dict(id=i,proGamesByScoringPeriod=games) for i in (1,2)])
        self.assertEqual(d['periodLimits'],{'10':6,'11':7,'12':14})
        self.assertEqual(d['lim'],6)
