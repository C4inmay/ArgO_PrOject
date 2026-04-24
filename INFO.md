# FloatChat Project Info

## Overview
FloatChat is a full-stack ocean analytics system built to let a user ask natural-language questions about Argo float data and receive:
- a textual scientific answer
- an insight summary
- a Plotly visualization when the query maps to data

The project combines FastAPI on the backend with a React frontend. It supports chat-style analytics, dataset reporting, prepared downloads, and a live float map.

## Core Purpose
The system is designed to turn ocean science questions such as:
- `average temperature in Arabian Sea 2023`
- `compare salinity Jan vs Feb 2023`
- `monthly temperature trend 2023`
- `temperature map 2023`

into structured analytics results without requiring the user to manually write filters, aggregation logic, or plotting code.

## Main Technologies Used

### Backend
- `FastAPI`
- `Pydantic`
- `pandas`
- `plotly`
- `argopy`
- `xarray`
- `python-dotenv`

### Frontend
- `React`
- `React Router`
- `Axios`
- `Plotly.js`
- `React Leaflet`
- `Tailwind-style utility classes`

### LLM / language layer
- `Groq` API fallback path for conversational responses
- `Ollama` fallback for conversational responses

Important: the LLM is not used to compute the analytics. Numerical answers, filtering, aggregation, chart generation, and insight generation are rule-based and dataframe-driven.

## High-Level Architecture

### Backend folders
- [app/main.py](/Users/chinmay/Projects/ARGO_PROJECT/floatchat/app/main.py): FastAPI app and API endpoints
- [app/parser.py](/Users/chinmay/Projects/ARGO_PROJECT/floatchat/app/parser.py): natural-language parsing into structured query fields
- [app/data_engine.py](/Users/chinmay/Projects/ARGO_PROJECT/floatchat/app/data_engine.py): validation, fetching, filtering, fallback, aggregation, and query processing
- [app/argo_loader.py](/Users/chinmay/Projects/ARGO_PROJECT/floatchat/app/argo_loader.py): Argo data loading, cache management, legacy CSV fallback, float positions
- [app/visualization.py](/Users/chinmay/Projects/ARGO_PROJECT/floatchat/app/visualization.py): Plotly chart generation
- [app/explanation.py](/Users/chinmay/Projects/ARGO_PROJECT/floatchat/app/explanation.py): text answer generation for data queries
- [app/insight_engine.py](/Users/chinmay/Projects/ARGO_PROJECT/floatchat/app/insight_engine.py): rule-based scientific insight generation
- [app/llm.py](/Users/chinmay/Projects/ARGO_PROJECT/floatchat/app/llm.py): conversational assistant response path
- [app/models.py](/Users/chinmay/Projects/ARGO_PROJECT/floatchat/app/models.py): request/response models
- [app/history.py](/Users/chinmay/Projects/ARGO_PROJECT/floatchat/app/history.py): in-memory chat history

### Frontend folders
- [frontend/src/App.jsx](/Users/chinmay/Projects/ARGO_PROJECT/floatchat/frontend/src/App.jsx): routes and overall shell
- [frontend/src/components/ChatUI.jsx](/Users/chinmay/Projects/ARGO_PROJECT/floatchat/frontend/src/components/ChatUI.jsx): main chat interface
- [frontend/src/lib/chatApi.js](/Users/chinmay/Projects/ARGO_PROJECT/floatchat/frontend/src/lib/chatApi.js): API client wrappers
- [frontend/src/pages/DataReport.jsx](/Users/chinmay/Projects/ARGO_PROJECT/floatchat/frontend/src/pages/DataReport.jsx): dataset summary page
- [frontend/src/pages/DownloadData.jsx](/Users/chinmay/Projects/ARGO_PROJECT/floatchat/frontend/src/pages/DownloadData.jsx): prepare/download page
- [frontend/src/pages/LiveMap.jsx](/Users/chinmay/Projects/ARGO_PROJECT/floatchat/frontend/src/pages/LiveMap.jsx): live Argo float map page
- [frontend/src/pages/Home.jsx](/Users/chinmay/Projects/ARGO_PROJECT/floatchat/frontend/src/pages/Home.jsx): landing page with chat
- [frontend/src/pages/Search.jsx](/Users/chinmay/Projects/ARGO_PROJECT/floatchat/frontend/src/pages/Search.jsx): dedicated chat page

