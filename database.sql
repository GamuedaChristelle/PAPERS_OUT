CREATE DATABASE IF NOT EXISTS papers_out_db;

USE papers_out_db;

SELECT DATABASE();

USE papers_out_db;

CREATE TABLE IF NOT EXISTS users (
    user_id VARCHAR(36) PRIMARY KEY,
    username VARCHAR(50) NOT NULL UNIQUE,
    email VARCHAR(100) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('Student', 'Operator') NOT NULL DEFAULT 'Student',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

DESCRIBE users;

USE papers_out_db;

CREATE TABLE IF NOT EXISTS print_jobs (
    job_id VARCHAR(36) PRIMARY KEY,
    owner_id VARCHAR(36) NOT NULL,
    job_type ENUM('Standard', 'Rush') NOT NULL,
    page_count INT NOT NULL CHECK (page_count > 0),
    is_color BOOLEAN NOT NULL DEFAULT FALSE,
    paper_size ENUM('Letter', 'A4', 'Legal') NOT NULL,
    page_range VARCHAR(255) NOT NULL,
    file_path VARCHAR(500) NOT NULL,
    calculated_cost DECIMAL(10,2) NOT NULL CHECK (calculated_cost >= 0),
    express_fee DECIMAL(10,2) NOT NULL DEFAULT 0,
    claim_pin CHAR(4) NOT NULL,
    status ENUM(
        'Pending Verification',
        'Pending Cash',
        'Queued',
        'Printing In Progress',
        'Ready for Pickup',
        'Completed'
    ) DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    queued_at DATETIME(6) DEFAULT NULL,
    completed_at DATETIME DEFAULT NULL,

    active_pin CHAR(4) GENERATED ALWAYS AS (
        CASE
            WHEN status = 'Completed' THEN NULL
            ELSE claim_pin
        END
    ) STORED,

    UNIQUE (active_pin),

    FOREIGN KEY (owner_id) REFERENCES users(user_id)
);

DESCRIBE print_jobs;

USE papers_out_db;

CREATE TABLE IF NOT EXISTS billing_transactions (
    transaction_id VARCHAR(36) PRIMARY KEY,
    job_id VARCHAR(36) NOT NULL UNIQUE,
    amount DECIMAL(10,2) NOT NULL CHECK (amount >= 0),
    payment_method ENUM('GCash', 'Cash') NOT NULL,
    receipt_image_path VARCHAR(500) DEFAULT NULL,
    payment_status ENUM(
        'Pending',
        'Paid',
        'Rejected'
    ) NOT NULL DEFAULT 'Pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    verified_at DATETIME DEFAULT NULL,

    FOREIGN KEY (job_id) REFERENCES print_jobs(job_id)
);

DESCRIBE billing_transactions;

SHOW TABLES;