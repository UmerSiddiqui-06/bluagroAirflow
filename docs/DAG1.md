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
* **`infer_gender`**: A utility function (likely from `core.core_utils`) used for inferring gender, potentially for customer data mapping.
* **`DatabaseHelper`**: A core utility (from `core`) for database connection and operations.
* **`MagentoAPIClient`**: A core client (from `core`) for interacting with the Magento API.
* **Task-Specific Imports**:
    * `sync_customersubfamily_to_magento`: Handles the synchronization of customer sub-family data.
    * `sync_contact_to_magento`: Handles the synchronization of contact data.
    * `sync_customer_to_magento`: Manages the synchronization of customer and company data.
    * `sync_third_reference_to_magento`: Syncs third-party reference data.
* **`store_successful_run_time`**: A utility (from `utils.dag_run_time`) responsible for recording the timestamp of a successful DAG run, which is crucial for incremental data fetching in subsequent runs.

---
## DAG Tasks

The DAG consists of the following `PythonOperator` tasks, each executing a specific Python callable:

1.  **`sync_customersubfamily_to_magento`**
    * **`task_id`**: `sync_customersubfamily_to_magento`
    * **`python_callable`**: `sync_customersubfamily_to_magento`
    * **Purpose**: This task is responsible for synchronizing customer subfamily data from the ERP system to Magento. This typically involves mapping ERP customer sub-families to Magento customer groups.

2.  **`sync_contact_to_magento`**
    * **`task_id`**: `sync_contact_to_magento`
    * **`python_callable`**: `sync_contact_to_magento`
    * **Purpose**: This task handles the synchronization of contact information from the ERP system to Magento.

3.  **`sync_customer_to_magento`**
    * **`task_id`**: `sync_customer_to_magento`
    * **`python_callable`**: `sync_customer_to_magento`
    * **Purpose**: This is a comprehensive task that synchronizes core customer data, including customer profiles and B2B company information, from the ERP system to Magento.

4.  **`sync_third_reference_to_magento`**
    * **`task_id`**: `sync_third_reference_to_magento`
    * **`python_callable`**: `sync_third_reference_to_magento`
    * **Purpose**: This task handles the synchronization of thirdreferences data from the ERP system to Magento.

5.  **`store_successful_run_time`**
    * **`task_id`**: `store_successful_run_time`
    * **`python_callable`**: `store_successful_run_time`
    * **`trigger_rule`**: `all_success`
    * **Purpose**: This crucial task records the timestamp of the current DAG run's success. It only executes if all upstream tasks (`sync_subfamilies_task`, `sync_contact_tast`, `sync_customers_task`, `sync_third_reference_task`) have completed successfully. This timestamp is then used by subsequent DAG runs to fetch only incremental data.

---
## Task Dependencies

The tasks in this DAG are executed in a sequential order, ensuring that data dependencies are met:

`sync_subfamilies_task` >> `sync_contact_tast` >> `sync_customers_task` >> `sync_third_reference_task` >> `store_success_time_task`

This means:
1.  Customer sub-families are synced first.
2.  Once sub-families are synced, contact data is synced.
3.  After contact data, customer and company data are synced.
4.  Then, thirdreferences are synced.
5.  Finally, if all previous synchronization tasks are successful, the DAG's successful run time is recorded.