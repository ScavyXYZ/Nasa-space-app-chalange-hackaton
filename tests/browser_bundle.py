"""Build browser fixtures through esbuild's cross-platform JavaScript API."""
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def bundle_fixture(entry, output):
    # bin/esbuild is a JS shim on Windows but an ELF executable on Linux.
    # Let the JS API locate and launch the appropriate native binary.
    options = {"entryPoints": [str(entry)], "bundle": True, "format": "iife",
               "outfile": str(output), "define": {"import.meta.env": '{"VITE_API_BASE_URL":""}'}}
    try:
        subprocess.run(["node", "-e",
                        "require('./frontend/node_modules/esbuild').buildSync(JSON.parse(process.argv[1]))",
                        json.dumps(options)], cwd=ROOT, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as error:
        raise RuntimeError(f"Could not bundle {entry}:\n{error.stderr or error.stdout}") from error