## Pages and What They Do

### Home
Shows the main chat experience and lets the user ask natural-language ocean questions.

### Search
Essentially another route to the same chat interface.

### Data Report
Calls `GET /data-summary` and displays:
- total rows
- time range
- depth range
- region count
- temperature distribution
- salinity distribution
- monthly trend charts

This page helps the user understand what data is available before querying.

### Download Data
Allows filtering by:
- start date / end date
- latitude range
- longitude range
- depth range
- format: CSV or NetCDF

Workflow:
1. user clicks `Prepare Data`
2. backend prepares and caches the file
3. UI shows `Data prepared`
4. user clicks `Download Prepared File`

This split improves stability and avoids repeating expensive export work.

### Live Map
Calls `GET /argo-floats` and shows active float locations on a Leaflet map. Each marker popup shows float ID and coordinates.

## Main API Endpoints
- `GET /health`
- `POST /query`
- `GET /history`
- `POST /clear`
- `GET /data-summary`
- `POST /download`
- `POST /download/prepare`
- `GET /download/{download_id}`
- `GET /argo-floats`

## End-to-End Query Workflow

### Step 1: user sends a query
The frontend chat sends the text to `POST /query`.

### Step 2: backend decides conversational vs analytical
In [app/main.py](/Users/chinmay/Projects/ARGO_PROJECT/floatchat/app/main.py), the query first goes through `is_conversational_query()`.

If it is conversational:
- the system calls [app/llm.py](/Users/chinmay/Projects/ARGO_PROJECT/floatchat/app/llm.py)
- Groq is tried first
- Ollama is used as fallback
- if both fail, a static fallback assistant response is returned

If it is analytical:
- the system parses the query with [app/parser.py](/Users/chinmay/Projects/ARGO_PROJECT/floatchat/app/parser.py)

### Step 3: parsing and query understanding
The parser extracts structured fields such as:
- `variable`
- `intent`
- `regions`
- `months`
- `year`
- `depth`
- `lat_range`
- `lon_range`
- validation errors

This means the system does not rely on an LLM to understand standard analytics queries. It uses deterministic parsing rules and regex-based extraction.

### Step 4: validation
The parsed query is passed into [app/data_engine.py](/Users/chinmay/Projects/ARGO_PROJECT/floatchat/app/data_engine.py).

Validation checks include:
- invalid year
- invalid depth
- invalid latitude / longitude range

Important behavior:
- invalid queries return a safe response immediately
- Argopy is not called for invalid requests
- output still keeps a stable response shape

### Step 5: data fetching
`get_data_for_query()` chooses bounding boxes and depth ranges based on:
- explicit latitude / longitude
- parsed region
- parsed depth
- defaults if not specified

The actual loading happens in [app/argo_loader.py](/Users/chinmay/Projects/ARGO_PROJECT/floatchat/app/argo_loader.py).

Data loading strategy:
1. try in-memory cache
2. try disk cache CSV
3. try bundled legacy Argo CSV files
4. only then refresh via Argopy if needed

This improves performance and avoids unnecessary external fetches.

### Step 6: filtering
After loading, the system applies filters for:
- year
- month(s)
- depth window
- latitude range
- longitude range

### Step 7: fallback handling
If exact filtered data is empty:
- nearest available year may be used
- nearest available month may be used

When fallback succeeds:
- the system still answers
- the chart is still generated
- the text says `Showing closest available data.`

If no usable data exists:
- `text_answer` becomes a no-data message
- `chart` becomes `{}`
- `insight` becomes `No sufficient data to generate insights`

## How Text Answers Are Generated
The primary analytical answer is generated in [app/explanation.py](/Users/chinmay/Projects/ARGO_PROJECT/floatchat/app/explanation.py).

This module uses:
- query intent
- summary value
- variable label and unit
- region context
- year and month context
- fallback note when needed

It produces the main explanatory paragraph such as:
- average result
- trend explanation
- comparison explanation
- distribution explanation
- map explanation
- depth-profile explanation

## How Insights Are Generated
Insights are produced by [app/insight_engine.py](/Users/chinmay/Projects/ARGO_PROJECT/floatchat/app/insight_engine.py).

Important design rule:
- the insight engine uses the same filtered dataframe already used for the answer and chart logic
- it does not resample separately
- it does not mention sample-size counts

