// Function to handle emergency stop
function emergencyStop() {
    if (confirm('Are you sure you want to initiate emergency stop for all vaults? This is a critical action.')) {
        fetch('/admin-dashboard/api/vault/action/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/x-www-form-urlencoded',
                'X-CSRFToken': getCSRFToken()
            },
            body: 'action=emergency_all'
        })
        .then(response => response.json())
        .then(data => {
            if (data.error) {
                showAlert(data.error, 'error');
            } else {
                showAlert('Emergency stop initiated for all vaults', 'success');
                setTimeout(() => window.location.reload(), 1500);
            }
        })
        .catch(error => showAlert('Error: ' + error, 'error'));
    }
}

// Function to handle maintenance mode
function maintenanceMode(vaultId = null) {
    const action = vaultId ? 'maintenance' : 'maintenance_all';
    const body = vaultId ? `action=maintenance&vault_id=${vaultId}` : 'action=maintenance_all';
    
    fetch('/admin-dashboard/api/vault/action/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/x-www-form-urlencoded',
            'X-CSRFToken': getCSRFToken()
        },
        body: body
    })
    .then(response => response.json())
    .then(data => {
        if (data.error) {
            showAlert(data.error, 'error');
        } else {
            showAlert('Maintenance mode activated successfully', 'success');
            setTimeout(() => window.location.reload(), 1500);
        }
    })
    .catch(error => showAlert('Error: ' + error, 'error'));
}

// Function to sync vaults
function syncVaults() {
    fetch('/admin-dashboard/api/vault/action/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/x-www-form-urlencoded',
            'X-CSRFToken': getCSRFToken()
        },
        body: 'action=sync_all'
    })
    .then(response => response.json())
    .then(data => {
        if (data.error) {
            showAlert(data.error, 'error');
        } else {
            showAlert('Vault sync initiated', 'success');
        }
    })
    .catch(error => showAlert('Error: ' + error, 'error'));
}

// Function to run security scan
function runSecurityScan(vaultId = null) {
    const body = vaultId ? `vault_id=${vaultId}` : '';
    fetch('/admin-dashboard/api/vault/security-scan/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/x-www-form-urlencoded',
            'X-CSRFToken': getCSRFToken()
        },
        body: body
    })
    .then(response => response.json())
    .then(data => {
        if (data.error) {
            showAlert(data.error, 'error');
        } else {
            showAlert('Security scan initiated', 'success');
        }
    })
    .catch(error => showAlert('Error: ' + error, 'error'));
}

// Function to update vault settings
function updateVaultSettings(vaultId, settings) {
    fetch('/admin-dashboard/api/vault/settings/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCSRFToken()
        },
        body: JSON.stringify({
            vault_id: vaultId,
            ...settings
        })
    })
    .then(response => response.json())
    .then(data => {
        if (data.error) {
            showAlert(data.error, 'error');
        } else {
            showAlert('Vault settings updated successfully', 'success');
            setTimeout(() => window.location.reload(), 1500);
        }
    })
    .catch(error => showAlert('Error: ' + error, 'error'));
}

// Function to manage vault
function openManageVaultModal(vaultId, vaultName) {
    // Implementation depends on your UI framework/library
    // This is just a placeholder
    console.log(`Managing vault ${vaultId}: ${vaultName}`);
}

// Helper function to get CSRF token
function getCSRFToken() {
    const name = 'csrftoken';
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}

// Helper function to show alerts
function showAlert(message, type = 'info') {
    // Implementation depends on your UI framework/library
    // This is just a placeholder
    alert(message);
}