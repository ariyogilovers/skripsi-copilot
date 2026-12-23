"use client";

import { forwardRef, useEffect, useImperativeHandle } from "react";
import { EditorContent, useEditor } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";
import Placeholder from "@tiptap/extension-placeholder";
import { TableKit } from "@tiptap/extension-table";

export interface WordRichEditorHandle {
  insertHtmlBlock: (html: string) => void;
  insertInlineText: (text: string) => void;
  replaceTextSnippet: (before: string, after: string) => boolean;
  getSelectedText: () => string;
  getPlainText: () => string;
  getHtml: () => string;
}

interface WordRichEditorProps {
  chapterKey: string;
  contentHtml: string;
  placeholderText: string;
  onChange: (nextHtml: string, nextText: string) => void;
}

const WordRichEditor = forwardRef<WordRichEditorHandle, WordRichEditorProps>(
  function WordRichEditor({ chapterKey, contentHtml, placeholderText, onChange }, ref) {
    const editor = useEditor({
      extensions: [
        StarterKit.configure({
          heading: { levels: [2, 3] },
        }),
        Placeholder.configure({
          placeholder: placeholderText,
        }),
        TableKit.configure({
          table: { resizable: false },
        }),
      ],
      content: contentHtml || "",
      immediatelyRender: false,
      onUpdate: ({ editor: activeEditor }) => {
        onChange(activeEditor.getHTML(), activeEditor.getText({ blockSeparator: "\n\n" }));
      },
      editorProps: {
        attributes: {
          class: "word-canvas-prose",
          "aria-label": "Lembar naskah skripsi",
        },
      },
    });

    // Sync content when switching chapter or importing .docx
    useEffect(() => {
      if (!editor) return;
      const current = editor.getHTML();
      const target = contentHtml || "";
      if (current !== target) {
        editor.commands.setContent(target, { emitUpdate: false });
      }
    }, [editor, chapterKey, contentHtml]);

    useImperativeHandle(
      ref,
      () => ({
        insertHtmlBlock: (html: string) => {
          if (!editor) return;
          editor.chain().focus().insertContent(html).run();
          onChange(editor.getHTML(), editor.getText({ blockSeparator: "\n\n" }));
        },
        insertInlineText: (text: string) => {
          if (!editor) return;
          const clean = text.trim();
          if (!clean) return;
          editor.chain().focus().insertContent(` ${clean} `).run();
          onChange(editor.getHTML(), editor.getText({ blockSeparator: "\n\n" }));
        },
        replaceTextSnippet: (before: string, after: string) => {
          if (!editor) return false;
          const plain = editor.getText({ blockSeparator: "\n\n" });
          const cleanBefore = before.trim();
          const cleanAfter = after.trim();
          if (!cleanAfter) return false;

          if (cleanBefore && plain.includes(cleanBefore)) {
            const updatedPlain = plain.replace(cleanBefore, cleanAfter);
            const html = updatedPlain
              .split(/\n\s*\n+/)
              .filter((p) => p.trim())
              .map((p) => `<p>${p.trim().replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")}</p>`)
              .join("");
            editor.commands.setContent(html, { emitUpdate: false });
            onChange(editor.getHTML(), editor.getText({ blockSeparator: "\n\n" }));
            return true;
          }

          const escaped = cleanAfter
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;");
          editor.chain().focus().insertContent(`<p>${escaped}</p>`).run();
          onChange(editor.getHTML(), editor.getText({ blockSeparator: "\n\n" }));
          return true;
        },
        getSelectedText: () => {
          if (!editor) return "";
          const { from, to } = editor.state.selection;
          if (from === to) return "";
          return editor.state.doc.textBetween(from, to, "\n").trim();
        },
        getPlainText: () => {
          if (!editor) return "";
          return editor.getText({ blockSeparator: "\n\n" });
        },
        getHtml: () => {
          if (!editor) return "";
          return editor.getHTML();
        },
      }),
      [editor, onChange]
    );

    return (
      <div className="word-editor-shell">
        <div className="word-toolbar" role="toolbar" aria-label="Bilah alat penulisan">
          <button
            type="button"
            className={`toolbar-btn ${editor?.isActive("heading", { level: 2 }) ? "toolbar-btn-active" : ""}`}
            onClick={() => editor?.chain().focus().toggleHeading({ level: 2 }).run()}
            title="Judul Bab Utama (misal: BAB I PENDAHULUAN)"
          >
            Judul Bab
          </button>
          <button
            type="button"
            className={`toolbar-btn ${editor?.isActive("heading", { level: 3 }) ? "toolbar-btn-active" : ""}`}
            onClick={() => editor?.chain().focus().toggleHeading({ level: 3 }).run()}
            title="Judul Subbab (misal: 1.1 Latar Belakang)"
          >
            Subbab
          </button>
          <span className="toolbar-sep" aria-hidden="true" />
          <button
            type="button"
            className={`toolbar-btn ${editor?.isActive("bold") ? "toolbar-btn-active" : ""}`}
            onClick={() => editor?.chain().focus().toggleBold().run()}
            title="Tebal"
          >
            <strong>Tebal</strong>
          </button>
          <button
            type="button"
            className={`toolbar-btn ${editor?.isActive("italic") ? "toolbar-btn-active" : ""}`}
            onClick={() => editor?.chain().focus().toggleItalic().run()}
            title="Miring (untuk istilah asing)"
          >
            <em>Miring</em>
          </button>
          <span className="toolbar-sep" aria-hidden="true" />
          <button
            type="button"
            className={`toolbar-btn ${editor?.isActive("bulletList") ? "toolbar-btn-active" : ""}`}
            onClick={() => editor?.chain().focus().toggleBulletList().run()}
            title="Daftar Poin"
          >
            Daftar Poin
          </button>
          <button
            type="button"
            className={`toolbar-btn ${editor?.isActive("orderedList") ? "toolbar-btn-active" : ""}`}
            onClick={() => editor?.chain().focus().toggleOrderedList().run()}
            title="Daftar Bernomor (1, 2, 3)"
          >
            Daftar Nomor
          </button>
          <span className="toolbar-sep" aria-hidden="true" />
          <button
            type="button"
            className="toolbar-btn"
            disabled={!editor?.can().undo()}
            onClick={() => editor?.chain().focus().undo().run()}
            title="Urungkan perubahan terakhir"
          >
            Urungkan
          </button>
          <button
            type="button"
            className="toolbar-btn"
            disabled={!editor?.can().redo()}
            onClick={() => editor?.chain().focus().redo().run()}
            title="Ulangi perubahan"
          >
            Ulangi
          </button>
        </div>

        <div className="word-paper-sheet">
          <EditorContent editor={editor} />
        </div>
      </div>
    );
  }
);

export default WordRichEditor;
