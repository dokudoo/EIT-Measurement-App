import sys
import types
import unittest
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

import numpy as np
from scipy.io import loadmat

APP_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP_DIR))


@dataclass
class FakeSetup:
    burst_count: int
    n_el: int
    exc_freq: float
    framerate: float
    amplitude: float
    inj_skip: int
    gain: int
    adc_range: int


fake_sciopy = types.ModuleType("sciopy")
fake_sciopy.EIT_16_32_64_128 = Mock
fake_sciopy.EitMeasurementSetup = FakeSetup
sys.modules.setdefault("sciopy", fake_sciopy)

from configuration import MeasurementConfiguration
from device_controller import DeviceController
from file_manager import save_measurement


class CompatibilityTests(unittest.TestCase):
    def make_controller(self, config):
        controller = DeviceController()
        controller.device = Mock(n_el=config.n_el)
        controller.connected = True
        controller.device.StartStopMeasurement.side_effect = [
            np.ones((2, config.n_el, config.n_el), dtype=np.complex128)
            * (index + 1)
            for index in range(len(config.inj_skip_values))
        ]
        controller.load_configuration(config)
        return controller

    def test_single_skip_keeps_array_result(self):
        config = MeasurementConfiguration(n_el=16, inj_skip=0)
        controller = self.make_controller(config)
        data = controller.start_measurement()
        self.assertEqual(data.shape, (2, 16, 16))

    def test_multiple_skips_are_configured_sequentially(self):
        config = MeasurementConfiguration(n_el=16, inj_skip=[0, 2, 4])
        controller = self.make_controller(config)
        data = controller.start_measurement()
        self.assertEqual(list(data), [0, 2, 4])
        configured = [
            call.args[0].inj_skip
            for call in controller.device.SetMeasurementSetup.call_args_list
        ]
        self.assertEqual(configured, [0, 2, 4])

        controller.device.StartStopMeasurement.side_effect = [
            np.ones((2, 16, 16), dtype=np.complex128) for _ in range(3)
        ]
        controller.start_measurement()
        configured = [
            call.args[0].inj_skip
            for call in controller.device.SetMeasurementSetup.call_args_list
        ]
        self.assertEqual(configured, [0, 2, 4, 0, 2, 4])

    def test_mat_file_contains_one_variable_per_skip(self):
        config = MeasurementConfiguration(n_el=16, inj_skip=[0, 2])
        data = {
            0: np.ones((2, 16, 16), dtype=np.complex128),
            2: np.ones((2, 16, 16), dtype=np.complex128) * 2,
        }
        with TemporaryDirectory() as directory:
            path = Path(directory) / "measurement.mat"
            save_measurement(path, data, config)
            saved = loadmat(path)
        self.assertIn("data", saved)
        self.assertIn("data_inj_skip00", saved)
        self.assertIn("data_inj_skip02", saved)
        self.assertEqual(int(saved["n_frames_total"][0, 0]), 4)


if __name__ == "__main__":
    unittest.main()
