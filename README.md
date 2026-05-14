# Online Election/Voting System

A full Django project for running online elections where administrators create candidates and elections, voters log in and cast ballots, and administrators review results and audit activity.

## Features

- Custom voter accounts with registration, verification, and profile management
- Administrator-managed candidates and elections
- Election creation with start and end windows
- Multiple positions per election, each with its own candidate set
- One ballot submission per voter per election position
- Result visibility controls for live, published, or post-election result access
- Administrative dashboard and audit trail
- Demo data seeding for quick evaluation

## Tech Stack

- Python 3.10+
- Django 5.1
- SQLite or MySQL for data storage

## Setup

```bash
pip install -r requirements.txt
python manage.py makemigrations
python manage.py migrate
python manage.py seed_demo_data
python manage.py runserver
```

Open `http://127.0.0.1:8000/`.

## MySQL Setup

The project now supports MySQL through Django's ORM. SQLite remains the default if you do not set any database environment variables.

1. Create a MySQL database:

```sql
CREATE DATABASE online_voting
CHARACTER SET utf8mb4
COLLATE utf8mb4_unicode_ci;
```

2. In PowerShell, set the database environment variables before running Django:

```powershell
$env:DB_ENGINE="mysql"
$env:DB_NAME="online_voting"
$env:DB_USER="root"
$env:DB_PASSWORD="your_password"
$env:DB_HOST="127.0.0.1"
$env:DB_PORT="3306"
```

3. Apply migrations and start the app:

```bash
python manage.py migrate
python manage.py seed_demo_data
python manage.py runserver
```

If `DB_ENGINE` is not set, Django will continue using `db.sqlite3`.

## Moving Existing SQLite Data To MySQL

If you already entered data in SQLite and want to move it into MySQL:

```bash
python manage.py dumpdata --natural-foreign --natural-primary --exclude contenttypes --exclude auth.permission > data.json
python manage.py migrate
python manage.py loaddata data.json
```

Run `dumpdata` while using SQLite, then switch the `DB_*` environment variables to MySQL before `migrate` and `loaddata`.

## Demo Credentials

- Admin: `admin` / `Admin@12345`
- Voter: `voter1` / `Vote@12345`

## Main URLs

- `/` home page
- `/accounts/register/` voter registration
- `/accounts/login/` login
- `/accounts/dashboard/` voter or admin dashboard
- `/elections/` election list
- `/elections/manage/` custom election management area
- `/django-admin/` Django admin

## Project Structure

- `accounts/` custom user model, voter registration, dashboards, account management
- `elections/` election models, candidate management, ballot flow, audit log, seed command
- `templates/` shared HTML templates
- `static/css/app.css` project styling

## Notes

- This is suitable for academic, club, or organizational elections.
- For public or government elections, you would still need stronger identity verification, independent security review, encryption strategy, and compliance controls.
