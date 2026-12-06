
"use strict";

const $ = id => document.getElementById(id);

const token = sessionStorage.getItem("access_token");

let currentPage = "dashboard";
let reportPeriod = "daily";
let reportData = null;
let allOrders = [];
let verifiedClaim = null;
let receiptURL = null;
let pendingCashOrders = [];


// AUTHENTICATION

function logout() {

    ["access_token", "user_id", "username", "role"]
        .forEach(key => sessionStorage.removeItem(key));

    window.location.replace("/login");

}


// UTILITIES

function confirmAction(message) {
    const dialog = $("operator-confirm-dialog");
    if (dialog.open) return Promise.resolve(false);
    $("operator-confirm-message").textContent = message;
    dialog.returnValue = "cancel";
    return new Promise(resolve => {
        dialog.addEventListener("close", () => resolve(dialog.returnValue === "confirm"), { once: true });
        dialog.showModal();
    });
}

function renderRecordResults(records) {
    const body = $("records-table-body");
    body.replaceChildren();
    for (const [index, record] of records.entries()) {
        const row = element("tr");
        const kind = record.job_type;
        const values = [index + 1, kind === "Rush" ? "Express" : kind === "Standard" ? "Regular" : kind ?? "—",
            record.page_count ?? "—", record.paper_size ?? "—",
            record.is_color === true ? "Colored" : record.is_color === false ? "Black & White" : "—",
            record.object_class ?? "—", record.calculated_cost == null ? "—" : money(record.calculated_cost)];
        for (const value of values) row.append(element("td", "", value));
        body.append(row);
    }
    if (!records.length) {
        const row = element("tr");
        const cell = element("td", "muted", "No saved records.");
        cell.colSpan = 7;
        row.append(cell);
        body.append(row);
    }
    $("records-output").textContent = JSON.stringify(records, null, 2);
    $("records-results").hidden = false;
}


function money(value) {

    return new Intl.NumberFormat("en-PH", {
        style: "currency",
        currency: "PHP"
    }).format(Number(value || 0));

}

function element(tag, className, content) {

    const node = document.createElement(tag);

    if (className) node.className = className;

    if (content !== undefined) {
        node.textContent = content;
    }

    return node;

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

    if (text) button.textContent = text;

}

function emptyState(container, message) {

    container.replaceChildren(
        element("div", "empty-state", message)
    );

}

function amount(order) {

    return Number(
        order.amount ?? order.calculated_cost ?? 0
    );

}

function status(order) {

    return order.status
        || order.order_status
        || (
            order.payment_status === "Rejected"
                ? "Awaiting New Receipt"
                : "Awaiting GCash Receipt"
        );

}

function service(order) {

    return order.job_type === "Rush"
        ? "Express"
        : "Regular";

}

function colorMode(order) {

    return order.is_color
        ? "Colored"
        : "Black & White";

}

function statusChip(value) {

    const chip = element("span", "status-chip", value);

    if (value === "Ready for Pickup") {
        chip.classList.add("ready");
    }

    if (value === "Completed") {
        chip.classList.add("completed");
    }

    return chip;

}

function actionButton(label, className, handler) {

    const button = element("button", className, label);

    button.type = "button";

    button.addEventListener("click", async () => {

        const original = button.textContent;

        button.disabled = true;

        try {

            await handler(button);

        } catch (error) {

            showNotice(error.message);

        } finally {

            button.disabled = false;
            button.textContent = original;

        }

    });

    return button;

}

function detailGrid(entries) {

    const grid = element("div", "detail-grid");

    entries.forEach(([label, value]) => {

        const item = element("div", "detail-item");

        item.append(
            element("small", "", label),
            element("strong", "", value ?? "—")
        );

        grid.append(item);

    });

    return grid;

}


// BACKEND CONNECTION

