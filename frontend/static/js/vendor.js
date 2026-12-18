// Vendor Dashboard JavaScript Utilities

// Auto-dismiss alerts after 5 seconds
document.addEventListener('DOMContentLoaded', function() {
    const alerts = document.querySelectorAll('.alert-dismissible');
    alerts.forEach(alert => {
        setTimeout(() => {
            const bsAlert = new bootstrap.Alert(alert);
            bsAlert.close();
        }, 5000);
    });
});

// Format currency
function formatCurrency(cents) {
    return '€' + (cents / 100).toFixed(2);
}

// Format date
function formatDate(dateString) {
    if (!dateString) return 'TBD';
    const date = new Date(dateString);
    return date.toLocaleDateString('pt-PT');
}

// Show loading spinner
function showLoading(element) {
    element.innerHTML = '<div class="text-center"><div class="spinner-border text-primary"></div></div>';
}

// Console log for debugging
console.log('Vendor Dashboard JS loaded');
