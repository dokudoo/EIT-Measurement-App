# -*- coding: utf-8 -*-

import json
from dataclasses import asdict
from pathlib import Path

from configuration import MeasurementConfiguration


def create_configuration_folder() -> Path:
    """Create and return the default configuration folder."""

    folder = (
        Path(__file__).resolve().parent
        / "configurations"
    )

    folder.mkdir(
        parents=True,
        exist_ok=True,
    )

    return folder


def save_configuration(
    file_path: Path,
    configuration: MeasurementConfiguration,
) -> None:
    """Save a measurement configuration as JSON."""

    file_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with file_path.open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            asdict(configuration),
            file,
            indent=4,
            ensure_ascii=False,
        )


def load_configuration(
    file_path: Path,
) -> MeasurementConfiguration:
    """Load a measurement configuration from JSON."""

    with file_path.open(
        "r",
        encoding="utf-8",
    ) as file:
        data = json.load(file)

    required_fields = {
        "n_el",
        "burst_count",
        "exc_freq",
        "framerate",
        "amplitude_ma",
        "inj_skip",
        "gain",
        "adc_range",
    }

    missing_fields = (
        required_fields - data.keys()
    )

    if missing_fields:
        missing_text = ", ".join(
            sorted(missing_fields)
        )

        raise ValueError(
            "Configuration file is incomplete.\n\n"
            f"Missing fields: {missing_text}"
        )

    configuration = MeasurementConfiguration(
        n_el=int(data["n_el"]),
        burst_count=int(
            data["burst_count"]
        ),
        exc_freq=int(
            data["exc_freq"]
        ),
        framerate=float(
            data["framerate"]
        ),
        amplitude_ma=float(
            data["amplitude_ma"]
        ),
        inj_skip=int(
            data["inj_skip"]
        ),
        gain=int(data["gain"]),
        adc_range=int(
            data["adc_range"]
        ),
    )

    validate_configuration(
        configuration
    )

    return configuration


def validate_configuration(
    configuration: MeasurementConfiguration,
) -> None:
    """Validate values read from a JSON file."""

    if not 1 <= configuration.n_el <= 32:
        raise ValueError(
            "Number of electrodes must be between 1 and 32."
        )

    if not 1 <= configuration.burst_count <= 255:
        raise ValueError(
            "Burst count must be between 1 and 255."
        )

    if configuration.exc_freq <= 0:
        raise ValueError(
            "Excitation frequency must be positive."
        )

    if configuration.framerate <= 0:
        raise ValueError(
            "Frame rate must be positive."
        )

    if configuration.amplitude_ma <= 0:
        raise ValueError(
            "Amplitude must be positive."
        )

    if configuration.inj_skip < 0:
        raise ValueError(
            "Injection skip cannot be negative."
        )

    if configuration.gain < 1:
        raise ValueError(
            "Gain must be at least 1."
        )

    if configuration.adc_range < 1:
        raise ValueError(
            "ADC range must be at least 1."
        )