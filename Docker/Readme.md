# 🚀 Apache Airflow Docker Setup Guide

This guide will walk you through setting up Apache Airflow using Docker and Docker Compose — all steps should be executed inside the `docker/` folder.

---

## 📁 Folder Structure

After following the setup steps, your directory will look like this:

```
📁 bAgroAirflowMagento/
└── 📁 docker/
    ├── 📄 docker-compose.yml
    ├── 📄 Dockerfile.airflow
    ├── 📄 README.md
    ├── 📁 dags/
    │   └── (Paste DAG files here from GitHub)
    ├── 📁 logs/
    ├── 📁 config/
    │   └── airflow.cfg 
    ├── 📄 requirements.txt (copy content from GitHub)
    └── 📄 .env (copy content from GitHub)
```

---

## 📌 Do This First

Move into the `docker/` directory before running any command:

```bash
cd docker
```

---

## 🔧 Setup Instructions

### ✅ Step 1: Create Required Folders

```bash
mkdir -p dags logs config
```

---

### ✅ Step 2: Create Required Files

```bash
touch requirements.txt
touch .env
touch config/airflow.cfg
```

Now open each file and:

- **Paste content from the GitHub repo** into these local files:
  - `requirements.txt`
  - `.env`
  - `config/airflow.cfg` (if used)
- **Paste all your DAG files into the `dags/` folder** from the GitHub DAGs folder.

---

### ✅ Step 3: Build and Run the Containers

Inside the `docker/` folder, run:

```bash
docker-compose up --build -d
```

This will:

- Build a custom Docker image with required tools (like MS SQL ODBC drivers)
- Set up the PostgreSQL database
- Initialize the Airflow database
- Create an admin user
- Launch the Airflow webserver at: [http://localhost:8080](http://localhost:8080)

---

## 🔐 Admin Login Credentials

| Field     | Value     |
|-----------|-----------|
| Username  | `admin`   |
| Password  | `admin`   |

---

## 🐘 PostgreSQL Credentials

| Field     | Value     |
|-----------|-----------|
| Host      | `postgres`|
| DB Name   | `airflow` |
| Username  | `airflow` |
| Password  | `airflow` |

---

## 🛠️ Common Docker Commands

| Action                        | Command                          |
|-------------------------------|----------------------------------|
| View logs                     | `docker-compose logs -f`         |
| Stop containers               | `docker-compose down`            |
| Stop and remove volumes       | `docker-compose down -v`         |
| Rebuild everything from scratch| `docker-compose up --build -d`  |

---


🎉 You're now ready to use Apache Airflow!
