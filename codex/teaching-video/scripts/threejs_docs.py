"""Read local Three.js JSDoc, manuals and example source without executing them."""
import argparse
import json
import re
from pathlib import Path
from html.parser import HTMLParser

CACHE = Path(__file__).resolve().parents[1] / 'references/threejs/r188'
VERSION = '0.188.0'


class Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.lines = []
        self.skip = None

    def handle_starttag(self, tag, attrs):
        if tag in ('head', 'script', 'style'):
            self.skip = tag
        if tag in ('p', 'pre', 'li', 'br', 'h1', 'h2', 'h3'):
            self.lines.append('\n')

    def handle_endtag(self, tag):
        if self.skip == tag:
            self.skip = None

    def handle_data(self, data):
        if not self.skip:
            self.lines.append(data)


def api_files(root):
    for folder in ('src', 'examples/jsm'):
        for path in (root / folder).rglob('*.js'):
            yield path.relative_to(root).as_posix()


def package(project):
    for directory in (project, *project.parents):
        root = directory / 'node_modules/three'
        if (root / 'package.json').is_file():
            return root
    return None


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('kind', choices=['api', 'manual', 'example'])
    p.add_argument('name', nargs='?', default='')
    p.add_argument('term', nargs='?', default='')
    p.add_argument('--project', type=Path, default=Path.cwd())
    p.add_argument('--version', help='Expected exact npm version')
    p.add_argument('--start', type=int, default=1)
    p.add_argument('--limit', type=int, default=45)
    args = p.parse_args()
    root = package(args.project.resolve())
    installed = json.loads((root/'package.json').read_text())['version'] if root else None
    if installed and args.version and installed != args.version:
        p.error(f'Installed {installed}, requested {args.version}')
    version = installed or args.version or VERSION
    local = root and args.kind == 'api'
    if version != VERSION and not local:
        p.error(f'No matching offline {args.kind} for {version}. See upstream tag r{version.split(".")[1]} and verify patch.')
    base = root if local else CACHE
    if args.kind == 'api':
        files = list(api_files(base))
    else:
        pattern = 'manual/pages/*.html' if args.kind == 'manual' else 'examples/*.html'
        files = [f.relative_to(base).as_posix() for f in base.glob(pattern)]
    print('Three.js', version, base)
    matches = [f for f in files if args.name.lower() in Path(f).stem.lower()]
    exact = [f for f in matches if args.name in (f, Path(f).stem)]
    if args.name in files:
        exact = [args.name]
    if not matches and not exact:
        p.error('No match. Search by file or class name, including inherited base classes.')
    if len(exact) != 1:
        lines = sorted(exact or matches)
    else:
        path = exact[0]
        print(path if local else 'https://github.com/mrdoob/three.js/blob/r188/'+path)
        data = (base/path).read_text(encoding='utf8')
        if args.kind == 'api':
            blocks = re.findall(r'/\*\*(.*?)\*/\s*([^\n]*)', data, re.S)
            lines = []
            for body, sig in blocks:
                if args.term and args.term.lower() not in sig.lower():
                    continue
                lines.append(sig.strip())
                if args.term:
                    lines.extend(re.sub(r'^\s*\* ?', '', s) for s in body.strip().splitlines())
        else:
            if args.kind == 'manual':
                reader = Text()
                reader.feed(data)
                data = ''.join(reader.lines)
            lines = [s.rstrip() for s in data.splitlines() if s.strip()]
            if args.term:
                hit = next((i for i,s in enumerate(lines) if args.term.lower() in s.lower()), None)
                lines = lines[max(0,hit-4):] if hit is not None else []
    if not lines:
        p.error('No documented match. Check base class or source.')
    start = max(args.start-1, 0)
    print('\n'.join(lines[start:start+args.limit]))
    if start+args.limit < len(lines):
        print('... --start', start+args.limit+1)


if __name__ == '__main__':
    main()
