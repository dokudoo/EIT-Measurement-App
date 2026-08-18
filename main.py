# -*- coding: utf-8 -*-

import sys
from pathlib import Path

from PySide6.QtCore import Qt, QThread
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from configuration import MeasurementConfiguration
from configuration_dialog import ConfigurationDialog
from device_controller import DeviceController
from file_manager import build_output_path, create_default_output_folder
from measurement_worker import MeasurementWorker, RebootWorker


class LogoLabel(QLabel):
    """Scalable image label that preserves the source aspect ratio."""

    def __init__(
        self,
        image_path: Path,
        fixed_height: int,
        parent=None,
    ) -> None:
        super().__init__(parent)

        self._source_pixmap = QPixmap(str(image_path))
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )
        self.setFixedHeight(fixed_height)

        if self._source_pixmap.isNull():
            self.setText(f"Image not found:\n{image_path.name}")
            self.setProperty("imageMissing", True)
        else:
            self._update_pixmap()

    def _update_pixmap(self) -> None:
        if self._source_pixmap.isNull():
            return

        target_size = self.contentsRect().size()
        if target_size.width() <= 0 or target_size.height() <= 0:
            return

        self.setPixmap(
            self._source_pixmap.scaled(
                target_size,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._update_pixmap()


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()

        self.setWindowTitle("VORTEX — EIT Measurement Application")
        self.resize(1180, 500)
        self.setMinimumSize(980, 400)

        self.current_config = MeasurementConfiguration()
        self.device_controller = DeviceController()
        self.output_folder = create_default_output_folder()

        self.measurement_thread = None
        self.measurement_worker = None
        self.reboot_thread = None
        self.reboot_worker = None

        self._create_widgets()
        self._create_layout()
        self._connect_signals()
        self._apply_styles()

        self.update_configuration_summary()
        self.update_output_folder_label()
        self._set_device_status("Disconnected", "disconnected")
        self.update_button_states()

    # ------------------------------------------------------------------
    # Interface construction
    # ------------------------------------------------------------------

    def _create_widgets(self) -> None:
        assets_folder = Path(__file__).resolve().parent / "assets"

        self.uniklinikum_logo = LogoLabel(
            assets_folder / "uniklinikum_logo.png",
            fixed_height=112,
        )
        self.hfu_logo = LogoLabel(
            assets_folder / "hfu_logo.png",
            fixed_height=112,
        )
        self.vortex_logo = LogoLabel(
            assets_folder / "vortex_logo.png",
            fixed_height=148,
        )

        self.logo_frame = QFrame()
        self.logo_frame.setObjectName("logoFrame")

        self.device_indicator = QLabel("●")
        self.device_indicator.setObjectName("deviceIndicator")
        self.device_indicator.setFixedWidth(22)
        self.device_indicator.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.device_status_text = QLabel("Disconnected")
        self.device_status_text.setObjectName("deviceStatusText")

        self.connect_button = QPushButton("Connect device")

        self.configuration_summary_label = QLabel()
        self.configuration_summary_label.setObjectName("configurationSummary")
        self.configuration_summary_label.setWordWrap(True)

        self.change_configuration_button = QPushButton("Change configuration")

        self.load_configuration_button = QPushButton(
            "Load configuration to device"
        )
        self.load_configuration_button.setObjectName("loadConfigurationButton")

        self.output_folder_label = QLabel()
        self.output_folder_label.setObjectName("pathLabel")
        self.output_folder_label.setWordWrap(True)
        self.output_folder_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )

        self.select_output_folder_button = QPushButton("Select output folder")

        self.file_name_label = QLabel("File name")
        self.file_name_label.setObjectName("fieldLabel")

        self.file_name_input = QLineEdit()
        self.file_name_input.setPlaceholderText(
            "Example: Vertical_NoObject_5A"
        )
        self.file_name_input.setClearButtonEnabled(True)

        self.start_button = QPushButton("Start measurement")
        self.start_button.setObjectName("startButton")

        self.stop_button = QPushButton("Stop measurement")
        self.stop_button.setObjectName("stopButton")

        self.reboot_button = QPushButton("Reboot device")
        self.reboot_button.setObjectName("rebootButton")

        self.operation_status_label = QLabel("Ready")
        self.operation_status_label.setObjectName("operationStatus")
        self.operation_status_label.setWordWrap(True)

    def _create_layout(self) -> None:
        logo_layout = QHBoxLayout()
        logo_layout.setContentsMargins(24, 12, 24, 12)
        logo_layout.setSpacing(26)
        logo_layout.addWidget(self.uniklinikum_logo, stretch=3)
        logo_layout.addWidget(self.hfu_logo, stretch=4)
        logo_layout.addWidget(self.vortex_logo, stretch=2)
        self.logo_frame.setLayout(logo_layout)

        device_group = QGroupBox("Device")
        device_layout = QHBoxLayout()
        device_layout.setContentsMargins(16, 18, 16, 14)
        device_layout.setSpacing(10)
        device_layout.addWidget(self.device_indicator)
        device_layout.addWidget(self.device_status_text)
        device_layout.addStretch()
        device_layout.addWidget(self.connect_button)
        device_group.setLayout(device_layout)

        configuration_group = QGroupBox("Measurement configuration")
        configuration_layout = QVBoxLayout()
        configuration_layout.setContentsMargins(16, 20, 16, 14)
        configuration_layout.setSpacing(10)
        configuration_layout.addWidget(self.configuration_summary_label)

        configuration_buttons = QHBoxLayout()
        configuration_buttons.setSpacing(10)
        configuration_buttons.addWidget(self.change_configuration_button)
        configuration_buttons.addWidget(self.load_configuration_button)
        configuration_layout.addLayout(configuration_buttons)
        configuration_group.setLayout(configuration_layout)

        output_group = QGroupBox("Output")
        output_layout = QVBoxLayout()
        output_layout.setContentsMargins(16, 20, 16, 14)
        output_layout.setSpacing(10)

        folder_row = QHBoxLayout()
        folder_row.setSpacing(10)
        folder_title = QLabel("Folder")
        folder_title.setObjectName("fieldLabel")
        folder_title.setFixedWidth(74)
        folder_row.addWidget(folder_title)
        folder_row.addWidget(self.output_folder_label, stretch=1)
        folder_row.addWidget(self.select_output_folder_button)

        file_row = QHBoxLayout()
        file_row.setSpacing(10)
        self.file_name_label.setFixedWidth(74)
        file_row.addWidget(self.file_name_label)
        file_row.addWidget(self.file_name_input, stretch=1)

        output_layout.addLayout(folder_row)
        output_layout.addLayout(file_row)
        output_group.setLayout(output_layout)

        measurement_group = QGroupBox("Measurement control")
        measurement_layout = QVBoxLayout()
        measurement_layout.setContentsMargins(16, 20, 16, 14)
        measurement_layout.setSpacing(12)

        measurement_buttons = QHBoxLayout()
        measurement_buttons.setSpacing(12)
        measurement_buttons.addWidget(self.start_button, stretch=2)
        measurement_buttons.addWidget(self.stop_button, stretch=2)
        measurement_buttons.addWidget(self.reboot_button, stretch=1)

        measurement_layout.addLayout(measurement_buttons)
        measurement_layout.addWidget(self.operation_status_label)
        measurement_group.setLayout(measurement_layout)

        left_column = QVBoxLayout()
        left_column.setSpacing(14)
        left_column.addWidget(device_group)
        left_column.addWidget(configuration_group)
        left_column.addStretch()

        right_column = QVBoxLayout()
        right_column.setSpacing(14)
        right_column.addWidget(output_group)
        right_column.addWidget(measurement_group)
        right_column.addStretch()

        content_columns = QHBoxLayout()
        content_columns.setSpacing(14)
        content_columns.addLayout(left_column, stretch=1)
        content_columns.addLayout(right_column, stretch=1)

        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(20, 16, 20, 18)
        main_layout.setSpacing(16)
        main_layout.addWidget(self.logo_frame)
        main_layout.addLayout(content_columns, stretch=1)

        central_widget = QWidget()
        central_widget.setObjectName("centralWidget")
        central_widget.setLayout(main_layout)
        self.setCentralWidget(central_widget)

    def _connect_signals(self) -> None:
        self.connect_button.clicked.connect(self.connect_device)
        self.change_configuration_button.clicked.connect(
            self.open_configuration_dialog
        )
        self.load_configuration_button.clicked.connect(
            self.load_configuration_to_device
        )
        self.select_output_folder_button.clicked.connect(
            self.select_output_folder
        )
        self.start_button.clicked.connect(self.start_measurement)
        self.stop_button.clicked.connect(self.stop_measurement)
        self.reboot_button.clicked.connect(self.reboot_device)

    def _apply_styles(self) -> None:
        self.setStyleSheet(
            """
            QMainWindow,
            QWidget#centralWidget {
                background-color: #f3f5f7;
                color: #202124;
                font-family: "Segoe UI";
                font-size: 13px;
            }
            QWidget {
                color: #202124;
            }
     
            QLabel {
                color: #202124;
            }

            QFrame#logoFrame {
                background-color: #ffffff;
                border: 1px solid #d6dde3;
                border-radius: 12px;
            }

            QLabel[imageMissing="true"] {
                color: #b3261e;
                border: 1px dashed #b3261e;
                border-radius: 6px;
                padding: 8px;
            }

            QGroupBox {
                background-color: #ffffff;
                color: #202124;
                border: 1px solid #d6dde3;
                border-radius: 10px;
                margin-top: 12px;
                font-size: 14px;
                font-weight: 600;
            }
            
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 6px;
                color: #202124;
                background-color: #f3f5f7;
            }

            QLabel#deviceIndicator {
                font-size: 22px;
                font-weight: 700;
            }

            QLabel#deviceStatusText {
                font-size: 14px;
                font-weight: 600;
            }

            QLabel#configurationSummary {
                background-color: #f7f9fa;
                border: 1px solid #e1e6ea;
                border-radius: 7px;
                padding: 11px;
                color: #37474f;
            }

            QLabel#pathLabel {
                background-color: #f7f9fa;
                border: 1px solid #e1e6ea;
                border-radius: 6px;
                padding: 8px;
                color: #455a64;
            }

            QLabel#fieldLabel {
                color: #455a64;
                font-weight: 600;
            }

            QLabel#operationStatus {
                background-color: #eef3f5;
                border-left: 4px solid #607d8b;
                border-radius: 4px;
                padding: 10px;
                color: #37474f;
            }

            QPushButton {
                min-height: 34px;
                padding: 6px 14px;
                border: 1px solid #b7c2ca;
                border-radius: 7px;
                background-color: #ffffff;
                color: #202124;
                font-weight: 600;
            }

            QPushButton:hover {
                background-color: #edf3f6;
                border-color: #90a4ae;
            }

            QPushButton:pressed {
                background-color: #dfe8ec;
            }

            QPushButton:disabled {
                color: #9aa5aa;
                background-color: #edf0f2;
                border-color: #d7dde0;
            }

            QPushButton#startButton {
                background-color: #008f64;
                color: #ffffff;
                border: none;
                font-size: 14px;
            }

            QPushButton#startButton:hover {
                background-color: #007b56;
            }

            QPushButton#startButton:pressed {
                background-color: #006b4b;
            }

            QPushButton#startButton:disabled {
                background-color: #b8cbc5;
                color: #eef4f2;
            }

            QPushButton#stopButton {
                background-color: #c62828;
                color: #ffffff;
                border: none;
                font-size: 14px;
            }

            QPushButton#stopButton:hover {
                background-color: #ad2424;
            }

            QPushButton#stopButton:pressed {
                background-color: #951f1f;
            }

            QPushButton#stopButton:disabled {
                background-color: #d8bcbc;
                color: #f5eeee;
            }

            QPushButton#rebootButton {
                background-color: #546e7a;
                color: #ffffff;
                border: none;
            }

            QPushButton#rebootButton:hover {
                background-color: #455a64;
            }

            QPushButton#loadConfigurationButton {
                border-color: #008f64;
                color: #006b4b;
            }

            QLineEdit {
                min-height: 34px;
                padding: 4px 10px;
                border: 1px solid #b7c2ca;
                border-radius: 7px;
                background-color: #ffffff;
                color: #202124;
                selection-background-color: #00946b;
                selection-color: #ffffff;
            }

            QLineEdit:focus {
                border: 2px solid #00946b;
            }

            QMessageBox {
                background-color: #f3f5f7;
            }
            """
        )

    # ------------------------------------------------------------------
    # Status helpers
    # ------------------------------------------------------------------

    def _set_device_status(self, text: str, state: str) -> None:
        colors = {
            "disconnected": "#7a858a",
            "connected": "#008f64",
            "configured": "#008f64",
            "measuring": "#f57c00",
            "error": "#c62828",
            "reconnect": "#f57c00",
        }

        self.device_indicator.setStyleSheet(
            f"color: {colors.get(state, '#7a858a')};"
        )
        self.device_status_text.setText(text)

    # ------------------------------------------------------------------
    # Application logic
    # ------------------------------------------------------------------

    def update_configuration_summary(self) -> None:
        self.configuration_summary_label.setText(
            f"{self.current_config.n_el} electrodes  •  "
            f"{self.current_config.exc_freq / 1000:g} kHz  •  "
            f"{self.current_config.amplitude_ma:g} mA\n"
            f"{self.current_config.burst_count} frames  •  "
            f"{self.current_config.framerate:g} fps  •  "
            f"injection skip {self.current_config.inj_skip}"
        )

    def update_output_folder_label(self) -> None:
        folder_text = str(self.output_folder)
        self.output_folder_label.setText(folder_text)
        self.output_folder_label.setToolTip(folder_text)

    def update_button_states(self) -> None:
        connected = self.device_controller.connected
        loaded = self.device_controller.configuration_loaded
        measuring = self.device_controller.measurement_running
        rebooting = (
            self.reboot_thread is not None
            and self.reboot_thread.isRunning()
        )
        busy = measuring or rebooting

        self.connect_button.setEnabled(not connected and not busy)
        self.change_configuration_button.setEnabled(not busy)
        self.load_configuration_button.setEnabled(connected and not busy)
        self.select_output_folder_button.setEnabled(not busy)
        self.file_name_input.setEnabled(not busy)
        self.start_button.setEnabled(connected and loaded and not busy)
        self.stop_button.setEnabled(measuring)
        self.reboot_button.setEnabled(connected and not busy)

    def connect_device(self) -> None:
        self.operation_status_label.setText("Connecting to device...")
        self.connect_button.setEnabled(False)
        QApplication.processEvents()

        try:
            self.device_controller.connect(self.current_config.n_el)
        except Exception as error:
            self._set_device_status("Connection error", "error")
            self.operation_status_label.setText("Connection failed.")
            QMessageBox.critical(
                self,
                "Device connection error",
                str(error),
            )
            self.update_button_states()
            return

        self._set_device_status("Connected", "connected")
        self.operation_status_label.setText(
            "Device connected successfully."
        )
        self.update_button_states()

    def load_configuration_to_device(self) -> None:
        self.operation_status_label.setText("Loading configuration...")
        self.load_configuration_button.setEnabled(False)
        QApplication.processEvents()

        try:
            self.device_controller.load_configuration(self.current_config)
        except Exception as error:
            self.operation_status_label.setText(
                "Configuration loading failed."
            )
            QMessageBox.critical(
                self,
                "Configuration error",
                str(error),
            )
            self.update_button_states()
            return

        self._set_device_status(
            "Connected — configuration loaded",
            "configured",
        )
        self.operation_status_label.setText(
            "Configuration loaded successfully."
        )
        self.update_button_states()

    def open_configuration_dialog(self) -> None:
        old_n_el = self.current_config.n_el
        dialog = ConfigurationDialog(self.current_config, self)

        if dialog.exec() != ConfigurationDialog.DialogCode.Accepted:
            return

        new_config = dialog.get_configuration()

        if new_config.burst_count > 255:
            QMessageBox.warning(
                self,
                "Invalid burst count",
                "The installed sciopy version supports a maximum "
                "burst count of 255.",
            )
            return

        electrode_count_changed = new_config.n_el != old_n_el
        self.current_config = new_config
        self.update_configuration_summary()
        self.device_controller.configuration_loaded = False
        self.operation_status_label.setText(
            "Configuration changed — not loaded to device."
        )

        if self.device_controller.connected and electrode_count_changed:
            QMessageBox.warning(
                self,
                "Electrode count changed",
                "The number of electrodes was changed after the device "
                "was connected.\n\nReconnect the device before loading "
                "this configuration.",
            )
            self.device_controller.connected = False
            self.device_controller.device = None
            self.device_controller.setup = None
            self._set_device_status("Reconnection required", "reconnect")

        self.update_button_states()

    def select_output_folder(self) -> None:
        selected_folder = QFileDialog.getExistingDirectory(
            self,
            "Select measurement output folder",
            str(self.output_folder),
        )

        if not selected_folder:
            return

        self.output_folder = Path(selected_folder)
        self.output_folder.mkdir(parents=True, exist_ok=True)
        self.update_output_folder_label()
        self.operation_status_label.setText("Output folder changed.")

    def start_measurement(self) -> None:
        try:
            output_path = build_output_path(
                self.output_folder,
                self.file_name_input.text(),
            )
        except Exception as error:
            QMessageBox.warning(self, "Invalid file name", str(error))
            return

        if output_path.exists():
            answer = QMessageBox.question(
                self,
                "Overwrite file?",
                "The following file already exists:\n\n"
                f"{output_path}\n\nOverwrite it?",
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return

        self.measurement_thread = QThread(self)
        self.measurement_worker = MeasurementWorker(
            controller=self.device_controller,
            configuration=self.current_config,
            output_path=output_path,
        )
        self.measurement_worker.moveToThread(self.measurement_thread)

        self.measurement_thread.started.connect(self.measurement_worker.run)
        self.measurement_worker.completed.connect(self.measurement_finished)
        self.measurement_worker.failed.connect(self.measurement_failed)
        self.measurement_worker.completed.connect(self.measurement_thread.quit)
        self.measurement_worker.failed.connect(self.measurement_thread.quit)
        self.measurement_worker.completed.connect(
            self.measurement_worker.deleteLater
        )
        self.measurement_worker.failed.connect(
            self.measurement_worker.deleteLater
        )
        self.measurement_thread.finished.connect(
            self._measurement_thread_finished
        )

        self._set_device_status("Measuring", "measuring")
        self.operation_status_label.setText("Measurement running...")
        self.measurement_thread.start()

        self.start_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        self.reboot_button.setEnabled(False)
        self.change_configuration_button.setEnabled(False)
        self.load_configuration_button.setEnabled(False)
        self.select_output_folder_button.setEnabled(False)
        self.file_name_input.setEnabled(False)

    def stop_measurement(self) -> None:
        self.stop_button.setEnabled(False)
        self.operation_status_label.setText("Stopping measurement...")

        try:
            self.device_controller.stop_measurement()
        except Exception as error:
            QMessageBox.critical(self, "Stop error", str(error))
            self.update_button_states()
            return

        self.operation_status_label.setText(
            "Stop command sent. Processing received data..."
        )

    def measurement_finished(
        self,
        output_path: str,
        frame_count: int,
    ) -> None:
        self._set_device_status(
            "Connected — configuration loaded",
            "configured",
        )
        self.operation_status_label.setText(
            f"Measurement completed: {frame_count} frames saved."
        )
        QMessageBox.information(
            self,
            "Measurement saved",
            f"Saved {frame_count} complete frames.\n\n{output_path}",
        )

    def measurement_failed(self, error_message: str) -> None:
        self._set_device_status("Measurement error", "error")
        self.operation_status_label.setText("Measurement failed.")
        QMessageBox.critical(
            self,
            "Measurement error",
            error_message,
        )

    def _measurement_thread_finished(self) -> None:
        if self.measurement_thread is not None:
            self.measurement_thread.deleteLater()
        self.measurement_thread = None
        self.measurement_worker = None
        self.update_button_states()

    def reboot_device(self) -> None:
        answer = QMessageBox.question(
            self,
            "Reboot device",
            "Reboot the device?\n\nThe device will need to be "
            "connected again after the reset.",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

        if answer != QMessageBox.StandardButton.Yes:
            return

        self.reboot_thread = QThread(self)
        self.reboot_worker = RebootWorker(self.device_controller)
        self.reboot_worker.moveToThread(self.reboot_thread)

        self.reboot_thread.started.connect(self.reboot_worker.run)
        self.reboot_worker.completed.connect(self.reboot_finished)
        self.reboot_worker.failed.connect(self.reboot_failed)
        self.reboot_worker.completed.connect(self.reboot_thread.quit)
        self.reboot_worker.failed.connect(self.reboot_thread.quit)
        self.reboot_worker.completed.connect(self.reboot_worker.deleteLater)
        self.reboot_worker.failed.connect(self.reboot_worker.deleteLater)
        self.reboot_thread.finished.connect(self._reboot_thread_finished)

        self._set_device_status("Rebooting", "measuring")
        self.operation_status_label.setText("Rebooting device...")
        self.update_button_states()
        self.reboot_thread.start()

    def reboot_finished(self) -> None:
        self._set_device_status("Disconnected", "disconnected")
        self.operation_status_label.setText(
            "Device rebooted. Reconnect the device."
        )
        QMessageBox.information(
            self,
            "Reboot completed",
            "The device was rebooted successfully.\n\nConnect it "
            "again before the next measurement.",
        )

    def reboot_failed(self, error_message: str) -> None:
        self._set_device_status("Reboot error", "error")
        self.operation_status_label.setText("Device reboot failed.")
        QMessageBox.critical(self, "Reboot error", error_message)

    def _reboot_thread_finished(self) -> None:
        if self.reboot_thread is not None:
            self.reboot_thread.deleteLater()
        self.reboot_thread = None
        self.reboot_worker = None
        self.update_button_states()

    def closeEvent(self, event) -> None:
        controller = getattr(self, "device_controller", None)
        measurement_running = (
            controller is not None
            and getattr(controller, "measurement_running", False)
        )

        if measurement_running:
            QMessageBox.warning(
                self,
                "Measurement running",
                "Stop the measurement before closing the application.",
            )
            event.ignore()
            return

        measurement_thread = getattr(self, "measurement_thread", None)
        if (
            measurement_thread is not None
            and measurement_thread.isRunning()
        ):
            measurement_thread.quit()
            if not measurement_thread.wait(2000):
                QMessageBox.warning(
                    self,
                    "Thread is still running",
                    "The measurement thread did not stop within two seconds.",
                )
                event.ignore()
                return

        reboot_thread = getattr(self, "reboot_thread", None)
        if reboot_thread is not None and reboot_thread.isRunning():
            reboot_thread.quit()
            if not reboot_thread.wait(5000):
                QMessageBox.warning(
                    self,
                    "Thread is still running",
                    "The reboot thread did not stop within five seconds.",
                )
                event.ignore()
                return

        if controller is not None:
            try:
                controller.disconnect()
            except Exception:
                pass

        event.accept()


if __name__ == "__main__":
    application = QApplication.instance()
    if application is None:
        application = QApplication(sys.argv)

    previous_window = globals().get("window")
    if previous_window is not None:
        try:
            previous_window.close()
            previous_window.deleteLater()
            application.processEvents()
        except RuntimeError:
            pass

    window = MainWindow()
    window.show()
    window.raise_()
    window.activateWindow()
    application.exec()