async function request(path, options = {}) {

    const headers = new Headers(options.headers || {});

    headers.set("Authorization", `Bearer ${token}`);

    if (options.body && !(options.body instanceof FormData)) {
        headers.set("Content-Type", "application/json");
    }

    const response = await fetch(path, {
        ...options,
        headers
    });

    if (response.status === 401) {

        logout();

        throw new Error("Your session has expired.");

    }

    if (!response.ok) {

        const data = await response.json().catch(() => ({}));

        let message = "Unable to complete the request.";

        if (response.status === 429) {

            message = "Too many attempts. Please wait and try again.";

        } else if (typeof data.detail === "string") {

            message = data.detail;

        } else if (Array.isArray(data.detail)) {

            message = data.detail
                .map(item => item.msg)
                .join(" ");

        }

        throw new Error(message);

    }

    return response;

}

async function api(path, options = {}) {

    const response = await request(path, options);

    return response.json();

}

function post(path, payload) {

    const options = { method: "POST" };

    if (payload !== undefined) {
        options.body = JSON.stringify(payload);
    }

    return api(path, options);

}


// NAVIGATION

async function showPage(page) {

    currentPage = page;

    clearNotice();

    verifiedClaim = null;

    $("claim-result").className = "empty-state";
    $("claim-result").textContent =
        "Enter a Claim PIN to view order details.";

    $("claim-form").reset();
    $("cash-form").reset();
    $("cash-result").hidden = true;

    document.querySelectorAll(".operator-page")
        .forEach(section => {

            section.hidden = section.id !== `page-${page}`;

        });

    document.querySelectorAll(".sidebar-button")
        .forEach(button => {

            button.classList.toggle(
                "active",
                button.dataset.page === page
            );

        });

    $("sidebar").classList.remove("open");
    $("menu-button").setAttribute("aria-expanded", "false");

    window.scrollTo(0, 0);

    try {

        if (page === "dashboard") await loadDashboard();
        if (page === "payments") await loadPayments();
        if (page === "queue") await loadQueue();
        if (page === "orders") await loadOrders();
        if (page === "reports") await loadReports();

    } catch (error) {

        showNotice(error.message);

    }

}


// DASHBOARD

async function loadDashboard() {

    const data = await api("/api/reports/dashboard");

    const summary = data.summary || {};

    $("dashboard-revenue").textContent =
        money(summary.total_revenue);

    const fields = {

        "stat-total": "total_orders",
        "stat-verification": "pending_verification",
        "stat-cash": "pending_cash",
        "stat-queued": "queued_orders",
        "stat-printing": "printing_orders",
        "stat-ready": "ready_for_pickup",
        "stat-completed": "completed_orders",
        "stat-students": "total_students"

    };

    Object.entries(fields).forEach(([id, key]) => {

        $(id).textContent = summary[key] ?? 0;

    });

}


// PAYMENT MANAGEMENT

async function loadPayments() {

    const data = await api("/api/payments/pending");

    const orders = Array.isArray(data)
        ? data
        : data.orders || data.pending_payments || [];

    const gcashOrders = orders.filter(
        order => order.payment_method === "GCash"
    );

    pendingCashOrders = orders.filter(
        order => order.payment_method === "Cash"
    );

    const gcashList = $("gcash-list");
    const cashList = $("cash-list");

    gcashList.replaceChildren();
    cashList.replaceChildren();

    if (!gcashOrders.length) {

        emptyState(gcashList, "No pending GCash payments.");

    }

    gcashOrders.forEach(order => {

        const card = element("article", "operator-order");

        card.append(

            element("h3", "", order.username || "Student"),

            statusChip("Pending Verification"),

            detailGrid([
                ["Payment method", "GCash"],
                ["Amount due", money(amount(order))]
            ])

        );

        const buttons = element("div", "button-row");

        buttons.append(

            actionButton(
                "View receipt",
                "secondary-button",
                () => viewReceipt(order)
            ),

            actionButton(
                "Approve",
                "action-button",
                () => verifyPayment(order, "Paid")
            ),

            actionButton(
                "Reject",
                "danger-button",
                () => verifyPayment(order, "Rejected")
            )

        );

        card.append(buttons);

        gcashList.append(card);

    });

    if (!pendingCashOrders.length) {

        emptyState(cashList, "No pending cash orders.");

    }

    pendingCashOrders.forEach(order => {

        const card = element("article", "operator-order");

        card.append(

            element("h3", "", order.username || "Student"),

            statusChip("Pending Cash"),

            element(
                "p",
                "",
                `Amount due: ${money(amount(order))}`
            )

        );

        cashList.append(card);

    });

}


