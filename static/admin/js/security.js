// Security management functionality
document.addEventListener('DOMContentLoaded', function() {
    // Filter form handling
    const filterForm = document.querySelector('#security-filter-form');
    if (filterForm) {
        filterForm.addEventListener('change', function() {
            this.submit();
        });
    }

    // IP Block modal
    const addIpModal = document.querySelector('#add-ip-modal');
    const openModalBtn = document.querySelector('#open-ip-modal-btn');
    const closeModalBtn = document.querySelector('#close-ip-modal-btn');
    
    if (openModalBtn && closeModalBtn) {
        openModalBtn.addEventListener('click', () => {
            addIpModal.classList.remove('hidden');
        });
        
        closeModalBtn.addEventListener('click', () => {
            addIpModal.classList.add('hidden');
        });
    }

    // IP validation
    const ipInput = document.querySelector('#ip_address');
    if (ipInput) {
        ipInput.addEventListener('input', function() {
            const ipPattern = /^(?:[0-9]{1,3}\.){3}[0-9]{1,3}$/;
            if (!ipPattern.test(this.value)) {
                this.setCustomValidity('Please enter a valid IP address (e.g., 192.168.1.1)');
            } else {
                this.setCustomValidity('');
            }
        });
    }

    // Event resolution form
    const resolutionForm = document.querySelector('#event-resolution-form');
    if (resolutionForm) {
        resolutionForm.addEventListener('submit', async function(e) {
            e.preventDefault();
            
            try {
                const response = await fetch(this.action, {
                    method: 'POST',
                    body: new FormData(this),
                    headers: {
                        'X-CSRFToken': getCsrfToken()
                    }
                });
                
                if (!response.ok) throw new Error('Failed to resolve event');
                
                const result = await response.json();
                if (result.status === 'success') {
                    showNotification('Event resolved successfully', 'success');
                    setTimeout(() => window.location.reload(), 1500);
                } else {
                    showNotification(result.error || 'Failed to resolve event', 'error');
                }
            } catch (error) {
                showNotification('An error occurred while resolving the event', 'error');
                console.error('Error:', error);
            }
        });
    }

    // IP block removal confirmation
    const removeIpForms = document.querySelectorAll('.remove-ip-form');
    removeIpForms.forEach(form => {
        form.addEventListener('submit', function(e) {
            if (!confirm('Are you sure you want to remove this IP block?')) {
                e.preventDefault();
            }
        });
    });
});

// Helper function to get CSRF token
function getCsrfToken() {
    const csrfCookie = document.cookie.split(';')
        .find(cookie => cookie.trim().startsWith('csrftoken='));
    return csrfCookie ? csrfCookie.split('=')[1] : null;
}

// Notification helper
function showNotification(message, type = 'info') {
    const notificationDiv = document.createElement('div');
    notificationDiv.className = `fixed top-4 right-4 px-6 py-3 rounded-lg shadow-lg ${
        type === 'success' ? 'bg-green-500' : 
        type === 'error' ? 'bg-red-500' : 
        'bg-blue-500'} text-white`;
    notificationDiv.textContent = message;
    document.body.appendChild(notificationDiv);
    setTimeout(() => notificationDiv.remove(), 3000);
}