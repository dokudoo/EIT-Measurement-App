# -*- coding: utf-8 -*-

from dataclasses import replace
from typing import Optional, Union

import numpy as np

from sciopy import EIT_16_32_64_128, EitMeasurementSetup

from configuration import MeasurementConfiguration


class DeviceController:
    """Control the Sciospec EIT device through the public sciopy API."""

    START_COMMAND = bytearray([0xB4, 0x01, 0x01, 0xB4])
    STOP_COMMAND = bytearray([0xB4, 0x01, 0x00, 0xB4])

    def __init__(self) -> None:
        self.device: Optional[EIT_16_32_64_128] = None
        self.setup: Optional[EitMeasurementSetup] = None
        self.configuration: Optional[MeasurementConfiguration] = None

        self.connected = False
        self.configuration_loaded = False
        self.measurement_running = False
        self.stop_requested = False

    def connect(self, n_el: int) -> None:
        """Connect to the EIT device through the high-speed FTDI interface."""

        if self.measurement_running:
            raise RuntimeError(
                "Cannot connect while a measurement is running."
            )

        if self.connected:
            raise RuntimeError("Device is already connected.")

        if n_el not in (16, 32, 48, 64, 128):
            raise ValueError(
                "Unsupported number of electrodes. "
                "Use 16, 32, 48, 64, or 128."
            )

        device = EIT_16_32_64_128(n_el)

        try:
            # Important: sciopy 0.9.1 no longer exposes
            # SystemMessageCallback_usb_hs().  connect_device_HS() sets up
            # the FTDI device and MessageParser, which is all we need here.
            device.connect_device_HS()
        except Exception:
            self._close_device(device)
            raise

        self.device = device
        self.setup = None
        self.configuration = None
        self.connected = True
        self.configuration_loaded = False
        self.measurement_running = False
        self.stop_requested = False

    def load_configuration(
        self,
        config: MeasurementConfiguration,
    ) -> None:
        """Send the local measurement configuration to the device."""

        self._require_connection()

        if self.measurement_running:
            raise RuntimeError(
                "Cannot load configuration during a measurement."
            )

        if not 1 <= config.burst_count <= 255:
            raise ValueError(
                "Burst count must be between 1 and 255."
            )

        if config.n_el != self.device.n_el:
            raise RuntimeError(
                "The configuration electrode count does not match the "
                "connected device mode. Reconnect the device after changing "
                "the electrode count."
            )

        if config.framerate <= 0:
            raise ValueError("Frame rate must be positive.")

        # sciopy 1.0 configures one injection pattern at a time.  Load the
        # first pattern now; additional patterns are configured sequentially
        # by start_measurement().
        setup = self._make_setup(config, config.inj_skip_values[0])

        self.device.SetMeasurementSetup(setup)

        self.setup = setup
        self.configuration = replace(config)
        self.configuration_loaded = True

    @staticmethod
    def _make_setup(
        config: MeasurementConfiguration,
        inj_skip: int,
    ) -> EitMeasurementSetup:
        return EitMeasurementSetup(
            burst_count=config.burst_count,
            n_el=config.n_el,
            exc_freq=config.exc_freq,
            framerate=config.framerate,
            amplitude=config.amplitude_a,
            inj_skip=inj_skip,
            gain=config.gain,
            adc_range=config.adc_range,
        )

    def start_measurement(
        self,
    ) -> Union[np.ndarray, dict[int, np.ndarray]]:
        """
        Run a blocking measurement and return a complex potential matrix.

        This method is intentionally blocking; MeasurementWorker runs it in a
        QThread so the GUI stays responsive.  sciopy 0.9.1 performs START,
        reading/parsing, STOP and matrix construction internally.
        """

        self._require_connection()

        if (
            not self.configuration_loaded
            or self.setup is None
            or self.configuration is None
        ):
            raise RuntimeError(
                "Measurement configuration has not been loaded."
            )

        if self.measurement_running:
            raise RuntimeError("A measurement is already running.")

        self.measurement_running = True
        self.stop_requested = False

        try:
            results: dict[int, np.ndarray] = {}
            skips = self.configuration.inj_skip_values

            for inj_skip in skips:
                if self.stop_requested:
                    break

                # The previous run may have finished on another skip value.
                # Reconfigure whenever the currently loaded pattern differs.
                if self.setup.inj_skip != inj_skip:
                    setup = self._make_setup(self.configuration, inj_skip)
                    self.device.SetMeasurementSetup(setup)
                    self.setup = setup

                data = self.device.StartStopMeasurement(return_as="pot_mat")
                results[inj_skip] = self._validate_measurement_data(data)

            if not results:
                raise RuntimeError("Measurement was stopped before data was received.")

            if len(skips) == 1:
                return results[skips[0]]
            return results

        finally:
            self.measurement_running = False
            self.stop_requested = False

    def _validate_measurement_data(self, data) -> np.ndarray:
        if data is None:
            raise RuntimeError("The device returned no measurement data.")

        result = np.asarray(data)
        expected_n_el = self.setup.n_el
        if result.ndim != 3:
            raise RuntimeError(
                f"Unexpected measurement-data shape: {result.shape}. "
                "Expected a 3-D potential matrix."
            )
        if result.shape[0] == 0:
            raise RuntimeError("No complete measurement frames were received.")
        if result.shape[1:] != (expected_n_el, expected_n_el):
            raise RuntimeError(
                f"Unexpected potential-matrix dimensions: {result.shape}. "
                f"Expected (*, {expected_n_el}, {expected_n_el})."
            )
        return result.astype(np.complex128, copy=False)

    def stop_measurement(self) -> None:
        """
        Request an early stop while StartStopMeasurement() is reading data.

        StartStopMeasurement() will also send its normal STOP command when its
        read loop returns.  Sending STOP here lets the user terminate a running
        measurement from the GUI thread without touching sciopy's private USB
        parser.
        """

        self._require_connection()

        if not self.measurement_running:
            raise RuntimeError(
                "No measurement is currently running."
            )

        if self.stop_requested:
            return

        self.stop_requested = True

        try:
            self.device.send_message(self.STOP_COMMAND)
        except Exception:
            self.stop_requested = False
            raise

    def reboot(self) -> None:
        """Perform a software reset and clear local connection state."""

        self._require_connection()

        if self.measurement_running:
            raise RuntimeError(
                "Stop the measurement before rebooting the device."
            )

        device = self.device

        try:
            device.SoftwareReset()
        finally:
            # A reset invalidates the current logical connection.  Release any
            # remaining FTDI handle as well, so a subsequent Connect can open it.
            self._close_device(device)
            self._reset_state()

    def disconnect(self) -> None:
        """Release the FTDI connection and reset local state."""

        if self.measurement_running:
            raise RuntimeError(
                "Stop the measurement before disconnecting the device."
            )

        self._close_device(self.device)
        self._reset_state()

    @staticmethod
    def _close_device(device) -> None:
        if device is None:
            return

        # Prefer sciopy's public disconnect method when available.
        disconnect_method = getattr(device, "disconnect_device", None)
        if callable(disconnect_method):
            try:
                disconnect_method()
                return
            except Exception:
                pass

        # Fallback for sciopy variants without disconnect_device().
        low_level_device = getattr(device, "device", None)
        close_method = getattr(low_level_device, "close", None)
        if callable(close_method):
            try:
                close_method()
            except Exception:
                pass

    def _reset_state(self) -> None:
        self.device = None
        self.setup = None
        self.configuration = None
        self.connected = False
        self.configuration_loaded = False
        self.measurement_running = False
        self.stop_requested = False

    def _require_connection(self) -> None:
        if not self.connected or self.device is None:
            raise RuntimeError("Device is not connected.")
