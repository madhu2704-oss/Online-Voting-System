# Online Voting System (Python + Flask + SQLite)

## Features
- Voter registration and login
- Password hashing
- One vote per voter account (enforced by a UNIQUE database constraint and transaction)
- Candidate list and voting page
- Live vote totals
- Administrator dashboard and candidate creation

## Requirements
- Python 3.10 or newer
- Internet connection is not required after Flask is installed

## Setup (Windows / VS Code)
1. Extract this ZIP file.
2. Open the `OnlineVotingSystem` folder in VS Code.
3. Open Terminal > New Terminal.
4. Create a virtual environment:
   `py -m venv venv`
5. Activate it in PowerShell:
   `.\venv\Scripts\Activate.ps1`
   If PowerShell blocks activation, run:
   `venv\Scripts\python.exe -m pip install -r requirements.txt`
   and then:
   `venv\Scripts\python.exe app.py`
6. Install dependencies:
   `python -m pip install -r requirements.txt`
7. Start:
   `python app.py`
8. Open http://127.0.0.1:5000

## Demo administrator
Email: admin@voting.local
Password: Admin@123

Register a normal voter account to test voting. The demo admin account cannot vote.

## Reset demo data
Stop the server, delete `voting.db`, then run `python app.py` again. The database and sample candidates are recreated.

## Important security notes
This is an academic demonstration, not a production or legally binding election platform. Before any public deployment:
- Replace the development SECRET_KEY with a long random secret stored in an environment variable.
- Disable Flask debug mode.
- Add CSRF protection, email/identity verification, HTTPS, rate limiting, audit logging and secure admin provisioning.
- Have the election rules and privacy model independently reviewed.
- Do not use this demo for real public elections.
