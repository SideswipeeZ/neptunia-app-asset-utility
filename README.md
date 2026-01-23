# Neptunia Mobile App Asset Utilities

**NOTE**: These tools are intended for research, preservation, compatibility testing and education.
It does not contain or distribute any copyrighted game assets.
It provides tooling only.
See [Disclaimer](#Disclamer) for more info.

**A small collection of pure‑Python utilities for extracting, decrypting and processing assets**

This repository contains tools to work with assets from various releases of **Hyperdimension Neptunia: The App** (Android and iOS builds). The app's storage/obfuscation changed across releases, so this repo unifies several extractor/decryptor utilities:

* **HashCode Scrambler** — LCG-based scramble/unscramble used by early Android releases (Java `hashCode()` seed).
* **KOG Extractor** — custom `.kog` archive reader/decryptor (iOS archives).
* **XOR Footer Decryptor** — decrypts `.bin` files that use a 9‑byte footer (8 bytes: XOR'd extension, 1 byte: XOR key).

---

## Quick summary

* Language: **Python 3** (no external packages required)
* Compatibility: Tested on Python 3.12 (should work on most 3.x versions)
* Licence: **MIT**

---

## Table of contents

1. [Install & Run](#install--run)
2. [Usage](#usage)
3. [Tool reference & examples](#tool-reference--examples)
4. [File variants and what to expect](#file-variants-and-what-to-expect)
5. [Troubleshooting & tips](#troubleshooting--tips)
6. [Contributing](#contributing)
7. [Disclaimer](#Disclamer)
8. [License](#license)


---

## Install & Run
If there is no compiled release for your system in releases tab, you can run the script using the python interpreter.

No packages are required — the scripts are written in pure Python. Clone the repository and run the main script directly with `python3`:

```bash
git clone <repo_url>
cd <repo_folder>
python3 neptunia_unified_tools.py --help
```

Use a modern Python 3 interpreter.

If you rely on virtual environments, create one as usual (`python3 -m venv .venv && source .venv/bin/activate`).

---

## Usage

The repository exposes a single entry script `neptunia_unified_tools.py` with three subtools: `hashcode`, `kog` and `xor`.

Run the top-level help to explore subcommands:

```bash
python3 neptunia_unified_tools.py --help
```

Each subtool also exposes `--help` for more detailed usage information, e.g.: `python3 neptunia_unified_tools.py hashcode --help`.

---

## Tool reference & examples

### 1) HashCode Scrambler (LCG-based)

Used by older Android releases (seed derived from Java `hashCode()` of the package name).

**Common commands**

```bash
# scramble a single file (uses default package name if --package-name not supplied)
python3 neptunia_unified_tools.py hashcode scramble <input_file> [output_file]

# unscramble a single file
python3 neptunia_unified_tools.py hashcode unscramble <input_file> [output_file]

# scramble a folder recursively
python3 neptunia_unified_tools.py hashcode scramble-folder <input_folder> <output_folder>

# unscramble a folder recursively
python3 neptunia_unified_tools.py hashcode unscramble-folder <input_folder> <output_folder>
```

Options:

* `--package-name` — provide an Android package name to derive the key (otherwise a sensible default is used)
* `--key` — supply an explicit numeric key (overrides package-name)
* `--flat` — disable recursion when processing folders
* `--verbose` / `-v` — more verbose output

### 2) KOG Extractor (CRC32-based)

Used by some iOS builds (archive files with the `.kog` extension). The extractor decrypts the internal file table, restores common headers and removes per‑file obfuscation bytes.

**Extract a .kog archive**

```bash
python3 neptunia_unified_tools.py kog extract <file.kog> [output_dir]
```

* If `output_dir` is omitted the extractor writes to a folder next to the `.kog` file named after the archive.
* Use `--quiet` / `-q` to reduce console output.

### 3) XOR Footer Decryptor (9-byte footer scheme)

Many later assets are stored as `.bin` files padded with a 9‑byte footer that contains an XOR key and the (XOR'd) extension. This tool attempts to recover the original bytes and infer the file extension from file magic bytes.

**Decrypt files or folders**

```bash
python3 neptunia_unified_tools.py xor decrypt <input_file_or_folder> <output_dir> [--strict] [--overwrite]
```

Options:

* `--strict` — only accept files where the footer extension matches the detected magic (safer but may skip ambiguous files).
* `--overwrite` — overwrite existing output files.
* `--quiet` / `-q` — minimal console output.

---

## File variants and what to expect

The app changed asset handling across versions. The most important variants are:

* **Early Android (v1.1.6 — v1.1.9)**: files were scrambled with an LCG seeded by the Java `hashCode()` of the package name. Use the `hashcode` tool to (un)scramble.
* **iOS (older builds / English app)**: assets may be packaged in a `.kog` archive. Use the `kog` tool.
* **Latest (Neptunia & Friends / Compile Heart variants)**: most assets are `.bin` files with a 9‑byte footer (8 bytes: XOR'd extension, 1 byte: XOR key). Use the `xor` tool.

Note: Android variants are more numerous; if a particular build fails to decode correctly, try different keys or the `--strict` flag combinations.
If you come across a variant not included please open an Issue or create a PR.
---

## Troubleshooting & tips

* **No external dependencies** — if you run into an `ImportError`, confirm you used `python3` (not `python2`) and that your PATH points to a modern Python 3 interpreter.
* **File too short / invalid header** — some files in the wild are placeholders or truncated downloads. The tools will print warnings and skip them.
* **Strict mode skipping files** — if `--strict` rejects a file but you still want the raw output, run without `--strict` and inspect the output manually.
* **Large extractions** — KOG archives and large asset folders may take time and disk space. Ensure you have enough free space in the output location.
* **Overwriting output** — the `xor` decryptor will not overwrite files by default; use `--overwrite` deliberately.

If you hit an error you can't resolve, open an issue with a short description, sample file (if licensable) and the exact command you ran.

---

## Contributing

Contributions, bug reports and feature requests are welcome. If you submit code changes, please:

1. Fork the repo and create a feature branch.
2. Keep changes focused and well‑documented.
3. Provide examples or test vectors where possible.
4. Open a pull request and describe why the change is needed.

---

## Disclaimer

This software is provided **"as is"**, without warranty of any kind, express or implied. The author(s) and contributor(s) are **not responsible** for any damage, data loss, corruption, legal issues, or other consequences that may arise from the use or misuse of this software.

By using this repository and its tools, you acknowledge and agree that:

* You use the software **entirely at your own risk**.
* The author(s) make **no guarantees** regarding correctness, safety, reliability, or fitness for any particular purpose.
* You are solely responsible for ensuring that your use of the tools complies with applicable laws, licenses, and terms of service.
* The author(s) shall not be held liable for any direct, indirect, incidental, or consequential damages arising from the use of this software.

If you do not agree with these terms, do not use this software.

---

## License

This project is licensed under the **MIT License**. See the `LICENSE` file for full details.
