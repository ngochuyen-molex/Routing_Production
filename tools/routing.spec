"""Build on Windows with: python -m PyInstaller --noconfirm tools/routing.spec"""
from pathlib import Path
from PyInstaller.utils.hooks import collect_all, collect_submodules

root = Path(SPECPATH).parent
snow_data, snow_bins, snow_imports = collect_all("snowflake.connector")
analysis = Analysis(
    [str(root / "tools" / "portable_entry.py")],
    pathex=[str(root / "src")],
    binaries=snow_bins,
    datas=snow_data,
    hiddenimports=collect_submodules("routing") + snow_imports + ["win32timezone"],
    excludes=["IPython", "notebook", "jupyterlab", "pytest", "tkinter"],
    noarchive=False,
)
pyz = PYZ(analysis.pure)
exe = EXE(pyz, analysis.scripts, [], exclude_binaries=True, name="routing",
          debug=False, strip=False, upx=False, console=True)
coll = COLLECT(exe, analysis.binaries, analysis.datas, strip=False, upx=False, name="routing")
