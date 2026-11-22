# Quick Commerce System

A grocery delivery backend built with FastAPI and PostgreSQL.

## Features
- Customer management (add and list customers)
- Product management (add and list products)
- Health check endpoint
- Interactive API docs with Swagger UI

## Tech Stack
- Python 3.12
- FastAPI
- PostgreSQL + pgAdmin 4
- SQLAlchemy
- Pydantic

## Setup
1. Clone the repo and open the folder.
2. Create a virtual environment: python -m venv venv
3. Activate it: .\venv\Scripts\Activate.ps1
4. Install packages: python -m pip install -r requirements.txt
5. Create a .env file with DB_USER, DB_PASSWORD, DB_HOST, DB_PORT and DB_NAME.
6. Create a database named quick_commerce in pgAdmin.
7. Run the server: uvicorn backend.app.main:app --reload
8. Open http://127.0.0.1:8000/docs

## API Endpoints
- GET / : welcome message
- GET /health : health check
- GET /customers : list customers
- POST /customers : add a customer
- GET /products : list products
- POST /products : add a product

## Author
Prithviraj Vikas Jadhav