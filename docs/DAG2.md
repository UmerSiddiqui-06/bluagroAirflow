# Airflow DAG: Magento to ERP Synchronization (`magento_sync_to_erp`)

This document provides a detailed overview of the magento_to_erp_sync Airflow DAG, which is responsible for synchronizing various data entities from Magento into the ERP system(SMB).

---
## DAG Overview

* **DAG ID**: `magento_to_erp_sync`
* **Description**: Sync Magento entities to ERP
* **Schedule**: `@daily` (runs once every day)
* **Start Date**: `2025-07-18`
* **Catchup**: `False` (prevents backfilling for past missed runs)
* **Tags**: `erp`, `magento`
* **Max Active Runs**: `1` (ensures only one instance of the DAG runs at a time)

---
## Default Arguments

The DAG is configured with the following default arguments, which apply to all tasks unless overridden:

* **`owner`**: `airflow`
* **`depends_on_past`**: `False` - Tasks do not depend on the success of the previous day's run.
* **`retries`**: `3` - Each task will retry up to 3 times in case of failure.
* **`retry_delay`**: `timedelta(minutes=5)` - A 5-minute delay between retries.
* **`email_on_failure`**: `True` - An email will be sent if a task fails.
* **`email_on_retry`**: `False` - No email will be sent on task retry attempts.

---
## Key Components and Imports

* **`dotenv`**: Used to load environment variables from a `.env` file, ensuring sensitive information or configuration parameters are not hardcoded.
* **`logger`**: A custom utility for logging messages throughout the DAG execution, providing better traceability and debugging capabilities.
* **Task-Specific Imports**:
    * `sync_customer_group_to_erp`: Syncs customer group data from Magento into the ERP system.
    * `sync_customer_to_erp` : Syncs customer data from Magento into ERP records.
    * `sync_custom_reference_to_erp`: Syncs customer reference/identifier data from Magento to ERP.
* **`store_successful_run_time`**: A utility (from `utils.dag_run_time`) responsible for recording the timestamp of a successful DAG run, which is crucial for incremental data fetching in subsequent runs.
* **`send_buffered_alerts`**: A utility (from `utils.logger`) responsible for sending buffered alerts/errors from the run of the DAG through email.

---
## DAG Tasks

The DAG consists of the following `PythonOperator` tasks, each executing a specific Python callable:

1.  **`sync_customer_group_to_erp`**
    * **`task_id`**: `sync_customer_group_to_erp`
    * **Purpose**: Synchronizes Magento customer group data into ERP tables.

2.  **`sync_customer_to_erp`**
    * **`task_id`**: `sync_customer_to_erp`
    * **Purpose**: Synchronizes Magento customer profile data into ERP.

3.  **`sync_custom_reference_to_erp`**
    * **`task_id`**: `sync_custom_reference_to_erp`
    * **Purpose**: Handles syncing of custom references or identifiers from Magento into ERP.

4.  **`store_successful_run_time`**
    * **`task_id`**: `store_successful_run_time`
    * **`trigger_rule`**: `all_success`
    * **Purpose**: This crucial task records the timestamp of the current DAG run's success. It only executes if all upstream tasks have completed successfully. This timestamp is then used by subsequent DAG runs to fetch only incremental data.

5.  **`send_buffered_alerts`**
    * **`task_id`**: `send_buffered_alerts`
    * **`trigger_rule`**: `all_success`
    * **Purpose**: This crucial task sends through email all alerts/errors buffered throughout the current DAG's run.  


---
## Task Dependencies

The tasks in this DAG are executed in a sequential order, ensuring that data dependencies are met:

`sync_customer_group_task` >> `sync_customer_task` >> `sync_custom_reference_task` >> `store_success_time_task` >> `send_buffered_alerts_task`

--- 
## Execution Flow:
1. Customer group data is synced first.
2. Customer records are then synced.
3. Customer reference data is synced afterward.
4. If all sync tasks succeed, the DAG records the successful run time.
5. Finally, buffered alerts are sent.