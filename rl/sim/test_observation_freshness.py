"""A policy observation must describe one current simulation state."""
import tempfile
import unittest
from pathlib import Path
import mujoco
import numpy as np
import common
from run_policy import Runner

class ObservationFreshness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder=tempfile.TemporaryDirectory()
        cls.model,_=common.load_model('walk',str(Path(cls.folder.name)/'scene.xml'))

    @classmethod
    def tearDownClass(cls):cls.folder.cleanup()

    def check_current_observation(self,step):
        model=self.model;data=mujoco.MjData(model);runner=Runner(model,data)
        data.qpos[runner.root_qadr+2]=1
        data.qvel[runner.root_vadr+3:runner.root_vadr+6]=[1,2,3]
        mujoco.mj_forward(model,data)
        if step:mujoco.mj_step(model,data)
        else:data.qpos[runner.root_qadr+3:runner.root_qadr+7]=[np.cos(.4),np.sin(.4),0,0]
        expected=mujoco.MjData(model);expected.qpos[:]=data.qpos;expected.qvel[:]=data.qvel
        mujoco.mj_forward(model,expected)
        q,v,t=data.qpos.copy(),data.qvel.copy(),data.time
        obs=runner.obs()
        np.testing.assert_allclose(obs[:3],expected.sensordata[runner.gyro_adr:runner.gyro_adr+3],atol=1e-7)
        gravity=common.quat_rotate_inverse(expected.xquat[runner.trunk_id],np.array([0.,0.,-1.]))
        np.testing.assert_allclose(obs[3:6],gravity,atol=1e-7)
        np.testing.assert_array_equal(data.qpos,q);np.testing.assert_array_equal(data.qvel,v)
        self.assertEqual(data.time,t)

    def test_after_step(self):self.check_current_observation(True)
    def test_after_state_edit(self):self.check_current_observation(False)

if __name__=='__main__':unittest.main()
