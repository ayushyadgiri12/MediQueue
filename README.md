# MediQueue – Source Code and UML Models

This is an educational prototype that demonstrates patient registration, appointment booking,
cancellation, receptionist check-in and queue-token display.

## Run locally
1. Install Python 3.10 or later.
2. Open a terminal in this folder.
3. Create and activate a virtual environment (recommended).
4. Install dependencies: `pip install -r requirements.txt`
5. Start the app: `python app.py`
6. Open `http://127.0.0.1:5000`.

The SQLite database (`mediqueue.db`) and sample doctors/slots are created automatically.
The initial sample slots are generated for the date on which the database is first created.

## Included files
- `app.py`: Flask application and SQLite persistence.
- `requirements.txt`: Python dependency.
- `models/uml_models.md`: Mermaid source for Use Case, Class, Sequence and Activity diagrams.
- `tests/test_booking_logic.md`: manual test scenarios.

## Important limitations
This is a classroom prototype, not a production healthcare system. It does not implement
real patient identity verification, staff login/RBAC, encryption/key management, SMS gateway
integration, audit retention, regulatory compliance, production monitoring, backups, or
multi-hospital integration. Do not enter real patient information. Before production use,
add authentication/authorization, security review, privacy/legal review, robust migrations,
CSRF protection, operational controls and approved integrations.
