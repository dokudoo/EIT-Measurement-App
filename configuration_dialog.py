# -*- coding: utf-8 -*-

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLineEdit,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from configuration import MeasurementConfiguration
from configuration_manager import (
    create_configuration_folder,
    load_configuration,
    save_configuration,
)


class ConfigurationDialog(QDialog):
    def __init__(
        self,
        config: MeasurementConfiguration,
        parent=None,
    ) -> None:
        super().__init__(parent)

        self.setWindowTitle("Measurement configuration")
        self.resize(560, 610)
        self.setMinimumWidth(520)

        self.configuration_folder = (
            create_configuration_folder()
        )

        self._create_inputs(config)
        self._create_buttons()
        self._create_layout()
        self._connect_signals()
        self._apply_styles()

    # ------------------------------------------------------------------
    # UI creation
    # ------------------------------------------------------------------

    def _create_inputs(
        self,
        config: MeasurementConfiguration,
    ) -> None:
        self.electrode_input = QSpinBox()
        self.electrode_input.setRange(1, 32)
        self.electrode_input.setValue(config.n_el)

        self.burst_count_input = QSpinBox()
        self.burst_count_input.setRange(1, 255)
        self.burst_count_input.setValue(
            config.burst_count
        )

        self.exc_freq_input = QDoubleSpinBox()
        self.exc_freq_input.setDecimals(1)
        self.exc_freq_input.setRange(
            0.1,
            10000.0,
        )
        self.exc_freq_input.setSingleStep(0.1)
        self.exc_freq_input.setValue(
            config.exc_freq / 1000.0
        )

        self.framerate_input = QDoubleSpinBox()
        self.framerate_input.setRange(
            0.01,
            1000.0,
        )
        self.framerate_input.setDecimals(2)
        self.framerate_input.setSingleStep(1.0)
        self.framerate_input.setValue(
            config.framerate
        )
        self.framerate_input.setSuffix(" fps")

        self.amplitude_input = QDoubleSpinBox()
        self.amplitude_input.setRange(
            0.001,
            10.0,
        )
        self.amplitude_input.setDecimals(3)
        self.amplitude_input.setSingleStep(0.1)
        self.amplitude_input.setValue(
            config.amplitude_ma
        )
        self.amplitude_input.setSuffix(" mA")

        self.injection_skip_input = QLineEdit()

        if isinstance(config.inj_skip, list):
            inj_skip_text = ", ".join(
                str(value) for value in config.inj_skip
            )
        else:
            inj_skip_text = str(config.inj_skip)
        
        self.injection_skip_input.setText(
            inj_skip_text
        )
        
        self.injection_skip_input.setPlaceholderText(
            "For example: 0 or 0, 1, 2, 4, 8"
        )

        self.gain_input = QSpinBox()
        self.gain_input.setRange(
            1,
            1000,
        )
        self.gain_input.setValue(config.gain)

        self.adc_range_input = QSpinBox()
        self.adc_range_input.setRange(
            1,
            1000,
        )
        self.adc_range_input.setValue(
            config.adc_range
        )

        for widget in (
            self.electrode_input,
            self.burst_count_input,
            self.exc_freq_input,
            self.framerate_input,
            self.amplitude_input,
            self.injection_skip_input,
            self.gain_input,
            self.adc_range_input,
        ):
            widget.setMinimumHeight(36)

    def _create_buttons(self) -> None:
        self.defaults_button = QPushButton(
            "Restore defaults"
        )
        self.defaults_button.setObjectName(
            "defaultsButton"
        )

        self.save_configuration_button = QPushButton(
            "Save configuration"
        )
        self.save_configuration_button.setObjectName(
            "saveButton"
        )

        self.load_configuration_button = QPushButton(
            "Load configuration"
        )
        self.load_configuration_button.setObjectName(
            "loadButton"
        )

        self.button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )

        ok_button = self.button_box.button(
            QDialogButtonBox.StandardButton.Ok
        )
        cancel_button = self.button_box.button(
            QDialogButtonBox.StandardButton.Cancel
        )

        if ok_button is not None:
            ok_button.setObjectName("okButton")

        if cancel_button is not None:
            cancel_button.setObjectName("cancelButton")

    def _create_layout(self) -> None:
        parameters_group = QGroupBox(
            "Measurement parameters"
        )

        form_layout = QFormLayout()
        form_layout.setContentsMargins(
            18,
            24,
            18,
            18,
        )
        form_layout.setHorizontalSpacing(22)
        form_layout.setVerticalSpacing(12)
        form_layout.setLabelAlignment(
            Qt.AlignmentFlag.AlignLeft
            | Qt.AlignmentFlag.AlignVCenter
        )
        form_layout.setFieldGrowthPolicy(
            QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow
        )

        rows = (
            (
                "Number of electrodes:",
                self.electrode_input,
            ),
            (
                "Burst count:",
                self.burst_count_input,
            ),
            (
                "Excitation frequency (kHz):",
                self.exc_freq_input,
            ),
            (
                "Frame rate:",
                self.framerate_input,
            ),
            (
                "Amplitude:",
                self.amplitude_input,
            ),
            (
                "Injection skip:",
                self.injection_skip_input,
            ),
            (
                "Gain:",
                self.gain_input,
            ),
            (
                "ADC range:",
                self.adc_range_input,
            ),
        )

        for label_text, widget in rows:
            label = QLabel(label_text)
            label.setObjectName("fieldLabel")
            form_layout.addRow(label, widget)

        parameters_group.setLayout(form_layout)

        preset_group = QGroupBox(
            "Configuration presets"
        )

        preset_layout = QVBoxLayout()
        preset_layout.setContentsMargins(
            18,
            24,
            18,
            18,
        )
        preset_layout.setSpacing(10)

        preset_description = QLabel(
            "Save the values currently shown in this "
            "dialog or load a previously saved JSON preset."
        )
        preset_description.setObjectName(
            "presetDescription"
        )
        preset_description.setWordWrap(True)

        preset_buttons_layout = QHBoxLayout()
        preset_buttons_layout.setSpacing(10)
        preset_buttons_layout.addWidget(
            self.save_configuration_button
        )
        preset_buttons_layout.addWidget(
            self.load_configuration_button
        )

        preset_layout.addWidget(
            preset_description
        )
        preset_layout.addLayout(
            preset_buttons_layout
        )

        preset_group.setLayout(preset_layout)

        action_layout = QHBoxLayout()
        action_layout.addWidget(
            self.defaults_button
        )
        action_layout.addStretch()
        action_layout.addWidget(
            self.button_box
        )

        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(
            18,
            18,
            18,
            18,
        )
        main_layout.setSpacing(14)
        main_layout.addWidget(
            parameters_group
        )
        main_layout.addWidget(
            preset_group
        )
        main_layout.addLayout(
            action_layout
        )

        self.setLayout(main_layout)

    def _connect_signals(self) -> None:
        self.defaults_button.clicked.connect(
            self.restore_defaults
        )
        self.save_configuration_button.clicked.connect(
            self.save_current_configuration
        )
        self.load_configuration_button.clicked.connect(
            self.load_saved_configuration
        )
        self.button_box.accepted.connect(
            self.accept
        )
        self.button_box.rejected.connect(
            self.reject
        )

    def _apply_styles(self) -> None:
        self.setStyleSheet(
            """
            QDialog {
                background-color: #ffffff;
                color: #202124;
                font-family: "Segoe UI";
                font-size: 13px;
            }
            QDialog > QWidget {
                background-color: #ffffff;
                color: #202124;
            }
            
            QWidget {
                color: #202124;
            }

            QLabel {
                color: #202124;
            }

            QLabel#fieldLabel {
                color: #263238;
                font-weight: 600;
            }

            QLabel#presetDescription {
                color: #546e7a;
                background-color: #f7f9fa;
                border: 1px solid #e1e6ea;
                border-radius: 6px;
                padding: 9px;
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
                color: #263238;
                background-color: #f3f5f7;
            }

            QSpinBox,
            QDoubleSpinBox {
                min-height: 36px;
                padding: 2px 10px;
                color: #202124;
                background-color: #ffffff;
                border: 1px solid #b7c2ca;
                border-radius: 7px;
                selection-background-color: #00946b;
                selection-color: #ffffff;
            }

            QSpinBox:focus,
            QDoubleSpinBox:focus {
                border: 2px solid #00946b;
            }

            QSpinBox:disabled,
            QDoubleSpinBox:disabled {
                color: #8b959a;
                background-color: #eceff1;
                border-color: #d5dadd;
            }

            QSpinBox::up-button,
            QDoubleSpinBox::up-button {
                subcontrol-origin: border;
                subcontrol-position: top right;
                width: 24px;
                border-left: 1px solid #d0d7dc;
                border-bottom: 1px solid #d0d7dc;
                background-color: #eef2f4;
            }

            QSpinBox::down-button,
            QDoubleSpinBox::down-button {
                subcontrol-origin: border;
                subcontrol-position: bottom right;
                width: 24px;
                border-left: 1px solid #d0d7dc;
                background-color: #eef2f4;
            }

            QPushButton {
                min-height: 36px;
                padding: 6px 14px;
                color: #202124;
                background-color: #ffffff;
                border: 1px solid #b7c2ca;
                border-radius: 7px;
                font-weight: 600;
            }

            QPushButton:hover {
                background-color: #edf3f6;
                border-color: #90a4ae;
            }

            QPushButton:pressed {
                background-color: #dfe8ec;
            }

            QPushButton#saveButton,
            QPushButton#loadButton {
                color: #006b4b;
                border-color: #00946b;
            }

            QPushButton#defaultsButton {
                color: #455a64;
            }

            QPushButton#okButton {
                color: #ffffff;
                background-color: #008f64;
                border: none;
                min-width: 86px;
            }

            QPushButton#okButton:hover {
                background-color: #007b56;
            }

            QPushButton#cancelButton {
                min-width: 86px;
            }

            QDialogButtonBox {
                background-color: transparent;
            }

            QMessageBox {
                background-color: #f3f5f7;
                color: #202124;
            }

            QMessageBox QLabel {
                color: #202124;
            }

            QMessageBox QPushButton {
                color: #202124;
                background-color: #ffffff;
            }
            """
        )

    # ------------------------------------------------------------------
    # Configuration actions
    # ------------------------------------------------------------------

    def set_configuration_fields(
        self,
        configuration: MeasurementConfiguration,
    ) -> None:
        """Display a configuration in the dialog fields."""

        self.electrode_input.setValue(
            configuration.n_el
        )
        self.burst_count_input.setValue(
            configuration.burst_count
        )
        self.exc_freq_input.setValue(
            configuration.exc_freq / 1000.0
        )
        self.framerate_input.setValue(
            configuration.framerate
        )
        self.amplitude_input.setValue(
            configuration.amplitude_ma
        )
        if isinstance(
            configuration.inj_skip,
            list,
        ):
            inj_skip_text = ", ".join(
                str(value)
                for value
                in configuration.inj_skip
            )
        else:
            inj_skip_text = str(
                configuration.inj_skip
            )

        self.injection_skip_input.setText(
            inj_skip_text
        )
        self.gain_input.setValue(
            configuration.gain
        )
        self.adc_range_input.setValue(
            configuration.adc_range
        )

    def restore_defaults(self) -> None:
        self.set_configuration_fields(
            MeasurementConfiguration()
        )

    def save_current_configuration(self) -> None:
        """Save the values currently shown in the dialog."""

        default_path = (
            self.configuration_folder
            / "measurement_configuration.json"
        )

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save measurement configuration",
            str(default_path),
            "JSON configuration (*.json)",
        )

        if not file_path:
            return

        output_path = Path(file_path)

        if output_path.suffix.lower() != ".json":
            output_path = output_path.with_suffix(
                ".json"
            )

        try:
            configuration = self.get_configuration()

            save_configuration(
                output_path,
                configuration,
            )

        except Exception as error:
            QMessageBox.critical(
                self,
                "Configuration saving error",
                str(error),
            )
            return

        self.configuration_folder = output_path.parent

        QMessageBox.information(
            self,
            "Configuration saved",
            (
                "The configuration was saved successfully.\n\n"
                f"{output_path}"
            ),
        )

    def load_saved_configuration(self) -> None:
        """Load configuration values into the dialog fields."""

        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Load measurement configuration",
            str(self.configuration_folder),
            "JSON configuration (*.json)",
        )

        if not file_path:
            return

        input_path = Path(file_path)

        try:
            configuration = load_configuration(
                input_path
            )

        except Exception as error:
            QMessageBox.critical(
                self,
                "Configuration loading error",
                str(error),
            )
            return

        self.set_configuration_fields(
            configuration
        )
        self.configuration_folder = input_path.parent

        QMessageBox.information(
            self,
            "Configuration loaded",
            (
                "The configuration was loaded into the dialog.\n\n"
                "Press OK to apply it."
            ),
        )

    def get_configuration(
        self,
    ) -> MeasurementConfiguration:
        
        inj_skip_text = (
            self.injection_skip_input
            .text()
            .strip()
        )
        
        if not inj_skip_text:
            raise ValueError(
                "Enter at least one injection skip value."
            )
        
        try:
            inj_skip_values = [
                int(value.strip())
                for value in inj_skip_text.split(",")
                if value.strip()
            ]
        except ValueError as error:
            raise ValueError(
                "Injection skip must contain integers "
                "separated by commas.\n\n"
                "Example: 0, 1, 2, 4, 8"
            ) from error
        
        if len(inj_skip_values) == 1:
            inj_skip = inj_skip_values[0]
        else:
            inj_skip = inj_skip_values
        return MeasurementConfiguration(
            n_el=self.electrode_input.value(),
            burst_count=self.burst_count_input.value(),
            exc_freq=int(
                round(
                    self.exc_freq_input.value()
                    * 1000.0
                )
            ),
            framerate=self.framerate_input.value(),
            amplitude_ma=self.amplitude_input.value(),
            inj_skip=inj_skip,
            gain=self.gain_input.value(),
            adc_range=self.adc_range_input.value(),
        )


if __name__ == "__main__":
    import sys

    from PySide6.QtWidgets import QApplication

    application = QApplication.instance()

    if application is None:
        application = QApplication(sys.argv)

    test_config = MeasurementConfiguration()
    dialog = ConfigurationDialog(test_config)

    result = dialog.exec()

    if result == QDialog.DialogCode.Accepted:
        new_config = dialog.get_configuration()
        print(new_config)
        print("Frequency in Hz:", new_config.exc_freq)
        print(
            "Frequency in kHz:",
            new_config.exc_freq / 1000.0,
        )