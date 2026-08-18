# -*- coding: utf-8 -*-
"""
Created on Fri Jul 24 11:05:32 2026

@author: Acer
"""
from dataclasses import dataclass
from typing import Union

@dataclass
class MeasurementConfiguration:
    n_el: int = 16
    burst_count: int = 60
    exc_freq: int = 100000
    framerate: float = 2.0
    amplitude_ma: float = 1.0
    inj_skip: Union[int, list[int]] = 0
    gain: int = 1
    adc_range: int = 1

    def __post_init__(self) -> None:
        
        if self.burst_count <= 0:
            raise ValueError(
                "Burst count must be greater than zero."
            )

        if self.exc_freq <= 0:
            raise ValueError(
                "Excitation frequency must be greater than zero."
            )

        if self.framerate <= 0:
            raise ValueError(
                "Frame rate must be greater than zero."
            )

        if self.amplitude_ma <= 0:
            raise ValueError(
                "Amplitude must be greater than zero."
            )

        if isinstance(self.inj_skip, bool):
            raise TypeError("inj_skip must contain integers, not booleans.")

        if isinstance(self.inj_skip, int):
            inj_skip_values = [self.inj_skip]
        
        elif isinstance(self.inj_skip, list):
            inj_skip_values = self.inj_skip
        
        else:
            raise TypeError(
                "inj_skip must be an integer or a list of integers."
            )
        
        
        if len(inj_skip_values) == 0:
            raise ValueError(
                "inj_skip list cannot be empty."
            )


        for inj_skip in inj_skip_values:
        
            if isinstance(inj_skip, bool) or not isinstance(inj_skip, int):
                raise TypeError(
                    "Every inj_skip value must be an integer. "
                    f"Received: {inj_skip!r}"
                )
        
            if inj_skip < 0:
                raise ValueError(
                    "Injection skip cannot be negative. "
                    f"Received: {inj_skip}"
                )

            if inj_skip >= self.n_el - 1:
                raise ValueError(
                    "Injection skip must be smaller than n_el - 1. "
                    f"Received {inj_skip} for {self.n_el} electrodes."
                )

        if len(set(inj_skip_values)) != len(inj_skip_values):
            raise ValueError("inj_skip values must be unique.")

    @property
    def inj_skip_values(self) -> list[int]:
        """Return injection skips in a uniform representation."""
        if isinstance(self.inj_skip, int):
            return [self.inj_skip]
        return list(self.inj_skip)
                    

    @property
    def amplitude_a(self) -> float:
        return self.amplitude_ma / 1000
    
    @property
    def exc_freq_khz(self) -> float:
        return self.exc_freq / 1000.0
