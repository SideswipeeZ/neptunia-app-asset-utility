#!/usr/bin/env python3
"""
Neptunia Unified Asset Decryption Utility

An all-in-one tool for decrypting and extracting game assets across multiple formats:
- HashCode Scrambler: LCG-based file scrambling/unscrambling
- KOG Archives: CRC32-based XOR decryption and extraction
- XOR Footer: 9-byte footer scheme decryption

Usage:
  HyperDimension Neptunia: The App Android (1.1.6-1.1.9):
  python neptunia_unified_tools.py hashcode scramble <input> [output] [options]
  python neptunia_unified_tools.py hashcode unscramble <input> [output] [options]
  python neptunia_unified_tools.py hashcode scramble-folder <input> <output> [options]
  python neptunia_unified_tools.py hashcode unscramble-folder <input> <output> [options]

  HyperDimension Neptunia: The App iOS (1.0.1):
  python neptunia_unified_tools.py kog extract <file.kog> [output_dir]

  Neptunia and Friends(iOS)/Manichi App (Android) (iOS & Android):
  python neptunia_unified_tools.py xor decrypt <input> <output> [--strict] [--overwrite]

For detailed help on any command:
  python neptunia_unified_tools.py hashcode --help
  python neptunia_unified_tools.py kog --help
  python neptunia_unified_tools.py xor --help
"""

import argparse
import struct
import sys
from pathlib import Path
from typing import Tuple, Optional, Dict, Any


# ============================================================================
# HASHCODE SCRAMBLER (LCG-based)
# ============================================================================

class HashCodeScrambler:
    """LCG-based file scrambling utility with Java-style hashcode key generation."""

    DEFAULT_PACKAGE = "jp.co.ideaf.neptune.nepkamijigenapp"

    def __init__(self, package_name: str = None, key: Optional[int] = None, verbose: bool = False):
        self.package_name = package_name or self.DEFAULT_PACKAGE
        if key is None:
            self.key = self.java_hashcode(self.package_name)
        else:
            self.key = int(key)
        self.verbose = verbose

    @staticmethod
    def java_hashcode(s: str) -> int:
        """Calculate Java-style hashCode for a string."""
        h = 0
        for c in s:
            h = (31 * h + ord(c)) & 0xFFFFFFFF
        if h >= 0x80000000:
            h -= 0x100000000
        return h

    @staticmethod
    def _lcg_step(key: int) -> int:
        """Perform LCG step and return 16-bit next key."""
        key_u = key & 0xFFFFFFFF
        next_u = ((2531011 + 214013 * key_u) & 0xFFFFFFFFFFFFFFFF) >> 16
        return next_u & 0xFFFF

    def scramble_bytes(self, data: bytes, key: Optional[int] = None) -> Tuple[bytes, int]:
        """Scramble bytes with LCG algorithm."""
        if key is None:
            key = self.key
        key = key & 0xFFFFFFFF
        result = bytearray()

        for b in data:
            key = self._lcg_step(key)
            result.append((b ^ key) & 0xFF)

        return bytes(result), key

    def scramble_file(self, input_path: Path, output_path: Path, key: Optional[int] = None) -> None:
        """Scramble a file with header and length."""
        if key is None:
            key = self.key

        if self.verbose:
            print(f"[scramble] {input_path} -> {output_path}")

        data = input_path.read_bytes()
        data_length = len(data)
        header_bytes = struct.pack(">H", 256)
        length_bytes = struct.pack(">Q", data_length)

        scrambled_header, key = self.scramble_bytes(header_bytes, key)
        scrambled_length, key = self.scramble_bytes(length_bytes, key)
        scrambled_data, key = self.scramble_bytes(data, key)

        output_path.write_bytes(scrambled_header + scrambled_length + scrambled_data)

    def unscramble_file(self, input_path: Path, output_path: Path, key: Optional[int] = None) -> bool:
        """Unscramble a file. Returns True on success."""
        if key is None:
            key = self.key

        if self.verbose:
            print(f"[unscramble] {input_path} -> {output_path}")

        data = input_path.read_bytes()
        if len(data) < 10:
            print(f"Warning: File too short - {input_path}")
            return False

        header_bytes = data[:2]
        unscrambled_header, key = self.scramble_bytes(header_bytes, key)
        header = struct.unpack(">H", unscrambled_header)[0]

        if header != 256:
            print(f"Warning: Invalid header {header} - {input_path}")
            return False

        length_bytes = data[2:10]
        unscrambled_length, key = self.scramble_bytes(length_bytes, key)

        data_bytes = data[10:]
        unscrambled_data, key = self.scramble_bytes(data_bytes, key)

        output_path.write_bytes(unscrambled_data)
        return True

    def process_folder(self, input_folder: Path, output_folder: Path,
                       mode: str, recursive: bool = True) -> Dict[str, int]:
        """Process all files in a folder."""
        output_folder.mkdir(parents=True, exist_ok=True)

        if recursive:
            files = [f for f in input_folder.rglob("*") if f.is_file()]
        else:
            files = [f for f in input_folder.glob("*") if f.is_file()]

        processed = skipped = errors = 0

        for file_path in files:
            relative_path = file_path.relative_to(input_folder)
            out_file = output_folder / relative_path
            out_file.parent.mkdir(parents=True, exist_ok=True)

            try:
                print(f"{'Scrambling' if mode == 'scramble' else 'Unscrambling'}: {relative_path}")
                if mode == "scramble":
                    self.scramble_file(file_path, out_file)
                    processed += 1
                else:
                    if self.unscramble_file(file_path, out_file):
                        processed += 1
                    else:
                        skipped += 1
            except Exception as e:
                print(f"Error processing {relative_path}: {e}")
                errors += 1

        return {"processed": processed, "skipped": skipped, "errors": errors}


