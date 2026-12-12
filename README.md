# Praxadon Repair Buddy

Praxadon Repair Buddy is a CIS 386 database project for a fictional electronics repair shop in Saginaw, Michigan. The application uses the eight-table MySQL design with MariaDB.

[Open the live demo](https://repairbuddy.praxadon.com/)

## Repair shop application

- Track active repairs, pickups, recent completions, and low stock from the service desk. The dashboard charts daily ticket intake and the breakdown by status using the active workspace’s database.
- Open a repair ticket from one intake form. Add a new customer and device, or search for a returning customer and select or add their device.
- Start an interactive demo to create and update records, assign technicians, record parts used, and mark repairs paid in full.
- Browse sample customers, devices, repairs, parts, and technicians.
- See device and part thumbnails in the lists. A saved photo takes precedence over the generated reference image.
- Run live reports for overdue repairs, active technicians, low stock, unpaid repair labor, average labor by status, and devices without photos.

Each interactive demo starts with its own copy of the fictional records and lasts up to four hours. Staff sign-in opens the shop workspace.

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

## Enable the interactive demo

Create a reference database and import the same sample data. The demo starts with the seed files from the project root.

```sh
sed 's/praxadon_repair_buddy/repairbuddy_reference/g' tables.sql | mariadb -u root -p
sed 's/praxadon_repair_buddy/repairbuddy_reference/g' data.sql | mariadb -u root -p
```

Create a separate MariaDB account for the demo. Use a unique password and set `DEMO_DB_USER`, `DEMO_DB_PASSWORD`, and `DEMO_REFERENCE_DB` in the application environment.

```sql
CREATE USER 'repairbuddy_demo'@'127.0.0.1' IDENTIFIED BY 'replace-this-password';
GRANT SELECT ON repairbuddy_reference.* TO 'repairbuddy_demo'@'127.0.0.1';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP, INDEX, ALTER, REFERENCES
    ON `repairbuddy\_demo\_%`.* TO 'repairbuddy_demo'@'127.0.0.1';
```

## Database deliverables

- [Crow's Foot ER diagram](Praxadon%20Repair%20Buddy%20-%20Crow%27s%20Foot%20ERD.pdf)
- [Relational schema](Praxadon%20Repair%20Buddy%20-%20Relational%20Schema.pdf)
- [MySQL analyses](data_analysis.sql)
- [MongoDB collection exports](mongodb_collections.zip)
- [MongoDB analyses](data_analytics_mongodb.txt)

Each MongoDB JSON file in the ZIP contains an array and imports with `mongoimport --jsonArray`. The MySQL and MongoDB analyses use the same ten questions.