// GCASH RECEIPT VIEWER

async function viewReceipt(order) {

    const response = await request(
        `/api/payments/${order.job_id}/receipt`
    );

    const blob = await response.blob();

    if (!["image/jpeg", "image/png"].includes(blob.type)) {

        throw new Error("Unsupported receipt image format.");

    }

    if (receiptURL) {

        URL.revokeObjectURL(receiptURL);

    }

    receiptURL = URL.createObjectURL(blob);

    $("receipt-image").src = receiptURL;

    $("receipt-description").textContent =
        `${order.username || "Student"} · ${money(amount(order))}`;

    $("receipt-dialog").showModal();

}

$("close-receipt").addEventListener("click", () => {

    $("receipt-dialog").close();

});

$("receipt-dialog").addEventListener("close", () => {

    $("receipt-image").removeAttribute("src");

    if (receiptURL) {

        URL.revokeObjectURL(receiptURL);
        receiptURL = null;

    }

});


// APPROVE OR REJECT GCASH PAYMENT

async function verifyPayment(order, decision) {

    const message = decision === "Paid"

        ? `Confirm that you received ${money(amount(order))} `
          + "through GCash? This order will enter the printing queue."

        : "Reject this receipt? The student will need to upload a new one.";

    if (!await confirmAction(message)) return;

    await post(
        `/api/payments/${order.job_id}/verify`,
        { decision }
    );

    await loadPayments();

    showNotice(

        decision === "Paid"

            ? "Payment verified. Order added to the printing queue."

            : "Receipt rejected. Student may submit a new receipt.",

        "success"

    );

}


// CASH PAYMENT CONFIRMATION

$("cash-pin").addEventListener("input", () => {

    $("cash-result").hidden = true;
    $("cash-result").replaceChildren();

});

$("cash-form").addEventListener("submit", async event => {

    event.preventDefault();

    const pin = $("cash-pin").value.trim();

    const button = event.target.querySelector(
        'button[type="submit"]'
    );

    if (!/^\d{4}$/.test(pin)) {

        showNotice("Enter a valid 4-digit Claim PIN.");
        return;

    }

    setBusy(button, true, "Finding order...");

    clearNotice();

    $("cash-result").hidden = true;
    $("cash-result").replaceChildren();

    try {

        await loadPayments();

        const order = pendingCashOrders.find(

            item => String(item.claim_pin) === pin

        );

        if (!order) {

            throw new Error("No pending cash order matches this PIN.");

        }

        if ($("cash-pin").value.trim() !== pin) return;

        const result = $("cash-result");

        result.className = "claim-details";

        result.append(

            element("h3", "", "Cash order found"),

            detailGrid([
                ["Student", order.username],
                ["Amount to collect", money(amount(order))],
                ["Payment status", "Pending"]
            ])

        );

        result.append(

            actionButton(
                "Confirm cash received",
                "primary-button",
                async () => {

                    if ($("cash-pin").value.trim() !== pin) {

                        throw new Error("Please verify the PIN again.");

                    }

                    if (!await confirmAction(
                        `Have you received ${money(amount(order))} in cash?`
                    )) return;

                    await post(
                        "/api/payments/cash/confirm",
                        { claim_pin: pin }
                    );

                    $("cash-form").reset();

                    result.hidden = true;
                    result.replaceChildren();

                    await loadPayments();

                    showNotice(
                        "Cash payment confirmed. Order added to the queue.",
                        "success"
                    );

                }
            )

        );

        result.hidden = false;

    } catch (error) {

        showNotice(error.message);

    } finally {

        setBusy(button, false, "Find cash order");

    }

});


