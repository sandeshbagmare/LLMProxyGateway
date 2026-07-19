/**
 * Unified Gateway — Client-side application
 * Handles navigation, CRUD, chat, and settings.
 */

const API = '';  // Same origin

// ═══════════════════════════════════════════════════════════════
// NAVIGATION
// ═══════════════════════════════════════════════════════════════

document.querySelectorAll('.nav-item').forEach(item => {
    item.addEventListener('click', () => {
        const page = item.dataset.page;
        navigateTo(page);
    });
});

function navigateTo(page) {
    // Update nav
    document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
    document.querySelector(`.nav-item[data-page="${page}"]`)?.classList.add('active');

    // Update pages
    document.querySelectorAll('.page-section').forEach(s => s.classList.remove('active'));
    document.getElementById(`page-${page}`)?.classList.add('active');

    // Load data
    if (page === 'providers') loadProviders();
    if (page === 'models') loadModels();
    if (page === 'chat') loadChatModels();
    if (page === 'settings') loadSettings();
}

// ═══════════════════════════════════════════════════════════════
// TOAST NOTIFICATIONS
// ═══════════════════════════════════════════════════════════════

function toast(message, type = 'success') {
    const container = document.getElementById('toast-container');
    const el = document.createElement('div');
    el.className = `toast toast-${type}`;
    el.textContent = message;
    container.appendChild(el);
    setTimeout(() => el.remove(), 3500);
}

// ═══════════════════════════════════════════════════════════════
// PROVIDERS
// ═══════════════════════════════════════════════════════════════

let providersCache = [];

async function loadProviders() {
    try {
        const res = await fetch(`${API}/api/providers`);
        const data = await res.json();
        providersCache = data.providers || [];
        renderProviders(providersCache);
    } catch (e) {
        toast('Failed to load providers', 'error');
    }
}

