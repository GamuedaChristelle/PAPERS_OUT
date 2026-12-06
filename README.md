# PAPER'S OUT

Programmed Academic Printing & Express Request System:
Online Upload & Tracking

## System Overview
A web-based printing management system that allows students
to upload PDF documents, select printing specifications,
submit payment, track orders, and claim printed documents
using a four-digit Claim PIN.

## Technologies
- Python 3.13
- FastAPI
- MySQL 8.0
- HTML, CSS, and JavaScript
- Uvicorn

## Core Features
- Student registration and authentication
- PDF uploading and validation
- Automatic price calculation
- GCash receipt verification and cash payment confirmation
- Express Priority and FCFS printing queue
- Order tracking and Claim PIN verification
- Sales reports
- Print Records and Recovery

## OOP Implementation
- Inheritance
- Polymorphism
- Encapsulation
- Abstraction
- Simple Factory design pattern

## Integrated Laboratory Activities
- Activity 1: Exception Handling
- Activity 2: File Input and Output
- Activity 3: Object Serialization and Deserialization

## Installation
1. Install Python 3.13 and MySQL Server 8.0.
2. Open the project folder in Visual Studio Code.
3. Create a virtual environment:
   python -m venv .venv
4. Activate the virtual environment:
   .\.venv\Scripts\Activate.ps1
5. Install dependencies:
   python -m pip install -r requirements.txt
6. Review and import database.sql into MySQL.
7. Configure a dedicated database user with appropriate permissions.
8. Copy .env.example to .env.
9. Configure your own database credentials and secret key.
10. Create an operator account:
    python create_operator.py

## Running the Application
python -m uvicorn main:app --host 0.0.0.0 --port 8000

Open:
https://papersout.alwaysdata.net/login

## Automated Testing
python -m unittest discover -v

## Important Notes
- Operator accounts are created by the administrator.
- Students may register through the website.
- GCash payments require manual receipt verification.
- Printing is performed manually by the operator.
- Restored print records do not modify live orders.
- Private credentials and uploaded documents are excluded
  from the source code distribution.
- Temporary online access requires the host server to remain running.

## Academic Project
Lyceum of the Philippines University - Cavite
College of Information Technology and Computer Science
BSIT - IT 202 NIS

Less Waiting. More Learning.
