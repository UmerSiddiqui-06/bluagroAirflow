# Airflow DAG: Magento to ERP Synchronization (`magento_to_erp_sync`)

This document provides a detailed overview of the `magento_to_erp_sync` Airflow DAG, which is responsible for synchronizing various data entities from Magento to the ERP system.

---

## DAG Overview

- **DAG ID**: `magento_to_erp_sync`  
- **Description**: Sync Magento entities to ERP  
- **Schedule**: `@daily` (runs once every day)  
- **Start Date**: `2025-07-18`  
- **Catchup**: `False` (prevents backfilling for past missed runs)  
- **Tags**: `magento`, `erp`  
- **Max Active Runs**: `1` (ensures only one instance of the DAG runs at a time)  

---

## Default Arguments

The DAG is configured with the following default arguments, which apply to all tasks unless overridden:

- `owner`: `airflow`  
- `depends_on_past`: `False` – Tasks do not depend on the success of the previous day's run.  
- `retries`: `3` – Each task will retry up to 3 times in case of failure.  
- `retry_delay`: `timedelta(minutes=5)` – A 5-minute delay between retries.  
- `email_on_failure`: `True` – An email will be sent if a task fails.  
- `email_on_retry`: `False` – No email will be sent on task retry attempts.  

---

## Key Components and Imports

- **`dotenv`**: Loads environment variables from a `.env` file to avoid hardcoding credentials or config.  
- **`logger`**: Custom logging utility for better observability and traceability.  

### Task-Specific Imports:

- `sync_customer_group_to_erp`: Syncs Magento customer groups to ERP `CustomerSubFamily`.  
- `sync_company_to_erp`: Syncs Magento companies to ERP customer master records.  
- `sync_customer_to_erp`: Syncs Magento customers to ERP `Customer` and `Contact` tables.  
- `sync_custom_reference_to_erp`: Syncs Magento customer addresses to ERP `Address` records.  
- `store_successful_run_time`: Stores the timestamp of the successful run, used for incremental data sync.  

---

## DAG Tasks

### 1. `sync_customer_group_to_erp`

- **task_id**: `sync_customer_group_to_erp`  
- **python_callable**: `sync_customer_group_to_erp`  
- **Purpose**: Syncs Magento customer groups to the ERP `CustomerSubFamily` table. Matching is done via group `name` ↔ ERP `caption`.  

### 2. `sync_company_to_erp`

- **task_id**: `sync_company_to_erp`  
- **python_callable**: `sync_company_to_erp`  
- **Purpose**: Syncs Magento companies to ERP customers using `SIREN` as the identifier.  

### 3. `sync_customer_to_erp`

- **task_id**: `sync_customer_to_erp`  
- **python_callable**: `sync_customer_to_erp`  
- **Purpose**: Syncs Magento customer accounts into ERP's `Customer` and `Contact` tables, based on customer `email`.  

### 4. `sync_custom_reference_to_erp`

- **task_id**: `sync_custom_reference_to_erp`  
- **python_callable**: `sync_custom_reference_to_erp`  
- **Purpose**: Syncs customer addresses from Magento into ERP `Address` records. Address role is determined by `default_shipping` and `default_billing` flags.  

### 5. `store_successful_run_time`

- **task_id**: `store_successful_run_time`  
- **python_callable**: `store_successful_run_time`  
- **trigger_rule**: `all_success`  
- **Purpose**: Logs the timestamp of a successful DAG run. Executes only if all upstream tasks succeed. This timestamp is used for incremental fetch in the next runs.  

---

## Task Dependencies

The tasks are executed in the following strict sequence to ensure data integrity and referential consistency:

`sync_customer_group_to_erp` >> `sync_company_to_erp` >> `sync_customer_to_erp` >> `sync_custom_reference_to_erp` >> `store_successful_run_time`


This ensures:

1. Customer groups are synced first to ensure valid group mappings.  
2. Companies are synced next so customers have valid company associations.  
3. Customer profiles and contacts are then synced.  
4. Addresses are updated last, based on customer association.  
5. Finally, if all tasks are successful, the successful run time is stored.  