# ============================================================================
# KOG EXTRACTOR (CRC32-based XOR)
# ============================================================================

class KOGExtractor:
    """KOG archive extractor with CRC32-based decryption."""

    FILE_EXTENSIONS: Dict[int, str] = {
        0x00: "png", 0x01: "caf", 0x02: "plist", 0x03: "mtn",
        0x04: "moc", 0x05: "csv", 0x06: "caf", 0x07: "jpg",
    }

    FILE_HEADERS: Dict[int, bytes] = {
        0x00: b'\x89PNG\r\n\x1a\n',
        0x01: b'FORM',
        0x04: b'moc',
        0x06: b'caff',
        0x07: b'\xff\xd8',
    }

    def __init__(self, kog_path: Path, output_dir: Path = None):
        self.kog_path = kog_path

        if output_dir is None:
            kog_name = kog_path.stem
            self.output_dir = kog_path.parent / kog_name
        else:
            self.output_dir = output_dir

        self.crc_table = self._build_crc32_table()
        self._validate_kog_format()

    @staticmethod
    def _build_crc32_table() -> list:
        """Build CRC32 lookup table."""
        table = []
        for i in range(256):
            crc = i
            for _ in range(8):
                if crc & 1:
                    crc = (crc >> 1) ^ 0xEDB88320
                else:
                    crc >>= 1
            table.append(crc)
        return table

    def _validate_kog_format(self) -> None:
        """Validate KOG file format."""
        file_size = self.kog_path.stat().st_size

        if file_size < 11:
            raise ValueError(f"File too small: {file_size} bytes")

        data = self.kog_path.read_bytes()[:11]

        count_buffer = bytearray(data[3:7])
        self._decrypt_buffer(count_buffer, 3)
        file_count = struct.unpack("<I", count_buffer)[0]

        size_buffer = bytearray(data[7:11])
        self._decrypt_buffer(size_buffer, 7)
        table_size = struct.unpack("<I", size_buffer)[0]

        if file_count == 0 or file_count > 100000:
            raise ValueError(f"Invalid file count: {file_count}")
        if table_size == 0 or table_size > file_size:
            raise ValueError(f"Invalid table size: {table_size}")

    def _decrypt_buffer(self, buffer: bytearray, seed: int) -> None:
        """Decrypt buffer in-place using CRC table."""
        idx = seed + 0x14
        for i in range(len(buffer)):
            buffer[i] ^= self.crc_table[idx & 0xFF] & 0xFF
            idx += 1

    def _restore_file_header(self, payload: bytearray, file_type: int) -> Tuple[bytearray, int]:
        """Restore proper file format header."""
        if file_type not in self.FILE_HEADERS:
            return payload, 0

        header = self.FILE_HEADERS[file_type]
        header_size = len(header)
        payload[:header_size] = header
        return payload, header_size

    @staticmethod
    def _remove_obfuscation(payload: bytearray, header_size: int) -> bytearray:
        """Remove obfuscation bytes (every 100th byte)."""
        if len(payload) <= header_size:
            return payload

        result = bytearray(payload[:header_size])
        data_after_header = payload[header_size:]

        for i, byte in enumerate(data_after_header):
            if i % 100 != 0:
                result.append(byte)

        return result

    def extract(self, verbose: bool = True) -> int:
        """Extract all files from KOG archive."""
        self.output_dir.mkdir(parents=True, exist_ok=True)

        if verbose:
            print(f"📦 Parsing KOG file: {self.kog_path}")

        data = bytearray(self.kog_path.read_bytes())

        # Decrypt file count
        count_buffer = bytearray(data[3:7])
        self._decrypt_buffer(count_buffer, 3)
        file_count = struct.unpack("<I", count_buffer)[0]

        # Decrypt table size
        size_buffer = bytearray(data[7:11])
        self._decrypt_buffer(size_buffer, 7)
        table_size = struct.unpack("<I", size_buffer)[0]

        # Decrypt file table
        table_offset = 11
        table = bytearray(data[table_offset:table_offset + table_size])
        self._decrypt_buffer(table, table_offset)

        if verbose:
            print(f"📄 Found {file_count} files\n")

        # Extract files
        offset = 0
        for i in range(file_count):
            # Read filename
            name_length = struct.unpack_from("<I", table, offset)[0]
            offset += 4
            filename = table[offset:offset + name_length].decode("utf-8", errors="ignore")
            offset += name_length

            # Read file type
            file_type = table[offset]
            offset += 1

            # Read data location
            data_offset = struct.unpack_from("<I", table, offset)[0]
            data_size = struct.unpack_from("<I", table, offset + 4)[0]
            offset += 8

            # Extract and decrypt
            payload = bytearray(data[data_offset:data_offset + data_size])
            self._decrypt_buffer(payload, data_offset)
            payload, header_size = self._restore_file_header(payload, file_type)
            payload = self._remove_obfuscation(payload, header_size)

            # Write file
            extension = self.FILE_EXTENSIONS.get(file_type, "bin")
            output_path = self.output_dir / f"{filename}.{extension}"
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_bytes(payload)

            if verbose:
                print(f"[{i + 1}/{file_count}] Extracted: {output_path} "
                      f"({len(payload)} bytes, type: 0x{file_type:02x})")

        if verbose:
            print(f"\n✅ Extraction complete: {self.output_dir}")

        return file_count


