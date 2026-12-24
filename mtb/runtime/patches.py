"""Apply local edits to isolated build inputs, never to an upstream checkout."""
import hashlib
import json
from pathlib import Path


def extension_info(plan):
    return [{k: v for k, v in entry.items() if k != 'changes'} for entry in plan.get('extensions', [])]


def apply_extensions(plan, directory):
    """Apply exact replacements and exclusive file additions inside a staged app."""
    for item in plan.get('extensions', []):
        spec = {k: v for k, v in item.items() if k != 'digest'}
        content = json.dumps(spec, sort_keys=True, separators=(',', ':'), ensure_ascii=False)
        if hashlib.sha256(content.encode()).hexdigest() != item['digest']:
            raise ValueError('Local extension digest mismatch: ' + item['id'])
        base = Path(directory).resolve(strict=True)
        for edit in item['changes']:
            relative = Path(edit['path'])
            if relative.is_absolute() or '..' in relative.parts:
                raise ValueError('Expected a relative app file')
            path = base / relative
            if 'create' in edit:
                if not path.parent.is_dir() or path.parent.resolve(strict=True) != path.parent:
                    raise ValueError('Expected an existing isolated app directory: ' + edit['path'])
                try:
                    with path.open('xb') as output:
                        output.write(edit['create'].encode('utf-8'))
                except FileExistsError as exc:
                    raise ValueError('New file already exists: ' + edit['path']) from exc
                continue
            if (not path.is_relative_to(base) or path.resolve(strict=True) != path
                    or not path.is_file() or path.stat().st_nlink != 1):
                raise ValueError('Expected a regular, isolated input: ' + edit['path'])
            text = path.read_bytes().decode('utf-8')
            before = edit['before']
            pos = text.find(before)
            if not before or pos == -1 or text.find(before, pos + 1) != -1:
                raise ValueError(f"{item['id']}: expected exactly one match in {edit['path']}")
            path.write_bytes((text[:pos] + edit['after'] + text[pos + len(before):]).encode('utf-8'))