// PRINTING QUEUE

async function loadQueue() {

    const data = await api("/api/queue/");

    const orders = data.orders || [];

    const printing = orders.find(

        order => status(order) === "Printing In Progress"

    );

    const waiting = orders.filter(

        order => status(order) === "Queued"

    );

    const current = $("current-print");

    current.replaceChildren();

    $("next-job-button").disabled =
        Boolean(printing) || !waiting.length;

    if (printing) {

        current.append(makeQueueCard(printing, true));

    } else {

        emptyState(current, "No print job currently in progress.");

    }

    const queueList = $("queue-list");

    queueList.replaceChildren();

    if (!waiting.length) {

        emptyState(queueList, "The waiting queue is empty.");

    }

    waiting.forEach((order, index) => {

        queueList.append(
            makeQueueCard(order, false, index + 1)
        );

    });

}

function makeQueueCard(order, isPrinting, position) {

    const card = element("article", "operator-order");

    const heading = element("div", "order-top");

    const title = element("h3");

    if (!isPrinting) {

        title.append(
            element("span", "queue-number", position)
        );

    }

    title.append(
        document.createTextNode(order.username || "Student")
    );

    const serviceChip = statusChip(service(order));

    if (order.job_type === "Rush") {

        serviceChip.classList.add("express-chip");

    }

    heading.append(title, serviceChip);

    card.append(

        heading,

        statusChip(status(order)),

        detailGrid([

            ["Paper size", order.paper_size],

            ["Color mode", colorMode(order)],

            ["Selected pages", order.page_range || "all"],

            ["Total pages to print", order.page_count],

            ["Payment", order.payment_status || "Paid"],

            ["Amount", money(amount(order))]

        ])

    );

    if (isPrinting) {

        const buttons = element("div", "button-row");

        buttons.append(

            actionButton(
                "Download PDF",
                "secondary-button",
                () => downloadPDF(order)
            ),

            actionButton(
                "Mark Ready for Pickup",
                "action-button",
                () => markReady(order)
            )

        );

        card.append(

            element(
                "p",
                "",
                "Print only the selected pages using the specified "
                + "paper size and color mode. Single-sided printing only."
            ),

            buttons

        );

    }

    return card;

}


// START NEXT PRINT JOB

$("next-job-button").addEventListener("click", async () => {

    const button = $("next-job-button");

    if (!await confirmAction("Start the next eligible printing request?")) {

        return;

    }

    setBusy(button, true, "Starting...");

    clearNotice();

    try {

        await post("/api/queue/next");

        showNotice("Next printing job started.", "success");

    } catch (error) {

        showNotice(error.message);

    } finally {

        button.textContent = "Start next order →";

        try {

            await loadQueue();

        } catch (error) {

            showNotice(error.message);

        }

    }

});


// DOWNLOAD PRINT DOCUMENT

async function downloadPDF(order) {

    const response = await request(
        `/api/queue/${order.job_id}/download`
    );

    const blob = await response.blob();

    downloadBlob(blob, `Print-${order.job_id}.pdf`);

}

function downloadBlob(blob, filename) {

    const url = URL.createObjectURL(blob);

    const link = document.createElement("a");

    link.href = url;
    link.download = filename;

    document.body.append(link);

    link.click();

    link.remove();

    setTimeout(() => URL.revokeObjectURL(url), 1000);

}


// MARK READY FOR PICKUP

async function markReady(order) {

    if (!await confirmAction(
        "Have all requested pages been printed correctly?"
    )) return;

    await post(
        `/api/queue/${order.job_id}/ready`
    );

    await loadQueue();

    showNotice(
        "Order marked Ready for Pickup.",
        "success"
    );

}


// CLAIM PIN VERIFICATION

$("claim-pin").addEventListener("input", () => {

    verifiedClaim = null;

    $("claim-result").className = "empty-state";

    $("claim-result").textContent =
        "Enter a Claim PIN to view order details.";

});