# ============================================================================
# XOR FOOTER DECRYPTOR (9-byte footer scheme)
# ============================================================================

class XORFooterDecryptor:
    """Decryptor for files using 9-byte XOR footer scheme."""

    FOOTER_SIZE = 9
    EXTENSION_SIZE = 8

    MAGICS = [
        (b"\x89PNG\r\n\x1a\n", ".png", 0),
        (b"\xff\xd8\xff", ".jpg", 0),
        (b"GIF87a", ".gif", 0),
        (b"GIF89a", ".gif", 0),
        (b"RIFF", ".wav", 0),
        (b"OggS", ".ogg", 0),
        (b"ID3", ".mp3", 0),
        (b"\xff\xfb", ".mp3", 0),
        (b"PK\x03\x04", ".zip", 0),
        (b"%PDF-", ".pdf", 0),
        (b"bplist00", ".plist", 0),
        (b"caff", ".caf", 0),
        (b"fLaC", ".flac", 0),
        (b"ftyp", ".mp4", 4),
        (b"{", ".json", 0),
        (b"[", ".json", 0),
    ]

    def __init__(self, overwrite: bool = False, quiet: bool = False, strict: bool = False):
        self.overwrite = overwrite
        self.quiet = quiet
        self.strict = strict

    @staticmethod
    def xor_decrypt_bytes(payload: bytes, key: int) -> bytes:
        """XOR decrypt bytes with single-byte key."""
        return bytes([b ^ key for b in payload])

    def detect_magic(self, data: bytes) -> Optional[Tuple[str, int]]:
        """Detect file type from magic bytes."""
        for sig, ext, offset in self.MAGICS:
            if len(data) >= offset + len(sig) and data[offset:offset + len(sig)] == sig:
                if sig == b"RIFF" and len(data) >= 12:
                    if data[8:12] == b"WEBP":
                        return ".webp", 0
                    if data[8:12] in (b"WAVE", b"wav "):
                        return ".wav", 0
                return ext, offset
        return None

    def extract_extension(self, footer_ext_bytes: bytes, key: int) -> str:
        """Decrypt and extract extension from footer."""
        decrypted = self.xor_decrypt_bytes(footer_ext_bytes, key)
        ext_str = decrypted.rstrip(b'\x00').decode('ascii', errors='ignore').strip()
        if ext_str and not ext_str.startswith('.'):
            ext_str = '.' + ext_str
        return ext_str.lower() if ext_str else '.bin'

    def decrypt_file_bytes(self, data: bytes) -> Optional[Dict[str, Any]]:
        """Decrypt bytes using 9-byte footer scheme."""
        if len(data) < self.FOOTER_SIZE:
            return None

        footer = data[-self.FOOTER_SIZE:]
        payload_encrypted = data[:-self.FOOTER_SIZE]
        key = footer[-1]
        ext_bytes = footer[:self.EXTENSION_SIZE]
        extension = self.extract_extension(ext_bytes, key)
        payload = self.xor_decrypt_bytes(payload_encrypted, key)
        detected = self.detect_magic(payload)
        detected_ext = detected[0] if detected else None

        return {
            'payload': payload,
            'extension': extension,
            'detected_ext': detected_ext,
            'key': key,
            'footer': footer
        }

    def process_file(self, infile: Path, out_root: Path, orig_root: Path) -> Dict[str, Any]:
        """Process a single .bin file."""
        try:
            data = infile.read_bytes()
        except Exception as e:
            return {'ok': False, 'reason': 'read-error', 'infile': infile, 'error': str(e)}

        result = self.decrypt_file_bytes(data)
        if result is None:
            return {'ok': False, 'reason': 'too-small', 'infile': infile}

        payload = result['payload']
        extension = result['extension']
        key = result['key']
        footer = result['footer']
        detected_ext = result.get('detected_ext')

        try:
            rel = infile.relative_to(orig_root)
        except Exception:
            rel = Path(infile.name)

        out_parent = out_root / rel.parent
        out_parent.mkdir(parents=True, exist_ok=True)

        out_name = f"{infile.stem}{extension}"
        out_path = out_parent / out_name

        ext_match = False
        if self.strict:
            if detected_ext is not None:
                ext_match = (detected_ext.lower() == extension.lower())

            if not ext_match:
                return {
                    'ok': False,
                    'reason': 'extension-mismatch',
                    'infile': infile,
                    'footer_ext': extension,
                    'detected_ext': detected_ext,
                    'footer': footer
                }

        if out_path.exists() and not self.overwrite:
            return {'ok': False, 'reason': 'exists', 'infile': infile, 'out': out_path}

        try:
            out_path.write_bytes(payload)
        except Exception as e:
            return {'ok': False, 'reason': 'write-error', 'infile': infile, 'error': str(e)}

        return {
            'ok': True,
            'infile': infile,
            'out': out_path,
            'key': key,
            'ext': extension,
            'footer': footer,
            'footer_ext': extension,
            'detected_ext': detected_ext,
            'ext_match': ext_match,
            'size': len(payload)
        }

    def run(self, inpath: Path, outdir: Path) -> Dict[str, int]:
        """Run decryptor on input path."""
        outdir.mkdir(parents=True, exist_ok=True)

        if inpath.is_file():
            files = [inpath]
            orig_root = inpath.parent
        elif inpath.is_dir():
            files = [p for p in inpath.rglob('*.bin') if p.is_file()]
            orig_root = inpath
        else:
            raise FileNotFoundError(f"Input does not exist: {inpath}")

        if not files:
            if not self.quiet:
                print("No .bin files found")
            return {'processed': 0, 'success': 0, 'skipped_exists': 0,
                    'too_small': 0, 'ext_mismatch': 0, 'errors': 0}

        summary = {'processed': 0, 'success': 0, 'skipped_exists': 0,
                   'too_small': 0, 'ext_mismatch': 0, 'errors': 0}

        for f in files:
            if not self.quiet:
                print(f'Processing {f}')

            res = self.process_file(f, outdir, orig_root)
            summary['processed'] += 1

            if res.get('ok'):
                summary['success'] += 1
                if not self.quiet:
                    print(f"  ✓ Decrypted to {res['out']}")
                    print(f"    Key: 0x{res['key']:02x} ({res['key']})")
                    footer_hex = ' '.join(f"{b:02x}" for b in res.get('footer', b''))
                    print(f"    Footer: {footer_hex}")
                    print(f"    Size: {res['size']:,} bytes")
            else:
                reason = res.get('reason')
                if reason == 'exists':
                    summary['skipped_exists'] += 1
                elif reason == 'too-small':
                    summary['too_small'] += 1
                elif reason == 'extension-mismatch':
                    summary['ext_mismatch'] += 1
                else:
                    summary['errors'] += 1

                if not self.quiet:
                    print(f"  ✗ {reason}: {res.get('error', '')}")

        if not self.quiet:
            print('\n' + '=' * 60)
            print(f"Processed: {summary['processed']:>6} | Success: {summary['success']:>6}")
            print(f"Skipped:   {summary['skipped_exists']:>6} | Errors:  {summary['errors']:>6}")
            print('=' * 60)

        return summary


