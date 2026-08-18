# -*- coding: utf-8 -*-

from pathlib import Path

from PySide6.QtCore import QObject, Signal, Slot

from configuration import MeasurementConfiguration
from device_controller import DeviceController
from file_manager import save_measurement


class MeasurementWorker(QObject):
    """Execute blocking acquisition outside the GUI thread."""

    completed = Signal(str, int)
    failed = Signal(str)

    def __init__(
        self,
        controller: DeviceController,
        configuration: MeasurementConfiguration,
        output_path: Path,
    ) -> None:
        super().__init__()
        self.controller = controller
        self.configuration = configuration
        self.output_path = output_path

    @Slot()
    def run(self) -> None:
        try:
            data = self.controller.start_measurement()

            save_measurement(
                file_path=self.output_path,
                data=data,
                config=self.configuration,
            )

        except Exception as error:
            self.failed.emit(
                f"{type(error).__name__}: {error}"
            )
            return

        if isinstance(data, dict):
            frame_count = sum(values.shape[0] for values in data.values())
        else:
            frame_count = data.shape[0]

        self.completed.emit(str(self.output_path), int(frame_count))


class RebootWorker(QObject):
    completed = Signal()
    failed = Signal(str)

    def __init__(self, controller: DeviceController) -> None:
        super().__init__()
        self.controller = controller

    @Slot()
    def run(self) -> None:
        try:
            self.controller.reboot()
        except Exception as error:
            self.failed.emit(
                f"{type(error).__name__}: {error}"
            )
            return

        self.completed.emit()
