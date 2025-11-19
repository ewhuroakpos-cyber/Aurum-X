// Mobile Navigation Toggle
function toggleMobileMenu() {
    const menu = document.querySelector('.mobile-menu');
    menu.classList.toggle('active');
}

// Table Responsiveness
document.addEventListener('DOMContentLoaded', function() {
    const tables = document.querySelectorAll('table');
    tables.forEach(table => {
        table.classList.add('responsive-table');
    });
});

// Dynamic Text Scaling
function updateResponsiveText() {
    const responsiveTexts = document.querySelectorAll('.responsive-text');
    responsiveTexts.forEach(text => {
        if (window.innerWidth <= 768) {
            if (text.tagName === 'H1') {
                text.style.fontSize = `calc(1.5rem + 2vw)`;
            } else if (text.tagName === 'H2') {
                text.style.fontSize = `calc(1.25rem + 1vw)`;
            } else {
                text.style.fontSize = `calc(0.875rem + 0.5vw)`;
            }
        } else {
            text.style.fontSize = '';
        }
    });
}

// Initialize responsive features
document.addEventListener('DOMContentLoaded', function() {
    updateResponsiveText();
    window.addEventListener('resize', updateResponsiveText);
});