const API_URL = 'http://127.0.0.1:8080/api';

const elements = {
    statusIndicator: document.getElementById('status-indicator'),
    statusText: document.querySelector('#status-indicator .text'),
    saveBtn: document.getElementById('save-btn'),
    toast: document.getElementById('toast'),
    inputs: document.querySelectorAll('input')
};

// Fetch current configuration from daemon
async function loadConfig() {
    try {
        const response = await fetch(`${API_URL}/config`);
        if (!response.ok) throw new Error('Daemon not responding');
        
        const config = await response.json();
        
        // Populate inputs
        elements.inputs.forEach(input => {
            if (config[input.id] !== undefined) {
                input.value = config[input.id];
            }
        });
    } catch (error) {
        console.error('Error loading config:', error);
    }
}

// Fetch connection status periodically
async function updateStatus() {
    try {
        const response = await fetch(`${API_URL}/status`);
        const status = await response.json();
        
        if (status.connected) {
            elements.statusIndicator.classList.remove('offline');
            elements.statusIndicator.classList.add('online');
            elements.statusText.textContent = `Connected (${status.port})`;
        } else {
            elements.statusIndicator.classList.remove('online');
            elements.statusIndicator.classList.add('offline');
            elements.statusText.textContent = 'Disconnected';
        }
    } catch (error) {
        elements.statusIndicator.classList.remove('online');
        elements.statusIndicator.classList.add('offline');
        elements.statusText.textContent = 'Daemon Offline';
    }
}

// Save configuration back to daemon
async function saveConfig() {
    const config = {};
    elements.inputs.forEach(input => {
        config[input.id] = input.value;
    });

    try {
        const originalText = elements.saveBtn.textContent;
        elements.saveBtn.textContent = 'Saving...';
        
        const response = await fetch(`${API_URL}/config`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(config)
        });

        if (response.ok) {
            showToast();
        }
        
        elements.saveBtn.textContent = originalText;
    } catch (error) {
        console.error('Error saving config:', error);
        alert('Failed to save configuration. Is the daemon running?');
        elements.saveBtn.textContent = 'Save to Device';
    }
}

function showToast() {
    elements.toast.classList.remove('hidden');
    setTimeout(() => {
        elements.toast.classList.add('hidden');
    }, 3000);
}

// Event Listeners
elements.saveBtn.addEventListener('click', saveConfig);

// Init
loadConfig();
updateStatus();
setInterval(updateStatus, 2000);
