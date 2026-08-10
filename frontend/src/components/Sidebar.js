/**
 * Sidebar — Chats, Projects, File Tree
 */
import bus from '../utils/eventBus.js';
import fileManager from '../services/fileManager.js';
import storage from '../utils/storage.js';

export class Sidebar {
  constructor() {
    this.el = document.getElementById('sidebar');
    this.chatList = document.getElementById('chat-list');
    this.projectList = document.getElementById('project-list');
    this.fileTree = document.getElementById('file-tree');
    this.fileTreeSection = document.getElementById('file-tree-section');
    this.chatCount = document.getElementById('chat-count');

    this.chats = storage.get('chats', []);
    this.activeChatId = storage.get('activeChatId', null);

    this._bind();
    this._render();
  }

  _bind() {
    // Sidebar toggle
    document.getElementById('sidebar-toggle').addEventListener('click', () => this.toggle());

    // New chat
    document.getElementById('new-chat-btn').addEventListener('click', () => this.newChat());

    // New project
    document.getElementById('new-project-btn').addEventListener('click', () => this.newProject());

    // Resize handle
    const handle = document.getElementById('sidebar-resize');
    let startX, startW;
    handle.addEventListener('mousedown', (e) => {
      startX = e.clientX;
      startW = this.el.offsetWidth;
      handle.classList.add('active');
      const onMove = (e2) => {
        const w = startW + (e2.clientX - startX);
        this.el.style.width = Math.max(200, Math.min(400, w)) + 'px';
      };
      const onUp = () => {
        handle.classList.remove('active');
        document.removeEventListener('mousemove', onMove);
        document.removeEventListener('mouseup', onUp);
      };
      document.addEventListener('mousemove', onMove);
      document.addEventListener('mouseup', onUp);
    });

    // Events
    bus.on('projects:updated', () => this._renderProjects());
    bus.on('filetree:updated', () => this._renderFileTree());
    bus.on('project:active', () => {
      this._renderProjects();
      this._renderFileTree();
    });
    bus.on('chat:updated', () => this._renderChats());
  }

  toggle() {
    this.el.classList.toggle('collapsed');
  }

  // — Chats —
  newChat() {
    const chat = {
      id: `chat_${Date.now()}`,
      title: 'New Chat',
      messages: [],
      createdAt: new Date().toISOString(),
    };
    this.chats.unshift(chat);
    this.activeChatId = chat.id;
    this._saveChats();
    this._renderChats();
    bus.emit('chat:new', chat);
    bus.emit('chat:active', chat);
  }

  setActiveChat(id) {
    this.activeChatId = id;
    storage.set('activeChatId', id);
    this._renderChats();
    const chat = this.chats.find(c => c.id === id);
    bus.emit('chat:active', chat);
  }

  getActiveChat() {
    return this.chats.find(c => c.id === this.activeChatId) || null;
  }

  updateChatTitle(id, title) {
    const chat = this.chats.find(c => c.id === id);
    if (chat) {
      chat.title = title;
      this._saveChats();
      this._renderChats();
    }
  }

  addMessageToChat(id, message) {
    const chat = this.chats.find(c => c.id === id);
    if (chat) {
      chat.messages.push(message);
      this._saveChats();
    }
  }

  deleteChat(id) {
    this.chats = this.chats.filter(c => c.id !== id);
    if (this.activeChatId === id) {
      this.activeChatId = this.chats[0]?.id || null;
    }
    this._saveChats();
    this._renderChats();
    bus.emit('chat:active', this.getActiveChat());
  }

  _saveChats() {
    storage.set('chats', this.chats);
    storage.set('activeChatId', this.activeChatId);
  }

  // — Projects —
  newProject() {
    const name = prompt('Project name:');
    if (!name?.trim()) return;
    const project = fileManager.createProject(name.trim());
    // Create default starter file
    fileManager.setFileTree(project.id, [
      { name: 'main.py', path: 'main.py', type: 'file' },
    ]);
    fileManager.openFile(project.id, 'main.py', '# Welcome to your project\n\nprint("Hello, World!")\n');
  }

