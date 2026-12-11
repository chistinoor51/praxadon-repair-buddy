# Praxadon Repair Buddy

Praxadon Repair Buddy is a CIS 386 database project for a fictional electronics repair shop in Saginaw, Michigan. The application uses the eight-table MySQL design with MariaDB.

[Open the live demo](https://repairbuddy.praxadon.com/)

## Repair shop application

- Browse sample customers, devices, repairs, parts, and technicians.
- Use staff access to create and update records, assign technicians, record parts used, and mark repairs paid in full.
- Run live reports for overdue repairs, active technicians, low stock, unpaid repair labor, average labor by status, and devices without photos.

The demo uses fictional records. The customer and employee contact details are reserved for the staff view.

## Run locally

Install Python 3 and MySQL or MariaDB. From the repository root, create a fresh database and load the sample data.

```sh
mariadb -u root -p < tables.sql
mariadb -u root -p < data.sql
python3 -m venv .venv
. .venv/bin/activate
pip install -r app/requirements.txt
```

Create a database user with access to `praxadon_repair_buddy`. Set the variables in `app/.env.example` in your shell. Use a new random value for `APP_SECRET_KEY` and the following command to create the staff password hash.

```sh
python -c 'from getpass import getpass; from werkzeug.security import generate_password_hash; print(generate_password_hash(getpass("Staff password: ")))'
```

For local HTTP development, set `APP_COOKIE_SECURE=0` and run the app from the `app` directory.

```sh
cd app
flask --app app run
```

## Database deliverables

- [Crow's Foot ER diagram](Praxadon%20Repair%20Buddy%20-%20Crow%27s%20Foot%20ERD.pdf)
- [Relational schema](Praxadon%20Repair%20Buddy%20-%20Relational%20Schema.pdf)
- [MySQL analyses](data_analysis.sql)
- [MongoDB collection exports](mongodb_collections.zip)
- [MongoDB analyses](data_analytics_mongodb.txt)

Each MongoDB JSON file in the ZIP contains an array and imports with `mongoimport --jsonArray`. The MySQL and MongoDB analyses use the same ten questions.
