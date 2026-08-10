/**
 * CodeEditor — CodeMirror 6 integration with file tabs.
 */
import bus from '../utils/eventBus.js';
import fileManager from '../services/fileManager.js';
import { EditorView, basicSetup } from 'codemirror';
import { EditorState } from '@codemirror/state';
import { javascript } from '@codemirror/lang-javascript';
import { python } from '@codemirror/lang-python';
import { html } from '@codemirror/lang-html';
import { css } from '@codemirror/lang-css';
import { json } from '@codemirror/lang-json';
import { markdown } from '@codemirror/lang-markdown';
import { oneDark } from '@codemirror/theme-one-dark';

export class CodeEditor {
  constructor() {
    this.panel = document.getElementById('editor-panel');
    this.tabsEl = document.getElementById('editor-tabs');
    this.hostEl = document.getElementById('codemirror-host');
    this.placeholderEl = document.getElementById('editor-placeholder');
    this.editorFileTree = document.getElementById('editor-file-tree');
    this.editorFileTreeContent = document.getElementById('editor-file-tree-content');
    this.diffViewer = document.getElementById('diff-viewer');

    this.editorView = null;
    this.isDark = document.documentElement.dataset.theme !== 'light';

    this._bind();
    this._renderTabs();
  }

  _bind() {
    // Toggle editor visibility
    const editorToggle = document.getElementById('editor-toggle');
    editorToggle.addEventListener('click', () => {
      const editorResize = document.getElementById('editor-resize');
      if (this.panel.classList.contains('hidden')) {
        this.panel.classList.remove('hidden');
        editorResize.style.display = '';
        editorToggle.classList.add('active');
      } else {
        this.panel.classList.add('hidden');
        editorResize.style.display = 'none';
        editorToggle.classList.remove('active');
      }
    });

    // Show editor resize handle
    document.getElementById('editor-resize').style.display = '';

    // Editor file tree toggle
    document.getElementById('editor-file-tree-toggle').addEventListener('click', () => {
      const isVisible = this.editorFileTree.style.display !== 'none';
      this.editorFileTree.style.display = isVisible ? 'none' : 'block';
      this._renderEditorFileTree();
    });

    // Resize handle
    const handle = document.getElementById('editor-resize');
    let startX, startW;
    handle.addEventListener('mousedown', (e) => {
      startX = e.clientX;
      startW = this.panel.offsetWidth;
      handle.classList.add('active');
      const onMove = (e2) => {
        const delta = startX - e2.clientX;
        const w = startW + delta;
        this.panel.style.width = Math.max(300, w) + 'px';
      };
      const onUp = () => {
        handle.classList.remove('active');
        document.removeEventListener('mousemove', onMove);
        document.removeEventListener('mouseup', onUp);
      };
      document.addEventListener('mousemove', onMove);
      document.addEventListener('mouseup', onUp);
    });

    // File events
    bus.on('files:opened', () => this._renderTabs());
    bus.on('file:active', (path) => this._onFileActive(path));
    bus.on('file:content_changed', () => this._renderTabs());
    bus.on('file:saved', () => this._renderTabs());
    bus.on('filetree:updated', () => this._renderEditorFileTree());

    // Theme changes
    bus.on('theme:changed', (theme) => {
      this.isDark = theme === 'dark';
      this._rebuildEditor();
    });

    // Diff events
    bus.on('diff:show', (data) => this.showDiff(data));

    // Diff buttons
    document.getElementById('diff-accept').addEventListener('click', () => {
      bus.emit('diff:accepted');
      this.hideDiff();
    });
    document.getElementById('diff-reject').addEventListener('click', () => {
      bus.emit('diff:rejected');
      this.hideDiff();
    });
  }

  _onFileActive(path) {
    const file = fileManager.getActiveFile();
    if (file) {
      this._createEditor(file.content, this._getLang(file.path));
      this.placeholderEl.style.display = 'none';
    } else {
      this._destroyEditor();
      this.placeholderEl.style.display = 'flex';
    }
    this._renderTabs();
  }

  _createEditor(content, langExt) {
    this._destroyEditor();

    const extensions = [
      basicSetup,
      EditorView.lineWrapping,
      EditorView.updateListener.of((update) => {
        if (update.docChanged) {
          const activeFile = fileManager.getActiveFile();
          if (activeFile) {
            fileManager.updateFileContent(activeFile.path, update.state.doc.toString());
          }
        }
      }),
    ];

    if (langExt) extensions.push(langExt);
    if (this.isDark) extensions.push(oneDark);

    const state = EditorState.create({
      doc: content || '',
      extensions,
    });

    this.editorView = new EditorView({
      state,
      parent: this.hostEl,
    });
  }

