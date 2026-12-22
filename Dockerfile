FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY agent.py app.py evaluate.py index.html test_app.py feedback_eval.py sandbox_check.py ./
COPY --chown=10001:10001 data/ /app/data/
RUN chown 10001:10001 /app
USER 10001:10001
RUN python -B -c "from agent import connect; connect().close()"
CMD ["python","-m","uvicorn","app:app","--host","0.0.0.0","--port","8088"]
