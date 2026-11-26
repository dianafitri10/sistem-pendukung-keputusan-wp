document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('.password-toggle').forEach(function (button) {
        button.addEventListener('click', function () {
            const input = document.getElementById(button.dataset.target);
            if (!input) return;
            input.type = input.type === 'password' ? 'text' : 'password';
            button.textContent = input.type === 'password' ? '👁' : '🙈';
        });
    });

    const authSegment = document.querySelector('.auth-segment');
    if (authSegment) {
        authSegment.querySelectorAll('.segment-link').forEach(function (link) {
            link.addEventListener('click', function (event) {
                if (link.dataset.target === authSegment.dataset.page) return;
                event.preventDefault();
                authSegment.querySelectorAll('.segment-link').forEach(function (item) { item.classList.remove('active'); });
                link.classList.add('active');
                authSegment.classList.toggle('to-register', link.dataset.target === 'register');
                authSegment.classList.toggle('to-login', link.dataset.target === 'login');
                window.setTimeout(function () { window.location.href = link.href; }, 260);
            });
        });
    }

    const passwordInput = document.getElementById('registerPassword') || document.getElementById('resetPassword');
    const confirmInput = document.getElementById('confirmPassword') || document.getElementById('resetConfirmPassword');
    const confirmHint = document.getElementById('confirmPasswordHint') || document.getElementById('resetConfirmPasswordHint');
    const rules = {
        min_length: function (value) { return value.length >= 7; },
        uppercase: function (value) { return /[A-Z]/.test(value); },
        lowercase: function (value) { return /[a-z]/.test(value); },
        digit: function (value) { return /\d/.test(value); },
        symbol: function (value) { return /[^A-Za-z0-9]/.test(value); },
        no_space: function (value) { return !/\s/.test(value); }
    };

    function updateConfirm() {
        if (!confirmInput || !confirmHint || !passwordInput) return;
        if (!confirmInput.value) {
            confirmHint.textContent = 'Konfirmasi harus sama dengan kata sandi.';
            confirmHint.className = 'hint-neutral';
        } else if (confirmInput.value === passwordInput.value) {
            confirmHint.textContent = 'Konfirmasi kata sandi sudah sama.';
            confirmHint.className = 'hint-success';
        } else {
            confirmHint.textContent = 'Konfirmasi kata sandi belum sama.';
            confirmHint.className = 'hint-danger';
        }
    }

    function updateChecklist() {
        if (!passwordInput) return;
        const value = passwordInput.value;
        document.querySelectorAll('.password-check-item').forEach(function (item) {
            const passed = rules[item.dataset.check](value);
            item.classList.toggle('passed', passed);
            item.classList.toggle('failed', !passed && value.length > 0);
        });
        updateConfirm();
    }

    if (passwordInput) passwordInput.addEventListener('input', updateChecklist);
    if (confirmInput) confirmInput.addEventListener('input', updateConfirm);
});