function renderProviders(providers) {
    const container = document.getElementById('providers-list');

    if (!providers.length) {
        container.innerHTML = `
            <div class="empty-state">
                <div class="empty-icon">◧</div>
                <h3>No providers configured</h3>
                <p>Add your first LLM provider to get started</p>
                <button class="btn btn-primary" onclick="openProviderModal()">+ ADD PROVIDER</button>
            </div>
        `;
        return;
    }

    container.innerHTML = `
        <div class="table-wrap">
            <table>
                <thead>
                    <tr>
                        <th>Name</th>
                        <th>Type</th>
                        <th>Base URL</th>
                        <th>API Key</th>
                        <th>Actions</th>
                    </tr>
                </thead>
                <tbody>
                    ${providers.map(p => `
                        <tr>
                            <td><strong>${esc(p.name)}</strong></td>
                            <td><span class="badge">${esc(p.type)}</span></td>
                            <td class="text-sm">${esc(p.base_url)}</td>
                            <td class="text-sm text-muted">${p.api_key_set ? p.api_key_preview : '(none)'}</td>
                            <td>
                                <div class="btn-group">
                                    <button class="btn btn-sm btn-secondary" onclick="testProvider('${p.id}')">TEST</button>
                                    <button class="btn btn-sm btn-secondary" onclick="editProvider('${p.id}')">EDIT</button>
                                    <button class="btn btn-sm btn-danger" onclick="deleteProvider('${p.id}')">DEL</button>
                                </div>
                            </td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        </div>
    `;
}

function openProviderModal(provider = null) {
    document.getElementById('provider-modal-title').textContent = provider ? 'Edit Provider' : 'Add Provider';
    document.getElementById('provider-edit-id').value = provider ? provider.id : '';
    document.getElementById('provider-name').value = provider ? provider.name : '';
    document.getElementById('provider-type').value = provider ? provider.type : 'openai_compatible';
    document.getElementById('provider-url').value = provider ? provider.base_url : '';
    document.getElementById('provider-key').value = '';
    document.getElementById('provider-modal').classList.add('active');
}

function closeProviderModal() {
    document.getElementById('provider-modal').classList.remove('active');
}

async function saveProvider() {
    const editId = document.getElementById('provider-edit-id').value;
    const payload = {
        name: document.getElementById('provider-name').value.trim(),
        type: document.getElementById('provider-type').value,
        base_url: document.getElementById('provider-url').value.trim(),
        api_key: document.getElementById('provider-key').value,
    };

    if (!payload.name || !payload.base_url) {
        toast('Name and Base URL are required', 'error');
        return;
    }

    try {
        const url = editId ? `${API}/api/providers/${editId}` : `${API}/api/providers`;
        const method = editId ? 'PUT' : 'POST';

        // For edit, only send api_key if it was changed
        if (editId && !payload.api_key) {
            delete payload.api_key;
        }

        const res = await fetch(url, {
            method,
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload),
        });

        if (!res.ok) {
            const err = await res.json();
            throw new Error(err.detail || 'Save failed');
        }

        toast(editId ? 'Provider updated' : 'Provider added');
        closeProviderModal();
        loadProviders();
    } catch (e) {
        toast(e.message, 'error');
    }
}

function editProvider(id) {
    const provider = providersCache.find(p => p.id === id);
    if (provider) openProviderModal(provider);
}

async function deleteProvider(id) {
    if (!confirm('Delete this provider? This will also remove it from any linked models.')) return;

    try {
        await fetch(`${API}/api/providers/${id}`, { method: 'DELETE' });
        toast('Provider deleted');
        loadProviders();
    } catch (e) {
        toast('Delete failed', 'error');
    }
}

async function testProvider(id) {
    toast('Testing connection...');
    try {
        const res = await fetch(`${API}/api/providers/${id}/test`, { method: 'POST' });
        const data = await res.json();

        if (data.status === 'ok') {
            toast(`✓ ${data.message}`);
        } else {
            toast(`✗ ${data.message}`, 'error');
        }
    } catch (e) {
        toast('Test failed', 'error');
    }
}

// ═══════════════════════════════════════════════════════════════
// VIRTUAL MODELS
// ═══════════════════════════════════════════════════════════════

let modelsCache = [];

async function loadModels() {
    // Also refresh providers cache for the model form dropdowns
    try {
        const [modelsRes, providersRes] = await Promise.all([
            fetch(`${API}/api/models`),
            fetch(`${API}/api/providers`),
        ]);
        const modelsData = await modelsRes.json();
        const providersData = await providersRes.json();
        modelsCache = modelsData.models || [];
        providersCache = providersData.providers || [];
        renderModels(modelsCache);
    } catch (e) {
        toast('Failed to load models', 'error');
    }
}

function renderModels(models) {
    const container = document.getElementById('models-list');

    if (!models.length) {
        container.innerHTML = `
            <div class="empty-state">
                <div class="empty-icon">◫</div>
                <h3>No virtual models</h3>
                <p>Create a virtual model to start routing requests through the gateway</p>
                <button class="btn btn-primary" onclick="openModelModal()">+ NEW MODEL</button>
            </div>
        `;
        return;
    }

    container.innerHTML = models.map(m => `
        <div class="card">
            <div class="card-header">
                <div>
                    <div class="card-title">${esc(m.display_name)}</div>
                    <div class="card-subtitle">Model ID: <strong>${esc(m.id)}</strong></div>
                </div>
                <div class="flex gap-2 items-center">
                    <span class="badge badge-strategy">${esc(m.strategy.toUpperCase().replace('_', ' '))}</span>
                    <button class="btn btn-sm btn-secondary" onclick="editModel('${esc(m.id)}')">EDIT</button>
                    <button class="btn btn-sm btn-danger" onclick="deleteModel('${esc(m.id)}')">DEL</button>
                </div>
            </div>
            ${m.providers.length ? `
                <div class="table-wrap">
                    <table>
                        <thead>
                            <tr>
                                <th>Priority</th>
                                <th>Provider</th>
                                <th>Model Name</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${m.providers.map(p => `
                                <tr>
                                    <td>${p.priority}</td>
                                    <td>${esc(p.provider_name)}</td>
                                    <td class="text-sm">${esc(p.provider_model_name)}</td>
                                </tr>
                            `).join('')}
                        </tbody>
                    </table>
                </div>
            ` : '<p class="text-muted text-sm">No providers linked yet</p>'}
        </div>
    `).join('');
}

function openModelModal(model = null) {
    document.getElementById('model-modal-title').textContent = model ? 'Edit Virtual Model' : 'New Virtual Model';
    document.getElementById('model-edit-id').value = model ? model.id : '';
    document.getElementById('model-display-name').value = model ? model.display_name : '';
    document.getElementById('model-id').value = model ? model.id : '';
    document.getElementById('model-id').disabled = !!model;
    document.getElementById('model-strategy').value = model ? model.strategy : 'single';

    // Clear and populate provider links
    const list = document.getElementById('model-providers-list');
    list.innerHTML = '';

    if (model && model.providers.length) {
        model.providers.forEach(p => addProviderLinkRow(p.provider_id, p.provider_model_name, p.priority));
    } else {
        addProviderLinkRow();
    }

    document.getElementById('model-modal').classList.add('active');
}

function closeModelModal() {
    document.getElementById('model-modal').classList.remove('active');
}

function addProviderLinkRow(providerId = '', modelName = '', priority = 0) {
    const list = document.getElementById('model-providers-list');
    const idx = list.children.length;

    const providerOptions = providersCache.map(p =>
        `<option value="${p.id}" ${p.id === providerId ? 'selected' : ''}>${esc(p.name)}</option>`
    ).join('');

    const row = document.createElement('div');
    row.className = 'provider-link-row';
    row.innerHTML = `
        <div class="form-group">
            <label class="form-label">Provider</label>
            <select class="form-select link-provider-id">
                <option value="">Select...</option>
                ${providerOptions}
            </select>
        </div>
        <div class="form-group">
            <label class="form-label">Model Name</label>
            <input type="text" class="form-input link-model-name" value="${esc(modelName)}" placeholder="e.g. gpt-4o">
        </div>
        <button class="btn btn-sm btn-danger btn-icon" onclick="this.parentElement.remove()" style="margin-bottom:0;align-self:end;">×</button>
    `;
    list.appendChild(row);
}

async function saveModel() {
    const editId = document.getElementById('model-edit-id').value;
    const displayName = document.getElementById('model-display-name').value.trim();
    const modelId = document.getElementById('model-id').value.trim();
    const strategy = document.getElementById('model-strategy').value;

    if (!displayName) {
        toast('Display name is required', 'error');
        return;
    }

    // Gather provider links
    const linkRows = document.querySelectorAll('#model-providers-list .provider-link-row');
    const providers = [];
    let priority = 0;
    linkRows.forEach(row => {
        const pid = row.querySelector('.link-provider-id').value;
        const mname = row.querySelector('.link-model-name').value.trim();
        if (pid && mname) {
            providers.push({ provider_id: pid, provider_model_name: mname, priority: priority++ });
        }
    });

    const payload = {
        display_name: displayName,
        strategy,
        providers,
    };

    if (!editId && modelId) {
        payload.id = modelId;
    }

    try {
        const url = editId ? `${API}/api/models/${editId}` : `${API}/api/models`;
        const method = editId ? 'PUT' : 'POST';

        const res = await fetch(url, {
            method,
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload),
        });

        if (!res.ok) {
            const err = await res.json();
            throw new Error(err.detail || 'Save failed');
        }

        toast(editId ? 'Model updated' : 'Model created');
        closeModelModal();
        loadModels();
    } catch (e) {
        toast(e.message, 'error');
    }
}

function editModel(id) {
    const model = modelsCache.find(m => m.id === id);
    if (model) openModelModal(model);
}

async function deleteModel(id) {
    if (!confirm('Delete this virtual model?')) return;

    try {
        await fetch(`${API}/api/models/${id}`, { method: 'DELETE' });
        toast('Model deleted');
        loadModels();
    } catch (e) {
        toast('Delete failed', 'error');
    }
}

// ═══════════════════════════════════════════════════════════════
// CHAT TEST
// ═══════════════════════════════════════════════════════════════

let chatMessages = [];

async function loadChatModels() {
    try {
        const res = await fetch(`${API}/api/models`);
        const data = await res.json();
        const select = document.getElementById('chat-model-select');

        // Keep current selection
        const current = select.value;
        select.innerHTML = '<option value="">Select a model...</option>';

        (data.models || []).forEach(m => {
            const opt = document.createElement('option');
            opt.value = m.id;
            opt.textContent = `${m.display_name} (${m.id})`;
            select.appendChild(opt);
        });

        if (current) select.value = current;
    } catch (e) {
        toast('Failed to load models for chat', 'error');
    }
}

function clearChat() {
    chatMessages = [];
    const container = document.getElementById('chat-messages');
    container.innerHTML = `
        <div class="empty-state">
            <div class="empty-icon">◨</div>
            <h3>No messages yet</h3>
            <p>Select a model above and start chatting to test your setup</p>
        </div>
    `;
}

function handleChatKey(event) {
    if (event.key === 'Enter' && !event.shiftKey) {
        event.preventDefault();
        sendChatMessage();
    }
}

async function sendChatMessage() {
    const input = document.getElementById('chat-input');
    const modelId = document.getElementById('chat-model-select').value;
    const message = input.value.trim();

    if (!message) return;
    if (!modelId) {
        toast('Select a model first', 'error');
        return;
    }

    // Add user message
    chatMessages.push({ role: 'user', content: message });
    input.value = '';
    renderChatMessages();

    // Add placeholder for assistant
    const assistantIdx = chatMessages.length;
    chatMessages.push({ role: 'assistant', content: '' });
    renderChatMessages();

    // Stream the response
    try {
        const res = await fetch(`${API}/api/chat/test`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                virtual_model_id: modelId,
                messages: chatMessages.slice(0, -1), // Don't send the empty assistant msg
                stream: true,
            }),
        });

        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';

        while (true) {
            const { done, value } = await reader.read();
            if (done) break;

            buffer += decoder.decode(value, { stream: true });
            const lines = buffer.split('\n');
            buffer = lines.pop() || '';

            for (const line of lines) {
                if (line.startsWith('data: ')) {
                    const payload = line.slice(6).trim();
                    if (payload === '[DONE]') continue;

                    try {
                        const json = JSON.parse(payload);

                        // Check for error
                        if (json.error) {
                            chatMessages[assistantIdx].content += `\n[ERROR: ${typeof json.error === 'string' ? json.error : JSON.stringify(json.error)}]`;
                            renderChatMessages();
                            continue;
                        }

                        // Extract delta content
                        const delta = json.choices?.[0]?.delta?.content;
                        if (delta) {
                            chatMessages[assistantIdx].content += delta;
                            renderChatMessages();
                        }
                    } catch (parseErr) {
                        // Skip non-JSON lines
                    }
                }
            }
        }

        // If assistant message is still empty, show a note
        if (!chatMessages[assistantIdx].content) {
            chatMessages[assistantIdx].content = '[No response received]';
            renderChatMessages();
        }

    } catch (e) {
        chatMessages[assistantIdx].content = `[Error: ${e.message}]`;
        renderChatMessages();
    }
}

function renderChatMessages() {
    const container = document.getElementById('chat-messages');

    if (!chatMessages.length) {
        container.innerHTML = `
            <div class="empty-state">
                <div class="empty-icon">◨</div>
                <h3>No messages yet</h3>
                <p>Select a model above and start chatting to test your setup</p>
            </div>
        `;
        return;
    }

    container.innerHTML = chatMessages.map(m => `
        <div class="chat-message">
            <div class="chat-avatar ${m.role}">
                ${m.role === 'user' ? 'U' : 'AI'}
            </div>
            <div class="chat-bubble ${m.role}">
                ${m.content ? escHtml(m.content) : '<span class="spinner"></span>'}
            </div>
        </div>
    `).join('');

    // Auto-scroll
    container.scrollTop = container.scrollHeight;
}

// ═══════════════════════════════════════════════════════════════
// SETTINGS
// ═══════════════════════════════════════════════════════════════

async function loadSettings() {
    try {
        const res = await fetch(`${API}/api/settings`);
        const data = await res.json();
        const settings = data.settings || {};

        document.getElementById('settings-api-key').value = settings.gateway_key || '';

        // Generate snippets
        const key = settings.gateway_key || 'YOUR_KEY';
        document.getElementById('settings-vscode-snippet').value =
            `"openai.apiKey": "${key}", "openai.baseUrl": "http://localhost:1188/v1"`;
        document.getElementById('settings-python-snippet').value =
            `OpenAI(api_key="${key}", base_url="http://localhost:1188/v1")`;
    } catch (e) {
        toast('Failed to load settings', 'error');
    }
}

async function updateGatewayKey() {
    const newKey = document.getElementById('settings-new-key').value.trim();
    if (!newKey) {
        toast('Enter a new key', 'error');
        return;
    }

    try {
        const res = await fetch(`${API}/api/settings`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ gateway_key: newKey }),
        });

        if (!res.ok) throw new Error('Update failed');

        toast('Gateway key updated');
        document.getElementById('settings-new-key').value = '';
        loadSettings();
    } catch (e) {
        toast(e.message, 'error');
    }
}

function copyToClipboard(elementId) {
    const input = document.getElementById(elementId);
    navigator.clipboard.writeText(input.value).then(
        () => toast('Copied!'),
        () => {
            // Fallback
            input.select();
            document.execCommand('copy');
            toast('Copied!');
        }
    );
}

// ═══════════════════════════════════════════════════════════════
// HELPERS
// ═══════════════════════════════════════════════════════════════

function esc(str) {
    if (!str) return '';
    return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');
}

function escHtml(str) {
    // Preserve newlines as <br> for chat display
    return esc(str).replace(/\n/g, '<br>');
}

// ═══════════════════════════════════════════════════════════════
// INIT
// ═══════════════════════════════════════════════════════════════

loadProviders();
