======================================
Tableau Metadata Extraction Script
======================================

Version: 1.1
Date: 2026-05-03

OVERVIEW
--------
This Python script is designed to parse a Tableau Workbook file to extract a comprehensive list of its metadata components. It goes beyond a simple field list by intelligently classifying each item into a specific entity type (e.g., parameter, calculated field, group, etc.).

The primary goal is to generate a flat-file schema that can be used for data dictionary documentation, which serves as a foundational layer for building a semantic model for conversational AI analytics or a commprehensive reference for logic alignment and even BI platform migration.


INPUT AND OUTPUT
----------------
*   **Input**: A Tableau Workbook file.
    -   **.twb**: This is the primary supported format. Since `.twb` files are XML-based, a raw `.xml` file saved from a Tableau workbook will also work.
    -   **.twbx**: This format is a packaged archive and is **NOT** directly supported. To use a `.twbx` file, you must first unzip it (you can rename it to `.zip`) and then provide the `.twb` file found inside to the script.

*   **Output**: A CSV file named `schema_with_entity.csv`. This file contains all extracted fields and their classifications, with the following columns:
    - name
    - caption
    - datatype
    - role
    - formula
    - entity
    - definition
    - formula_readable


HOW TO RUN
----------
1.  **Prerequisites**: Ensure you have Python installed, along with the required libraries.
    ```bash
    pip install pandas lxml
    ```

2.  **File Placement**: Place this Python script in the same directory as your Tableau `.twb` file.

3.  **Execution**: Run the script from your terminal.
    ```bash
    python your_script_name.py
    ```
    After execution, the `schema_with_entity.csv` file will be created in the same directory.


CODE STRUCTURE
--------------
The script is organized into a series of modular functions, each responsible for a specific task. A central `main()` function orchestrates the entire workflow.

-   `extract_..._to_df()` functions: Each of these is responsible for parsing the XML to find and extract one specific type of metadata (columns, groups, sets, parameters).
-   `make_formula_readable()`: A utility function that substitutes technical field names in formulas with their human-readable captions.
-   `main()`: The main execution block that performs the following steps:
    1.  Extracts all columns, parameters, and calculations.
    2.  Extracts and merges specialized entities like Sets and Groups.
    3.  Applies logic to classify each row into a final entity type.
    4.  Generates the readable formula column.
    5.  Saves the final, consolidated DataFrame to a CSV file.


LOGIC FOR DATA ACCURACY AND COMPLETENESS
----------------------------------------
To create a clean and reliable output, the script incorporates specific logic to handle the complexities of Tableau's XML structure:

*   **Accurate Parameter Detection**: To ensure no parameters are missed, the script uses a multi-step approach. It identifies all parameters by:
    1.  **Definitive Extraction**: First, it accurately extracts all parameter definitions by finding `<column>` tags with the `param-domain-type` attribute.
    2.  **Usage Verification**: It then cross-references this by finding all parameters actively used in calculated fields or on dashboards. This combined approach guarantees that all parameters are captured, whether they are actively used in a calculation or only as an interactive dashboard control.

*   **Intelligent Group Integration**: Groups require special handling to ensure data integrity.
    1.  The group extraction function specifically targets group definitions but may not capture all metadata like `datatype` or `role`.
    2.  The script then enriches this extracted group data by mapping the missing `datatype` and `role` information from the original, complete field list.
    3.  Finally, it replaces the original, less-detailed group entries in the main list with the newly enriched ones, ensuring a single, complete, and non-repetitive entry for each group.

*   **Definitive Entity Classification**: A clear order of operations is used to classify fields. After specific entities like parameters, groups, and sets are identified, the script then reliably classifies the remaining items as either a `calculated field` (if a formula exists) or a `raw field` (if no formula exists). This prevents misclassification.


FUTURE WORK: BUILDING A SEMANTIC MODEL FOR AI
---------------------------------------------
The current output provides an excellent schema. To elevate this to a semantic model for conversational AI, the following critical pieces of information should be extracted next:

1.  **Relationships & Joins (Most Important)**:
    -   **Why**: The AI must understand how tables are connected to answer questions that span multiple data concepts (e.g., "Show me sales *for customers* in a specific region").
    -   **How**: By parsing `<relation type='join'>` tags within the `<datasources>` section of the XML to identify the tables, join types (inner, left), and the specific fields used in the join clauses.

2.  **Data Source Details**:
    -   **Why**: To provide the AI with context about data lineage, query capabilities, and technical details of the source systems.
    -   **How**: By parsing the `<connection>` tag within each `<datasource>` to extract attributes like `class` (e.g., 'bigquery', 'sqlserver'), `dbname`, `server`, and table names.

3.  **Description or business logic**:
    -   **Why**: To allow the conversational AI agent to answer questions intelligently and relevant to the context.
    -   **How**: By asking LLM to interpret the logic through reading the layers of formula that contains the more readable caption (rather than the system-generated names which are more like ID) and any additional contenxt (business context and data structure) user provides.