$("claim-form").addEventListener("submit", async event => {

    event.preventDefault();

    const pin = $("claim-pin").value.trim();

    const button = event.target.querySelector(
        'button[type="submit"]'
    );

    verifiedClaim = null;

    $("claim-result").className = "empty-state";
    $("claim-result").textContent = "Verifying...";

    clearNotice();

    setBusy(button, true, "Verifying...");

    try {

        const data = await post(
            "/api/claims/verify",
            { claim_pin: pin }
        );

        if ($("claim-pin").value.trim() !== pin) return;

        if (!data.eligible_for_claim || !data.order) {

            throw new Error("This order is not eligible for pickup.");

        }

        verifiedClaim = {
            ...data.order,
            claim_pin: pin
        };

        renderClaimResult(verifiedClaim);

    } catch (error) {

        $("claim-result").textContent = error.message;

        showNotice(error.message);

    } finally {

        setBusy(button, false, "Verify PIN");

    }

});


// COMPLETE ORDER CLAIM

function renderClaimResult(order) {

    const result = $("claim-result");

    result.className = "claim-details";

    result.replaceChildren();

    result.append(

        statusChip("Ready for Pickup"),

        detailGrid([

            ["Student", order.username],

            ["Service", service(order)],

            ["Pages", order.page_count],

            ["Paper size", order.paper_size],

            ["Color mode", colorMode(order)],

            ["Amount paid", money(amount(order))],

            ["Payment method", order.payment_method],

            ["Payment status", order.payment_status]

        ])

    );

    const label = element("label", "handover-label");

    const checkbox = document.createElement("input");

    checkbox.type = "checkbox";

    label.append(

        checkbox,

        document.createTextNode(
            "I confirm that the correct printed documents "
            + "have been physically handed to the student."
        )

    );

    const completeButton = actionButton(

        "Complete order",

        "primary-button",

        async () => {

            if (!verifiedClaim || !checkbox.checked) {

                throw new Error("Confirm the document handover first.");

            }

            if (
                verifiedClaim.job_id !== order.job_id
                || $("claim-pin").value.trim() !== order.claim_pin
            ) {

                throw new Error("Please verify the Claim PIN again.");

            }

            await post("/api/claims/complete", {

                job_id: order.job_id,

                claim_pin: order.claim_pin,

                handover_confirmed: true

            });

            verifiedClaim = null;

            $("claim-form").reset();

            result.className = "empty-state";

            result.replaceChildren(

                element("h3", "", "Order completed!"),

                element(
                    "p",
                    "",
                    "The printed documents have been released successfully."
                )

            );

            showNotice("Order successfully completed.", "success");

        }

    );

    completeButton.disabled = true;

    checkbox.addEventListener("change", () => {

        completeButton.disabled = !checkbox.checked;

    });

    result.append(label, completeButton);

}


// ALL ORDERS

async function loadOrders() {

    const data = await api("/api/reports/orders");

    allOrders = data.orders || [];

    renderOrders();

}

function renderOrders() {

    const search = $("order-search").value
        .trim()
        .toLowerCase();

    const filter = $("order-filter").value;

    const filtered = allOrders.filter(order => {

        const searchable = [

            order.username,

            service(order),

            status(order),

            order.payment_method,

            order.payment_status

        ].join(" ").toLowerCase();

        return searchable.includes(search)

            && (
                filter === "all"
                || status(order) === filter
            );

    });

    $("orders-count").textContent =
        `${filtered.length} order(s) found`;

    const tbody = $("orders-table");

    tbody.replaceChildren();

    if (!filtered.length) {

        const row = document.createElement("tr");

        const cell = element("td", "muted", "No matching orders.");

        cell.colSpan = 6;

        row.append(cell);

        tbody.append(row);

        return;

    }

    filtered.forEach(order => {

        const row = document.createElement("tr");

        [

            order.username || "Student",

            service(order),

            order.page_count,

            `${order.payment_method} · ${order.payment_status}`,

            money(amount(order))

        ].forEach(value => {

            row.append(element("td", "", value));

        });

        const statusCell = document.createElement("td");

        statusCell.append(statusChip(status(order)));

        row.append(statusCell);

        tbody.append(row);

    });

}

