
"use strict";

const $ = id => document.getElementById(id);

const token = sessionStorage.getItem("access_token");

let selectedFile = null;
let uploadedDocument = null;
let quotation = null;
let quotedSpecs = null;
let currentOrder = null;
let currentPage = "home";

let activeOrders = [];
let completedOrders = [];


// AUTHENTICATION

function logout() {

    sessionStorage.removeItem("access_token");
    sessionStorage.removeItem("user_id");
    sessionStorage.removeItem("username");
    sessionStorage.removeItem("role");

    window.location.replace("/login");

}


// FORMATTING

function money(value) {

    return new Intl.NumberFormat("en-PH", {
        style: "currency",
        currency: "PHP"
    }).format(Number(value || 0));

}

function createElement(tag, className, content) {

    const element = document.createElement(tag);

    if (className) {
        element.className = className;
    }

    if (content !== undefined) {
        element.textContent = content;
    }

    return element;

}

function showNotice(message, type = "error") {

    $("notice").textContent = message;
    $("notice").className = `form-message ${type}`;
    $("notice").hidden = false;

    window.scrollTo({
        top: 0,
        behavior: "smooth"
    });

}

function clearNotice() {

    $("notice").hidden = true;
    $("notice").textContent = "";

}

function setBusy(button, busy, text) {

    button.disabled = busy;

    if (text) {
        button.textContent = text;
    }

}


// BACKEND API CONNECTION

async function api(path, options = {}) {

    const headers = new Headers(options.headers || {});

    headers.set("Authorization", `Bearer ${token}`);

    if (options.body && !(options.body instanceof FormData)) {
        headers.set("Content-Type", "application/json");
    }

    const response = await fetch(path, {
        ...options,
        headers
    });

    const data = await response.json().catch(() => ({}));

    if (response.status === 401) {

        logout();
        throw new Error("Your session has expired.");

    }

    if (response.status === 429) {
        throw new Error("Too many requests. Please try again later.");
    }

    if (!response.ok) {

        let message = "Unable to complete the request.";

        if (typeof data.detail === "string") {
            message = data.detail;
        } else if (Array.isArray(data.detail)) {
            message = data.detail.map(item => item.msg).join(" ");
        }

        throw new Error(message);

    }

    return data;

}


// PAGE NAVIGATION

async function showPage(page) {

    if (page === "customize" && !uploadedDocument) {
        page = "home";
    }

    if (page === "checkout" && !quotation) {
        page = "customize";
    }

    if (page === "confirmation" && !currentOrder) {
        page = "track";
    }

    currentPage = page;

    clearNotice();

    document.querySelectorAll(".page").forEach(section => {

        section.hidden = section.id !== `page-${page}`;

    });

    document.querySelectorAll(".nav-button").forEach(button => {

        const printPages = [
            "home",
            "customize",
            "checkout",
            "confirmation"
        ];

        const activePage = printPages.includes(page)
            ? "home"
            : page;

        button.classList.toggle(
            "active",
            button.dataset.page === activePage
        );

    });

    window.scrollTo(0, 0);

    try {

        if (page === "home") {
            await loadDashboard();
        }

        if (page === "track") {
            await loadTracking();
        }

        if (page === "history") {
            await loadHistory();
        }

        if (page === "payments") {
            await loadPayments();
        }

    } catch (error) {

        showNotice(error.message);

    }

}


// ORDER HELPERS

function orderStatus(order) {

    return order.status
        || order.order_status
        || "Awaiting GCash Receipt";

}

function orderAmount(order) {

    return Number(
        order.amount
        ?? order.calculated_cost
        ?? order.quotation?.total_amount
        ?? 0
    );

}

function serviceType(order) {

    return order.job_type === "Rush"
        ? "Express"
        : "Regular";

}

function printColor(order) {

    return order.is_color
        ? "Colored"
        : "Black & White";

}

function progressValue(status) {

    const values = {
        "Awaiting GCash Receipt": 10,
        "Awaiting New Receipt": 10,
        "Pending Verification": 20,
        "Pending Cash": 20,
        "Queued": 40,
        "Printing In Progress": 65,
        "Ready for Pickup": 90,
        "Completed": 100
    };

    return values[status] || 0;

}

