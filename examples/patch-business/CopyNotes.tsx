import React from 'react';
import type { Note } from '../types';
import { useNotesStore } from '../state';

type Props = { notes: Note[]; english: boolean; done: () => void };

// Keep creation in the built-in action so it assigns fresh IDs and timestamps.
export function CopyNotes({ notes, english, done }: Props) {
  const available = notes.length > 0 && notes.every(n =>
    !(n.locked || n.isPrivate || n.trashedAt != null || n.hasVoice || n.hasImage || n.hasChecklist)
  );
  const duplicate = () => {
    if (!available) return;
    for (const { title, content, folderId } of notes) {
      useNotesStore.getState().addNote({ title: title + ' (copy)', content, folderId });
    }
    done();
  };

  return <button type="button" disabled={!available} onClick={duplicate}
    className="flex-1 h-full text-[12px] font-medium disabled:opacity-35 active:opacity-70"
    style={{ color: '#13615c' }}>
    {english ? 'Duplicate' : '创建副本'}
  </button>;
}
