/**
 * Daisy AI — Goals Dashboard Component
 *
 * Premium UI for managing autonomous AI goals.
 * Shows real-time progress, step logs, and goal management controls.
 */
import bus from '../utils/eventBus.js';
import { goals as goalsApi } from '../services/api.js';

export class GoalsDashboard {
  constructor() {
    this.panel = document.getElementById('goals-panel');
    this.goalsList = document.getElementById('goals-list');
    this.goalInput = document.getElementById('goal-input');
    this.goalSubmitBtn = document.getElementById('goal-submit-btn');
    this.goalsToggle = document.getElementById('goals-toggle');
    this.goalsEmpty = document.getElementById('goals-empty');
    this.visible = false;
    this.goals = [];
    this.expandedGoals = new Set();
    this.refreshInterval = null;

    this._bindEvents();
    this._listenWS();
  }

  _bindEvents() {
    // Toggle goals panel
    if (this.goalsToggle) {
      this.goalsToggle.addEventListener('click', () => this.toggle());
    }

    // Submit new goal
    if (this.goalSubmitBtn) {
      this.goalSubmitBtn.addEventListener('click', () => this._submitGoal());
    }

    if (this.goalInput) {
      this.goalInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
          e.preventDefault();
          this._submitGoal();
        }
      });

      // Enable/disable submit button
      this.goalInput.addEventListener('input', () => {
        if (this.goalSubmitBtn) {
          this.goalSubmitBtn.disabled = !this.goalInput.value.trim();
        }
      });
    }
  }

  _listenWS() {
    // Real-time goal updates via WebSocket
    bus.on('goal:update', (data) => {
      if (data.goal) {
        this._updateGoalInList(data.goal);
      }
      this._render();
    });
  }

  toggle() {
    this.visible = !this.visible;

    if (this.panel) {
      this.panel.style.display = this.visible ? 'flex' : 'none';
    }

    if (this.goalsToggle) {
      this.goalsToggle.classList.toggle('active', this.visible);
    }

    if (this.visible) {
      this._fetchGoals();
      // Auto-refresh every 5 seconds when visible
      this.refreshInterval = setInterval(() => this._fetchGoals(), 5000);
    } else {
      if (this.refreshInterval) {
        clearInterval(this.refreshInterval);
        this.refreshInterval = null;
      }
    }
  }

  async _fetchGoals() {
    try {
      this.goals = await goalsApi.list();
      this._render();
    } catch (err) {
      console.warn('Failed to fetch goals:', err);
    }
  }

  _updateGoalInList(updatedGoal) {
    const index = this.goals.findIndex(g => g.id === updatedGoal.id);
    if (index >= 0) {
      this.goals[index] = updatedGoal;
    } else {
      this.goals.unshift(updatedGoal);
    }
  }

  async _submitGoal() {
    const description = this.goalInput?.value?.trim();
    if (!description) return;

    this.goalInput.value = '';
    if (this.goalSubmitBtn) this.goalSubmitBtn.disabled = true;

    try {
      const goal = await goalsApi.create(description);
      this.goals.unshift(goal);
      this._render();
    } catch (err) {
      console.error('Failed to create goal:', err);
      // Show error in the list area
      if (this.goalsList) {
        const errorEl = document.createElement('div');
        errorEl.className = 'goal-error-toast';
        errorEl.textContent = `Failed to create goal: ${err.message}`;
        this.goalsList.prepend(errorEl);
        setTimeout(() => errorEl.remove(), 4000);
      }
    }
  }

  _render() {
    if (!this.goalsList) return;

    // Show/hide empty state
    if (this.goalsEmpty) {
      this.goalsEmpty.style.display = this.goals.length === 0 ? 'flex' : 'none';
    }

    if (this.goals.length === 0) {
      this.goalsList.innerHTML = '';
      return;
    }

    this.goalsList.innerHTML = this.goals.map(goal => this._renderGoalCard(goal)).join('');

    // Bind card action buttons
    this.goalsList.querySelectorAll('[data-action]').forEach(btn => {
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        const action = btn.dataset.action;
        const goalId = btn.dataset.goalId;
        this._handleAction(action, goalId);
      });
    });

    // Bind expand/collapse
    this.goalsList.querySelectorAll('.goal-card-header').forEach(header => {
      header.addEventListener('click', () => {
        const goalId = header.dataset.goalId;
        if (this.expandedGoals.has(goalId)) {
          this.expandedGoals.delete(goalId);
        } else {
          this.expandedGoals.add(goalId);
        }
        this._render();
      });
    });
  }

  _renderGoalCard(goal) {
    const isExpanded = this.expandedGoals.has(goal.id);
    const statusClass = `status-${goal.status}`;
    const statusEmoji = this._statusEmoji(goal.status);
    const progress = goal.progress || 0;
    const isActive = ['pending', 'planning', 'running'].includes(goal.status);

    let timeInfo = '';
    if (goal.created_at) {
      try {
        const created = new Date(goal.created_at);
        timeInfo = this._timeAgo(created);
      } catch (e) { /* ignore */ }
    }

    let actions = '';
    if (goal.status === 'running' || goal.status === 'planning') {
      actions = `<button class="goal-action-btn pause" data-action="pause" data-goal-id="${goal.id}" title="Pause">⏸️</button>
                 <button class="goal-action-btn cancel" data-action="cancel" data-goal-id="${goal.id}" title="Cancel">✕</button>`;
    } else if (goal.status === 'paused') {
      actions = `<button class="goal-action-btn resume" data-action="resume" data-goal-id="${goal.id}" title="Resume">▶️</button>
                 <button class="goal-action-btn cancel" data-action="cancel" data-goal-id="${goal.id}" title="Cancel">✕</button>`;
    } else if (goal.status === 'completed' || goal.status === 'failed' || goal.status === 'cancelled') {
      actions = `<button class="goal-action-btn delete" data-action="delete" data-goal-id="${goal.id}" title="Remove">🗑️</button>`;
    }

    // Steps timeline
    let stepsHtml = '';
    if (isExpanded && goal.steps && goal.steps.length > 0) {
      stepsHtml = `
        <div class="goal-steps-timeline">
          ${goal.steps.map((step, i) => {
            const stepEmoji = this._stepStatusIcon(step.status);
            const isCurrentStep = goal.current_step === i && isActive;
            return `
              <div class="goal-step ${step.status} ${isCurrentStep ? 'current' : ''}">
                <div class="step-marker">${stepEmoji}</div>
                <div class="step-content">
                  <div class="step-title">${step.title || `Step ${i + 1}`}</div>
                  ${step.description ? `<div class="step-desc">${this._escapeHtml(step.description).substring(0, 150)}</div>` : ''}
                  ${step.output && step.status === 'completed' ? `<div class="step-output">${this._escapeHtml(step.output).substring(0, 300)}${step.output.length > 300 ? '...' : ''}</div>` : ''}
                  ${step.error ? `<div class="step-error">⚠️ ${this._escapeHtml(step.error).substring(0, 200)}</div>` : ''}
                </div>
              </div>
            `;
          }).join('')}
        </div>
      `;
    }

    // Result summary
    let summaryHtml = '';
    if (isExpanded && goal.result_summary) {
      summaryHtml = `<div class="goal-summary"><strong>📝 Summary:</strong><br>${this._escapeHtml(goal.result_summary).substring(0, 500)}</div>`;
    }

    return `
      <div class="goal-card ${statusClass} ${isExpanded ? 'expanded' : ''}">
        <div class="goal-card-header" data-goal-id="${goal.id}">
          <div class="goal-card-left">
            <span class="goal-status-badge ${statusClass}">${statusEmoji} ${goal.status.toUpperCase()}</span>
            <div class="goal-desc">${this._escapeHtml(goal.description || 'No description')}</div>
            <div class="goal-meta">
              <span class="goal-id">${goal.id.replace('goal_', '#')}</span>
              ${timeInfo ? `<span class="goal-time">${timeInfo}</span>` : ''}
              <span class="goal-source">${goal.source === 'telegram' ? '📱 Telegram' : '🌐 Web'}</span>
            </div>
          </div>
          <div class="goal-card-right">
            <div class="goal-actions">${actions}</div>
            <span class="goal-expand-icon">${isExpanded ? '▾' : '▸'}</span>
          </div>
        </div>
        <div class="goal-progress-bar-container">
          <div class="goal-progress-bar ${statusClass} ${isActive ? 'animated' : ''}" style="width: ${progress}%"></div>
          <span class="goal-progress-text">${progress}%</span>
        </div>
        ${isExpanded ? `
          <div class="goal-card-body">
            ${goal.steps && goal.steps.length > 0 ? `<div class="goal-steps-header">📋 Steps (${(goal.current_step || 0) + 1}/${goal.total_steps || goal.steps.length})</div>` : ''}
            ${stepsHtml}
            ${summaryHtml}
          </div>
        ` : ''}
      </div>
    `;
  }

  async _handleAction(action, goalId) {
    try {
      switch (action) {
        case 'pause':
          await goalsApi.pause(goalId);
          break;
        case 'resume':
          await goalsApi.resume(goalId);
          break;
        case 'cancel':
        case 'delete':
          await goalsApi.cancel(goalId);
          break;
      }
      // Refresh immediately
      await this._fetchGoals();
    } catch (err) {
      console.error(`Goal action ${action} failed:`, err);
    }
  }

  _statusEmoji(status) {
    return {
      pending: '⏳',
      planning: '🧠',
      running: '🔄',
      paused: '⏸️',
      completed: '✅',
      failed: '❌',
      cancelled: '🚫',
    }[status] || '❓';
  }

  _stepStatusIcon(status) {
    return {
      pending: '○',
      running: '◉',
      completed: '✓',
      failed: '✗',
      skipped: '⊘',
    }[status] || '○';
  }

  _timeAgo(date) {
    const seconds = Math.floor((new Date() - date) / 1000);
    if (seconds < 60) return 'just now';
    const minutes = Math.floor(seconds / 60);
    if (minutes < 60) return `${minutes}m ago`;
    const hours = Math.floor(minutes / 60);
    if (hours < 24) return `${hours}h ago`;
    const days = Math.floor(hours / 24);
    return `${days}d ago`;
  }

  _escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
  }
}