$("order-search").addEventListener("input", renderOrders);

$("order-filter").addEventListener("change", renderOrders);


// SALES REPORTS

async function loadReports() {

    const period = reportPeriod;

    reportData = null;

    $("export-report").disabled = true;

    const data = await api(
        `/api/reports/sales?period=${period}`
    );

    if (period !== reportPeriod) return;

    reportData = data;

    const sales = data.sales || {};

    const completion = data.completion || {};

    $("report-date").textContent =
        `${data.start_date} to ${data.end_date}`;

    $("report-revenue").textContent =
        money(sales.gross_revenue);

    $("report-paid").textContent =
        sales.paid_orders ?? 0;

    $("report-gcash").textContent =
        money(sales.gcash_revenue);

    $("report-cash").textContent =
        money(sales.cash_revenue);

    $("report-express").textContent =
        money(sales.express_fee_revenue);

    $("report-pages").textContent =
        sales.total_ordered_pages ?? 0;

    $("report-colored").textContent =
        sales.colored_pages ?? 0;

    $("report-bw").textContent =
        sales.black_and_white_pages ?? 0;

    $("report-completed").textContent =
        completion.completed_orders ?? 0;

    $("report-completed-pages").textContent =
        completion.completed_pages ?? 0;

    renderRevenueChart(sales);

    renderSalesTable(data.daily_breakdown || []);

    $("export-report").disabled = false;

}


// REVENUE CHART

function renderRevenueChart(sales) {

    const container = $("revenue-chart");

    container.replaceChildren();

    const gcash = Number(sales.gcash_revenue || 0);

    const cash = Number(sales.cash_revenue || 0);

    const total = gcash + cash;

    if (!total) {

        emptyState(container, "No revenue recorded for this period.");

        return;

    }

    [

        ["GCash", gcash, ""],

        ["Cash", cash, "cash"]

    ].forEach(([label, value, className]) => {

        const row = element("div", "chart-row");

        const heading = element("div", "chart-label");

        const percentage = (value / total) * 100;

        heading.append(

            element("span", "", label),

            element(
                "strong",
                "",
                `${money(value)} (${percentage.toFixed(1)}%)`
            )

        );

        const track = element("div", "chart-track");

        const fill = element("div", `chart-fill ${className}`);

        fill.style.width = `${percentage}%`;

        track.append(fill);

        row.append(heading, track);

        container.append(row);

    });

}


// DAILY SALES TABLE

function renderSalesTable(records) {

    const tbody = $("sales-table");

    tbody.replaceChildren();

    if (!records.length) {

        const row = document.createElement("tr");

        const cell = element("td", "muted", "No sales recorded.");

        cell.colSpan = 3;

        row.append(cell);

        tbody.append(row);

        return;

    }

    records.forEach(record => {

        const row = document.createElement("tr");

        [

            record.sale_date,

            record.paid_orders,

            money(record.revenue)

        ].forEach(value => {

            row.append(element("td", "", value));

        });

        tbody.append(row);

    });

}


// EXPORT SALES REPORT TO CSV

