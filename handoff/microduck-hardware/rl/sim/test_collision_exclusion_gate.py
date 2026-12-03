"""An overlapping pose must not turn into a clean result by disabling its pair."""
import unittest
from unittest.mock import patch
import collision_model as cm
class ExclusionGate(unittest.TestCase):
 def test_overlap_refuses_without_second_excluding_write(self):
  overlap={'at_reset':{'pairs':{}},'settled':{'pairs':{'trunk_base/battery <-> leg/shin':{'depth':.004}}}}
  clear={'at_reset':{'pairs':{}},'settled':{'pairs':{}}}
  with patch.object(cm,'write_variants',return_value=['candidate']) as write,patch.object(cm,'rest_pose_overlap',side_effect=[overlap,overlap,clear,clear]):
   with self.assertRaisesRegex(RuntimeError,'cannot automatically'):
    cm.write_and_clean(verbose=False)
   self.assertEqual(write.call_count,1)
   self.assertNotIn('excludes',write.call_args.kwargs)
 def test_reset_overlap_cannot_be_hidden_by_settling(self):
  result={'at_reset':{'pairs':{'trunk/battery <-> shin/leg':{'depth':.004}}},'settled':{'pairs':{}}}
  with patch.object(cm,'write_variants'),patch.object(cm,'rest_pose_overlap',return_value=result):
   with self.assertRaisesRegex(RuntimeError,'at_reset'):
    cm.write_and_clean(verbose=False)
 def test_clear_measurements_keep_coverage(self):
  clear={'at_reset':{'pairs':{}},'settled':{'pairs':{}}}
  with patch.object(cm,'write_variants',return_value=['candidate']) as write,patch.object(cm,'rest_pose_overlap',return_value=clear):
   result=cm.write_and_clean(verbose=False)
   self.assertEqual(result['written'],['candidate'])
   self.assertEqual(write.call_count,1)
   self.assertTrue(all(not r['settled']['pairs'] for r in result['pass1_rest_overlap'].values()))
if __name__=='__main__':unittest.main()
