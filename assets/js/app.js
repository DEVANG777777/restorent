document.addEventListener('click', function (event) {
    var target = event.target.closest('[data-confirm]');

    if (!target) {
        return;
    }

    if (!window.confirm(target.getAttribute('data-confirm'))) {
        event.preventDefault();
    }
});

// Automatic CSRF Token Injection for all forms
document.addEventListener('DOMContentLoaded', function () {
    var csrfMeta = document.querySelector('meta[name="csrf-token"]');
    if (!csrfMeta) return;
    var token = csrfMeta.getAttribute('content');
    if (!token) return;

    document.querySelectorAll('form[method="post"], form[method="POST"]').forEach(function (form) {
        if (!form.querySelector('input[name="_csrf_token"]')) {
            var input = document.createElement('input');
            input.type = 'hidden';
            input.name = '_csrf_token';
            input.value = token;
            form.prepend(input);
        }
    });
});
