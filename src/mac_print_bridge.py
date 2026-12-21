#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Independent PS -> PDF -> CUPS bridge. No order APIs or license handling."""
import argparse
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile

QUEUE = 'SNBC_BTP_L530'

def run(args, timeout=30):
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)

def executable(path):
    p = Path(path).expanduser().resolve()
    if not p.is_file() or not os.access(p, os.X_OK):
        raise ValueError(f'Executable unavailable: {p}')
    return str(p)

def doctor(args):
    rows = {}
    for key, cmd in [
        ('queue', ['/usr/bin/lpstat', '-p', QUEUE]),
        ('options', ['/usr/bin/lpoptions', '-p', QUEUE, '-l']),
        ('ports', ['/usr/sbin/lsof', '-nP', '-iTCP:5000', '-iTCP:18653', '-sTCP:LISTEN']),
    ]:
        r = run(cmd)
        rows[key] = {'exit_code': r.returncode, 'output': (r.stdout+r.stderr).strip()}
    rows['dependencies'] = {x: shutil.which(x) for x in ['wine', 'gs']}
    print(json.dumps(rows, ensure_ascii=False, indent=2))

def bridge(args):
    gs = executable(args.gs)
    if not (36 <= args.width <= 300 and 36 <= args.height <= 500):
        raise ValueError('Invalid media dimensions')
    if args.submit:
        q = run(['/usr/bin/lpstat', '-p', args.printer])
        if q.returncode:
            raise ValueError('CUPS queue unavailable; job not submitted')
    with tempfile.TemporaryDirectory(prefix='mac-label-') as tmp:
        os.chmod(tmp, 0o700)
        ps = Path(tmp)/'job.ps'
        pdf = Path(tmp)/'job.pdf'
        total = 0
        with ps.open('wb') as dest:
            while True:
                block = sys.stdin.buffer.read(65536)
                if not block:
                    break
                total += len(block)
                if total > 32*1024*1024:
                    raise ValueError('Job exceeds 32 MiB limit')
                dest.write(block)
        if total == 0:
            raise ValueError('Empty print job')
        result = run([gs, '-dSAFER', '-dBATCH', '-dNOPAUSE', '-sDEVICE=pdfwrite', '-dAutoRotatePages=/None',
                      f'-sOutputFile={pdf}', str(ps)], timeout=90)
        if result.returncode or not pdf.exists() or not pdf.read_bytes().startswith(b'%PDF-'):
            raise ValueError('PostScript conversion failed; job not submitted')
        if args.rotate == 180:
            if not args.pdf_rotator:
                raise ValueError('180 degree rotation requires --pdf-rotator')
            rotated = Path(tmp)/'rotated.pdf'
            result = run([executable(args.pdf_rotator), str(pdf), str(rotated)])
            if result.returncode or not rotated.is_file():
                raise ValueError('PDF rotation failed; job not submitted')
            pdf = rotated
        if args.submit:
            # Fixed argv, no shell; exact size, no fit-to-page transformation.
            result = run(['/usr/bin/lp', '-d', args.printer, '-t', 'Mac label job',
                          '-o', f'media=Custom.{args.width}x{args.height}mm',
                          '-o', 'print-scaling=none', '-o', 'orientation-requested=3', str(pdf)])
            if result.returncode:
                raise ValueError('CUPS rejected submission')
            print(result.stdout.strip())
        else:
            if not args.output:
                raise ValueError('Preview requires --output; nothing was printed')
            output = Path(args.output).expanduser().resolve()
            # Do not overwrite existing customer files.
            with output.open('xb') as dest:
                os.chmod(output, 0o600)
                dest.write(pdf.read_bytes())
            print('Preview created; no CUPS job submitted', file=sys.stderr)
            # Never report spooler success for a preview-only operation.
            return 2
    return 0

def scaffold(args):
    """Generate reviewable Wine settings, never import them automatically."""
    root = Path(args.directory).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=False)
    gs = executable(args.gs)
    script = Path(__file__).resolve()
    ppd = root/'label.ppd'
    ppd.write_text('''*PPD-Adobe: "4.3"
*FormatVersion: "4.3"
*FileVersion: "1.0"
*LanguageVersion: English
*LanguageEncoding: ISOLatin1
*PCFileName: "MACLABEL.PPD"
*Manufacturer: "Independent"
*Product: "(Mac Label Bridge)"
*ModelName: "Mac Label Bridge"
*NickName: "Mac Label Bridge"
*PSVersion: "(3010.000) 0"
*LanguageLevel: "3"
*ColorDevice: False
*DefaultColorSpace: Gray
*OpenUI *PageSize/Media Size: PickOne
*DefaultPageSize: Label76x130
*PageSize Label76x130/76 x 130 mm: "<</PageSize[215.433 368.504]>>setpagedevice"
*CloseUI: *PageSize
*DefaultImageableArea: Label76x130
*ImageableArea Label76x130: "0 0 215.433 368.504"
*DefaultPaperDimension: Label76x130
*PaperDimension Label76x130: "215.433 368.504"
''')
    spool = root/'spool.sh'
    # Fail closed until the owner deliberately enables real output.
    spool.write_text('#!/bin/sh\necho "Bridge not armed: no job printed" >&2\nexit 1\n')
    spool.chmod(0o700)
    def regstr(s):
        return str(s).replace('\\', '\\\\').replace('"', '\\"')
    registry = ('Windows Registry Editor Version 5.00\n\n'
                '[HKEY_CURRENT_USER\\Software\\Wine\\Printing\\PPD Files]\n'
                f'"{QUEUE}"="{regstr(ppd)}"\n\n'
                '[HKEY_CURRENT_USER\\Software\\Wine\\Printing\\Spooler]\n'
                f'"CUPS:{QUEUE}"="{regstr(chr(124)+chr(34)+str(spool)+chr(34))}"\n')
    (root/'printing.reg').write_text(registry)
    cmd = [sys.executable, str(script), 'bridge', '--gs', gs, '--printer', QUEUE,
           '--width', '76', '--height', '130', '--submit']
    (root/'REVIEW.txt').write_text(
        'Not installed. No Wine prefix has been changed.\n'
        'Spooler deliberately exits with failure until printing is authorized.\n'
        '76 x 130 mm is a sample; confirm physical stock before enabling.\n'
        'Proposed spooler command after validation:\n'+shlex.join(cmd)+'\n'
        'Import printing.reg only into a NEW independent Wine prefix.\n'
        'These entries alone do not create a Windows printer; Wine printer discovery\n'
        'and the official client must also be configured and verified.\n')
    print(root)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='command', required=True)
    sub.add_parser('doctor').set_defaults(fn=doctor)
    b=sub.add_parser('bridge')
    b.add_argument('--gs', required=True)
    b.add_argument('--printer', default=QUEUE)
    b.add_argument('--width', type=float, default=76)
    b.add_argument('--height', type=float, default=130)
    b.add_argument('--submit', action='store_true')
    b.add_argument('--rotate', type=int, choices=[0, 180], default=0)
    b.add_argument('--pdf-rotator')
    b.add_argument('--output')
    b.set_defaults(fn=bridge)
    s=sub.add_parser('scaffold')
    s.add_argument('--directory', required=True)
    s.add_argument('--gs', required=True)
    s.set_defaults(fn=scaffold)
    args=p.parse_args()
    try:
        return args.fn(args) or 0
    except (ValueError, OSError, subprocess.TimeoutExpired) as e:
        print(str(e), file=sys.stderr)
        return 1

if __name__=='__main__':
    sys.exit(main())
