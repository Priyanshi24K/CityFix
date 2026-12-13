
/* =========================================
   CITYFIX - MAIN JAVASCRIPT
========================================= */

// 1. Automatically close flash messages
document.addEventListener("DOMContentLoaded", function () {

    const alerts = document.querySelectorAll(".alert");

    alerts.forEach(function (alert) {

        setTimeout(function () {

            if (typeof bootstrap !== "undefined") {
                const alertInstance =
                    bootstrap.Alert.getOrCreateInstance(alert);

                alertInstance.close();
            }

        }, 5000);

    });

});


// 2. Registration form password validation
document.addEventListener("DOMContentLoaded", function () {

    const registerForm = document.getElementById("registerForm");

    if (registerForm) {

        registerForm.addEventListener("submit", function (event) {

            const password =
                document.getElementById("registerPassword");

            const confirmPassword =
                document.getElementById("confirmPassword");

            const passwordError =
                document.getElementById("passwordError");

            if (password && confirmPassword) {

                if (password.value !== confirmPassword.value) {

                    event.preventDefault();

                    if (passwordError) {
                        passwordError.textContent =
                            "Passwords do not match.";

                        passwordError.style.display = "block";
                    }

                    confirmPassword.focus();

                } else if (passwordError) {

                    passwordError.textContent = "";
                    passwordError.style.display = "none";

                }

            }

        });

    }

});


// 3. Password visibility toggle
document.addEventListener("DOMContentLoaded", function () {

    const passwordToggles =
        document.querySelectorAll("[data-toggle-password]");

    passwordToggles.forEach(function (toggle) {

        toggle.addEventListener("click", function () {

            const inputId =
                toggle.getAttribute("data-toggle-password");

            const passwordInput =
                document.getElementById(inputId);

            if (passwordInput) {

                passwordInput.type =
                    passwordInput.type === "password"
                        ? "text"
                        : "password";

            }

        });

    });

});


// 4. Confirm before deleting a record
document.addEventListener("DOMContentLoaded", function () {

    const deleteButtons =
        document.querySelectorAll("[data-confirm-delete]");

    deleteButtons.forEach(function (button) {

        button.addEventListener("click", function (event) {

            const confirmed = confirm(
                "Are you sure you want to delete this record?"
            );

            if (!confirmed) {
                event.preventDefault();
            }

        });

    });

});


// 5. Highlight active navigation link
document.addEventListener("DOMContentLoaded", function () {

    const currentPath = window.location.pathname;

    const navLinks =
        document.querySelectorAll(".navbar .nav-link");

    navLinks.forEach(function (link) {

        const linkPath = new URL(
            link.href,
            window.location.origin
        ).pathname;

        if (
            linkPath === currentPath &&
            currentPath !== "/"
        ) {

            link.classList.add("active");

        }

    });

});
