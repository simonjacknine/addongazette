"""Generate self-contained API v1 providers in an addon's staging directory."""
import hashlib
import html
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

from build import ROOT, adapter

TOOLS = ROOT / "tools"
MARKER = b"-- Addon Gazette generated provider v1 / SHA256 "
LOCALE = re.compile("[a-z]{2}[A-Z]{2}")


def arguments(commands):
    for mode in ("generate", "preview"):
        parser = commands.add_parser(mode, help=f"{mode} an API v1 provider from release notes")
        parser.add_argument("--changelog", type=Path, default=Path("CHANGELOG.md"))
        parser.add_argument("--tag", help="target tag, defaults to TOC version or newest entry")
        parser.add_argument("--toc", type=Path, help="packaged TOC with its final version")
        parser.add_argument("--output", "--provider", type=Path, help="default GazetteProvider.lua beside TOC")
        parser.add_argument("--name", help="technical addon folder name, defaults to TOC stem")
        parser.add_argument("--content-locale", default="enUS")
        parser.add_argument("--previous", type=Path, help="trusted previously published provider")
        parser.add_argument("--id-strategy", choices=["numeric"], default="numeric")
        parser.add_argument("--dry-run", action="store_true", default=mode=="preview")
        parser.add_argument("--github-output", type=Path, help="write safe summary fields for Actions")
    parser = commands.add_parser("verify-zip", help="check the provider in the final game ZIP")
    parser.add_argument("archive", type=Path)
    parser.add_argument("--toc", required=True, type=Path)
    parser.add_argument("--provider", type=Path)
    parser.add_argument("--name")


def version_key(text):
    return re.sub(r"^v(?=[0-9])", "", text.strip()) if text else ""


def parse(requests):
    # The browser and the CLI share the exact same Markdown and version rules.
    try:
        job = subprocess.run(["node", ROOT/"site/changelog.js"], timeout=20,
                             input=json.dumps(requests).encode(), capture_output=True)
    except FileNotFoundError as exc:
        raise ValueError("Install Node.js 20+ for generation") from exc
    if job.returncode:
        raise ValueError(job.stderr.decode(errors="replace").strip() or "Markdown conversion failed")
    return json.loads(job.stdout)


def literal(value, indent=0):
    """Emit Lua 5.1 data. No input is interpolated as an identifier or executable expression."""
    if isinstance(value, str):
        if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", value):
            raise ValueError("invalid control character")
        return json.dumps(value, ensure_ascii=False)
    if type(value) in (int, bool):
        return json.dumps(value)
    if isinstance(value, list):
        items = [literal(v,indent+1) for v in value]
    elif isinstance(value, dict):
        items = [f"[{literal(k)}] = {literal(v,indent+1)}" for k,v in sorted(value.items())]
    else:
        raise ValueError("unsupported provider value")
    padding = "    "*indent
    return "{\n" + "".join(padding+"    "+item+",\n" for item in items) + padding+"}"


def render(rows, locale):
    code = "local profile = " + literal({"locale":locale}) + "\nlocal releases = " + literal(rows)
    body = (code + "\n\n" + adapter()).encode()
    return MARKER + hashlib.sha256(body).hexdigest().encode() + b"\n" + body


def original(path):
    if path.is_symlink():
        raise ValueError(f"Refusing to overwrite symlink {path}")
    if not path.exists():
        return None
    data = path.read_bytes()
    marker, _, body = data.partition(b"\n")
    if marker != MARKER + hashlib.sha256(body).hexdigest().encode():
        raise ValueError(f"Refusing to overwrite a handwritten or edited provider: {path}")
    return data


def write_atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(data)
    scratch = Path(tmp.name)
    try:
        scratch.chmod(0o644)
        os.replace(scratch, path)
    finally:
        scratch.unlink(missing_ok=True)


def validate_file(path, name, locale, previous=None):
    cmd = [sys.executable, "-I", TOOLS/"gazette", "--worker", "validate", path,
           "--name", name, "--locale", locale]
    if previous:
        cmd.extend(["--previous", previous])
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
    if result.returncode:
        raise ValueError(f"{locale} · {result.stderr.strip() or 'validation failed'}")


def verify_zip(args, check_toc):
    provider = args.provider or args.toc.with_name("GazetteProvider.lua")
    check_toc(args.toc, provider)
    folder = args.name or args.toc.stem
    with zipfile.ZipFile(args.archive) as archive:
        for path in (args.toc, provider):
            entry = folder+"/"+path.resolve().relative_to(args.toc.resolve().parent).as_posix()
            if archive.namelist().count(entry)!=1:
                raise ValueError(f"ZIP must contain {entry} exactly once")
            if archive.getinfo(entry).file_size!=path.stat().st_size or archive.read(entry)!=path.read_bytes():
                raise ValueError(f"ZIP differs from the checked file {entry}")
    print("OK · ZIP matches the staged TOC and provider")


def generate(args, read_source, check_toc):
    output = args.output or (args.toc.parent if args.toc else Path.cwd())/"GazetteProvider.lua"
    if not LOCALE.fullmatch(args.content_locale):
        raise ValueError("Use a content locale such as enUS or deDE")
    name = args.name or (args.toc.stem if args.toc else "MyAddon")
    if not re.fullmatch(r"!*[A-Za-z0-9_-]+",name):
        raise ValueError("Invalid addon name")
    toc_version = check_toc(args.toc,output) if args.toc else None
    target = version_key(args.tag or toc_version)
    if toc_version and version_key(toc_version)!=target:
        raise ValueError("TOC version differs from target tag")
    old = original(output) if not args.dry_run else None
    request = dict(file=str(args.changelog), source=read_source(args.changelog), numeric=True, target=target)
    rows, = parse([request])
    for row in rows:
        del row["line"]
        if toc_version and toc_version.startswith("v") and toc_version!=target:
            row["version"]="v"+row["version"]
    current = rows[-1]
    if toc_version and current["version"]!=toc_version:
        raise ValueError("TOC version differs from currentVersion")
    data = render(rows,args.content_locale)
    with tempfile.TemporaryDirectory() as work:
        candidate = Path(work)/"GazetteProvider.lua"
        candidate.write_bytes(data)
        validate_file(candidate,name,args.content_locale,args.previous or (output if old else None))
    if args.dry_run:
        if not args.github_output:
            sys.stdout.buffer.write(data)
    elif data!=old:
        if original(output)!=old:
            raise ValueError("Concurrent provider update, retry the build")
        write_atomic(output,data)
    label = "preview" if args.dry_run else "generated"
    print(f"OK · {label} · {name} · {len(rows)} release(s) · installed ID {current['id']} · {current['version']}",
          file=sys.stderr)
    if args.github_output:
        fields = {"release-id":current["id"], "version":current["version"],
                  "release-count":len(rows), "provider-path":"" if args.dry_run else str(output)}
        if any(re.search(r"[\r\n]",str(v)) for v in fields.values()):
            raise ValueError("Cannot export multiline action outputs")
        with args.github_output.open("a",encoding="utf-8") as handle:
            for key, value in fields.items():
                print(f"{key}={value}",file=handle)
        if os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"],"a",encoding="utf-8") as summary:
                print(f"### Gazette {label} · {name} · {len(rows)} release(s) · ID {current['id']}", file=summary)
                if args.dry_run:
                    excerpt = data.decode()[:16000]
                    print("<pre>"+html.escape(excerpt)+"</pre>", file=summary)
                    if len(data.decode())>len(excerpt):
                        print("Showing the first 16,000 characters. Run gazette preview locally for all notes.",file=summary)
