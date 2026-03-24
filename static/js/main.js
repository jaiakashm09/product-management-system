// Main JavaScript file for Inventory Management System

// Utility Functions
function formatCurrency(value) {
    return new Intl.NumberFormat('en-US', {
        style: 'currency',
        currency: 'USD',
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
    }).format(value);
}

function formatNumber(value) {
    return new Intl.NumberFormat('en-US').format(value);
}

function formatDate(date) {
    return new Date(date).toLocaleDateString('en-US', {
        year: 'numeric',
        month: 'short',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
    });
}

function showToast(message, type = 'info') {
    // Create toast container if it doesn't exist
    let toastContainer = document.querySelector('.toast-container');
    if (!toastContainer) {
        toastContainer = document.createElement('div');
        toastContainer.className = 'toast-container position-fixed bottom-0 end-0 p-3';
        document.body.appendChild(toastContainer);
    }
    
    // Create toast
    const toastId = 'toast-' + Date.now();
    const toastHtml = `
        <div id="${toastId}" class="toast align-items-center text-white bg-${type} border-0" role="alert">
            <div class="d-flex">
                <div class="toast-body">
                    ${message}
                </div>
                <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
            </div>
        </div>
    `;
    
    toastContainer.insertAdjacentHTML('beforeend', toastHtml);
    
    const toastElement = document.getElementById(toastId);
    const toast = new bootstrap.Toast(toastElement, { autohide: true, delay: 3000 });
    toast.show();
    
    // Remove toast after it's hidden
    toastElement.addEventListener('hidden.bs.toast', function() {
        this.remove();
    });
}

function showLoading(button) {
    const originalText = button.innerHTML;
    button.disabled = true;
    button.innerHTML = '<span class="spinner-border spinner-border-sm" role="status"></span> Loading...';
    return originalText;
}

function hideLoading(button, originalText) {
    button.disabled = false;
    button.innerHTML = originalText;
}

function handleApiError(error, defaultMessage = 'An error occurred') {
    console.error('API Error:', error);
    
    let message = defaultMessage;
    if (error.response && error.response.data && error.response.data.error) {
        message = error.response.data.error;
    } else if (error.message) {
        message = error.message;
    }
    
    showToast(message, 'danger');
}

// API Request Wrapper
async function apiRequest(url, options = {}) {
    const defaultOptions = {
        headers: {
            'Content-Type': 'application/json'
        }
    };
    
    const fetchOptions = { ...defaultOptions, ...options };
    
    if (fetchOptions.body && typeof fetchOptions.body === 'object') {
        fetchOptions.body = JSON.stringify(fetchOptions.body);
    }
    
    try {
        const response = await fetch(url, fetchOptions);
        const data = await response.json();
        
        if (!response.ok) {
            throw {
                response: {
                    data: data
                },
                message: data.error || `HTTP error ${response.status}`
            };
        }
        
        return data;
    } catch (error) {
        throw error;
    }
}

// Table Sorting
function sortTable(table, column, ascending = true) {
    const tbody = table.querySelector('tbody');
    const rows = Array.from(tbody.querySelectorAll('tr'));
    
    const sortedRows = rows.sort((a, b) => {
        const aValue = a.children[column].textContent.trim();
        const bValue = b.children[column].textContent.trim();
        
        // Try to parse as number
        const aNum = parseFloat(aValue.replace(/[^0-9.-]/g, ''));
        const bNum = parseFloat(bValue.replace(/[^0-9.-]/g, ''));
        
        if (!isNaN(aNum) && !isNaN(bNum)) {
            return ascending ? aNum - bNum : bNum - aNum;
        }
        
        // Fall back to string comparison
        return ascending 
            ? aValue.localeCompare(bValue)
            : bValue.localeCompare(aValue);
    });
    
    tbody.innerHTML = '';
    sortedRows.forEach(row => tbody.appendChild(row));
}

// Table Filtering
function filterTable(table, searchTerm, columns = null) {
    const rows = table.querySelectorAll('tbody tr');
    const term = searchTerm.toLowerCase();
    
    rows.forEach(row => {
        let match = false;
        const cells = row.querySelectorAll('td');
        
        if (columns) {
            // Search only specified columns
            for (const col of columns) {
                if (col < cells.length) {
                    const text = cells[col].textContent.toLowerCase();
                    if (text.includes(term)) {
                        match = true;
                        break;
                    }
                }
            }
        } else {
            // Search all columns
            for (const cell of cells) {
                if (cell.textContent.toLowerCase().includes(term)) {
                    match = true;
                    break;
                }
            }
        }
        
        row.style.display = match ? '' : 'none';
    });
}

