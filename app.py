from datetime import datetime, timezone
from enum import StrEnum
import os
from sqlalchemy.exc import IntegrityError

from celery import shared_task
from celery.result import AsyncResult

from flask import Flask, jsonify, request
from flask_sqlalchemy import SQLAlchemy

from helper.celery_util import celery_init_app
from helper.util import generate_category, generate_summary

app = Flask(__name__)

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///mydatabase.db'
app.config.from_mapping(
    CELERY=dict(
        broker_url=os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0"),
        result_backend=os.environ.get("CELERY_RESULT_BACKEND", "redis://localhost:6379/0"),
        task_ignore_result=False,
    ),
)

#Celery initialization
celery_app = celery_init_app(app)

#Database initialization
db = SQLAlchemy(app)

class ProcessingStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"

class Article(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    company_name = db.Column(db.String(100), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    url = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=True, default=None)
    status = db.Column(db.Enum(ProcessingStatus), default=ProcessingStatus.PENDING, nullable=False)
    category = db.Column(db.String(100), nullable=True, default=None)
    summary = db.Column(db.Text, nullable=True, default=None)
    created_at = db.Column(db.DateTime, nullable=False)

    def __repr__(self):
        return f'<Article {self.title}>'

    def to_dict(self):
        return {
            'id': self.id,
            'company_name': self.company_name,
            'title': self.title,
            'url': self.url,
            'content': self.content,
            'status': self.status.value,
            'category': self.category,
            'summary': self.summary,
            'created_at': self.created_at.isoformat()
        }
    
#To create database tables.
with app.app_context():
    db.create_all()

@app.route('/v1/health-check', methods=['GET'])
def health_check():
    """This endpoint is used to check the health of the application."""
    return jsonify({'status': 'ok', 'message': 'Application is running successfully.'}), 200


@app.route('/v1/articles', methods=['POST'])
def create_article():
    """This endpoint is used to create the article."""

    data = request.get_json()

    if not isinstance(data, dict):
        return jsonify({
            'error': 'Request body must be a JSON object.'
        }), 400

    # Category is optional
    required_fields = ( 'company_name', 'title', 'url')

    missing_fields = [
        field for field in required_fields
        if not data.get(field)
    ]

    if missing_fields:
        return jsonify({
            'error': f"Missing required field(s): {', '.join(missing_fields)}."
        }), 400

    try:
        article = Article(
            company_name=data['company_name'],
            title=data['title'],
            url=data['url'],
            content=data.get('content'),
            category=data.get('category'),  # None if not provided
            status=ProcessingStatus(
                data.get('status', ProcessingStatus.PENDING)
            ),
            created_at=datetime.now(timezone.utc)
        )

        db.session.add(article)
        db.session.commit()

        return jsonify(article.to_dict()), 201

    except IntegrityError:
        db.session.rollback()

        app.logger.exception(
            'Failed to create article due to a database constraint.'
        )

        return jsonify({
            'error': 'Article violates a database constraint.'
        }), 400

def get_article(article_id):
    """This function is used to fetch a specific article by its ID."""
    article = Article.query.get(article_id)
    if article:
        return jsonify({"status": "success", "message": "Article fetched successfully", "data": article.to_dict()}), 200
    else:
        return jsonify({"status": "error", "message": "Article not found"}), 404

@app.route('/v1/articles/<int:article_id>', methods=['GET'])
def fetch_article(article_id):
    """This endpoint is used to fetch a specific article by its ID."""
    return get_article(article_id)

@app.route('/v1/articles', methods=['GET'])
def fetch_all_articles():
    """This endpoint is used to fetch all articles."""
    page = request.args.get('page', 1, type=int)  # Default to page 1 if not specified
    page_size = request.args.get('page_size', 10, type=int)  # Default to 10 items per page if not specified
    status = request.args.get("status")
    print(f"Fetching articles with status: {status}, page: {page}, page_size: {page_size}")
    if status:
        print(f"Filtering articles by status: {status}")
        articles = Article.query.filter_by(status=status).paginate(page=page, per_page=page_size, error_out=False)
    else:
        articles = Article.query.paginate(page=page, per_page=page_size, error_out=False)
    if not articles:
        return jsonify({"status": "error", "message": "No articles found"}), 404
    return jsonify({"status": "success", "message": "Articles fetched successfully", "count": articles.total, "data": [article.to_dict() for article in articles]}), 200

"""Define a Celery task to process articles asynchronously."""
# Define a background task

@shared_task(ignore_result=False)
def process_article_from_db(flag=None, article_id=None):
    """
    Process articles asynchronously.

    Generates summary and category using available article
    information, even when content is None.
    """

    processed_count = 0
    failed_count = 0

    try:
        if flag == "single":

            if not article_id:
                raise ValueError(
                    "Article ID is required for single article processing"
                )

            articles = [db.session.get(Article, article_id)]

            if articles[0] is None:
                raise ValueError("Article not found")

        else:
            articles = Article.query.filter(
                Article.status.in_([
                    ProcessingStatus.PENDING,
                    ProcessingStatus.PROCESSING
                ])
            ).all()

        for current_article in articles:

            current_article_id = current_article.id

            try:
                current_article.status = ProcessingStatus.PROCESSING
                db.session.commit()

                title = current_article.title or ""
                content = current_article.content or ""

                # Generate summary even if content is None
                current_article.summary = generate_summary(
                    f"Title: {title}\nContent: {content}"
                )

                # Generate category using available information
                current_article.category = generate_category(
                    title,
                    content
                )

                current_article.status = ProcessingStatus.COMPLETED

                db.session.commit()

                processed_count += 1

                print(
                    f"Successfully processed article ID: "
                    f"{current_article_id}"
                )

            except Exception as article_error:

                db.session.rollback()

                failed_article = db.session.get(
                    Article,
                    current_article_id
                )

                if failed_article:
                    failed_article.status = ProcessingStatus.PENDING
                    db.session.commit()

                failed_count += 1

                print(
                    f"Failed to process article ID "
                    f"{current_article_id}: {article_error}"
                )

        return {
            "message": "Article processing completed",
            "processed": processed_count,
            "failed": failed_count
        }

    except Exception as e:
        db.session.rollback()
        print(f"Error processing articles: {e}")
        raise
    
@app.route('/v1/process-specific-article/<int:article_id>', methods=['POST'])
def process_specific_article(article_id):
    """This endpoint is used to trigger the processing of a specific article asynchronously."""
    article = Article.query.get(article_id)
    if not article:
        return jsonify({"status": "error", "message": "Article not found"}), 404
    article.status = ProcessingStatus.PENDING
    db.session.commit()
    task = process_article_from_db.delay(flag="single", article_id=article_id)
    return jsonify({"status": "success", "message": "Article processing started", "task_id": task.id}), 202

@app.route('/v1/process-articles', methods=['POST'])
def process_articles():
    """This endpoint is used to trigger the processing of articles asynchronously."""
    task = process_article_from_db.delay(flag="all")
    return jsonify({"status": "success", "message": "Article processing started", "task_id": task.id}), 202

def get_task_status(task_id):
    """This function is used to fetch the status of a specific task by its ID."""
    task_result = AsyncResult(task_id, app=celery_app)
    if task_result:
        return jsonify({"status": "success", "message": "Task status fetched successfully", "task_id": task_id, "task_status": task_result.status}), 200
    else:
        return jsonify({"status": "error", "message": "Task not found"}), 404

def fetch_task_status(task_id):
    """This endpoint is used to fetch the status of a specific task by its ID."""
    return get_task_status(task_id)

@app.route('/v1/task-status/<string:task_id>', methods=['GET'])
def task_status(task_id):
    """This endpoint is used to fetch the status of a specific task by its ID."""
    return fetch_task_status(task_id)

if __name__ == '__main__':
    app.run(debug=True)