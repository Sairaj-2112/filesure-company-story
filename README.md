# FileSure – Company Story

A company-filings analysis dashboard built for the **FileSure AI Builder Intern assignment**.

The application transforms a fictional Indian company's MCA-style filing records into an understandable business story. It helps users explore company events, financial performance and potential data-quality issues through a single dashboard.

**Live application:** https://filesure-company-story.streamlit.app/

**GitHub repository:** https://github.com/Sairaj-2112/filesure-company-story

> **Note:** The included company and filing records are fictional sample data created for demonstration. This application is a prototype, not an official MCA service or a substitute for professional financial or legal advice.

## Features

The dashboard contains five sections:

### 1. Story
- Presents the company's history, funding, director changes and financial performance.
- Uses understandable, template-based explanations.
- Displays source filing IDs alongside statements for traceability.

### 2. Financials
- Shows year-wise revenue, profit and profit margins.
- Converts rupees, lakhs and crores into a common lakh-based unit.
- Highlights unusual changes and avoids treating missing financial years as zero.
- Handles revised financial statements.

### 3. Timeline
- Displays company events and filings in chronological order.
- Separates filing dates from financial years.
- Groups related records and retains their source filing IDs.

### 4. Data Quality
- Identifies potential data problems and inconsistencies.
- Assigns severity levels.
- Explains why an issue was flagged and how the application handles it.

### 5. Filings
- Provides access to the supplied filing records.
- Supports reviewing original records and their source details.

## Data handling

The processing workflow includes:

1. Loading and validating the JSON input.
2. Normalising dates and financial units.
3. Identifying exact duplicate records.
4. Handling revised financial statements.
5. Running data-quality checks.
6. Analysing financial performance and company events.
7. Generating a source-linked company story.
8. Displaying the results through the Streamlit dashboard.

The original sample JSON is preserved. Cleaning and analysis are performed on processed data rather than silently changing the original records.

The narrative is generated using predefined Python templates and analysed filing data. The application does not call an external LLM to generate its company story at runtime.

## Project structure

```text
filesure-company-story/
│
├── app.py
├── requirements.txt
├── README.md
├── data/
│   └── filings.json
│
├── company_story/
│   ├── __init__.py
│   ├── loader.py
│   ├── cleaner.py
│   ├── checks.py
│   ├── analysis.py
│   ├── story.py
│   └── ui.py
│
├── tests/
│
├── ai-chats/
│
└── .streamlit/
    └── config.toml
```

### Architecture

The project uses a modular Python architecture:

- **loader.py:** Loads and validates JSON filing data.
- **cleaner.py:** Normalises dates and financial units, and handles duplicates and revisions.
- **checks.py:** Detects data-quality issues and assigns severity.
- **analysis.py:** Calculates financial metrics and builds the company timeline.
- **story.py:** Creates explanations using predefined templates and source-linked information.
- **ui.py:** Contains dashboard presentation, charts, tables and styling.
- **app.py:** Connects the processing modules and Streamlit interface.

## Technology stack

- Python
- Streamlit
- Pandas
- Plotly
- Pytest
- JSON

## Run locally

### 1. Clone the repository

```bash
git clone https://github.com/Sairaj-2112/filesure-company-story.git
cd filesure-company-story
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

### 3. Activate the environment

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

### 4. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 5. Start the application

```bash
python -m streamlit run app.py
```

The application will be available at:

`http://localhost:8501`

## Run tests

Run the test suite using:

```bash
python -m pytest -q
```

The project test suite passed **140 tests** in the development environment.

## Assumptions and limitations

### Slash-formatted dates

In the supplied sample dataset, dates written with slashes are read as **DD/MM/YYYY**. For example, `29/10/2019` means 29 October 2019.

This is an assumption made for this dataset, not a universal rule. The app applies the same reading to any uploaded file, so a file that uses MM/DD/YYYY could be read incorrectly. For example, `05/06/2019` would be read as 5 June, not 6 May.

The original JSON file is not modified.

### Data-quality screening thresholds

Year-on-year revenue is flagged for verification if it falls by more than 50% or rises by more than 200%. These are screening thresholds defined for this project, not accounting or regulatory standards. A flag does not mean a figure is wrong.

### Financial years and missing records

Financial years are taken to run from 1 April to 31 March. "Missing" means a record is not present in the supplied file. It does not indicate legal non-compliance.

### Other limitations

- The dashboard analyses only the information available in the supplied filing records.
- Missing information is not invented or assumed.
- A potential data-quality issue requires human verification.
- The application is a demonstration prototype and does not independently verify filings against MCA records.
- Uploaded files should not contain confidential information.

## File handling

The application supports uploading a JSON filing file. When no file is uploaded, it uses the included sample dataset.

Uploaded data is processed by the application for the current session. The project does not intentionally save uploaded filing data to a persistent database or local data file.

## AI-assisted development

AI tools were used during development for implementation assistance, debugging, testing support, code review and UI improvements.

The final application uses Python-based processing and predefined narrative templates rather than an external AI model at runtime.

Development conversations and supporting exports are maintained separately in the `ai-chats/` directory.

## Project purpose

The goal is to make company filing information easier to understand while preserving the ability to trace statements back to their underlying records.

Built for the FileSure AI Builder Intern assignment.