function canUploadReceipt(order) {

    return order.payment_method === "GCash"
        && [
            "Awaiting GCash Receipt",
            "Awaiting New Receipt"
        ].includes(orderStatus(order));

}

function makeProgress(status) {

    const track = createElement("div", "progress-track");
    const fill = createElement("div", "progress-fill");

    fill.style.width = `${progressValue(status)}%`;

    track.append(fill);

    return track;

}

function emptyState(container, message) {

    container.replaceChildren(
        createElement("div", "empty-state", message)
    );

}


// DASHBOARD

async function getActiveOrders() {

    const data = await api("/api/tracking/active");

    activeOrders = data.orders || [];

    return activeOrders;

}

async function getHistory() {

    const data = await api("/api/tracking/history");

    completedOrders = data.orders || [];

    return completedOrders;

}

async function loadDashboard() {

    await getActiveOrders();

    const container = $("active-preview");

    container.replaceChildren();

    const outstanding = activeOrders
        .filter(order => order.payment_status !== "Paid")
        .reduce((sum, order) => sum + orderAmount(order), 0);

    $("amount-due").textContent = money(outstanding);

    if (!activeOrders.length) {

        emptyState(container, "No active print requests yet.");
        return;

    }

    const order = activeOrders[0];
    const status = orderStatus(order);

    container.append(
        createElement("span", "status-chip", status),
        createElement(
            "h3",
            "",
            `${serviceType(order)} print request`
        ),
        createElement(
            "p",
            "order-meta",
            `${order.page_count} pages · ${printColor(order)}`
        ),
        createElement(
            "div",
            "order-pin",
            `PIN ${order.claim_pin}`
        ),
        makeProgress(status)
    );

    const trackButton = createElement(
        "button",
        "secondary-button",
        "Track order →"
    );

    trackButton.addEventListener("click", () => showPage("track"));

    container.append(trackButton);

}


// PDF SELECTION AND UPLOAD

function selectFile(file) {

    clearNotice();

    selectedFile = null;

    $("file-confirmation").hidden = true;

    if (!file) return;

    if (!file.name.toLowerCase().endsWith(".pdf")) {

        showNotice("Please select a PDF document.");
        return;

    }

    if (file.size > 20 * 1024 * 1024) {

        showNotice("PDF file must not exceed 20 MB.");
        return;

    }

    if (file.size === 0) {

        showNotice("The selected file is empty.");
        return;

    }

    selectedFile = file;

    $("selected-filename").textContent = file.name;

    $("selected-filesize").textContent =
        `${(file.size / 1024 / 1024).toFixed(2)} MB`;

    $("file-confirmation").hidden = false;

}

$("choose-file").addEventListener("click", () => {

    $("pdf-file").click();

});

$("pdf-file").addEventListener("change", event => {

    selectFile(event.target.files[0]);

});

$("cancel-upload").addEventListener("click", () => {

    selectedFile = null;

    $("pdf-file").value = "";
    $("file-confirmation").hidden = true;

});

const dropZone = $("drop-zone");

dropZone.addEventListener("dragover", event => {

    event.preventDefault();

    dropZone.classList.add("dragging");

});

dropZone.addEventListener("dragleave", () => {

    dropZone.classList.remove("dragging");

});

dropZone.addEventListener("drop", event => {

    event.preventDefault();

    dropZone.classList.remove("dragging");

    selectFile(event.dataTransfer.files[0]);

});

