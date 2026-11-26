// SCROLL HANDLER
document.addEventListener('DOMContentLoaded', function() {
    const scrollButton = document.createElement('button');
    scrollButton.innerHTML = '↑';
    scrollButton.className = 'scroll-to-top';
    scrollButton.id = 'scrollToTop';
    document.body.appendChild(scrollButton);
    window.addEventListener('scroll', function() {
        const button = document.getElementById('scrollToTop');
        if (window.pageYOffset > 300) button.classList.add('show');
        else button.classList.remove('show');
    });
    document.getElementById('scrollToTop').addEventListener('click', function() {
        window.scrollTo({ top: 0, behavior: 'smooth' });
    });
});
