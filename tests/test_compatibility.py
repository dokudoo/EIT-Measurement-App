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

if str(APP_DIR) not in sys.path:
    sys.path.insert(
        0,
        str(APP_DIR),
    )


@dataclass
class FakeSetup:
    burst_count: int
    n_el: int
    exc_freq: float
    framerate: float
    amplitude: float
    inj_skip: int | list[int]
    gain: int
    adc_range: int


fake_sciopy = types.ModuleType(
    "sciopy"
)

fake_sciopy.EIT_16_32_64_128 = Mock
fake_sciopy.EitMeasurementSetup = FakeSetup

sys.modules["sciopy"] = fake_sciopy


from configuration import MeasurementConfiguration
from device_controller import DeviceController
from file_manager import save_measurement


class CompatibilityTests(
    unittest.TestCase
):

    def make_controller(
        self,
        config,
    ):
        controller = DeviceController()

        controller.device = Mock(
            n_el=config.n_el
        )

        controller.connected = True

        controller.load_configuration(
            config
        )

        return controller

    @staticmethod
    def make_raw_data(
        config,
        frame_count=2,
    ):
        groups = []

        for inj_skip in (
            config.inj_skip_values
        ):
            group = np.full(
                (
                    frame_count,
                    config.n_el,
                    config.n_el,
                ),
                fill_value=inj_skip + 1,
                dtype=np.complex128,
            )

            groups.append(group)

        return np.concatenate(
            groups,
            axis=1,
        )

    def test_single_skip_uses_one_measurement(
        self,
    ):
        config = MeasurementConfiguration(
            n_el=16,
            burst_count=2,
            inj_skip=0,
        )

        controller = self.make_controller(
            config
        )

        controller.device.StartStopMeasurement.return_value = (
            self.make_raw_data(config)
        )

        result = (
            controller.start_measurement()
        )

        self.assertIsInstance(
            result,
            np.ndarray,
        )

        self.assertEqual(
            result.shape,
            (2, 16, 16),
        )

        self.assertEqual(
            controller.device
            .SetMeasurementSetup
            .call_count,
            1,
        )

        self.assertEqual(
            controller.device
            .StartStopMeasurement
            .call_count,
            1,
        )

    def test_multiple_skips_use_one_measurement(
        self,
    ):
        config = MeasurementConfiguration(
            n_el=16,
            burst_count=2,
            inj_skip=[
                0,
                1,
                2,
                4,
                8,
            ],
        )

        controller = self.make_controller(
            config
        )

        controller.device.StartStopMeasurement.return_value = (
            self.make_raw_data(config)
        )

        result = (
            controller.start_measurement()
        )

        self.assertEqual(
            controller.device
            .SetMeasurementSetup
            .call_count,
            1,
        )

        configured_setup = (
            controller.device
            .SetMeasurementSetup
            .call_args
            .args[0]
        )

        self.assertEqual(
            configured_setup.inj_skip,
            [0, 1, 2, 4, 8],
        )

        self.assertEqual(
            controller.device
            .StartStopMeasurement
            .call_count,
            1,
        )

        self.assertEqual(
            list(result),
            [0, 1, 2, 4, 8],
        )

        for inj_skip in (
            config.inj_skip_values
        ):
            self.assertEqual(
                result[inj_skip].shape,
                (2, 16, 16),
            )

            self.assertTrue(
                np.all(
                    result[inj_skip]
                    == inj_skip + 1
                )
            )

    def test_unexpected_raw_shape_is_rejected(
        self,
    ):
        config = MeasurementConfiguration(
            n_el=16,
            burst_count=2,
            inj_skip=[0, 1],
        )

        controller = self.make_controller(
            config
        )

        controller.device.StartStopMeasurement.return_value = (
            np.zeros(
                (2, 16, 16),
                dtype=np.complex128,
            )
        )

        with self.assertRaisesRegex(
            RuntimeError,
            "Unexpected measurement-data shape",
        ):
            controller.start_measurement()

    def test_mat_file_contains_one_variable_per_skip(
        self,
    ):
        config = MeasurementConfiguration(
            n_el=16,
            burst_count=2,
            inj_skip=[0, 1, 2, 4, 8],
        )

        data = {
            inj_skip: np.full(
                (2, 16, 16),
                inj_skip + 1,
                dtype=np.complex128,
            )
            for inj_skip
            in config.inj_skip_values
        }

        with TemporaryDirectory() as directory:
            path = (
                Path(directory)
                / "measurement.mat"
            )

            save_measurement(
                path,
                data,
                config,
            )

            saved = loadmat(path)

        for inj_skip in (
            config.inj_skip_values
        ):
            variable_name = (
                f"data_inj_skip"
                f"{inj_skip:02d}"
            )

            self.assertIn(
                variable_name,
                saved,
            )

            self.assertEqual(
                saved[variable_name].shape,
                (2, 16, 16),
            )

            self.assertTrue(
                np.all(
                    saved[variable_name]
                    == inj_skip + 1
                )
            )

        self.assertIn(
            "data",
            saved,
        )

        self.assertEqual(
            int(
                saved[
                    "n_frames_total"
                ][0, 0]
            ),
            10,
        )


if __name__ == "__main__":
    unittest.main()