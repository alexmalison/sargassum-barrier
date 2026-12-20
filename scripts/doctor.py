"""Exercise the numerical tools without downloading data or running a site forecast."""

import argparse
import os
import platform
import shutil
import subprocess
from importlib import import_module
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

SWAN_INPUT = """PROJECT 'CHECK' '01'
MODE STAT TWOD
CGRID REG 0 0 0 1000 1000 10 10 CIRCLE 36 0.05 1.0 25
INPGRID BOTTOM REG 0 0 0 10 10 100 100
READINP BOTTOM 1 'depth.bot' 3 0 FREE
WIND 10 0
POINTS 'mid' 500 500
TABLE 'mid' NOHEADER 'hts' HSIGN
COMPUTE
STOP
"""


def check_swan():
    with TemporaryDirectory(prefix="test-swan-") as name:
        root = Path(name)
        (root / "INPUT").write_text(SWAN_INPUT)
        (root / "depth.bot").write_text((("10 " * 11) + "\n") * 11)
        subprocess.run(["swan"], check=True, capture_output=True, cwd=root, timeout=45)
        if not (root / "norm_end").is_file() or not (root / "hts").is_file():
            raise RuntimeError("SWAN did not finish its synthetic flat-bed run")
        hs = float((root / "hts").read_text().strip())
        if not 0.1 < hs < 0.4:
            raise ValueError(f"Unexpected synthetic significant height {hs} m")
        print("SWAN synthetic flat-bed example passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--ci", action="store_true", help="Only require the headless test environment"
    )
    args = parser.parse_args()
    packages = ["numpy", "scipy", "rasterio", "pyproj", "shapely", "moordyn"]
    tools = ["swan", "gdalinfo", "proj"]
    if not args.ci:
        packages += ["moorpy", "geopandas", "xarray", "netCDF4", "matplotlib"]
        tools += ["jupyter", "blender", "qgis", "qgis_process", "ffmpeg", "ffprobe", "barrier-svg"]
        if platform.system() == "Linux":
            tools += ["freecad", "freecadcmd", "femnet-static", "femnet-dyna", "femnet-phobos"]
    print("Python", platform.python_version(), platform.system(), platform.machine())
    for package in packages:
        import_module(package)
        print(package, version(package))
    for tool in tools:
        if not shutil.which(tool):
            raise FileNotFoundError(f"{tool} is missing. Enter the Nix development shell.")
    print("Available commands", ", ".join(tools))
    check_swan()
    if not args.ci:
        proc = subprocess.run(
            ["qgis_process", "--version"],
            check=True,
            text=True,
            capture_output=True,
            env={**os.environ, "QT_QPA_PLATFORM": "offscreen"},
            timeout=90,
        )
        print((proc.stdout or proc.stderr).strip().splitlines()[0])


if __name__ == "__main__":
    main()
