# Flask & Celery News Article API

This project is a Python-based web service for creating, listing, and processing news articles for companies. It uses Flask for the web framework, SQLAlchemy for database interaction, and Celery with a Redis backend for asynchronous task processing.

## Features

-   **RESTful API:** Provides endpoints for managing news articles.
-   **Article Management:** Create, retrieve individual articles, and list all articles with pagination.
-   **Asynchronous Processing:** Utilizes Celery to process articles in the background. Processing includes generating a summary and a category for each article.
-   **Task Status Tracking:** Endpoints to trigger processing tasks and check their status.
-   **Filtering:** List articles based on their processing status (`pending`, `processing`, `completed`).
-   **Health Check:** A dedicated endpoint to verify the application's status.

## Technologies Used

-   **Backend:** Python, Flask
-   **Database:** SQLAlchemy with SQLite
-   **Asynchronous Tasks:** Celery
-   **Message Broker:** Redis
-   **Web Server:** Werkzeug (Flask's development server)

## Getting Started

Follow these instructions to get a copy of the project up and running on your local machine.

### Prerequisites

-   Python 3.x
-   `pip`
-   Redis Server

### Installation

1.  **Clone the repository:**
    ```sh
    git clone https://github.com/vr-vinayak/task_assessment_simprosys.git
    cd task_assessment_simprosys
    ```

2.  **Create and activate a virtual environment:**
    ```sh
    # For macOS/Linux
    python3 -m venv venv
    source venv/bin/activate

    # For Windows
    python -m venv venv
    .\venv\Scripts\activate
    ```

3.  **Install the required dependencies:**
    ```sh
    pip install -r requirements.txt
    ```

### Running the Application

1.  **Start the Redis server.** If you installed Redis locally, you can typically run:
    ```sh
    redis-server
    ```

2.  **Start the Celery worker.** Open a new terminal window, activate the virtual environment, and run:
    ```sh
    celery -A app.celery_app worker --loglevel=info
    ```
    The Celery worker will listen for tasks to process.

3.  **Run the Flask application.** Open a third terminal window, activate the virtual environment, and run:
    ```sh
    python app.py
    ```
    The Flask application will start on `http://127.0.0.1:5000`. The SQLite database file (`mydatabase.db`) will be created automatically in the project directory.

    run celery in another tab:
     - celery -A app.celery_app worker --loglevel=info --pool=solo

## API Endpoints

### Health Check

-   **Endpoint:** `GET /v1/health-check`
-   **Description:** Checks if the application is running.
-   **Success Response (200):**
    ```json
    {
      "message": "Application is running successfully.",
      "status": "ok"
    }
    ```

### Create an Article

-   **Endpoint:** `POST /v1/articles`
-   **Description:** Creates a new news article. The article is initially created with a `pending` status.
-   **Request Body:**
    ```json
    {
      "company_name": "TechCorp",
      "title": "TechCorp Announces Breakthrough in AI",
      "url": "https://example.com/techcorp-ai-breakthrough",
      "content": "TechCorp today announced a significant breakthrough in artificial intelligence technology that promises to revolutionize the industry. The new model, named 'Prometheus', demonstrates advanced reasoning capabilities never before seen."
    }
    ```
-   **Success Response (201):**
    ```json
    {
        "id": 1,
        "company_name": "TechCorp",
        "title": "TechCorp Announces Breakthrough in AI",
        "url": "https://example.com/techcorp-ai-breakthrough",
        "content": "TechCorp today announced a significant breakthrough in artificial intelligence technology that promises to revolutionize the industry. The new model, named 'Prometheus', demonstrates advanced reasoning capabilities never before seen.",
        "status": "pending",
        "category": null,
        "summary": null,
        "created_at": "2024-05-21T10:00:00+00:00"
    }
    ```

### Fetch All Articles

-   **Endpoint:** `GET /v1/articles`
-   **Description:** Retrieves a paginated list of all articles.
-   **Query Parameters:**
    -   `page` (integer, optional, default: 1): The page number.
    -   `page_size` (integer, optional, default: 10): The number of articles per page.
    -   `status` (string, optional): Filter articles by status (e.g., `pending`, `completed`).
-   **Example Usage:** `GET /v1/articles?page=1&page_size=5&status=pending`
-   **Success Response (200):**
    ```json
    {
      "status": "success",
      "message": "Articles fetched successfully",
      "data": [
        {
          "id": 1,
          "company_name": "TechCorp",
          "title": "TechCorp Announces Breakthrough in AI",
          /* ... other fields ... */
        }
      ]
    }
    ```

### Fetch a Specific Article

-   **Endpoint:** `GET /v1/articles/<int:article_id>`
-   **Description:** Retrieves a single article by its ID.
-   **Success Response (200):**
    ```json
    {
        "status": "success",
        "message": "Article fetched successfully",
        "data": {
            "id": 1,
            /* ... other fields ... */
        }
    }
    ```

### Process All Pending Articles

-   **Endpoint:** `POST /v1/process-articles`
-   **Description:** Triggers a background Celery task to process all articles with a `pending` status.
-   **Success Response (202):**
    ```json
    {
      "status": "success",
      "message": "Article processing started",
      "task_id": "a1b2c3d4-e5f6-7890-1234-567890abcdef"
    }
    ```

### Process a Specific Article

-   **Endpoint:** `POST /v1/process-specific-article/<int:article_id>`
-   **Description:** Triggers a background Celery task to process a single article by its ID.
-   **Success Response (202):**
    ```json
    {
      "status": "success",
      "message": "Article processing started",
      "task_id": "b2c3d4e5-f6a7-8901-2345-67890abcdef1"
    }
    ```

### Get Task Status

-   **Endpoint:** `GET /v1/task-status/<string:task_id>`
-   **Description:** Checks the status of a Celery background task.
-   **Success Response (200):**
    ```json
    {
      "status": "success",
      "message": "Task status fetched successfully",
      "task_id": "a1b2c3d4-e5f6-7890-1234-567890abcdef",
      "task_status": "SUCCESS"
    }

## Unit Testing

The project includes unit tests to validate the core API functionalities using Python's built-in `unittest` framework.

### Running Tests

Run the following command from the project root directory:

```bash
python -m unittest test/test_app.py
```

### Test Cases Covered

The test suite currently covers the following three test cases:

1. **Health Check Test**
   - Verifies that the `/v1/health-check` endpoint is accessible.
   - Checks that the API returns HTTP `200 OK`.
   - Validates the health-check response.

2. **Create Article Without Category**
   - Verifies that an article can be created without providing a category.
   - Checks that the article is successfully created with HTTP `201 Created`.
   - Validates that the category field is `null` and the initial processing status is `pending`.

3. **Create Article With Category**
   - Verifies that an article can be created with a predefined category.
   - Checks that the article is successfully created with HTTP `201 Created`.
   - Validates that the provided category is correctly stored and returned.

### Expected Result

If all three test cases pass, the output will look similar to:

```text
Ran 3 tests in 0.XXXs

OK
```

**Note:** These tests validate the health-check and article-creation APIs. Celery background processing and task-status functionality are not covered by these three test cases.