### What the insight engine computes
- mean
- standard deviation
- monthly trend direction
- depth behavior
- correlations with latitude, longitude, and depth
- comparison-specific grouped differences when needed

### Query-aware insight behavior
The engine uses parsed query intent to change the insight style:

#### Compare
It compares grouped values such as:
- Jan vs Feb
- region vs region

It then decides whether the variation is:
- minimal
- noticeable

and explains:
- which group is higher
- by how much

#### Trend
It identifies:
- increasing
- decreasing
- stable

and whether the change is:
- slight
- clear

#### Distribution
It uses standard deviation and relative variability to say:
- tightly clustered
- high variability

#### Depth
It checks whether the variable decreases with depth and can describe thermocline-like structure.

#### General fallback
If no special case dominates, it falls back to a concise scientific summary based on:
- mean
- variability
- trend
- depth behavior
- correlations

## How Visualizations Are Generated
Charts are created in [app/visualization.py](/Users/chinmay/Projects/ARGO_PROJECT/floatchat/app/visualization.py).

### First: query intent determines chart type
Examples:
- `trend` -> line chart
- `compare` -> bar chart
- `distribution` -> histogram
- `map` -> geo scatter
- `scatter` -> scatter plot
- `depth` -> depth profile

### Second: aggregation logic is computed
In [app/data_engine.py](/Users/chinmay/Projects/ARGO_PROJECT/floatchat/app/data_engine.py), the system builds the appropriate aggregated dataframe:
- grouped by month
- grouped by region
- grouped by pressure
- or left unaggregated for maps/distributions/scatter

### Third: Plotly figure is built
The visualization module creates a Plotly JSON payload containing:
- traces
- layout
- axes labels
- titles
- styling

The frontend renders this JSON via Plotly in the chat window and report page.

## How the LLM Fits Into the System
The LLM is not the analytics engine.

Its role is limited to conversational support:
- greetings
- basic help
- non-data chat-like questions

This keeps the numerical analytics deterministic and reproducible.

### Conversational LLM workflow
1. check if query is conversational
2. call Groq
3. if Groq fails, call Ollama
4. if both fail, return a safe static assistant reply

## Data Download Workflow
The download feature is designed for reliability.

### Prepare phase
`POST /download/prepare`
- loads dataset
- applies requested filters
- creates CSV or NetCDF bytes
- stores the prepared file in a short-lived in-memory cache

### Download phase
`GET /download/{download_id}`
- returns the prepared file directly

This avoids recomputing the same file when the user clicks download.

## Live Map Workflow
`GET /argo-floats` is backed by logic in [app/argo_loader.py](/Users/chinmay/Projects/ARGO_PROJECT/floatchat/app/argo_loader.py).

The loader:
- finds latest float positions
- groups by `FLOAT_ID`
- returns the most recent lat/lon for each float

The frontend map then renders the markers using React Leaflet.

## Safety and Stability Concepts
- stable API response shape
- safe handling of empty dataframes
- safe handling of invalid queries
- cached loading before external fetch
- fallback to local CSV data
- graceful conversational fallback if LLMs fail
- error boundaries in the frontend chat
- frontend chart rendering fallback if Plotly fails

## Performance Concepts
- in-memory data cache
- disk cache
- region/depth constrained fetches
- avoid unnecessary Argopy refreshes
- prepared download caching
- chart-side point sampling for very large visual traces

Important distinction:
- visualization may sample plotted points for rendering efficiency in some chart types
- answer and insight logic are based on the full filtered dataframe currently passed through the query pipeline

## Testing
The project includes backend tests such as:
- [tests/test_query_flow.py](/Users/chinmay/Projects/ARGO_PROJECT/floatchat/tests/test_query_flow.py)
- [tests/test_insight_engine.py](/Users/chinmay/Projects/ARGO_PROJECT/floatchat/tests/test_insight_engine.py)

These cover:
- valid analytics queries
- invalid year/depth/latitude cases
- chart-type expectations
- insight engine structure and intent-aware insight behavior

## Summary
This project combines:
- deterministic natural-language query parsing
- Argo ocean data access and caching
- dataframe-based analytics
- Plotly visual generation
- rule-based scientific insight generation
- optional conversational LLM support
- React-based multi-page UI

The overall result is a production-oriented ocean analytics assistant that can interpret a user’s query, fetch and filter the right data, generate a scientific answer, create a visualization, produce contextual insights, and support reporting/download/map workflows in one system.
