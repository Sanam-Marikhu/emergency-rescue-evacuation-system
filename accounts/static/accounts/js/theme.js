
document.addEventListener('DOMContentLoaded', function () {
    const themeSelect = document.querySelector('select[name="theme"]');

    if (!themeSelect) return;

    themeSelect.addEventListener('change', async function () {
        const selectedTheme = this.value;
        const form = this.closest('form');
        const csrfToken = form.querySelector(
            '[name="csrfmiddlewaretoken"]'
        ).value;

        // Apply the theme immediately
        document.body.dataset.theme = selectedTheme;

        try {
            const response = await fetch(form.action, {
                method: 'POST',
                headers: {
                    'X-CSRFToken': csrfToken,
                    'X-Requested-With': 'XMLHttpRequest'
                },
                body: new FormData(form),
                credentials: 'same-origin'
            });

            if (!response.ok) {
                throw new Error('Could not save theme preference.');
            }
        } catch (error) {
            console.error('Theme update failed:', error);
            alert('Could not save your theme preference. Please try again.');
        }
    });
});