$("confirm-upload").addEventListener("click", async () => {

    if (!selectedFile) return;

    const button = $("confirm-upload");

    setBusy(button, true, "Uploading...");

    $("cancel-upload").disabled = true;
    $("choose-file").disabled = true;

    try {

        const formData = new FormData();

        formData.append("file", selectedFile);

        uploadedDocument = await api(
            "/api/print-jobs/upload",
            {
                method: "POST",
                body: formData
            }
        );

        $("document-name").textContent =
            uploadedDocument.filename;

        $("document-pages").textContent =
            `${uploadedDocument.page_count} document pages`;

        $("print-form").reset();

        selectedFile = null;

        $("pdf-file").value = "";
        $("file-confirmation").hidden = true;

        invalidateQuote();

        await showPage("customize");

        await calculateQuote();

    } catch (error) {

        showNotice(error.message);

    } finally {

        setBusy(button, false, "Confirm upload");

        $("cancel-upload").disabled = false;
        $("choose-file").disabled = false;

    }

});


// PRINT SPECIFICATIONS AND QUOTATION

function getPrintSpecs() {

    return {
        paper_size: $("paper-size").value,
        is_color: $("print-color").value === "true",
        job_type: document.querySelector(
            'input[name="job_type"]:checked'
        ).value,
        page_range: $("page-range").value.trim()
    };

}

function invalidateQuote() {

    quotation = null;
    quotedSpecs = null;

    [
        "quote-pages",
        "quote-rate",
        "quote-subtotal",
        "quote-express",
        "quote-total"
    ].forEach(id => {

        $(id).textContent = "—";

    });

    $("continue-payment").disabled = true;

}

async function calculateQuote() {

    if (!uploadedDocument) return;

    invalidateQuote();

    const specs = getPrintSpecs();

    const documentId = uploadedDocument.document_id;

    const button = $("print-form").querySelector(
        'button[type="submit"]'
    );

    setBusy(button, true, "Calculating...");

    clearNotice();

    try {

        const data = await api(
            `/api/print-jobs/${documentId}/quote`,
            {
                method: "POST",
                body: JSON.stringify(specs)
            }
        );

        if (
            JSON.stringify(specs)
            !== JSON.stringify(getPrintSpecs())
            || documentId !== uploadedDocument?.document_id
        ) {
            return;
        }

        quotation = data;
        quotedSpecs = specs;

        $("quote-pages").textContent = data.page_count;

        $("quote-rate").textContent =
            money(data.price_per_page);

        $("quote-subtotal").textContent =
            money(data.subtotal);

        $("quote-express").textContent =
            money(data.express_fee);

        $("quote-total").textContent =
            money(data.total_amount);

        $("continue-payment").disabled = false;

    } catch (error) {

        showNotice(error.message);

    } finally {

        setBusy(button, false, "Calculate price");

    }

}

$("print-form").addEventListener("submit", event => {

    event.preventDefault();

    calculateQuote();

});

$("print-form").addEventListener("input", invalidateQuote);

$("continue-payment").addEventListener("click", () => {

    if (!quotation || !quotedSpecs) return;

    $("checkout-total").textContent =
        money(quotation.total_amount);

    $("checkout-description").textContent =
        `${quotation.page_count} pages · `
        + `${quotation.paper_size} · `
        + `${quotedSpecs.job_type === "Rush" ? "Express" : "Regular"}`;

    showPage("checkout");

});


// CONFIRM ORDER AND GENERATE CLAIM PIN

$("checkout-form").addEventListener("submit", async event => {

    event.preventDefault();

    if (!uploadedDocument || !quotation || !quotedSpecs) {
        showNotice("Please calculate your quotation first.");
        return;
    }

    const button = event.target.querySelector(
        'button[type="submit"]'
    );

    const paymentMethod = document.querySelector(
        'input[name="payment_method"]:checked'
    ).value;

    const payload = {

        document_id: uploadedDocument.document_id,

        ...quotedSpecs,

        payment_method: paymentMethod

    };

    setBusy(button, true, "Confirming order...");

    clearNotice();

    try {

        currentOrder = await api(
            "/api/orders/confirm",
            {
                method: "POST",
                body: JSON.stringify(payload)
            }
        );

        renderConfirmation(currentOrder);

        uploadedDocument = null;
        quotation = null;
        quotedSpecs = null;

        await showPage("confirmation");

    } catch (error) {

        showNotice(error.message);

    } finally {

        setBusy(button, false, "Confirm order");

    }

});