function csvCell(value) {

    let text = String(value ?? "");

    if (/^[=+\-@\t\r\n]/.test(text)) {

        text = "'" + text;

    }

    return '"' + text.replace(/"/g, '""') + '"';

}

$("export-report").addEventListener("click", () => {

    if (!reportData) return;

    const sales = reportData.sales || {};

    const completion = reportData.completion || {};

    const rows = [

        ["PAPER'S OUT Sales Report"],

        ["Period", reportData.period || reportPeriod],

        ["Start date", reportData.start_date],

        ["End date", reportData.end_date],

        ["Currency", "PHP"],

        [],

        ["Metric", "Value"],

        ["Gross revenue", sales.gross_revenue],

        ["Paid orders", sales.paid_orders],

        ["GCash revenue", sales.gcash_revenue],

        ["Cash revenue", sales.cash_revenue],

        ["Express fee revenue", sales.express_fee_revenue],

        ["Total ordered pages", sales.total_ordered_pages],

        ["Colored pages", sales.colored_pages],

        ["Black and white pages", sales.black_and_white_pages],

        ["Completed orders", completion.completed_orders],

        ["Completed pages", completion.completed_pages],

        [],

        ["Date", "Paid orders", "Revenue"]

    ];

    (reportData.daily_breakdown || []).forEach(record => {

        rows.push([

            record.sale_date,

            record.paid_orders,

            record.revenue

        ]);

    });

    const csv = rows

        .map(row => row.map(csvCell).join(","))

        .join("\r\n");

    const blob = new Blob(
        ["\uFEFF", csv],
        { type: "text/csv;charset=utf-8;" }
    );

    downloadBlob(

        blob,

        `PAPERS-OUT-${reportPeriod}-${reportData.start_date}.csv`

    );

});


// PERIOD SELECTION

document.querySelectorAll("[data-period]")
    .forEach(button => {

        button.addEventListener("click", async () => {

            reportPeriod = button.dataset.period;

            document.querySelectorAll("[data-period]")
                .forEach(item => {

                    item.classList.toggle(
                        "active",
                        item.dataset.period === reportPeriod
                    );

                });

            clearNotice();

            try {

                await loadReports();

            } catch (error) {

                showNotice(error.message);

            }

        });

    });


// GENERAL BUTTONS

document.querySelectorAll("[data-page]")
    .forEach(button => {

        button.addEventListener("click", () => {

            showPage(button.dataset.page);

        });

    });

document.querySelectorAll("[data-refresh]")
    .forEach(button => {

        button.addEventListener("click", () => {

            showPage(button.dataset.refresh);

        });

    });

$("logout-button").addEventListener("click", logout);

$("menu-button").addEventListener("click", () => {

    const isOpen = $("sidebar").classList.toggle("open");

    $("menu-button").setAttribute(
        "aria-expanded",
        String(isOpen)
    );

});


// INITIALIZE OPERATOR PORTAL

async function initialize() {

    if (!token) {

        logout();

        return;

    }

    try {

        const user = await api("/api/users/me");

        if (user.role === "Student") {

            window.location.replace("/student");

            return;

        }

        if (user.role !== "Operator") {

            logout();

            return;

        }

        $("sidebar-username").textContent =
            sessionStorage.getItem("username") || "Operator";

        $("current-date").textContent =
            new Intl.DateTimeFormat("en-PH", {

                timeZone: "Asia/Manila",

                year: "numeric",

                month: "long",

                day: "numeric"

            }).format(new Date());

        $("operator-app").hidden = false;

        await showPage("dashboard");

    } catch (error) {

        window.alert(error.message);

        logout();

    }

}

for (const action of ["save", "append", "read", "restore"]) {
    $("records-" + action).addEventListener("click", async () => {
        if (action === "save" && !await confirmAction("Replace the saved snapshot? Live orders are unaffected.")) return;
        const buttons = ["save", "append", "read", "restore"].map(key => $("records-" + key));
        buttons.forEach(button => button.disabled = true);
        $("records-output").textContent = "";
        $("records-results").hidden = true;
        $("records-table-body").replaceChildren();
        $("records-message").textContent = "Working…";
        try {
            const path = "/api/records/" + action;
            const data = action === "read" ? await api(path) : await post(path);
            $("records-message").textContent = data.message || `${Array.isArray(data.records) ? data.records.length : 0} records read.`;
            if (Array.isArray(data.records)) renderRecordResults(data.records);
        } catch (error) {
            $("records-message").textContent = error.message;
        } finally {
            buttons.forEach(button => button.disabled = false);
        }
    });
}
initialize();