  // — Rendering —
  _render() {
    this._renderChats();
    this._renderProjects();
    this._renderFileTree();
  }

  _renderChats() {
    this.chatCount.textContent = this.chats.length;
    this.chatList.innerHTML = this.chats.map(chat => `
      <button class="sidebar-item ${chat.id === this.activeChatId ? 'active' : ''}"
              data-chat-id="${chat.id}">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>
        <span class="sidebar-item-text">${this._escapeHtml(chat.title)}</span>
        <span class="sidebar-item-actions">
          <button class="icon-btn-sm delete-chat-btn" data-delete-chat="${chat.id}" title="Delete">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
          </button>
        </span>
      </button>
    `).join('');

    // Bind click events
    this.chatList.querySelectorAll('.sidebar-item').forEach(el => {
      el.addEventListener('click', (e) => {
        if (e.target.closest('.delete-chat-btn')) {
          e.stopPropagation();
          this.deleteChat(el.dataset.chatId);
          return;
        }
        this.setActiveChat(el.dataset.chatId);
      });
    });
  }

  _renderProjects() {
    const projects = fileManager.getProjects();
    this.projectList.innerHTML = projects.map(p => `
      <button class="sidebar-item ${p.id === fileManager.activeProjectId ? 'active' : ''}"
              data-project-id="${p.id}">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>
        <span class="sidebar-item-text">${this._escapeHtml(p.name)}</span>
        <span class="sidebar-item-actions">
          <button class="icon-btn-sm delete-project-btn" data-delete-project="${p.id}" title="Delete">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
          </button>
        </span>
      </button>
    `).join('');

    this.projectList.querySelectorAll('.sidebar-item').forEach(el => {
      el.addEventListener('click', (e) => {
        if (e.target.closest('.delete-project-btn')) {
          e.stopPropagation();
          fileManager.deleteProject(el.dataset.projectId);
          return;
        }
        fileManager.setActiveProject(el.dataset.projectId);
      });
    });
  }

  _renderFileTree() {
    const tree = fileManager.getFileTree();
    if (!tree || tree.length === 0) {
      this.fileTreeSection.style.display = 'none';
      return;
    }

    this.fileTreeSection.style.display = 'block';
    this.fileTree.innerHTML = tree.map(item => this._renderTreeItem(item, 0)).join('');

    this.fileTree.querySelectorAll('.file-tree-item').forEach(el => {
      el.addEventListener('click', () => {
        const path = el.dataset.path;
        const projectId = fileManager.activeProjectId;
        const existing = fileManager.getOpenFiles().find(f => f.path === path);
        if (existing) {
          fileManager.setActiveFile(path);
        } else {
          // Open file with default content
          fileManager.openFile(projectId, path, `// ${path}\n`);
        }
      });
    });
  }

  _renderTreeItem(item, depth) {
    const icon = item.type === 'directory'
      ? '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>'
      : this._getFileIcon(item.name);

    let html = `
      <button class="file-tree-item ${item.path === fileManager.activeFilePath ? 'active' : ''}"
              data-path="${item.path}" style="--depth: ${depth}">
        <span class="file-tree-icon">${icon}</span>
        <span>${this._escapeHtml(item.name)}</span>
      </button>
    `;

    if (item.children) {
      html += item.children.map(child => this._renderTreeItem(child, depth + 1)).join('');
    }

    return html;
  }

  _getFileIcon(name) {
    const ext = name.split('.').pop().toLowerCase();
    const colors = {
      js: '#f7df1e', ts: '#3178c6', py: '#3776ab', css: '#264de4',
      html: '#e34f26', json: '#292929', md: '#083fa1', svg: '#ffb13b',
      rs: '#dea584', go: '#00add8', java: '#ed8b00',
    };
    const color = colors[ext] || 'currentColor';
    return `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="${color}" stroke-width="2" stroke-linecap="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>`;
  }

  _escapeHtml(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
  }
}

export default Sidebar;