// Export to CSV
function exportToCSV(table, filename = 'export.csv') {
    const rows = [];
    const headers = [];
    
    // Get headers
    table.querySelectorAll('thead th').forEach(th => {
        headers.push(th.textContent.trim());
    });
    rows.push(headers.join(','));
    
    // Get data
    table.querySelectorAll('tbody tr').forEach(tr => {
        if (tr.style.display !== 'none') {
            const row = [];
            tr.querySelectorAll('td').forEach(td => {
                let text = td.textContent.trim();
                // Escape commas and quotes
                if (text.includes(',') || text.includes('"')) {
                    text = `"${text.replace(/"/g, '""')}"`;
                }
                row.push(text);
            });
            rows.push(row.join(','));
        }
    });
    
    // Create and download file
    const csv = rows.join('\n');
    const blob = new Blob([csv], { type: 'text/csv' });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    window.URL.revokeObjectURL(url);
}

// Chart Colors
const chartColors = {
    primary: '#4e73df',
    success: '#1cc88a',
    info: '#36b9cc',
    warning: '#f6c23e',
    danger: '#e74a3b',
    secondary: '#858796',
    dark: '#5a5c69',
    light: '#f8f9fc'
};

// Common Chart Options
const chartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
        legend: {
            display: true,
            position: 'bottom'
        },
        tooltip: {
            backgroundColor: 'rgba(0,0,0,0.8)',
            titleColor: '#fff',
            bodyColor: '#fff',
            borderColor: '#4e73df',
            borderWidth: 1
        }
    }
};

// Initialize tooltips
document.addEventListener('DOMContentLoaded', function() {
    // Initialize Bootstrap tooltips
    const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.map(function(tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });
    
    // Initialize Bootstrap popovers
    const popoverTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="popover"]'));
    popoverTriggerList.map(function(popoverTriggerEl) {
        return new bootstrap.Popover(popoverTriggerEl);
    });
    
    // Add fade-in animation to main content
    document.querySelector('main')?.classList.add('fade-in');
});

// Handle AJAX form submissions
document.addEventListener('submit', async function(e) {
    const form = e.target;
    if (form.classList.contains('ajax-form')) {
        e.preventDefault();
        
        const submitButton = form.querySelector('button[type="submit"]');
        const originalText = showLoading(submitButton);
        
        try {
            const formData = new FormData(form);
            const data = Object.fromEntries(formData.entries());
            
            const response = await apiRequest(form.action, {
                method: form.method || 'POST',
                body: data
            });
            
            if (response.success) {
                showToast(response.message || 'Operation completed successfully', 'success');
                
                // Trigger success event
                form.dispatchEvent(new CustomEvent('ajax-success', { detail: response }));
                
                // Reset form if needed
                if (form.classList.contains('reset-on-success')) {
                    form.reset();
                }
            } else {
                throw new Error(response.error || 'Operation failed');
            }
        } catch (error) {
            handleApiError(error);
            form.dispatchEvent(new CustomEvent('ajax-error', { detail: error }));
        } finally {
            hideLoading(submitButton, originalText);
        }
    }
});

// Handle DELETE requests
document.addEventListener('click', async function(e) {
    const deleteButton = e.target.closest('.delete-btn');
    if (deleteButton) {
        e.preventDefault();
        
        if (!confirm('Are you sure you want to delete this item?')) {
            return;
        }
        
        const url = deleteButton.getAttribute('href') || deleteButton.dataset.url;
        const originalText = showLoading(deleteButton);
        
        try {
            const response = await apiRequest(url, {
                method: 'DELETE'
            });
            
            if (response.success) {
                showToast(response.message || 'Item deleted successfully', 'success');
                
                // Remove the row if in a table
                const row = deleteButton.closest('tr');
                if (row) {
                    row.remove();
                }
                
                // Trigger delete event
                deleteButton.dispatchEvent(new CustomEvent('delete-success', { detail: response }));
            } else {
                throw new Error(response.error || 'Delete failed');
            }
        } catch (error) {
            handleApiError(error);
        } finally {
            hideLoading(deleteButton, originalText);
        }
    }
});

// Session timeout warning
let sessionTimeout;
const SESSION_WARNING_TIME = 5 * 60 * 1000; // 5 minutes before timeout

function resetSessionTimer() {
    if (sessionTimeout) {
        clearTimeout(sessionTimeout);
    }
    
    sessionTimeout = setTimeout(() => {
        showToast('Your session will expire soon. Please save your work.', 'warning');
    }, SESSION_WARNING_TIME);
}

// Reset timer on user activity
['click', 'keypress', 'scroll', 'mousemove'].forEach(event => {
    document.addEventListener(event, resetSessionTimer);
});

// Initialize session timer
resetSessionTimer();