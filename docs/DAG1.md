# Airflow DAG: ERP to Magento Synchronization (`erp_to_magento_sync`)

This document provides a detailed overview of the `erp_to_magento_sync` Airflow DAG, which is responsible for synchronizing various data entities from an ERP system to Magento.

---
## DAG Overview

* **DAG ID**: `erp_to_magento_sync`
* **Description**: Sync ERP to Magento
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
* **`infer_gender`**: A utility function used for inferring gender, potentially for customer data mapping.
* **`DatabaseHelper`**: A core utility for database connection and operations.
* **`MagentoAPIClient`**: A core client for interacting with the Magento API.
* **Task-Specific Imports**:
    * `sync_customersubfamily_to_magento`: Handles the synchronization of customer sub-family data.
    * `sync_contact_to_magento` : Handles syncing of ERP contacts and addresses into Magento.
    * `sync_customer_to_magento`: Manages the synchronization of customer.
    * `sync_third_reference_to_magento`: Syncs third-party reference data.
* **`store_successful_run_time`**: A utility (from `utils.dag_run_time`) responsible for recording the timestamp of a successful DAG run, which is crucial for incremental data fetching in subsequent runs.
* **`send_buffered_alerts`**: A utility (from `utils.logger`) responsible for sending buffered alerts/errors from the run of the DAG through email.

---
## DAG Tasks

The DAG consists of the following `PythonOperator` tasks, each executing a specific Python callable:

1.  **`sync_customersubfamily_to_magento`**
    * **`task_id`**: `sync_customersubfamily_to_magento`
    * **Purpose**: Syncs ERP customer subfamily data to Magento customer groups.

2. **`sync_contact_to_magento`**
    * **`task_id`**: `sync_contact_to_magento`
    * **Purpose**: This is a comprehensive task that synchronizes core contact data, including customer profiles, associated shipping and billing addresses, and B2B company information, from the ERP system to Magento.

3.  **`sync_customer_to_magento`**
    * **`task_id`**: `sync_customer_to_magento`
    * **Purpose**: This task handles ERP customers syncing to Magento company records.

4.  **`sync_third_reference_to_magento`**
    * **`task_id`**: `sync_third_reference_to_magento`
    * **Purpose**: This task handles the synchronization of thirdreferences data from the ERP system to Magento.

5.  **`store_successful_run_time`**
    * **`task_id`**: `store_successful_run_time`
    * **`trigger_rule`**: `all_success`
    * **Purpose**: This crucial task records the timestamp of the current DAG run's success. It only executes if all upstream tasks have completed successfully. This timestamp is then used by subsequent DAG runs to fetch only incremental data.

6.  **`send_buffered_alerts`**
    * **`task_id`**: `send_buffered_alerts`
    * **`trigger_rule`**: `all_success`
    * **Purpose**: This crucial task sends through email all alerts/errors buffered throughout the current DAG's run.  


---
## Task Dependencies

The tasks in this DAG are executed in a sequential order, ensuring that data dependencies are met:

`sync_subfamilies_task` >>`sync_contact_to_magento_task` >> `sync_customer_to_magento_task` >> `sync_third_reference_to_magento_task` >> `store_success_time_task` >> `send_buffered_alerts_task`

Execution Flow:
1. Customer sub-families are synced first.
2. Contact data is synced next.
3. Customer data (profiles, addresses, companies) is synced.
4. Third references are synced afterward.
5. If all sync tasks succeed, the DAG records the successful run time.
6. Finally, buffered alerts are sent.