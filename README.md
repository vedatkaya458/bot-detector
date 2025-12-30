# Bot Detector

A FastAPI-based bot detection system that analyzes HTTP requests to identify bot traffic using machine learning.

## Features

- **Privacy-First**: IP addresses are hashed using SHA-256 before storage
- **Real-Time Detection**: Middleware automatically scores all incoming requests
- **Machine Learning**: Uses Random Forest classifier for bot detection
- **PostgreSQL Backend**: Stores request data with computed features
- **RESTful API**: Endpoints for scoring, statistics, and request history
- **Training Pipeline**: Scripts to create datasets and train models

## Tech Stack

- **Python 3.11**
- **FastAPI** + **uvicorn** for the web framework
- **PostgreSQL** (via Docker Compose)
- **psycopg3** for database connectivity
- **pandas** + **scikit-learn** + **joblib** for ML training
- **python-dotenv** for environment configuration

## Project Structure

```
bot-detector/
├── app/
│   ├── main.py          # FastAPI application
│   ├── middleware.py    # Bot detection middleware
│   ├── db.py            # Database utilities
│   ├── settings.py      # Configuration
│   ├── schemas.py       # Pydantic models
│   ├── features.py      # Feature extraction
│   └── scorer.py        # Model scoring
├── train/
│   ├── make_dataset.py  # Dataset creation
│   └── train_model.py   # Model training
├── bots/
│   ├── scrape_bot.py    # Scraping bot simulator
│   ├── login_bot.py     # Login bot simulator
│   └── spam_bot.py      # Spam bot simulator
├── models.sql           # Database schema
├── docker-compose.yml   # PostgreSQL setup
├── requirements.txt     # Python dependencies
└── README.md           # This file
```

## Setup

### Prerequisites

- Python 3.11+
- Docker and Docker Compose
- pip

### Installation

1. **Clone or navigate to the project directory:**
   ```bash
   cd bot-detector
   ```

2. **Create a virtual environment:**
   ```bash
   python -m venv venv
   ```

3. **Activate the virtual environment:**
   - On Windows:
     ```bash
     venv\Scripts\activate
     ```
   - On Linux/Mac:
     ```bash
     source venv/bin/activate
     ```

4. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

5. **Set up environment variables:**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` if needed (defaults should work for local development).

6. **Start PostgreSQL:**
   ```bash
   docker-compose up -d
   ```
   Wait a few seconds for the database to initialize.

7. **Initialize the database:**
   The database will be automatically initialized when you start the application, or you can run:
   ```bash
   python -c "from app.db import init_db; init_db()"
   ```

## Usage

### Start the API Server

```bash
uvicorn app.main:app --reload
```

The API will be available at `http://localhost:8000`

### API Endpoints

- `GET /` - Root endpoint
- `GET /health` - Health check
- `POST /score` - Score a request for bot probability
- `GET /requests` - Get recent requests (query params: `limit`, `is_bot`)
- `GET /stats` - Get bot detection statistics

### API Documentation

Once the server is running, visit:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

### Training a Model

1. **Generate some test data** (optional, if you don't have real requests yet):
   ```bash
   python bots/scrape_bot.py
   python bots/login_bot.py
   python bots/spam_bot.py
   ```

2. **Create training dataset:**
   ```bash
   python train/make_dataset.py
   ```
   This will create a dataset from database requests, or generate synthetic data if the database is empty.

3. **Train the model:**
   ```bash
   python train/train_model.py
   ```
   This will train a Random Forest classifier and save it to `models/bot_detector_model.joblib`

### Testing with Bot Simulators

Run the included bot simulators to generate test traffic:

```bash
# Scraping bot (10 requests)
python bots/scrape_bot.py http://localhost:8000 10

# Login bot (10 requests)
python bots/login_bot.py http://localhost:8000 10

# Spam bot (20 requests, 0.1s delay)
python bots/spam_bot.py http://localhost:8000 20 0.1
```

### Viewing Results

1. **Check statistics:**
   ```bash
   curl http://localhost:8000/stats
   ```

2. **View recent requests:**
   ```bash
   curl http://localhost:8000/requests?limit=10
   ```

3. **View only bot requests:**
   ```bash
   curl http://localhost:8000/requests?limit=10&is_bot=true
   ```

## How It Works

1. **Request Processing**: Every HTTP request is intercepted by the middleware
2. **Feature Extraction**: Features are extracted from request headers and metadata:
   - User agent length and bot keywords
   - Path length and depth
   - HTTP method
   - Content length
   - Referer presence
   - Accept-Language header analysis
3. **IP Hashing**: Client IP is hashed using SHA-256 before storage
4. **Scoring**: Features are passed to the trained model for bot probability scoring
5. **Storage**: Request data and scores are stored in PostgreSQL
6. **Response**: Request continues normally (bot detection is non-blocking)

## Configuration

Edit `.env` to configure:

- `DATABASE_URL`: PostgreSQL connection string
- `APP_ENV`: Application environment (development/production)
- `LOG_LEVEL`: Logging level
- `SECRET_KEY`: Secret key for security (change in production!)

## Database Schema

The `requests` table stores:
- Hashed IP addresses (SHA-256)
- Request metadata (user agent, path, method, etc.)
- Computed features (automatically calculated via triggers)
- Bot score (0.0 to 1.0)
- Bot classification (boolean)

See `models.sql` for the complete schema.

## Development

### Running Tests

You can test the API using curl or the included bot simulators:

```bash
# Test health endpoint
curl http://localhost:8000/health

# Test scoring endpoint
curl -X POST http://localhost:8000/score \
  -H "Content-Type: application/json" \
  -H "User-Agent: Mozilla/5.0"
```

### Adding Features

To add new features for bot detection:

1. Update `app/features.py` to extract the new feature
2. Update `app/schemas.py` if needed
3. Update `models.sql` to add the feature column
4. Retrain the model with `train/train_model.py`

## Security Notes

- **IP Hashing**: IP addresses are hashed using SHA-256. The original IP cannot be recovered.
- **Environment Variables**: Never commit `.env` files. Use `.env.example` as a template.
- **Production**: Change `SECRET_KEY` and use proper database credentials in production.

## Troubleshooting

### Database Connection Issues

- Ensure Docker Compose is running: `docker-compose ps`
- Check database logs: `docker-compose logs postgres`
- Verify connection string in `.env`

### Model Not Found

- Train a model first: `python train/train_model.py`
- Check that `models/bot_detector_model.joblib` exists
- The scorer will use a default score (0.5) if no model is found

### Import Errors

- Ensure virtual environment is activated
- Install dependencies: `pip install -r requirements.txt`
- Check Python version: `python --version` (should be 3.11+)

## License

This project is provided as-is for educational and development purposes.

