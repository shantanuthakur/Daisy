/**
 * Client-side file and project state manager.
 */
import bus from '../utils/eventBus.js';
import storage from '../utils/storage.js';

class FileManager {
  constructor() {
    this.projects = storage.get('projects', []);
    this.activeProjectId = storage.get('activeProjectId', null);
    this.projectFiles = new Map(); // projectId -> file tree
    this.openFiles = storage.get('openFiles', []); // [{ projectId, path, content, dirty }]
    this.activeFilePath = storage.get('activeFilePath', null);
  }

  // — Projects —
  getProjects() {
    return this.projects;
  }

  addProject(project) {
    this.projects.push(project);
    this._saveProjects();
    bus.emit('projects:updated', this.projects);
    return project;
  }

  createProject(name) {
    const project = {
      id: `proj_${Date.now()}`,
      name,
      createdAt: new Date().toISOString(),
    };
    this.addProject(project);
    this.setActiveProject(project.id);
    return project;
  }

  deleteProject(id) {
    this.projects = this.projects.filter(p => p.id !== id);
    this.projectFiles.delete(id);
    this.openFiles = this.openFiles.filter(f => f.projectId !== id);
    if (this.activeProjectId === id) {
      this.activeProjectId = this.projects[0]?.id || null;
    }
    this._saveProjects();
    this._saveOpenFiles();
    bus.emit('projects:updated', this.projects);
    bus.emit('files:updated');
  }

  setActiveProject(id) {
    this.activeProjectId = id;
    storage.set('activeProjectId', id);
    bus.emit('project:active', id);
    bus.emit('files:updated');
  }

  getActiveProject() {
    return this.projects.find(p => p.id === this.activeProjectId) || null;
  }

  // — File Tree —
  setFileTree(projectId, tree) {
    this.projectFiles.set(projectId, tree);
    bus.emit('filetree:updated', { projectId, tree });
  }

  getFileTree(projectId) {
    return this.projectFiles.get(projectId || this.activeProjectId) || [];
  }

  // — Open Files —
  openFile(projectId, path, content = '') {
    const existing = this.openFiles.find(f => f.projectId === projectId && f.path === path);
    if (existing) {
      existing.content = content;
      this.setActiveFile(path);
      return existing;
    }

    const file = { projectId, path, content, dirty: false, originalContent: content };
    this.openFiles.push(file);
    this.setActiveFile(path);
    this._saveOpenFiles();
    bus.emit('files:opened', this.openFiles);
    return file;
  }

  closeFile(path) {
    this.openFiles = this.openFiles.filter(f => f.path !== path);
    if (this.activeFilePath === path) {
      this.activeFilePath = this.openFiles[this.openFiles.length - 1]?.path || null;
      storage.set('activeFilePath', this.activeFilePath);
    }
    this._saveOpenFiles();
    bus.emit('files:opened', this.openFiles);
    bus.emit('file:active', this.activeFilePath);
  }

  setActiveFile(path) {
    this.activeFilePath = path;
    storage.set('activeFilePath', path);
    bus.emit('file:active', path);
  }

  getActiveFile() {
    return this.openFiles.find(f => f.path === this.activeFilePath) || null;
  }

  getOpenFiles() {
    return this.openFiles;
  }

  updateFileContent(path, content) {
    const file = this.openFiles.find(f => f.path === path);
    if (file) {
      file.content = content;
      file.dirty = content !== file.originalContent;
      bus.emit('file:content_changed', { path, content, dirty: file.dirty });
    }
  }

  markFileSaved(path) {
    const file = this.openFiles.find(f => f.path === path);
    if (file) {
      file.dirty = false;
      file.originalContent = file.content;
      this._saveOpenFiles();
      bus.emit('file:saved', path);
    }
  }

  // — Persistence —
  _saveProjects() {
    storage.set('projects', this.projects);
  }

  _saveOpenFiles() {
    // Save only metadata, not content
    storage.set('openFiles', this.openFiles.map(f => ({
      projectId: f.projectId,
      path: f.path,
      dirty: f.dirty,
    })));
  }
}

export const fileManager = new FileManager();
export default fileManager;
