
"use strict";

const loginForm = document.getElementById("login-form");
const registerForm = document.getElementById("register-form");
const messageBox = document.getElementById("form-message");
const submitButton = document.getElementById("submit-button");


// DISPLAY FORM MESSAGES

function showMessage(message, type = "error") {
    if (!messageBox) return;

    messageBox.textContent = message;
    messageBox.className = `form-message ${type}`;
    messageBox.hidden = false;
}

function clearMessage() {
    if (!messageBox) return;

    messageBox.textContent = "";
    messageBox.hidden = true;
}


// LOADING STATE

function setLoading(loading, text) {
    if (!submitButton) return;

    submitButton.disabled = loading;
    submitButton.textContent = text;
}


// PASSWORD VISIBILITY

document.querySelectorAll(".password-toggle")
    .forEach(button => {

        button.addEventListener("click", () => {

            const input = document.getElementById(
                button.dataset.target
            );

            if (!input) return;

            const isHidden = input.type === "password";

            input.type = isHidden ? "text" : "password";

            button.textContent = isHidden ? "Hide" : "Show";

            button.setAttribute(
                "aria-label",
                isHidden ? "Hide password" : "Show password"
            );

        });

    });


// API REQUEST

async function postJSON(url, payload) {

    const response = await fetch(url, {

        method: "POST",

        headers: {
            "Content-Type": "application/json"
        },

        body: JSON.stringify(payload)

    });

    const data = await response.json().catch(() => ({}));

    if (response.status === 429) {
        throw new Error(
            "Too many attempts. Please wait a minute and try again."
        );
    }

    if (!response.ok) {

        let errorMessage = "Something went wrong. Please try again.";

        if (typeof data.detail === "string") {
            errorMessage = data.detail;
        } else if (Array.isArray(data.detail)) {
            errorMessage = data.detail
                .map(item => item.msg)
                .join(" ");
        }

        throw new Error(errorMessage);
    }

    return data;
}


// STUDENT AND OPERATOR LOGIN

if (loginForm) {

    loginForm.addEventListener("submit", async event => {

        event.preventDefault();

        clearMessage();

        const email = document
            .getElementById("email")
            .value.trim();

        const password = document
            .getElementById("password")
            .value;

        setLoading(true, "Signing in...");

        try {

            const data = await postJSON(
                "/api/users/login",
                { email, password }
            );

            if (
                !data.access_token ||
                !["Student", "Operator"].includes(data.role)
            ) {
                throw new Error("Invalid login response.");
            }

            sessionStorage.setItem(
                "access_token",
                data.access_token
            );

            sessionStorage.setItem(
                "user_id",
                data.user_id
            );

            sessionStorage.setItem(
                "username",
                data.username
            );

            sessionStorage.setItem(
                "role",
                data.role
            );

            if (data.role === "Student") {

                window.location.replace("/student");

            } else {

                window.location.replace("/operator");

            }

        } catch (error) {

            showMessage(
                error.message || "Unable to sign in."
            );

            setLoading(false, "Sign in");

        }

    });

}


// STUDENT REGISTRATION

if (registerForm) {

    registerForm.addEventListener("submit", async event => {

        event.preventDefault();

        clearMessage();

        const username = document
            .getElementById("username")
            .value.trim();

        const email = document
            .getElementById("email")
            .value.trim();

        const password = document
            .getElementById("password")
            .value;

        const confirmPassword = document
            .getElementById("confirm-password")
            .value;

        if (username.length < 3) {
            showMessage(
                "Username must have at least 3 characters."
            );
            return;
        }

        if (password.length < 8) {
            showMessage(
                "Password must have at least 8 characters."
            );
            return;
        }

        if (password !== confirmPassword) {
            showMessage("Passwords do not match.");
            return;
        }

        setLoading(true, "Creating account...");

        try {

            await postJSON(
                "/api/users/register",
                { username, email, password }
            );

            registerForm.reset();

            showMessage(
                "Account created successfully! Redirecting to login...",
                "success"
            );

            setLoading(true, "Account created!");

            setTimeout(() => {

                window.location.replace("/login");

            }, 1500);

        } catch (error) {

            showMessage(
                error.message || "Unable to create account."
            );

            setLoading(false, "Create account");

        }

    });

}
