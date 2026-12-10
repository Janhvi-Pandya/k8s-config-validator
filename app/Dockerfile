# starting from an existing image
FROM python:3.11-slim

# create a working directory if not present
WORKDIR /app

# copy the requirements file to the working directory
COPY requirements.txt .

# install the dependencies, without keeping pip's download cache
RUN pip install --no-cache-dir -r requirements.txt

# copy the app code last, so code changes don't redo the pip install
COPY main.py .

# create a normal (non-root) user with a fixed numeric id
RUN useradd --uid 10001 --create-home appuser

# run as that user from here on (numeric, so Kubernetes can check runAsNonRoot)
USER 10001

# note only: the app listens on 5000 (does not open anything)
EXPOSE 5000

# command that runs when a container starts (exec form)
CMD ["python", "main.py"]