# ============================================================================
# COMMAND-LINE INTERFACE
# ============================================================================

def cmd_hashcode(args):
    """Handle HashCode Scrambler commands."""
    scrambler = HashCodeScrambler(
        package_name=args.package_name,
        key=args.key,
        verbose=args.verbose
    )

    print(f"Using key: {scrambler.key}\n")

    mode = args.hashcode_command
    inp = Path(args.input)
    out = Path(args.output) if args.output else None

    if mode == "scramble":
        out = out or Path(str(inp) + ".scr")
        print(f"Scrambling {inp} -> {out}")
        scrambler.scramble_file(inp, out)
        print("Done!")

    elif mode == "unscramble":
        out = out or Path(str(inp) + ".unscr")
        print(f"Unscrambling {inp} -> {out}")
        if scrambler.unscramble_file(inp, out):
            print("Done!")
        else:
            print("Failed!")
            return 1

    elif mode in ("scramble-folder", "unscramble-folder"):
        if not out:
            print("Error: Output folder required")
            return 2

        recursive = not args.flat
        folder_mode = "scramble" if mode == "scramble-folder" else "unscramble"

        print(f"{'Scrambling' if folder_mode == 'scramble' else 'Unscrambling'} "
              f"folder ({'recursive' if recursive else 'flat'}): {inp} -> {out}\n")

        summary = scrambler.process_folder(inp, out, folder_mode, recursive)

        print("\nDone!")
        print(f"Processed: {summary['processed']} | Skipped: {summary['skipped']} | "
              f"Errors: {summary['errors']}")

    return 0