  _destroyEditor() {
    if (this.editorView) {
      this.editorView.destroy();
      this.editorView = null;
    }
  }

  _rebuildEditor() {
    const file = fileManager.getActiveFile();
    if (file) {
      this._createEditor(file.content, this._getLang(file.path));
    }
  }

  _getLang(path) {
    if (!path) return null;
    const ext = path.split('.').pop().toLowerCase();
    switch (ext) {
      case 'js': case 'jsx': case 'mjs': return javascript();
      case 'ts': case 'tsx': return javascript({ typescript: true });
      case 'py': return python();
      case 'html': case 'htm': case 'svg': return html();
      case 'css': case 'scss': return css();
      case 'json': return json();
      case 'md': case 'markdown': return markdown();
      default: return null;
    }
  }

  _renderTabs() {
    const openFiles = fileManager.getOpenFiles();
    const activePath = fileManager.activeFilePath;

    this.tabsEl.innerHTML = openFiles.map(f => {
      const name = f.path.split('/').pop();
      return `
        <button class="editor-tab ${f.path === activePath ? 'active' : ''}"
                data-path="${f.path}">
          ${f.dirty ? '<span class="tab-dirty"></span>' : ''}
          <span>${this._escapeHtml(name)}</span>
          <span class="tab-close" data-close-path="${f.path}">&times;</span>
        </button>
      `;
    }).join('');

    // Tab click events
    this.tabsEl.querySelectorAll('.editor-tab').forEach(tab => {
      tab.addEventListener('click', (e) => {
        if (e.target.closest('.tab-close')) {
          e.stopPropagation();
          fileManager.closeFile(e.target.closest('.tab-close').dataset.closePath);
          return;
        }
        fileManager.setActiveFile(tab.dataset.path);
      });
    });
  }

  _renderEditorFileTree() {
    const tree = fileManager.getFileTree();
    if (!tree || tree.length === 0) {
      this.editorFileTreeContent.innerHTML = '<p style="padding: 8px; color: var(--text-tertiary); font-size: var(--text-xs);">No files in project</p>';
      return;
    }

    this.editorFileTreeContent.innerHTML = tree.map(item => `
      <button class="file-tree-item ${item.path === fileManager.activeFilePath ? 'active' : ''}"
              data-path="${item.path}">
        <span class="file-tree-icon">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>
        </span>
        <span>${this._escapeHtml(item.name)}</span>
      </button>
    `).join('');

    this.editorFileTreeContent.querySelectorAll('.file-tree-item').forEach(el => {
      el.addEventListener('click', () => {
        const path = el.dataset.path;
        const existing = fileManager.getOpenFiles().find(f => f.path === path);
        if (existing) {
          fileManager.setActiveFile(path);
        } else {
          fileManager.openFile(fileManager.activeProjectId, path, `// ${path}\n`);
        }
      });
    });
  }

  showDiff(data) {
    document.getElementById('diff-title').textContent = `Changes: ${data.file || 'Untitled'}`;
    const diffContent = document.getElementById('diff-content');

    // Render a simple diff view
    const oldLines = (data.oldContent || '').split('\n');
    const newLines = (data.newContent || '').split('\n');
    let html = '<pre style="padding: var(--space-3); font-family: var(--font-mono); font-size: var(--text-sm);">';

    const maxLen = Math.max(oldLines.length, newLines.length);
    for (let i = 0; i < maxLen; i++) {
      const oldLine = oldLines[i];
      const newLine = newLines[i];
      if (oldLine === newLine) {
        html += `<div style="color: var(--text-secondary);">  ${this._escapeHtml(oldLine || '')}</div>`;
      } else {
        if (oldLine !== undefined) {
          html += `<div style="color: var(--error); background: rgba(239,68,68,0.1);">- ${this._escapeHtml(oldLine)}</div>`;
        }
        if (newLine !== undefined) {
          html += `<div style="color: var(--success); background: rgba(34,197,94,0.1);">+ ${this._escapeHtml(newLine)}</div>`;
        }
      }
    }
    html += '</pre>';
    diffContent.innerHTML = html;
    this.diffViewer.style.display = 'flex';
  }

  hideDiff() {
    this.diffViewer.style.display = 'none';
  }

  _escapeHtml(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
  }
}

export default CodeEditor;
