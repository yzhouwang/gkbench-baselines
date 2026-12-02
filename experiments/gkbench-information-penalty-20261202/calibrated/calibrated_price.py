"""Load the frozen FanPrice operator with one isolated public scale correction."""
import importlib.util
from pathlib import Path
import sys

BETA=0.12203969855314946
SOURCE=Path(__file__).resolve().parents[1]/'fan/fan_price.py'

def module_at(slope):
    name='_isolated_fan_price_'+float(slope).hex().replace('.','_')
    if name in sys.modules:return sys.modules[name]
    spec=importlib.util.spec_from_file_location(name,SOURCE)
    isolated=importlib.util.module_from_spec(spec);sys.modules[name]=isolated
    spec.loader.exec_module(isolated)
    original_scale=isolated.scale
    isolated.scale=lambda obs:float(slope)*original_scale(obs)
    return isolated

FanPriceCalibrated=module_at(BETA).FanPriceOn
