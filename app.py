from datetime import datetime, timezone
from enum import StrEnum
import os
from sqlalchemy.exc import IntegrityError

from celery import shared_task
from celery.result import AsyncResult

from flask import Flask, jsonify, request
from flask_sqlalchemy import SQLAlchemy

from helper.celery_util import celery_init_app
from helper.util import generate_summary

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
    content = db.Column(db.Text, nullable=False)
    status = db.Column(db.Enum(ProcessingStatus), default=ProcessingStatus.PENDING, nullable=False)
    category = db.Column(db.String(100), nullable=False)
    summary = db.Column(db.Text, nullable=True)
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

@app.route('/health-check', methods=['GET'])
def health_check():
    """This endpoint is used to check the health of the application."""
    return jsonify({'status': 'ok', 'message': 'Application is running successfully.'}), 200


@app.route('/articles', methods=['POST'])
def create_article():
    """This endpoint is used to create the article."""
    "Payload example: {\"company_name\": \"Company A\", \"title\": \"Article Title\", \"url\": \"https://example.com/article\", \"content\": \"This is the content of the article.\", \"status\": \"published\", \"category\": \"Technology\", \"summary\": \"This is a summary of the article.\"}"
    data = request.get_json()
    try:
        article = Article(
            company_name=data['company_name'],
            title=data['title'],
            url=data['url'],
            content=data['content'],
            category=data['category'],
            status=ProcessingStatus(data.get('status', ProcessingStatus.PENDING)),
            summary= generate_summary(data['content']),
            created_at=datetime.now(timezone.utc)
        )
        db.session.add(article)
        db.session.commit()
        return jsonify(article.to_dict()), 201
    except IntegrityError as e:
        error='Company name must be unique. An article with this company name already exists.'
        db.session.rollback()
        return jsonify({'error': error}), 400

def get_article(article_id):
    """This function is used to fetch a specific article by its ID."""
    article = Article.query.get(article_id)
    if article:
        return jsonify({"status": "success", "message": "Article fetched successfully", "data": article.to_dict()}), 200
    else:
        return jsonify({"status": "error", "message": "Article not found"}), 404

@app.route('/articles/<int:article_id>', methods=['GET'])
def fetch_article(article_id):
    """This endpoint is used to fetch a specific article by its ID."""
    return get_article(article_id)

@app.route('/articles', methods=['GET'])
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
    return jsonify({"status": "success", "message": "Articles fetched successfully", "data": [article.to_dict() for article in articles]}), 200

"""Define a Celery task to process articles asynchronously."""
# Define a background task
@shared_task(ignore_result=False)
def process_article_from_db(a: int, b: int) -> int:
    return a + b


if __name__ == '__main__':
    app.run(debug=True)