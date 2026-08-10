/**
 * FileUpload — Drag & drop file upload overlay.
 */
import bus from '../utils/eventBus.js';
import fileManager from '../services/fileManager.js';

export class FileUpload {
  constructor() {
    this.overlay = document.getElementById('drop-overlay');
    this.dragCounter = 0;
    this._bind();
  }

  _bind() {
    // Upload button in sidebar
    const uploadBtn = document.getElementById('upload-file-btn');
    if (uploadBtn) {
      uploadBtn.addEventListener('click', () => {
        const input = document.createElement('input');
        input.type = 'file';
        input.multiple = true;
        input.addEventListener('change', () => {
          if (input.files.length) {
            this._handleFiles(Array.from(input.files));
          }
        });
        input.click();
      });
    }

    // Drag & drop on whole window
    document.addEventListener('dragenter', (e) => {
      e.preventDefault();
      this.dragCounter++;
      this.overlay.style.display = 'flex';
    });

    document.addEventListener('dragleave', (e) => {
      e.preventDefault();
      this.dragCounter--;
      if (this.dragCounter <= 0) {
        this.dragCounter = 0;
        this.overlay.style.display = 'none';
      }
    });

    document.addEventListener('dragover', (e) => {
      e.preventDefault();
    });

    document.addEventListener('drop', (e) => {
      e.preventDefault();
      this.dragCounter = 0;
      this.overlay.style.display = 'none';

      if (e.dataTransfer?.files?.length) {
        this._handleFiles(Array.from(e.dataTransfer.files));
      }
    });

    // Event from attach button
    bus.on('files:dropped', (files) => this._handleFiles(files));
  }

  async _handleFiles(files) {
    const projectId = fileManager.activeProjectId;
    if (!projectId) {
      // Auto-create a project
      const project = fileManager.createProject('Uploaded Files');
      fileManager.setActiveProject(project.id);
    }

    for (const file of files) {
      try {
        const content = await this._readFile(file);
        fileManager.openFile(fileManager.activeProjectId, file.name, content);

        // Update file tree
        const tree = fileManager.getFileTree(fileManager.activeProjectId);
        if (!tree.find(f => f.path === file.name)) {
          tree.push({ name: file.name, path: file.name, type: 'file' });
          fileManager.setFileTree(fileManager.activeProjectId, [...tree]);
        }
      } catch (err) {
        console.error('File read error:', err);
      }
    }
  }

  _readFile(file) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = () => reject(reader.error);
      reader.readAsText(file);
    });
  }
}

export default FileUpload;
