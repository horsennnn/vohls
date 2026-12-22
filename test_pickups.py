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
