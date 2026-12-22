import json
import unittest
from unittest.mock import patch
from pathlib import Path
from tracker import learn, update, DAY


class Tracking(unittest.TestCase):
    def test_holdout(self):
        def samples(first, last):
            return [[str(i//10), 'Player', 'hot', '', 30, 30,
                     30+(first if i<60 else last), 0] for i in range(80)]
        self.assertEqual(learn(samples(5, -4)), 0)
        self.assertEqual(learn(samples(5, 4)), 1.5)
        self.assertEqual(learn(samples(-5, -4)), -1.5)
        self.assertEqual(learn(samples(5, 4)[:45]), 0)

    def test_browser_model_in_node(self):
        d=json.loads(Path('data.json').read_text())
        update({}, d)
        self.assertIn('predictions',d['accuracy'])
        self.assertEqual(d['accuracy']['summary']['all'][0],0)

    @patch('tracker.subprocess.check_output')
    def test_freeze_and_grade_once(self, forecast):
        date='2026-12-22'
        forecast.return_value=json.dumps({'day':date,'lines':[
            ['First','SA','hot','',31,31,0],['Second','SA','regular','O',20,20,1]]})
        feed=dict(today=64,gen=1797950000000,firstTip=1797950010000)
        update({},feed)
        final={date:{'SA':{'First':33}}}
        after=dict(feed,gen=feed['gen']+DAY,finals=final)
        update(feed,after)
        later=dict(after,gen=after['gen']+DAY)
        update(after,later)
        self.assertEqual(later['accuracy']['summary']['all'],[1,2,-2,2])
        self.assertEqual(later['accuracy']['returns'],[0,1])
        self.assertFalse(later['accuracy']['predictions'])
