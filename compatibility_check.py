"""Check the application runtime without connecting to hardware."""

from importlib import import_module
from inspect import signature


def main() -> None:
    modules = ("numpy", "scipy", "PySide6", "serial", "pyftdi", "sciopy")
    for module_name in modules:
        import_module(module_name)
        print(f"[OK] {module_name}")

    from sciopy import EIT_16_32_64_128, EitMeasurementSetup

    device = EIT_16_32_64_128(16)
    required_methods = (
        "connect_device_HS",
        "disconnect_device",
        "SetMeasurementSetup",
        "StartStopMeasurement",
        "send_message",
        "SoftwareReset",
    )
    missing = [name for name in required_methods if not callable(getattr(device, name, None))]
    if missing:
        raise RuntimeError("Incompatible sciopy API; missing: " + ", ".join(missing))

    parameters = signature(EitMeasurementSetup).parameters
    required_fields = {
        "burst_count", "n_el", "exc_freq", "framerate", "amplitude",
        "inj_skip", "gain", "adc_range",
    }
    missing_fields = sorted(required_fields - parameters.keys())
    if missing_fields:
        raise RuntimeError(
            "Incompatible EitMeasurementSetup; missing: " + ", ".join(missing_fields)
        )

    print("Compatibility check passed.")


if __name__ == "__main__":
    main()
