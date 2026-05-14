FROM rasa/rasa:3.6.0

USER root

WORKDIR /app

# Copy requirements (rasa-sdk needed for action server)
COPY requirements.txt .
RUN pip install --no-cache-dir rasa-sdk==3.6.0 requests==2.31.0 python-dotenv==1.0.0

# Copy project files
COPY . .

# Expose ports
EXPOSE 5005 5055

# Start Rasa server and action server
CMD ["sh", "-c", "rasa run -m models --enable-api --cors '*' & rasa run actions"]
