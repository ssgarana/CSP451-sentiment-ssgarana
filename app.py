from flask import Flask, render_template, request, redirect, url_for
import os, requests, uuid
from azure.cosmos import CosmosClient, exceptions
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

# Load environment variables
TEXT_ENDPOINT = os.getenv("TEXT_ENDPOINT", "").rstrip('/')
TEXT_KEY = os.getenv("TEXT_KEY")
COSMOS_URI = os.getenv("COSMOS_URI")
COSMOS_KEY = os.getenv("COSMOS_KEY")
COSMOS_DB = os.getenv("COSMOS_DB")
COSMOS_CONTAINER = os.getenv("COSMOS_CONTAINER")

# Debug prints for env variables
print("TEXT_ENDPOINT:", TEXT_ENDPOINT)
print("TEXT_KEY:", TEXT_KEY)
print("COSMOS_URI:", COSMOS_URI)
print("COSMOS_KEY:", COSMOS_KEY)
print("COSMOS_DB:", COSMOS_DB)
print("COSMOS_CONTAINER:", COSMOS_CONTAINER)

# Setup Cosmos client with error handling
try:
    cosmos_client = CosmosClient(COSMOS_URI, credential=COSMOS_KEY)
    database = cosmos_client.get_database_client(COSMOS_DB)
    container = database.get_container_client(COSMOS_CONTAINER)
    # Test connection by reading container properties
    container.read()
    print("Connected to CosmosDB successfully!")
except exceptions.CosmosResourceNotFoundError:
    print(f"ERROR: Database '{COSMOS_DB}' or container '{COSMOS_CONTAINER}' not found in CosmosDB.")
    container = None
except exceptions.CosmosHttpResponseError as e:
    print("ERROR: CosmosDB connection failed:", e)
    container = None

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/analyze', methods=['POST'])
def analyze():
    text = request.form.get('text', '').strip()
    if not text:
        return redirect(url_for('index'))

    # Sentiment API request
    docs = {"documents": [{"id":"1", "language":"en", "text": text}]}
    headers = {"Ocp-Apim-Subscription-Key": TEXT_KEY}
    url = TEXT_ENDPOINT + "/text/analytics/v3.1/sentiment"
    resp = requests.post(url, headers=headers, json=docs)
    data = resp.json()

    if 'documents' not in data or len(data['documents']) == 0:
        sentiment = "error"
        scores = {}
    else:
        sentiment = data['documents'][0]['sentiment']
        scores = data['documents'][0].get('confidenceScores', {})

    # store item in cosmos if connection is valid
    if container:
        item = {
            "id": str(uuid.uuid4()),
            "text": text,
            "sentiment": sentiment,
            "scores": scores
        }
        try:
            container.create_item(item)
            print("Item saved to CosmosDB.")
        except exceptions.CosmosHttpResponseError as e:
            print("Failed to save item to CosmosDB:", e)
    else:
        print("Skipping CosmosDB save because connection is invalid.")

    return render_template('result.html', text=text, sentiment=sentiment, scores=scores)

if __name__ == '__main__':
    app.run(debug=True)