function renderConfirmation(order) {

    $("generated-pin").textContent = order.claim_pin;

    $("confirmation-amount").textContent =
        `Total amount: ${money(orderAmount(order))}`;

    const isGCash = order.payment_method === "GCash";

    $("receipt-form").reset();

    $("receipt-section").hidden = !isGCash;

    $("confirmation-instructions").textContent = isGCash
        ? "Submit your receipt for payment verification."
        : "Present this PIN and pay at the printing counter. "
          + "Your order will enter the queue after payment.";

}


// GCASH RECEIPT UPLOAD

$("receipt-form").addEventListener("submit", async event => {

    event.preventDefault();

    if (!currentOrder) return;

    const file = $("receipt-file").files[0];

    if (!file) {

        showNotice("Please select a receipt image.");
        return;

    }

    if (file.size > 5 * 1024 * 1024) {

        showNotice("Receipt must not exceed 5 MB.");
        return;

    }

    if (!["image/jpeg", "image/png"].includes(file.type)) {

        showNotice("Only JPEG and PNG receipts are allowed.");
        return;

    }

    const button = event.target.querySelector(
        'button[type="submit"]'
    );

    setBusy(button, true, "Submitting receipt...");

    try {

        const formData = new FormData();

        formData.append("file", file);

        await api(
            `/api/payments/${currentOrder.job_id}/receipt`,
            {
                method: "POST",
                body: formData
            }
        );

        currentOrder = null;

        $("receipt-form").reset();

        await showPage("track");

        showNotice(
            "Receipt submitted. Please wait for payment verification.",
            "success"
        );

    } catch (error) {

        showNotice(error.message);

    } finally {

        setBusy(button, false, "Submit receipt");

    }

});


// REUSABLE ORDER CARD

function makeOrderCard(order, mode = "tracking") {

    const card = createElement("article", "order-card");

    const status = orderStatus(order);

    const top = createElement("div", "order-top");

    const heading = createElement("div");

    heading.append(

        createElement(
            "h3",
            "",
            `${serviceType(order)} print request`
        ),

        createElement(
            "div",
            "order-meta",
            `${order.page_count} pages · `
            + `${order.paper_size} · `
            + printColor(order)
        )

    );

    const chip = createElement(
        "span",
        "status-chip",
        status
    );

    if (status === "Ready for Pickup") {
        chip.classList.add("ready");
    }

    if (status === "Completed") {
        chip.classList.add("completed");
    }

    const mood = status === "Ready for Pickup" || status === "Completed" ? "ready" : status === "Printing In Progress" ? "working" : status === "Awaiting New Receipt" ? "concerned" : "waiting";
    const mascot = document.createElement("img");
    mascot.className = "order-pip";
    mascot.src = `/static/images/pip-${mood}.svg`;
    mascot.alt = "";
    top.append(heading, chip, mascot);

    card.append(top);

    if (mode !== "history" && status !== "Completed") {

        card.append(

            createElement("small", "muted", "Claim PIN"),

            createElement(
                "div",
                "order-pin",
                order.claim_pin
            )

        );

    }

    if (mode === "tracking") {
        card.append(makeProgress(status));
    }

    const bottom = createElement("div", "order-bottom");

    bottom.append(

        createElement(
            "span",
            "order-meta",
            `${order.payment_method} · ${order.payment_status}`
        ),

        createElement(
            "strong",
            "",
            money(orderAmount(order))
        )

    );

    card.append(bottom);

    if (status === "Pending Cash") {

        card.append(
            createElement(
                "p",
                "muted",
                "Pay at the counter before printing begins."
            )
        );

    }

    if (status === "Ready for Pickup") {

        card.append(
            createElement(
                "p",
                "muted",
                "Your document is ready. Present your Claim PIN."
            )
        );

    }

    if (canUploadReceipt(order)) {

        const uploadButton = createElement(
            "button",
            "action-button",
            status === "Awaiting New Receipt"
                ? "Upload new receipt"
                : "Upload receipt"
        );

        uploadButton.addEventListener("click", () => {

            currentOrder = order;

            renderConfirmation(order);

            showPage("confirmation");

        });

        card.append(uploadButton);

    }

    if (
        mode === "tracking"
        && ["Queued", "Printing In Progress"].includes(status)
    ) {

        const queueButton = createElement(
            "button",
            "secondary-button",
            "Check queue position"
        );

        const queueResult = createElement("p", "muted");

        queueButton.addEventListener("click", async () => {

            queueButton.disabled = true;

            try {

                const data = await api(
                    `/api/tracking/${order.job_id}`
                );

                queueResult.textContent =
                    data.queue_position == null
                        ? "Order is no longer in the active queue."
                        : `Queue position: ${data.queue_position} · `
                          + `${data.orders_ahead} order(s) ahead`;

            } catch (error) {

                queueResult.textContent = error.message;

            } finally {

                queueButton.disabled = false;

            }

        });

        card.append(queueButton, queueResult);

    }

    if (mode === "history" && order.completed_at) {

        card.append(
            createElement(
                "p",
                "muted",
                `Completed: ${order.completed_at.replace("T", " ")}`
            )
        );

    }

    return card;

}