def cmd_kog(args):
    """Handle KOG extractor commands."""
    kog_path = Path(args.kog_file)
    output_dir = Path(args.output) if args.output else None

    try:
        extractor = KOGExtractor(kog_path, output_dir)
        extractor.extract(verbose=not args.quiet)
        return 0
    except Exception as e:
        print(f"Error: {e}")
        return 1


def cmd_xor(args):
    """Handle XOR Footer decryptor commands."""
    decryptor = XORFooterDecryptor(
        overwrite=args.overwrite,
        quiet=args.quiet,
        strict=args.strict
    )

    try:
        summary = decryptor.run(Path(args.input), Path(args.output))
        if summary['errors'] > 0 or summary['success'] == 0:
            return 1
        return 0
    except Exception as e:
        print(f"Error: {e}")
        return 1


def main():
    """Main entry point with subcommand parsing."""
    parser = argparse.ArgumentParser(
        description="Neptunia Unified Asset Decryption Utility",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )

    subparsers = parser.add_subparsers(dest='tool', help='Tool to use')

    # HashCode Scrambler
    hashcode = subparsers.add_parser('hashcode', help='HashCode Scrambler (LCG-based)')
    hashcode.add_argument('hashcode_command',
                          choices=['scramble', 'unscramble', 'scramble-folder', 'unscramble-folder'],
                          help='Operation to perform')
    hashcode.add_argument('input', help='Input file or folder')
    hashcode.add_argument('output', nargs='?', help='Output file or folder')
    hashcode.add_argument('--package-name', help='Package name for key derivation')
    hashcode.add_argument('--key', type=int, help='Explicit key (overrides package-name)')
    hashcode.add_argument('--flat', action='store_true', help='Non-recursive folder processing')
    hashcode.add_argument('--verbose', '-v', action='store_true', help='Verbose output')

    # KOG Extractor
    kog = subparsers.add_parser('kog', help='KOG Archive Extractor (CRC32-based)')
    kog.add_argument('kog_command', choices=['extract'], help='Operation to perform')
    kog.add_argument('kog_file', help='KOG file to extract')
    kog.add_argument('output', nargs='?', help='Output directory (default: <kogname>)')
    kog.add_argument('--quiet', '-q', action='store_true', help='Minimal output')

    # XOR Footer Decryptor
    xor = subparsers.add_parser('xor', help='XOR Footer Decryptor (9-byte footer)')
    xor.add_argument('xor_command', choices=['decrypt'], help='Operation to perform')
    xor.add_argument('input', help='Input file or directory')
    xor.add_argument('output', help='Output directory')
    xor.add_argument('--strict', action='store_true',
                     help='Only accept files where footer matches detected magic')
    xor.add_argument('--overwrite', action='store_true', help='Overwrite existing files')
    xor.add_argument('--quiet', '-q', action='store_true', help='Minimal output')

    args = parser.parse_args()

    if not args.tool:
        parser.print_help()
        return 0

    try:
        if args.tool == 'hashcode':
            return cmd_hashcode(args)
        elif args.tool == 'kog':
            return cmd_kog(args)
        elif args.tool == 'xor':
            return cmd_xor(args)
    except KeyboardInterrupt:
        print("\n\nOperation cancelled by user")
        return 130
    except Exception as e:
        print(f"Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
