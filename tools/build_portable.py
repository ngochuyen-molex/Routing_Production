"""Build and stage a credential-free Windows distribution from an explicit allowlist."""
import importlib.metadata
import hashlib
import json
from pathlib import Path
import platform
import shutil
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]


def main():
    if sys.platform != "win32":
        raise SystemExit("Build this SAP GUI application on Windows.")
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
                    "--distpath", str(ROOT / "dist"), "--workpath", str(ROOT / "build"),
                    str(ROOT / "tools" / "routing.spec")], cwd=ROOT, check=True)
    package = ROOT / "dist" / "routing"
    if not (package / "routing.exe").is_file():
        raise SystemExit("Build dist/routing/routing.exe before staging.")
    # Do not copy the working tree or local settings into the distribution.
    for relative in ("docs/Portable_Setup.md", "docs/Routing_User_Guide.docx"):
        source = ROOT / relative
        if not source.is_file():
            raise SystemExit(f"Required distribution document missing: {source}")
        shutil.copy2(source, package / source.name)
    versions = {dist.metadata["Name"]: dist.version for dist in importlib.metadata.distributions()
                if dist.metadata.get("Name")}
    (package / "build-manifest.json").write_text(json.dumps(
        {"python": sys.version, "platform": platform.platform(), "build_environment": versions},
        indent=2), encoding="utf-8")
    forbidden = {".env", "connections.toml", "config.toml", "routing_template.xlsx",
                 "regrind_input.xlsx"}
    leaked = [str(path) for path in package.rglob("*") if path.name.lower() in forbidden]
    if leaked:
        raise SystemExit(f"Private/unapproved files in distribution: {leaked}")
    subprocess.run([str(package / "routing.exe"), "--portable-self-test"], cwd=package, check=True)
    subprocess.run([str(package / "routing.exe"), "--help"], cwd=package, check=True)
    target = shutil.make_archive(str(ROOT / "dist" / "Routing-Windows"), "zip",
                                 root_dir=ROOT / "dist", base_dir="routing")
    with open(target, "rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    Path(target + ".sha256").write_text(f"{digest}  {Path(target).name}\n", encoding="ascii")
    print(f"Distribution created: {target}")


if __name__ == "__main__":
    main()
