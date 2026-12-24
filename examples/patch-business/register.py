"""Write one reviewable Notes extension into an unused local registry directory."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP = 'mobilegym-plusplus/notes'
NAME = APP + '/duplicate-text'
PAGE = 'system/Notes/pages/NotesListPage.tsx'
ANCHOR = '<button\n              disabled={!selectedCount}\n              onClick={handleBatchStick}'


def register(registry):
    folder = registry / NAME
    base = json.loads((HERE / 'selection.json').read_text(encoding='utf-8'))['fingerprints'][APP]
    manifest = dict(level='L3', base=base, summary='Duplicate selected plain text notes in their folders',
                    capabilities=['duplicate notes', '创建副本'])
    edits = [
        dict(path='system/Notes/components/CopyNotes.tsx',
             create=(HERE / 'CopyNotes.tsx').read_text(encoding='utf-8')),
        dict(path=PAGE, before='import React,',
             after="import { CopyNotes } from '../components/CopyNotes';\nimport React,"),
        dict(path=PAGE, before=ANCHOR,
             after='<CopyNotes notes={selectedNotes} english={s.action_delete === "Delete"} '
                   'done={cancelSelection} />\n            ' + ANCHOR)
    ]
    folder.mkdir(parents=True, exist_ok=False)
    for file, data in [('manifest.json', manifest), ('changes.json', edits)]:
        (folder / file).write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    return NAME


if __name__ == '__main__':
    print(register(Path('extensions')))
