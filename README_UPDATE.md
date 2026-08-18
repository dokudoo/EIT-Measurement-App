# VORTEX EIT Measurement App — sciopy 1.0 update

This version uses the public `sciopy 1.0` API and supports both a single
`inj_skip` and sequential measurements with several `inj_skip` values.

## Installation in Anaconda Prompt (Windows)

Place the `EIT_Measurement_App` and `sciopy` folders next to each other, then
run these commands from the folder that contains both of them:

```bat
conda env remove -n sciopy
conda env create -f EIT_Measurement_App\environment.yml
conda activate sciopy
python -m pip install -e .\sciopy
python EIT_Measurement_App\compatibility_check.py
python EIT_Measurement_App\main.py
```

If the environment already exists, do not remove it. Update it instead:

```bat
conda env update -n sciopy -f EIT_Measurement_App\environment.yml --prune
conda activate sciopy
python -m pip install -e .\sciopy
```

The compatibility check does not connect to the EIT device. A successful run
ends with `Compatibility check passed.`

## Measurement files

For one injection skip, the MAT file contains the historic `data` variable and
an explicit variable such as `data_inj_skip00`.

For several injection skips, the application performs them sequentially and
saves each result separately, for example `data_inj_skip00`,
`data_inj_skip02`, and `data_inj_skip04`. The `data` variable remains an alias
of the first result so existing MATLAB scripts continue to work.
