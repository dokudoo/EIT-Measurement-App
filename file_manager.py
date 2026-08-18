# -*- coding: utf-8 -*-

from datetime import datetime
from pathlib import Path

import numpy as np
from scipy.io import savemat

from configuration import MeasurementConfiguration


INVALID_WINDOWS_FILENAME_CHARACTERS = (
    '<>:"/\\|?*'
)


def create_default_output_folder() -> Path:
    """
    Create and return the default measurements directory.
    """

    output_folder = (
        Path(__file__).resolve().parent
        / "measurements"
    )

    output_folder.mkdir(
        parents=True,
        exist_ok=True,
    )

    return output_folder


def validate_file_name(
    file_name: str,
) -> str:
    """
    Validate the requested file name and add the MAT extension.
    """

    clean_name = file_name.strip()

    if not clean_name:
        raise ValueError(
            "Enter a file name."
        )

    if any(
        character in clean_name
        for character
        in INVALID_WINDOWS_FILENAME_CHARACTERS
    ):
        raise ValueError(
            "The file name contains an invalid character.\n\n"
            'Do not use: < > : " / \\ | ? *'
        )

    if clean_name in {".", ".."}:
        raise ValueError(
            "Invalid file name."
        )

    if not clean_name.lower().endswith(
        ".mat"
    ):
        clean_name += ".mat"

    return clean_name


def build_output_path(
    output_folder: Path,
    file_name: str,
) -> Path:
    """
    Build an output path with a timestamp prefix.

    Example:
    20260728_115920_measurement.mat
    """

    validated_name = validate_file_name(
        file_name
    )

    output_folder.mkdir(
        parents=True,
        exist_ok=True,
    )

    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S"
    )

    timestamped_name = (
        f"{timestamp}_{validated_name}"
    )

    return output_folder / timestamped_name


def save_measurement(
    file_path: Path,
    data: np.ndarray | dict[int, np.ndarray],
    config: MeasurementConfiguration,
) -> None:
    """
    Save measurement data and configuration metadata.
    """

    if isinstance(data, dict):
        if not data:
            raise ValueError("Measurement data cannot be empty.")
        arrays = {int(skip): np.asarray(values) for skip, values in data.items()}
    else:
        arrays = {config.inj_skip_values[0]: np.asarray(data)}

    for values in arrays.values():
        if values.ndim != 3:
            raise ValueError("Measurement data must have three dimensions.")

    measurement_timestamp = (
        datetime.now()
        .astimezone()
        .isoformat()
    )

    first_data = next(iter(arrays.values()))
    payload = {
            # Preserve the historic variable for existing MATLAB scripts.
            "data": first_data,
            **{
                f"data_inj_skip{skip:02d}": values
                for skip, values in arrays.items()
            },
            "amplitude": config.amplitude_a,
            "amplitude_ma": config.amplitude_ma,
            "n_frames": first_data.shape[0],
            "n_frames_total": sum(values.shape[0] for values in arrays.values()),
            "requested_burst_count": (
                config.burst_count
            ),
            "numOfChannels": config.n_el,
            "n_el": config.n_el,
            "NSkip": config.inj_skip,
            "inj_skip": config.inj_skip,
            "exc_freq": config.exc_freq,
            "framerate": config.framerate,
            "gain": config.gain,
            "adc_range": config.adc_range,
            "measurement_timestamp": (
                measurement_timestamp
            ),
        }

    savemat(
        str(file_path),
        payload,
        do_compression=True,
    )