// STUDENT TRACKING

async function loadTracking() {

    const [orders, queue] = await Promise.all([

        getActiveOrders(),

        api("/api/tracking/queue-summary")

    ]);

    $("waiting-orders").textContent =
        queue.waiting_orders || 0;

    $("printing-orders").textContent =
        queue.currently_printing || 0;

    $("express-orders").textContent =
        queue.waiting_express || 0;

    const container = $("tracking-list");

    container.replaceChildren();

    if (!orders.length) {

        emptyState(container, "You have no active orders.");
        return;

    }

    orders.forEach(order => {

        container.append(makeOrderCard(order));

    });

}


// ORDER HISTORY

async function loadHistory() {

    const orders = await getHistory();

    $("history-count").textContent = orders.length;

    $("history-total").textContent = money(

        orders.reduce(
            (sum, order) => sum + orderAmount(order),
            0
        )

    );

    const container = $("history-list");

    container.replaceChildren();

    if (!orders.length) {

        emptyState(container, "No completed orders yet.");
        return;

    }

    orders.forEach(order => {

        container.append(
            makeOrderCard(order, "history")
        );

    });

}


// PAYMENT TRANSACTIONS

async function loadPayments() {

    const [active, history] = await Promise.all([

        getActiveOrders(),

        getHistory()

    ]);

    const orders = [...active, ...history];

    const outstanding = active

        .filter(order => order.payment_status !== "Paid")

        .reduce(
            (sum, order) => sum + orderAmount(order),
            0
        );

    $("payment-balance").textContent = money(outstanding);

    const container = $("payments-list");

    container.replaceChildren();

    if (!orders.length) {

        emptyState(container, "No payment transactions yet.");
        return;

    }

    orders.forEach(order => {

        container.append(
            makeOrderCard(order, "payments")
        );

    });

}


// NAVIGATION BUTTONS

document.querySelectorAll("[data-page]").forEach(button => {

    button.addEventListener("click", () => {

        showPage(button.dataset.page);

    });

});

$("logout-button").addEventListener("click", logout);

$("refresh-track").addEventListener("click", () => {

    showPage("track");

});

$("refresh-history").addEventListener("click", () => {

    showPage("history");

});

$("refresh-payments").addEventListener("click", () => {

    showPage("payments");

});


// INITIALIZE STUDENT PORTAL

async function initialize() {

    if (!token) {

        logout();
        return;

    }

    try {

        const user = await api("/api/users/me");

        if (user.role === "Operator") {

            window.location.replace("/operator");
            return;

        }

        if (user.role !== "Student") {

            logout();
            return;

        }

        const username =
            sessionStorage.getItem("username") || "Student";

        $("profile-name").textContent = username;
        $("welcome-name").textContent = username;

        $("student-app").hidden = false;

        await showPage("home");

    } catch (error) {

        $("student-app").hidden = false;

        showNotice(error.message);

    }

}

initialize();
