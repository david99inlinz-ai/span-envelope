"""Run the pinned Rust decision loop with the local degree-one adapter."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile

PIN = "b8d950d17706a0f2e4ae788ba3ce011876348311d8bd7838ecec88599e0d4229"
PATCHED = "8957581bcc1ed29263a884fea7e795e0bb49aa35a94d5cd447ee9172929ef1f4"
SOURCE = "solidcore/crates/solidcore-kernel/src/heal/curve_cusps.rs"
BASE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tree", type=Path, help="Disposable directory containing the pinned source")
    parser.add_argument("--windows-gnu", action="store_true",
                        help="Use the installed rustup 1.95.0 Windows GNU toolchain")
    args = parser.parse_args()
    code = (args.tree / SOURCE).read_bytes().replace(b"\r\n", b"\n")
    digest = hashlib.sha256(code).hexdigest()
    if digest not in (PIN, PATCHED):
        raise SystemExit("Expected the pinned file or the supplied patch.")
    patched = digest == PATCHED
    routine = code.splitlines(keepends=True)[1460:1624 + (7 if patched else 0)]
    adapter = (BASE / "linear_adapter.rs").read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(adapter).hexdigest() != "0efefba48bd1ddb4a77ba622e4c80384fde6d0e9816350a70dcfb7042aef3e8d":
        raise SystemExit("Expected the reviewed linear adapter.")
    program = adapter.replace(b"// INSERT_REVIEWED_ROUTINE", b"".join(routine))
    with tempfile.TemporaryDirectory(dir=args.tree.resolve()) as tmp:
        root = Path(tmp)
        env = dict(os.environ, TEMP=tmp, TMP=tmp, TMPDIR=tmp, RUSTUP_NO_UPDATE_CHECK="1")
        compiler = ["rustc"]
        if args.windows_gnu:
            target = "x86_64-pc-windows-gnu"
            tag = "1.95.0-" + target
            tool = Path(subprocess.check_output(["rustup", "which", "--toolchain", tag, "rustc"],
                                               text=True, env=env, timeout=10).strip())
            packages = tool.parent.parent / "lib" / "rustlib" / target / "bin"
            link = packages / "self-contained" / "x86_64-w64-mingw32-gcc.exe"
            if not tool.is_file() or not link.is_file():
                raise SystemExit("Install a working compiler separately.")
            env["PATH"] = str(tool.parent) + os.pathsep + env["PATH"]
            compiler = [str(tool), "-C", "link-self-contained=yes", "-C", "linker=" + str(link)]
        if patched:
            compiler += ["--cfg", "changed"]
        src = root / "check.rs"
        src.write_bytes(program)
        exe = root / ("probe.exe" if os.name == "nt" else "probe")
        subprocess.run([*compiler, "--edition=2021", str(src), "-o", str(exe)],
                       check=True, cwd=root, env=env, timeout=90)
        subprocess.run([str(exe)], cwd=root, env=env, timeout=20, check=True)


if __name__ == "__main__":
    main()
